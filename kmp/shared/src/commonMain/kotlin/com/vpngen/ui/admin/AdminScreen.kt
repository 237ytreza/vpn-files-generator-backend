package com.vpngen.ui.admin

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.vpngen.shared.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonPrimitive

/** Équivalent des commandes admin du bot : /mess /filemess /setquota /setorangequota /addorange /listorange /delorange /addpayload /addsni. */
@Composable
fun AdminScreen(api: ApiClient) {
    val scope = rememberCoroutineScope()
    var status by remember { mutableStateOf<String?>(null) }
    var oranges by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
    var payloads by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
    var snis by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
    fun run(block: suspend () -> Unit) = scope.launch {
        status = try { block(); "OK" } catch (e: Exception) { e.message ?: "Erreur" }
    }
    suspend fun reload() { oranges = api.oranges(); payloads = api.payloads(); snis = api.snis() }
    LaunchedEffect(Unit) { runCatching { reload() } }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text("Administration", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        status?.let { Text(it, color = MaterialTheme.colorScheme.primary) }

        Section("Messages")
        SettingField(label = "/mess (message du chat)", key = "mess") { k, v -> run { api.putSetting(k, v) } }
        SettingField(label = "/filemess (message dans les fichiers)", key = "file_message") { k, v -> run { api.putSetting(k, v) } }

        Section("Quotas")
        listOf("quota_free", "quota_premium", "orange_quota_free", "orange_quota_premium", "orange_quota_premiumplus").forEach { key ->
            SettingField(label = key, key = key, numeric = true) { k, v -> run { api.putSetting(k, v) } }
        }

        Section("Orange (/addorange)")
        var vless by remember { mutableStateOf("") }; var host by remember { mutableStateOf("") }; var path by remember { mutableStateOf("") }
        OutlinedTextField(vless, { vless = it }, label = { Text("Identifiant VLESS") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(host, { host = it }, label = { Text("Host (doit finir par .run.app)") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(path, { path = it }, label = { Text("Path") }, modifier = Modifier.fillMaxWidth())
        Button(onClick = {
            if (!host.trim().endsWith(".run.app")) { status = "Host invalide : il doit finir par .run.app"; return@Button }
            run { api.addOrange(OrangeBody(vlessId = vless.trim(), host = host.trim(), path = path.trim())); reload() }
        }) { Text("Ajouter la config Orange") }
        oranges.forEach { o -> Row2(o.str("host") + "  exp. " + o.str("expires_at")) { run { api.delOrange(o.id()); reload() } } }

        Section("Payloads (/addpayload)")
        var pp by remember { mutableStateOf("Cameroun") }; var pr by remember { mutableStateOf("MTN") }; var pl by remember { mutableStateOf("") }
        OutlinedTextField(pp, { pp = it }, label = { Text("Pays") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(pr, { pr = it }, label = { Text("Réseau") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(pl, { pl = it }, label = { Text("Payload") }, modifier = Modifier.fillMaxWidth())
        Button(onClick = { run { api.addPayload(PayloadBody(pp, pr, pl)); reload() } }) { Text("Ajouter le payload") }
        payloads.forEach { o -> Row2(o.str("pays") + " / " + o.str("reseau") + " : " + o.str("payload").take(40)) { run { api.delPayload(o.id()); reload() } } }

        Section("SNI (/addsni)")
        var sp by remember { mutableStateOf("Cameroun") }; var sr by remember { mutableStateOf("MTN") }; var sn by remember { mutableStateOf("") }
        OutlinedTextField(sp, { sp = it }, label = { Text("Pays") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(sr, { sr = it }, label = { Text("Réseau") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(sn, { sn = it }, label = { Text("SNI") }, modifier = Modifier.fillMaxWidth())
        Button(onClick = { run { api.addSni(SniBody(sp, sr, sn)); reload() } }) { Text("Ajouter le SNI") }
        snis.forEach { o -> Row2(o.str("pays") + " / " + o.str("reseau") + " : " + o.str("sni")) { run { api.delSni(o.id()); reload() } } }
    }
}

private fun JsonObject.str(k: String) = this[k]?.jsonPrimitive?.content ?: ""
private fun JsonObject.id() = str("id").toLongOrNull() ?: 0L

@Composable private fun Section(t: String) { HorizontalDivider(); Text(t, fontWeight = FontWeight.Bold) }

@Composable private fun Row2(text: String, onDelete: () -> Unit) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(text, Modifier.weight(1f)); TextButton(onClick = onDelete) { Text("Supprimer") }
    }
}

@Composable private fun SettingField(label: String, key: String, numeric: Boolean = false, onSave: (String, String) -> Unit) {
    var v by remember { mutableStateOf("") }
    Row(Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
        OutlinedTextField(v, { v = if (numeric) it.filter(Char::isDigit) else it }, label = { Text(label) }, modifier = Modifier.weight(1f))
        Spacer(Modifier.width(8.dp)); Button(onClick = { onSave(key, v) }) { Text("Enregistrer") }
    }
}
