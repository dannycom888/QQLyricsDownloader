# SPDX-License-Identifier: GPL-3.0-only
"""Real MP3 duration in seconds.

Strategy (first that succeeds wins):
1. mutagen, when installed (the Windows exe build bundles it — see
   requirements.txt / the GitHub Actions workflow).
2. A stdlib MPEG-audio frame walk: parse every frame header, sum
   samples-per-frame / sample-rate. Handles VBR correctly.
3. ffprobe, when present on PATH.

Raises DurationError when all three fail (the song is then skipped during
library scan, mirroring the Android app skipping unreadable durations).
"""
from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path


class DurationError(Exception):
    pass


def mp3_duration(path) -> float:
    path = Path(path)
    try:
        return _duration_mutagen(path)
    except Exception:
        pass
    try:
        return _duration_frames(path)
    except Exception:
        pass
    try:
        return _duration_ffprobe(path)
    except Exception as e:  # noqa: BLE001
        raise DurationError(f"无法读取时长：{path.name}") from e


def _duration_mutagen(path: Path) -> float:
    from mutagen.mp3 import MP3  # imported lazily; optional dependency

    length = MP3(str(path)).info.length
    if not length or length <= 0:
        raise DurationError("mutagen returned no length")
    return float(length)


# ---- stdlib MPEG frame walk ---------------------------------------------

_BITRATES_V1 = {  # MPEG1, kbps by (layer, bitrate_index 1..14)
    1: [32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448],
    2: [32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384],
    3: [32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
}
_BITRATES_V2 = {  # MPEG2 / 2.5
    1: [32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256],
    2: [8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
    3: [8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}
_SAMPLE_RATES = {
    3: [44100, 48000, 32000],      # MPEG1 (version bits 0b11)
    2: [22050, 24000, 16000],      # MPEG2 (0b10)
    0: [11025, 12000, 8000],       # MPEG2.5 (0b00)
}
_SAMPLES_PER_FRAME = {1: 384, 2: 1152, 3: 1152}  # layer -> samples (MPEG1)


def _skip_id3v2(data: bytes) -> int:
    if len(data) >= 10 and data[:3] == b"ID3":
        size = 0
        for b in data[6:10]:
            size = (size << 7) | (b & 0x7F)
        return 10 + size
    return 0


def _duration_frames(path: Path) -> float:
    data = path.read_bytes()
    pos = _skip_id3v2(data)
    total_samples = 0
    sample_rate_ref = None
    frames = 0
    n = len(data)
    while pos + 4 <= n:
        if data[pos] != 0xFF or (data[pos + 1] & 0xE0) != 0xE0:
            pos += 1
            continue
        header = struct.unpack(">I", data[pos:pos + 4])[0]
        version = (header >> 19) & 0x3
        layer = (header >> 17) & 0x3
        if version == 1 or layer == 0:
            pos += 1
            continue
        # header layer bits: 01 = Layer III, 10 = Layer II, 11 = Layer I
        layer_bits = (header >> 17) & 0x3
        layer_num = {3: 1, 2: 2, 1: 3}[layer_bits]
        br_idx = (header >> 12) & 0xF
        sr_idx = (header >> 10) & 0x3
        if br_idx == 0 or br_idx == 15 or sr_idx == 3:
            pos += 1
            continue
        padding = (header >> 9) & 0x1
        if version == 3:
            bitrate = _BITRATES_V1[layer_num][br_idx - 1] * 1000
        else:
            bitrate = _BITRATES_V2[layer_num][br_idx - 1] * 1000
        sample_rate = _SAMPLE_RATES[version][sr_idx]
        if layer_num == 1:
            frame_len = (12 * bitrate // sample_rate + padding) * 4
            spf = 384
        elif layer_num == 2:
            frame_len = 144 * bitrate // sample_rate + padding
            spf = 1152
        else:
            frame_len = (144 if version == 3 else 72) * bitrate // sample_rate + padding
            spf = 1152 if version == 3 else 576
        if frame_len < 4:
            pos += 1
            continue
        if sample_rate_ref is None:
            sample_rate_ref = sample_rate
        total_samples += spf
        frames += 1
        pos += frame_len
    if frames == 0 or not sample_rate_ref:
        raise DurationError("no MPEG frames found")
    return total_samples / sample_rate_ref


def _duration_ffprobe(path: Path) -> float:
    exe = shutil.which("ffprobe")
    if not exe:
        raise DurationError("ffprobe not found")
    out = subprocess.run(
        [exe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, timeout=30,
    )
    if out.returncode != 0:
        raise DurationError("ffprobe failed")
    return float(out.stdout.strip())
