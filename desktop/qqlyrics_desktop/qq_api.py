# SPDX-License-Identifier: GPL-3.0-only
# QQ Music access, following the feasibility-verified approach used by
# the Android app. Transport: httpx (HTTP/2, like LDDC) when available --
# measured 10/10 success vs 2/10 for stdlib urllib through a proxied
# network, where HTTP/1.1 responses from u.y.qq.com get truncated
# (IncompleteRead); urllib remains as the fallback when httpx is absent.
# - Search: QQ web classic endpoint client_search_cp (the LDDC Lite search
#   endpoints return code 2001 with empty results under oversea sessions).
# - Lyrics: LDDC's musicu.fcg GetPlayLyricInfo request (anonymous), then
#   QRC decryption via qrc_decrypt.
from __future__ import annotations

import http.client
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from base64 import b64encode
from dataclasses import dataclass

from .models import SongCandidate
from .qrc_decrypt import decrypt_hex

_TIMEOUT = 30
_RETRIES = 5

_TRANSIENT = (
    http.client.IncompleteRead,
    http.client.RemoteDisconnected,
    ConnectionError,
    TimeoutError,
    urllib.error.URLError,
)

try:  # optional but strongly preferred transport
    import httpx as _httpx
except Exception:  # noqa: BLE001
    _httpx = None

# Some environments ship a NO_PROXY containing bracketed IPv6 entries like
# "[::1]", which makes httpx's proxy parsing fail with "Invalid port".
# Sanitize it the same way the feasibility test did.
import os as _os
for _var in ("NO_PROXY", "no_proxy"):
    if "[" in _os.environ.get(_var, ""):
        _os.environ[_var] = "localhost,127.0.0.1"

_httpx_client = None


def _httpx_get_client():
    global _httpx_client
    if _httpx_client is None:
        _httpx_client = _httpx.Client(timeout=_TIMEOUT, http2=True, follow_redirects=True)
    return _httpx_client


def _read_with_retries(do_request) -> str:
    """Runs do_request() with retries on transient connection failures
    (observed through proxied egress: IncompleteRead / RemoteDisconnected
    on HTTP/1.1; httpx transport errors)."""
    last_exc: Exception | None = None
    for attempt in range(_RETRIES):
        try:
            return do_request()
        except Exception as e:  # noqa: BLE001
            if _httpx is not None and isinstance(e, _httpx.TransportError):
                last_exc = e
            elif isinstance(e, _TRANSIENT):
                last_exc = e
            else:
                raise
            if attempt < _RETRIES - 1:
                time.sleep(1.5 * (attempt + 1))
    raise last_exc  # type: ignore[misc]


def _http_get(url: str, headers: dict) -> str:
    if _httpx is not None:
        def do():
            resp = _httpx_get_client().get(url, headers={**headers, "Accept-Encoding": "identity"})
            resp.raise_for_status()
            return resp.text
        return _read_with_retries(do)
    req = urllib.request.Request(
        url, headers={**headers, "Accept-Encoding": "identity"}, method="GET")
    return _read_with_retries(lambda: _urllib_read(req))


def _http_post_json(url: str, body: str, headers: dict) -> str:
    if _httpx is not None:
        def do():
            resp = _httpx_get_client().post(
                url, content=body.encode("utf-8"),
                headers={**headers, "Content-Type": "application/json", "Accept-Encoding": "identity"})
            resp.raise_for_status()
            return resp.text
        return _read_with_retries(do)
    req = urllib.request.Request(
        url, data=body.encode("utf-8"),
        headers={**headers, "Content-Type": "application/json", "Accept-Encoding": "identity"},
        method="POST")
    return _read_with_retries(lambda: _urllib_read(req))


def _urllib_read(req: urllib.request.Request) -> str:
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
        return resp.read().decode("utf-8", errors="replace")


@dataclass
class LyricResponse:
    decrypted: str | None
    qrc_t: str
    lrc_t: str
    raw_lyric_empty: bool


