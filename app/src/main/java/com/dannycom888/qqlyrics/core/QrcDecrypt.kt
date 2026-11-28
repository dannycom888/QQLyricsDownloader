// SPDX-License-Identifier: GPL-3.0-only
// QRC decryption ported from LDDC (https://github.com/chenmozhijin/LDDC):
// hex decode -> Triple-DES decrypt (LDDC's own DES variant, see TripleDes.kt;
// it is NOT FIPS-standard, platform DESede gives different bytes)
// -> zlib inflate -> UTF-8.
package com.dannycom888.qqlyrics.core

import java.io.ByteArrayOutputStream
import java.util.zip.Inflater

object QrcDecrypt {

    private val QRC_KEY = "!@#)(*\$%123ZXC!@!@#)(NHL".toByteArray(Charsets.US_ASCII)

    class DecryptException(message: String, cause: Throwable? = null) : Exception(message, cause)

    fun hexToBytes(hex: String): ByteArray {
        val clean = hex.trim()
        require(clean.length % 2 == 0) { "hex length must be even" }
        val out = ByteArray(clean.length / 2)
        var i = 0
        while (i < clean.length) {
            val hi = Character.digit(clean[i], 16)
            val lo = Character.digit(clean[i + 1], 16)
            require(hi >= 0 && lo >= 0) { "invalid hex" }
            out[i / 2] = ((hi shl 4) or lo).toByte()
            i += 2
        }
        return out
    }

    /** Decrypts an encrypted QRC payload given as a hex string (QrcType CLOUD). */
    fun decryptHex(encryptedHex: String): String {
        if (encryptedHex.isBlank()) throw DecryptException("没有可解密的数据")
        return decryptBytes(hexToBytes(encryptedHex))
    }

    fun decryptBytes(encrypted: ByteArray): String {
        try {
            val schedules = TripleDes.keySetup(QRC_KEY, TripleDes.DECRYPT)
            val out = ByteArrayOutputStream(encrypted.size)
            var i = 0
            while (i + 8 <= encrypted.size) {
                out.write(TripleDes.cryptBlock(encrypted.copyOfRange(i, i + 8), schedules))
                i += 8
            }
            val inflated = inflate(out.toByteArray())
            return inflated.toString(Charsets.UTF_8)
        } catch (e: DecryptException) {
            throw e
        } catch (e: Exception) {
            throw DecryptException("QRC解密失败", e)
        }
    }

    private fun inflate(data: ByteArray): ByteArray {
        val inflater = Inflater()
        inflater.setInput(data)
        val out = ByteArrayOutputStream(data.size * 3)
        val buf = ByteArray(8192)
        while (!inflater.finished()) {
            val n = inflater.inflate(buf)
            if (n == 0) {
                if (inflater.needsInput() || inflater.needsDictionary()) break
            } else {
                out.write(buf, 0, n)
            }
        }
        inflater.end()
        val bytes = out.toByteArray()
        if (bytes.isEmpty()) throw DecryptException("QRC解密失败：解压无输出")
        return bytes
    }
}
