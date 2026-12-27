package com.vpngen.shared

import kotlinx.browser.document
import kotlinx.browser.localStorage
import kotlinx.browser.window
import kotlinx.serialization.json.Json
import org.w3c.dom.HTMLAnchorElement

actual fun apiBaseUrl(): String =
    (window.asDynamic().API_BASE_URL as? String)?.takeIf { it.isNotBlank() } ?: window.location.origin

actual object TokenStorage {
    actual fun get(): String? = localStorage.getItem("vpngen_token")
    actual fun set(token: String?) { if (token == null) localStorage.removeItem("vpngen_token") else localStorage.setItem("vpngen_token", token) }
}

actual fun openUrl(url: String) { window.open(url, "_blank") }

private val cacheJson = Json { ignoreUnknownKeys = true }
private fun cacheKey(id: Int) = "vpn_file_$id"

actual fun saveAndDownloadVpnFile(id: Int, filename: String, contentBase64: String): Boolean {
    // Le cache peut échouer (quota du navigateur plein) : le téléchargement est tenté quand même.
    runCatching {
        localStorage.setItem(cacheKey(id), cacheJson.encodeToString(CachedVpnFile.serializer(), CachedVpnFile(id, filename, contentBase64)))
    }
    return downloadVpnFileFromBase64(filename, contentBase64)
}

actual fun getCachedVpnFile(id: Int): CachedVpnFile? {
    val raw = localStorage.getItem(cacheKey(id)) ?: return null
    return runCatching { cacheJson.decodeFromString(CachedVpnFile.serializer(), raw) }.getOrNull()
}

actual fun downloadVpnFileFromBase64(filename: String, contentBase64: String): Boolean = runCatching {
    val link = document.createElement("a") as HTMLAnchorElement
    link.href = "data:application/octet-stream;base64,$contentBase64"
    link.download = filename
    link.style.display = "none"
    document.body?.appendChild(link)
    link.click()
    link.remove()
}.isSuccess