class QqApi:
    def __init__(self) -> None:
        self._session: dict | None = None

    # ---- classic search -------------------------------------------------

    def classic_search(self, keyword: str) -> list:
        params = {
            "p": 1, "n": 20, "w": keyword, "format": "json",
            "inCharset": "utf8", "outCharset": "utf-8", "notice": 0,
            "platform": "yqq.json", "needNewCode": 1,
        }
        url = "https://c.y.qq.com/soso/fcgi-bin/client_search_cp?" + urllib.parse.urlencode(params)
        text = _http_get(url, {"User-Agent": "Mozilla/5.0", "Referer": "https://y.qq.com/"})
        root = json.loads(text)
        lst = (((root.get("data") or {}).get("song") or {}).get("list")) or []
        out = []
        for s in lst:
            artist = "/".join(x.get("name", "") for x in (s.get("singer") or []))
            out.append(SongCandidate(
                song_id=int(s.get("songid") or 0),
                mid=s.get("songmid") or None,
                title=s.get("songname") or "",
                artist=artist,
                album=s.get("albumname") or "",
                duration_sec=int(s.get("interval") or 0),
            ))
        return out

    # ---- musicu session + lyric fetch (LDDC QMAPI approach) -------------

    def _comm(self, with_session: bool) -> dict:
        comm = {
            "ct": 11, "cv": "1003006", "v": "1003006", "os_ver": "15",
            "phonetype": "24122RKC7C",
            "rom": "Redmi/miro/miro:15/AE3A.240806.005/OS2.0.10"
                   + random.choice(["5", "4", "2"]) + ".0.VOMCNXM:user/release-keys",
            "tmeAppID": "qqmusiclight", "nettype": "NETWORK_WIFI", "udid": "0",
        }
        if with_session and self._session:
            comm["uid"] = self._session.get("uid", "")
            comm["sid"] = self._session.get("sid", "")
            comm["userip"] = self._session.get("userip", "")
        return comm

    def _musicu_request(self, method: str, module: str, param: dict, with_session: bool = True) -> dict | None:
        body = json.dumps(
            {"comm": self._comm(with_session),
             "request": {"method": method, "module": module, "param": param}},
            ensure_ascii=False, separators=(",", ":"),
        )
        text = _http_post_json(
            "https://u.y.qq.com/cgi-bin/musicu.fcg", body,
            {"Cookie": "tmeLoginType=-1;", "User-Agent": "okhttp/3.14.9"},
        )
        root = json.loads(text)
        req = root.get("request") or {}
        code = root.get("code", -1)
        req_code = req.get("code", -1)
        if code != 0 or req_code != 0:
            raise RuntimeError(f"QQ接口错误，错误码：{code if code != 0 else req_code}")
        return req.get("data")

    def _ensure_session(self) -> None:
        if self._session is not None:
            return
        data = self._musicu_request(
            "GetSession", "music.getSession.session",
            {"caller": 0, "uid": "0", "vkey": 0}, with_session=False,
        )
        self._session = (data or {}).get("session") or {}

    # ---- lyric fetch ------------------------------------------------------

    def fetch_lyric(self, candidate: SongCandidate) -> LyricResponse:
        """Fetches and decrypts the lyric for one candidate (LDDC
        GetPlayLyricInfo). Raises on network/API/decrypt errors."""
        self._ensure_session()

        def b64(s: str) -> str:
            return b64encode(s.encode("utf-8")).decode()

        param = {
            "albumName": b64(candidate.album), "crypt": 1, "ct": 19, "cv": 2111,
            "interval": candidate.duration_sec, "lrc_t": 0, "qrc": 1, "qrc_t": 0,
            "roma": 1, "roma_t": 0, "singerName": b64(candidate.artist),
            "songID": candidate.song_id, "songName": b64(candidate.title),
            "trans": 1, "trans_t": 0, "type": 0,
        }
        data = self._musicu_request("GetPlayLyricInfo", "music.musichallSong.PlayLyricInfo", param)
        if data is None:
            return LyricResponse(None, "0", "0", raw_lyric_empty=True)
        enc = data.get("lyric") or ""
        qrc_t = str(data.get("qrc_t", "0"))
        lrc_t = str(data.get("lrc_t", "0"))
        if not enc:
            return LyricResponse(None, qrc_t, lrc_t, raw_lyric_empty=True)
        decrypted = decrypt_hex(enc)
        return LyricResponse(decrypted, qrc_t, lrc_t, raw_lyric_empty=False)
