package com.vpngen.shared

import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import android.widget.Toast
import java.io.File

/** Initialisé par MainActivity au démarrage. */
object AndroidContext {
    lateinit var app: Context
    var baseUrl: String = "http://10.0.2.2:8000"
}

actual fun apiBaseUrl(): String = AndroidContext.baseUrl

actual object TokenStorage {
    private val prefs get() = AndroidContext.app.getSharedPreferences("vpngen", Context.MODE_PRIVATE)
    actual fun get(): String? = prefs.getString("token", null)
    actual fun set(token: String?) { prefs.edit().apply { if (token == null) remove("token") else putString("token", token) }.apply() }
}

actual fun openUrl(url: String) {
    AndroidContext.app.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}

/** Nom de fichier sans séparateur de dossier. */
private fun safeName(filename: String): String =
    filename.replace(Regex("[/\\\\:*?\"<>|]"), "_").ifBlank { "fichier_vpn" }

/** Cache privé de l'app : files/vpn_cache/<id>/<nom du fichier>. */
private fun cacheDir(id: Int): File = File(AndroidContext.app.filesDir, "vpn_cache/$id")

actual fun saveAndDownloadVpnFile(id: Int, filename: String, contentBase64: String): Boolean {
    val bytes = runCatching { Base64.decode(contentBase64, Base64.DEFAULT) }.getOrElse { return false }
    runCatching {
        val dir = cacheDir(id).apply { deleteRecursively(); mkdirs() }
        File(dir, safeName(filename)).writeBytes(bytes)
    }
    return writeToDownloads(safeName(filename), bytes)
}

actual fun getCachedVpnFile(id: Int): CachedVpnFile? {
    val file = cacheDir(id).listFiles()?.firstOrNull { it.isFile } ?: return null
    return runCatching {
        CachedVpnFile(id, file.name, Base64.encodeToString(file.readBytes(), Base64.NO_WRAP))
    }.getOrNull()
}

actual fun downloadVpnFileFromBase64(filename: String, contentBase64: String): Boolean {
    val bytes = runCatching { Base64.decode(contentBase64, Base64.DEFAULT) }.getOrElse { return false }
    return writeToDownloads(safeName(filename), bytes)
}

/**
 * Android 10+ : dossier public Téléchargements (MediaStore, aucune permission).
 * Android 7 à 9 : dossier Téléchargements propre à l'app (aucune permission).
 */
private fun writeToDownloads(name: String, bytes: ByteArray): Boolean {
    val ctx = AndroidContext.app
    val ok = runCatching {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val resolver = ctx.contentResolver
            val values = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, name)
                put(MediaStore.Downloads.MIME_TYPE, "application/octet-stream")
                put(MediaStore.Downloads.IS_PENDING, 1)
            }
            val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                ?: error("Téléchargements indisponible")
            resolver.openOutputStream(uri)?.use { it.write(bytes) } ?: error("Écriture impossible")
            values.clear()
            values.put(MediaStore.Downloads.IS_PENDING, 0)
            resolver.update(uri, values, null, null)
        } else {
            val dir = ctx.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS) ?: File(ctx.filesDir, "downloads")
            dir.mkdirs()
            File(dir, name).writeBytes(bytes)
        }
    }.isSuccess
    runCatching {
        Toast.makeText(ctx, if (ok) "$name enregistré dans Téléchargements" else "Enregistrement impossible", Toast.LENGTH_SHORT).show()
    }
    return ok
}
