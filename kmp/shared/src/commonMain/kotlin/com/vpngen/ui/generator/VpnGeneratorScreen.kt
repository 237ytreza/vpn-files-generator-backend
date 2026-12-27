package com.vpngen.ui.generator

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.vpngen.ui.theme.*

data class VpnFormatUi(val id: String, val name: String, val ext: String, val isVipOnly: Boolean = false)

/** Aligné sur web/src/features/vpn/data.ts (mêmes id API). */
val SUPPORTED_FORMATS = listOf(
    VpnFormatUi("hat", "HA Tunnel Plus", ".hat"),
    VpnFormatUi("netmod", "NetMod Syna", ".nm"),
    VpnFormatUi("darktunnel", "DarkTunnel", ".dark"),
    VpnFormatUi("socksip", "SocksIP", ".sip"),
    VpnFormatUi("zivpn", "ZIVPN", ".ziv", isVipOnly = true),
    VpnFormatUi("orange", "Orange", ".dark")
)

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun VpnGeneratorScreen(
    infoNote: String?,
    isUserPremiumPlus: Boolean,
    countries: List<String>,
    networks: List<String>,
    quotaRemaining: Int,
    onGenerate: (formatId: String, country: String, network: String) -> Unit,
    lastGeneratedFile: String? = null,
    onDownloadLastFile: () -> Unit = {}
) {
    var selectedFormat by remember { mutableStateOf(SUPPORTED_FORMATS.first().id) }
    var selectedCountry by remember { mutableStateOf(countries.firstOrNull() ?: "Canada") }
    var selectedNetwork by remember { mutableStateOf(networks.firstOrNull() ?: "Orange") }
    var isLoading by remember { mutableStateOf(false) }

    LaunchedEffect(countries) {
        if (countries.isNotEmpty() && selectedCountry !in countries) {
            selectedCountry = countries.first()
        }
    }
    LaunchedEffect(networks) {
        if (networks.isNotEmpty() && selectedNetwork !in networks) {
            selectedNetwork = networks.first()
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(DarkBg)
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        Text(
            "VPN Files Generator",
            color = TextPrimary,
            fontWeight = FontWeight.Bold,
            fontSize = 20.sp
        )
        Text(
            "Fichier créé à la demande — pas un upload Telegram recyclé.",
            color = TextSecondary,
            fontSize = 13.sp,
            modifier = Modifier.padding(top = 4.dp, bottom = 12.dp)
        )

        // Note d'information Admin dynamique
        if (!infoNote.isNullOrBlank()) {
            Card(
                colors = CardDefaults.cardColors(containerColor = SurfaceDark),
                border = BorderStroke(1.dp, CyberCyan.copy(alpha = 0.5f)),
                modifier = Modifier.fillMaxWidth().padding(bottom = 16.dp)
            ) {
                Text(
                    text = "ℹ️ $infoNote",
                    color = CyberCyan,
                    fontSize = 13.sp,
                    modifier = Modifier.padding(12.dp)
                )
            }
        }

        // 1. Choix du format VPN
        Text("1. Format VPN (même catalogue que le site)", color = TextPrimary, fontWeight = FontWeight.Bold, fontSize = 15.sp)
        Spacer(modifier = Modifier.height(8.dp))

        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            SUPPORTED_FORMATS.forEach { format ->
                val isSelected = selectedFormat == format.id
                val locked = format.isVipOnly && !isUserPremiumPlus

                Card(
                    modifier = Modifier
                        .clickable(enabled = !locked) { selectedFormat = format.id }
                        .border(
                            1.dp,
                            if (isSelected) NeonGreen else CardBorder,
                            RoundedCornerShape(10.dp)
                        ),
                    colors = CardDefaults.cardColors(
                        containerColor = if (isSelected) NeonGreen.copy(alpha = 0.15f) else SurfaceDark
                    ),
                    shape = RoundedCornerShape(10.dp)
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp)
                    ) {
                        Text(format.name, color = if (locked) TextSecondary else TextPrimary, fontSize = 13.sp)
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(format.ext, color = if (isSelected) NeonGreen else CyberCyan, fontSize = 11.sp, fontWeight = FontWeight.Bold)

                        if (locked) {
                            Spacer(modifier = Modifier.width(6.dp))
                            Icon(Icons.Default.Lock, contentDescription = "VIP", tint = AlertOrange, modifier = Modifier.size(14.dp))
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(20.dp))

        // 2. Choix du Pays
        Text("2. Pays du serveur", color = TextPrimary, fontWeight = FontWeight.Bold, fontSize = 15.sp)
        Spacer(modifier = Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            countries.forEach { c ->
                FilterChip(
                    selected = selectedCountry == c,
                    onClick = { selectedCountry = c },
                    label = { Text(c) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = CyberCyan.copy(alpha = 0.2f),
                        selectedLabelColor = CyberCyan
                    )
                )
            }
        }

        Spacer(modifier = Modifier.height(20.dp))

        // 3. Choix de l'Opérateur / Réseau
        Text("3. Opérateur mobile", color = TextPrimary, fontWeight = FontWeight.Bold, fontSize = 15.sp)
        Spacer(modifier = Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            networks.forEach { n ->
                FilterChip(
                    selected = selectedNetwork == n,
                    onClick = { selectedNetwork = n },
                    label = { Text(n) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = NeonGreen.copy(alpha = 0.2f),
                        selectedLabelColor = NeonGreen
                    )
                )
            }
        }

        Spacer(modifier = Modifier.height(28.dp))

        // Bouton de Génération avec Quota
        Button(
            onClick = {
                isLoading = true
                onGenerate(selectedFormat, selectedCountry, selectedNetwork)
                isLoading = false
            },
            modifier = Modifier.fillMaxWidth().height(52.dp),
            colors = ButtonDefaults.buttonColors(containerColor = NeonGreen),
            shape = RoundedCornerShape(10.dp),
            enabled = quotaRemaining > 0 && !isLoading
        ) {
            if (isLoading) {
                CircularProgressIndicator(color = Color.Black, modifier = Modifier.size(24.dp))
            } else {
                Text(
                    "Générer le fichier ($quotaRemaining restant${if (quotaRemaining > 1) "s" else ""})",
                    color = Color.Black,
                    fontWeight = FontWeight.Bold,
                    fontSize = 15.sp
                )
            }
        }

        // Carte de téléchargement immédiat si un fichier vient d'être généré
        if (lastGeneratedFile != null) {
            Spacer(modifier = Modifier.height(16.dp))
            Card(
                colors = CardDefaults.cardColors(containerColor = SurfaceDark),
                border = BorderStroke(1.dp, NeonGreen),
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(
                    modifier = Modifier.padding(14.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("Fichier prêt !", color = NeonGreen, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                        Text(lastGeneratedFile, color = TextSecondary, fontSize = 12.sp)
                    }
                    IconButton(
                        onClick = onDownloadLastFile,
                        colors = IconButtonDefaults.iconButtonColors(containerColor = NeonGreen)
                    ) {
                        Icon(Icons.Default.Download, contentDescription = "Télécharger", tint = Color.Black)
                    }
                }
            }
        }
    }
}
