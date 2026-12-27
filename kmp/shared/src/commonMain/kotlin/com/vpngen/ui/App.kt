package com.vpngen.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.vpngen.shared.*
import com.vpngen.ui.admin.AdminScreen
import com.vpngen.ui.auth.LoginScreen
import com.vpngen.ui.auth.VerifyEmailScreen
import com.vpngen.ui.generator.VpnGeneratorScreen
import com.vpngen.ui.history.HistoryItemUi
import com.vpngen.ui.history.HistoryScreen
import com.vpngen.ui.profile.ProfileAndAdminScreen
import com.vpngen.ui.theme.VpnAppTheme
import kotlinx.coroutines.launch

private enum class Screen { Login, Register, Verify, Generator, History, Profile, Admin }

@Composable
fun App() {
    val api = remember { ApiClient() }
    val scope = rememberCoroutineScope()
    var screen by remember { mutableStateOf(if (TokenStorage.get() != null) Screen.Generator else Screen.Login) }
    var error by remember { mutableStateOf<String?>(null) }
    var pendingEmail by remember { mutableStateOf("") }
    var user by remember { mutableStateOf<UserProfile?>(null) }
    var quota by remember { mutableStateOf<QuotaInfo?>(null) }
    var countries by remember { mutableStateOf<List<String>>(emptyList()) }
    var networks by remember { mutableStateOf<List<String>>(emptyList()) }
    var history by remember { mutableStateOf<List<HistoryEntry>>(emptyList()) }
    var last by remember { mutableStateOf<GenerationResponse?>(null) }
    var info by remember { mutableStateOf<String?>(null) }

    /** Fichier gardé sur l'appareil en priorité ; sinon lien du serveur (VPS, 7 jours). */
    fun downloadEntry(id: Int, downloadUrl: String) {
        val cached = getCachedVpnFile(id)
        if (cached != null) {
            info = if (downloadVpnFileFromBase64(cached.filename, cached.contentBase64)) "Fichier ouvert depuis l'appareil" else "Enregistrement impossible"
        } else {
            openUrl(api.downloadUrl(downloadUrl))
        }
    }

    suspend fun refresh() {
        try {
            user = api.profile(); quota = api.quota()
            countries = api.countries().map { it.name }
            networks = countries.firstOrNull()?.let { api.networks(it).map { n -> n.name } } ?: emptyList()
        } catch (e: ApiException) {
            if (e.status == 401) { api.logout(); screen = Screen.Login } else error = e.message
        } catch (e: Exception) { error = e.message }
    }
    LaunchedEffect(screen) {
        if (screen in listOf(Screen.Generator, Screen.Profile)) refresh()
        if (screen == Screen.History) runCatching { history = api.history() }.onFailure { error = it.message }
    }

    VpnAppTheme {
        Scaffold(bottomBar = {
            if (screen !in listOf(Screen.Login, Screen.Register, Screen.Verify)) NavigationBar {
                NavigationBarItem(screen == Screen.Generator, { screen = Screen.Generator }, icon = {}, label = { Text("Générer") })
                NavigationBarItem(screen == Screen.History, { screen = Screen.History }, icon = {}, label = { Text("Historique") })
                NavigationBarItem(screen == Screen.Profile, { screen = Screen.Profile }, icon = {}, label = { Text("Profil") })
                if (user?.isAdmin == true) NavigationBarItem(screen == Screen.Admin, { screen = Screen.Admin }, icon = {}, label = { Text("Admin") })
            }
        }) { pad ->
            Box(Modifier.padding(pad).fillMaxSize()) {
                when (screen) {
                    Screen.Login -> LoginScreen(
                        onLoginClick = { e, p -> scope.launch {
                            try { user = api.login(e.trim(), p).user; error = null; screen = Screen.Generator }
                            catch (ex: ApiException) {
                                if (ex.status == 403 && ex.message?.contains("not verified") == true) { pendingEmail = e.trim(); screen = Screen.Verify } else error = ex.message
                            }
                        } },
                        onNavigateToRegister = { error = null; screen = Screen.Register },
                        errorMessage = error,
                    )
                    Screen.Register -> RegisterScreen(error, onBack = { screen = Screen.Login }) { e, p -> scope.launch {
                        try { api.register(e.trim(), p); pendingEmail = e.trim(); error = null; screen = Screen.Verify }
                        catch (ex: Exception) { error = ex.message }
                    } }
                    Screen.Verify -> VerifyEmailScreen(
                        email = pendingEmail,
                        onVerifyClick = { code -> scope.launch {
                            try { api.verify(pendingEmail, code.trim()); error = "Email vérifié, connecte-toi."; screen = Screen.Login }
                            catch (ex: Exception) { error = ex.message }
                        } },
                        onResendCode = { scope.launch { runCatching { api.resend(pendingEmail) } } },
                    )
                    Screen.Generator -> Column {
                        error?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(8.dp)) }
                        info?.let { Text(it, color = MaterialTheme.colorScheme.primary, modifier = Modifier.padding(8.dp)) }
                        VpnGeneratorScreen(
                            infoNote = null,
                            isUserPremiumPlus = user?.isPremiumPlus == true || user?.isAdmin == true,
                            countries = countries,
                            networks = networks,
                            quotaRemaining = quota?.remaining ?: 0,
                            onGenerate = { f, c, n -> scope.launch {
                                try {
                                    val res = api.generate(f, c, n)
                                    last = res; error = null; info = null
                                    // Téléchargement direct + cache local dès la génération
                                    val b64 = res.contentBase64
                                    if (b64 != null) {
                                        info = if (saveAndDownloadVpnFile(res.id, res.filename, b64))
                                            "${res.filename} téléchargé et gardé sur l'appareil"
                                        else "Fichier généré mais enregistrement impossible sur l'appareil"
                                    } else {
                                        openUrl(api.downloadUrl(res.downloadUrl))
                                    }
                                    quota = api.quota()
                                }
                                catch (ex: Exception) { error = ex.message; info = null }
                            } },
                            lastGeneratedFile = last?.filename,
                            onDownloadLastFile = { last?.let { downloadEntry(it.id, it.downloadUrl) } },
                        )
                    }
                    Screen.History -> HistoryScreen(
                        items = history.map { HistoryItemUi(it.id, it.filename, it.vpnType, it.createdAt.take(16), it.expiresAt.take(16)) },
                        // Ré-export depuis le cache local, sans appel au serveur quand le fichier y est
                        onDownloadClick = { id -> history.firstOrNull { it.id == id }?.let { downloadEntry(it.id, it.downloadUrl) } },
                    )
                    Screen.Profile -> ProfileAndAdminScreen(
                        userEmail = user?.email ?: "",
                        isPremium = user?.isPremium == true,
                        isPremiumPlus = user?.isPremiumPlus == true,
                        quotaUsed = quota?.used ?: 0,
                        quotaLimit = quota?.limit ?: 0,
                        orangeQuotaUsed = quota?.orangeUsed ?: 0,
                        orangeQuotaLimit = quota?.orangeLimit ?: 0,
                        supportContact = "",
                        isAdmin = user?.isAdmin == true,
                        onUpdateInfoNote = { note -> scope.launch { runCatching { api.putSetting("mess", note) } } },
                        onUpdateContact = { },
                        onSetUserPremium = { email, days, plus -> scope.launch {
                            error = runCatching { api.setPremium(email.trim(), if (plus) "premium_plus" else "premium", days); null }.getOrElse { it.message }
                        } },
                        onLogout = { api.logout(); user = null; screen = Screen.Login },
                    )
                    Screen.Admin -> AdminScreen(api)
                }
            }
        }
    }
}

@Composable
private fun RegisterScreen(error: String?, onBack: () -> Unit, onRegister: (String, String) -> Unit) {
    var email by remember { mutableStateOf("") }; var pass by remember { mutableStateOf("") }
    Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Créer un compte", style = MaterialTheme.typography.titleLarge)
        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        OutlinedTextField(email, { email = it }, label = { Text("Email") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(pass, { pass = it }, label = { Text("Mot de passe") }, modifier = Modifier.fillMaxWidth(),
            visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation())
        Button(onClick = { onRegister(email, pass) }, modifier = Modifier.fillMaxWidth()) { Text("S'inscrire") }
        TextButton(onClick = onBack) { Text("J'ai déjà un compte") }
    }
}
