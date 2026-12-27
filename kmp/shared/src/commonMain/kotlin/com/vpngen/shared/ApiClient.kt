package com.vpngen.shared

import io.ktor.client.HttpClient
import io.ktor.client.call.body
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.request.*
import io.ktor.client.statement.HttpResponse
import io.ktor.client.statement.bodyAsText
import io.ktor.http.ContentType
import io.ktor.http.contentType
import io.ktor.http.encodeURLParameter
import io.ktor.http.isSuccess
import io.ktor.serialization.kotlinx.json.json
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject

class ApiException(message: String, val status: Int) : Exception(message)

class ApiClient(private val baseUrl: String = apiBaseUrl().trimEnd('/')) {
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
    private val http = HttpClient { install(ContentNegotiation) { json(json) } }

    private fun HttpRequestBuilder.auth() {
        TokenStorage.get()?.let { header("Authorization", "Bearer $it") }
    }

    private suspend fun check(r: HttpResponse): HttpResponse {
        if (r.status.isSuccess()) return r
        val text = r.bodyAsText()
        val msg = runCatching {
            when (val d = json.decodeFromString(ErrorBody.serializer(), text).detail) {
                is JsonPrimitive -> d.content
                is JsonArray, is JsonObject -> d.toString()
                else -> text
            }
        }.getOrDefault(text)
        throw ApiException(msg.ifBlank { "Erreur ${r.status.value}" }, r.status.value)
    }

    private suspend inline fun <reified T> get(path: String): T =
        check(http.get(baseUrl + path) { auth() }).body()
    private suspend inline fun <reified B, reified T> send(method: String, path: String, b: B): T =
        check(http.request(baseUrl + path) {
            this.method = io.ktor.http.HttpMethod.parse(method); auth()
            contentType(ContentType.Application.Json); setBody(b)
        }).body()
    private suspend fun delete(path: String) { check(http.delete(baseUrl + path) { auth() }) }

    // Connexion
    suspend fun login(email: String, password: String): AuthResponse =
        send<LoginBody, AuthResponse>("POST", "/api/v1/auth/login", LoginBody(email, password)).also { TokenStorage.set(it.accessToken) }
    suspend fun register(email: String, password: String): JsonObject = send("POST", "/api/v1/auth/register", RegisterBody(email, password))
    suspend fun verify(email: String, code: String): JsonObject = send("POST", "/api/v1/auth/verify-email", VerifyBody(email, code))
    suspend fun resend(email: String) {
        check(http.post("$baseUrl/api/v1/auth/resend-verification?email=${email.encodeURLParameter()}"))
    }
    fun logout() = TokenStorage.set(null)

    // Utilisateur
    suspend fun profile(): UserProfile = get("/api/v1/user/profile")
    suspend fun quota(): QuotaInfo = get("/api/v1/user/quota")

    // Génération
    suspend fun types(): List<VpnType> = get("/api/v1/vpn/types")
    suspend fun countries(): List<Country> = get("/api/v1/vpn/countries")
    suspend fun networks(country: String): List<Network> = get("/api/v1/vpn/networks?country=${country.encodeURLParameter()}")
    suspend fun generate(type: String, country: String, network: String, diamondProduct: String? = null): GenerationResponse =
        send("POST", "/api/v1/vpn/generate", GenerateBody(type, country, network, diamondProduct))
    suspend fun wheelStatus(): JsonObject = get("/api/v1/user/diamonds/wheel")
    suspend fun spinWheel(useExtra: Boolean = false): JsonObject =
        send("POST", "/api/v1/user/diamonds/wheel", WheelSpinBody(useExtra))
    suspend fun diamondProducts(): List<JsonObject> = get("/api/v1/user/diamonds/products")
    suspend fun orange2Apps(): List<JsonObject> = get("/api/v1/orange2/apps")
    suspend fun orange2Servers(): JsonObject = get("/api/v1/orange2/servers")
    suspend fun history(): List<HistoryEntry> = get("/api/v1/vpn/history")
    fun downloadUrl(path: String): String = baseUrl + path + "?token=" + (TokenStorage.get() ?: "")

    // Administration (mêmes réglages que les commandes du bot)
    suspend fun setPremium(email: String, plan: String, days: Int): JsonObject = send("POST", "/api/v1/admin/set-premium", SetPremiumBody(email, plan, days))
    suspend fun putSetting(key: String, value: String): JsonObject = send("PUT", "/api/v1/admin/settings", SettingBody(key, value))
    suspend fun settings(): List<JsonObject> = get("/api/v1/admin/settings")
    suspend fun oranges(): List<JsonObject> = get("/api/v1/admin/orange")
    suspend fun addOrange(b: OrangeBody): JsonObject = send("POST", "/api/v1/admin/orange", b)
    suspend fun delOrange(id: Long) = delete("/api/v1/admin/orange/$id")
    suspend fun payloads(): List<JsonObject> = get("/api/v1/admin/payloads")
    suspend fun addPayload(b: PayloadBody): JsonObject = send("POST", "/api/v1/admin/payloads", b)
    suspend fun delPayload(id: Long) = delete("/api/v1/admin/payloads/$id")
    suspend fun snis(): List<JsonObject> = get("/api/v1/admin/snis")
    suspend fun addSni(b: SniBody): JsonObject = send("POST", "/api/v1/admin/snis", b)
    suspend fun delSni(id: Long) = delete("/api/v1/admin/snis/$id")
}
