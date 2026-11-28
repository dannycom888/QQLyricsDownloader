// SPDX-License-Identifier: GPL-3.0-only
// QQ Music access, following the feasibility-verified approach:
// - Search: QQ web classic endpoint client_search_cp (the LDDC Lite search
//   endpoints return code 2001 with empty results under oversea sessions).
// - Lyrics: LDDC's musicu.fcg GetPlayLyricInfo request (anonymous), then
//   QRC decryption via QrcDecrypt.
package com.dannycom888.qqlyrics.net

import android.util.Base64
import com.dannycom888.qqlyrics.core.QrcDecrypt
import com.dannycom888.qqlyrics.core.SongCandidate
import org.json.JSONArray
import org.json.JSONObject

class QqApi {

    data class LyricResponse(
        /** Decrypted lyric payload (QRC XML when qrc, plain LRC otherwise), or null. */
        val decrypted: String?,
        /** Response "qrc_t" flag: "1" means the lyric payload is QRC. */
        val qrcT: String,
        val lrcT: String,
        val rawLyricEmpty: Boolean,
    )

    private var session: JSONObject? = null

    // ---- classic search -------------------------------------------------

    fun classicSearch(keyword: String): List<SongCandidate> {
        val url = "https://c.y.qq.com/soso/fcgi-bin/client_search_cp" +
            "?p=1&n=20&w=${Http.encode(keyword)}&format=json&inCharset=utf8&outCharset=utf-8" +
            "&notice=0&platform=yqq.json&needNewCode=1"
        val text = Http.get(
            url,
            mapOf("User-Agent" to "Mozilla/5.0", "Referer" to "https://y.qq.com/"),
        )
        val list: JSONArray = JSONObject(text)
            .optJSONObject("data")?.optJSONObject("song")?.optJSONArray("list")
            ?: return emptyList()
        val out = mutableListOf<SongCandidate>()
        for (i in 0 until list.length()) {
            val s = list.optJSONObject(i) ?: continue
            val singers = s.optJSONArray("singer")
            val artist = buildString {
                if (singers != null) {
                    for (j in 0 until singers.length()) {
                        if (j > 0) append("/")
                        append(singers.optJSONObject(j)?.optString("name") ?: "")
                    }
                }
            }
            out.add(
                SongCandidate(
                    songId = s.optLong("songid"),
                    mid = s.optString("songmid").ifEmpty { null },
                    title = s.optString("songname"),
                    artist = artist,
                    album = s.optString("albumname"),
                    durationSec = s.optInt("interval"),
                ),
            )
        }
        return out
    }

    // ---- musicu session + lyric fetch (LDDC QMAPI approach) --------------

    private fun ensureSession() {
        if (session != null) return
        val param = JSONObject().put("caller", 0).put("uid", "0").put("vkey", 0)
        val data = musicuRequest("GetSession", "music.getSession.session", param, withSession = false)
        session = data?.optJSONObject("session")
    }

    private fun commJson(withSession: Boolean): JSONObject {
        val comm = JSONObject()
        comm.put("ct", 11)
        comm.put("cv", "1003006")
        comm.put("v", "1003006")
        comm.put("os_ver", "15")
        comm.put("phonetype", "24122RKC7C")
        comm.put(
            "rom",
            "Redmi/miro/miro:15/AE3A.240806.005/OS2.0.10${listOf("5", "4", "2").random()}.0.VOMCNXM:user/release-keys",
        )
        comm.put("tmeAppID", "qqmusiclight")
        comm.put("nettype", "NETWORK_WIFI")
        comm.put("udid", "0")
        if (withSession) {
            session?.let {
                comm.put("uid", it.optString("uid"))
                comm.put("sid", it.optString("sid"))
                comm.put("userip", it.optString("userip"))
            }
        }
        return comm
    }

    private fun musicuRequest(
        method: String,
        module: String,
        param: JSONObject,
        withSession: Boolean = true,
    ): JSONObject? {
        val request = JSONObject()
            .put("method", method)
            .put("module", module)
            .put("param", param)
        val body = JSONObject()
            .put("comm", commJson(withSession))
            .put("request", request)
            .toString()
        val text = Http.postJson(
            "https://u.y.qq.com/cgi-bin/musicu.fcg",
            body,
            mapOf(
                "Cookie" to "tmeLoginType=-1;",
                "User-Agent" to "okhttp/3.14.9",
            ),
        )
        val root = JSONObject(text)
        val req = root.optJSONObject("request")
        val code = root.optInt("code", -1)
        val reqCode = req?.optInt("code", -1) ?: -1
        if (code != 0 || reqCode != 0) {
            throw IllegalStateException("QQ接口错误，错误码：${if (code != 0) code else reqCode}")
        }
        return req?.optJSONObject("data")
    }

    /** Fetches and decrypts the lyric for one candidate (LDDC GetPlayLyricInfo). */
    fun fetchLyric(candidate: SongCandidate): LyricResponse {
        ensureSession()
        fun b64(s: String): String =
            Base64.encodeToString(s.toByteArray(Charsets.UTF_8), Base64.NO_WRAP)

        val param = JSONObject()
        param.put("albumName", b64(candidate.album))
        param.put("crypt", 1)
        param.put("ct", 19)
        param.put("cv", 2111)
        param.put("interval", candidate.durationSec)
        param.put("lrc_t", 0)
        param.put("qrc", 1)
        param.put("qrc_t", 0)
        param.put("roma", 1)
        param.put("roma_t", 0)
        param.put("singerName", b64(candidate.artist))
        param.put("songID", candidate.songId)
        param.put("songName", b64(candidate.title))
        param.put("trans", 1)
        param.put("trans_t", 0)
        param.put("type", 0)

        val data = musicuRequest("GetPlayLyricInfo", "music.musichallSong.PlayLyricInfo", param)
            ?: return LyricResponse(null, "0", "0", rawLyricEmpty = true)
        val enc = data.optString("lyric")
        val qrcT = data.opt("qrc_t")?.toString() ?: "0"
        val lrcT = data.opt("lrc_t")?.toString() ?: "0"
        if (enc.isEmpty()) return LyricResponse(null, qrcT, lrcT, rawLyricEmpty = true)
        val decrypted = QrcDecrypt.decryptHex(enc)
        return LyricResponse(decrypted, qrcT, lrcT, rawLyricEmpty = false)
    }
}
