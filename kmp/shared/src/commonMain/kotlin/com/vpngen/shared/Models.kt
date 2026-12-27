package com.vpngen.shared

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable data class LoginBody(val email: String, val password: String)
@Serializable data class RegisterBody(val email: String, val password: String, val language: String = "fr")
@Serializable data class VerifyBody(val email: String, val code: String)
@Serializable data class WheelSpinBody(@SerialName("use_extra") val useExtra: Boolean = false)
@Serializable data class GenerateBody(@SerialName("vpn_type") val vpnType: String, val country: String, val network: String, @SerialName("diamond_product") val diamondProduct: String? = null)
@Serializable data class SetPremiumBody(val email: String, val plan: String, @SerialName("duration_days") val durationDays: Int)
@Serializable data class SettingBody(val key: String, val value: String)
@Serializable data class OrangeBody(
    @SerialName("vless_id") val vlessId: String,
    @SerialName("server_name") val serverName: String = "crashlyticsreports-pa.googleapis.com",
    val host: String,
    val path: String,
    @SerialName("expiry_minutes") val expiryMinutes: Int = 270,
)
@Serializable data class PayloadBody(val pays: String, val reseau: String, val payload: String, @SerialName("quantite_mo") val quantiteMo: Int = 0)
@Serializable data class SniBody(val pays: String, val reseau: String, val sni: String)

@Serializable data class UserProfile(
    val id: Int,
    val email: String,
    @SerialName("is_verified") val isVerified: Boolean = false,
    @SerialName("is_premium") val isPremium: Boolean = false,
    @SerialName("is_premium_plus") val isPremiumPlus: Boolean = false,
    @SerialName("daily_quota") val dailyQuota: Int = 0,
    @SerialName("is_admin") val isAdmin: Boolean = false,
    val diamonds: Int = 0,
    val stars: Int = 0,
    val language: String = "fr",
)
@Serializable data class AuthResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    val user: UserProfile,
)
@Serializable data class VpnType(
    val id: String,
    @SerialName("display_name") val displayName: String,
    @SerialName("requires_premium_plus") val requiresPremiumPlus: Boolean = false,
)
@Serializable data class Country(val name: String, @SerialName("available_accounts") val availableAccounts: Int = 0)
@Serializable data class Network(val name: String)
@Serializable data class GenerationResponse(
    val id: Int,
    val filename: String,
    @SerialName("download_url") val downloadUrl: String,
    @SerialName("expires_at") val expiresAt: String,
    /** Fichier encodé en Base64, renvoyé directement par /generate (serveur Vercel). */
    @SerialName("content_base64") val contentBase64: String? = null,
)
/** Fichier généré gardé sur l'appareil (cache local). */
@Serializable data class CachedVpnFile(val id: Int, val filename: String, val contentBase64: String)
@Serializable data class QuotaInfo(
    val limit: Int, val used: Int, val remaining: Int,
    @SerialName("orange_limit") val orangeLimit: Int? = null,
    @SerialName("orange_used") val orangeUsed: Int? = null,
    @SerialName("orange_remaining") val orangeRemaining: Int? = null,
    val diamonds: Int = 0,
    val stars: Int = 0,
)
@Serializable data class HistoryEntry(
    val id: Int, val filename: String,
    @SerialName("vpn_type") val vpnType: String,
    @SerialName("download_url") val downloadUrl: String,
    @SerialName("expires_at") val expiresAt: String,
    @SerialName("created_at") val createdAt: String,
)
@Serializable data class ErrorBody(val detail: JsonElement? = null)
