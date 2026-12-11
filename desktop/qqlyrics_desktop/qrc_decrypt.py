# SPDX-License-Identifier: GPL-3.0-only
# QRC decryption ported from LDDC (https://github.com/chenmozhijin/LDDC):
# hex decode -> Triple-DES decrypt (LDDC's own DES variant, see tripledes.py;
# it is NOT FIPS-standard, platform DESede gives different bytes)
# -> zlib inflate -> UTF-8. CLOUD type only (no local qmc1 path).
from __future__ import annotations

import zlib

from .tripledes import DECRYPT, tripledes_crypt, tripledes_key_setup

QRC_KEY = b"!@#)(*$%123ZXC!@!@#)(NHL"


class DecryptException(Exception):
    pass


def hex_to_bytes(hex_str: str) -> bytes:
    clean = hex_str.strip()
    if len(clean) % 2 != 0:
        raise ValueError("hex length must be even")
    return bytes.fromhex(clean)


def decrypt_hex(encrypted_hex: str) -> str:
    if not encrypted_hex or not encrypted_hex.strip():
        raise DecryptException("没有可解密的数据")
    return decrypt_bytes(hex_to_bytes(encrypted_hex))


def decrypt_bytes(encrypted: bytes) -> str:
    try:
        schedule = tripledes_key_setup(QRC_KEY, DECRYPT)
        data = bytearray()
        # LDDC iterates in 8-byte steps, passing the remaining slice; its
        # crypt() consumes the first 8 bytes of each slice.
        src = bytearray(encrypted)
        for i in range(0, len(src), 8):
            data += tripledes_crypt(src[i:], schedule)
        inflated = zlib.decompress(bytes(data))
        if not inflated:
            raise DecryptException("QRC解密失败：解压无输出")
        return inflated.decode("utf-8")
    except DecryptException:
        raise
    except Exception as e:  # noqa: BLE001
        raise DecryptException("QRC解密失败") from e
