// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.net

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

object Http {

    private const val TIMEOUT_MS = 30_000

    fun encode(value: String): String = URLEncoder.encode(value, "UTF-8")

    fun get(url: String, headers: Map<String, String> = emptyMap()): String {
        val conn = open(URL(url))
        headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
        conn.requestMethod = "GET"
        return read(conn)
    }

    fun postJson(url: String, body: String, headers: Map<String, String> = emptyMap()): String {
        val conn = open(URL(url))
        headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
        conn.requestMethod = "POST"
        conn.doOutput = true
        conn.setRequestProperty("Content-Type", "application/json")
        conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
        return read(conn)
    }

    private fun open(url: URL): HttpURLConnection {
        val conn = url.openConnection() as HttpURLConnection
        conn.connectTimeout = TIMEOUT_MS
        conn.readTimeout = TIMEOUT_MS
        conn.instanceFollowRedirects = true
        return conn
    }

    private fun read(conn: HttpURLConnection): String {
        val code = conn.responseCode
        val stream = if (code in 200..299) conn.inputStream else conn.errorStream
        val text = stream?.readBytes()?.toString(Charsets.UTF_8) ?: ""
        if (code !in 200..299) throw IOException("HTTP $code: ${text.take(200)}")
        return text
    }
}
