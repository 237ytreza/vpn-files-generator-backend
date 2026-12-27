package com.vpngen.shared

/** Adresse du serveur (Android : BuildConfig, site : window.API_BASE_URL). */
expect fun apiBaseUrl(): String
/** Jeton de connexion conservé sur l'appareil. */
expect object TokenStorage {
    fun get(): String?
    fun set(token: String?)
}
/** Ouvre un lien (téléchargement d'un fichier généré). */
expect fun openUrl(url: String)

/**
 * Garde le fichier généré dans le cache local de l'appareil puis le télécharge.
 * Web : localStorage (`vpn_file_<id>`) + téléchargement navigateur.
 * Android : stockage privé de l'app + dossier Téléchargements.
 * Renvoie false si l'enregistrement a échoué.
 */
expect fun saveAndDownloadVpnFile(id: Int, filename: String, contentBase64: String): Boolean
/** Fichier déjà gardé sur l'appareil, ou null s'il n'est pas en cache. */
expect fun getCachedVpnFile(id: Int): CachedVpnFile?
/** Enregistre (télécharge) un fichier à partir de son contenu Base64. */
expect fun downloadVpnFileFromBase64(filename: String, contentBase64: String): Boolean
