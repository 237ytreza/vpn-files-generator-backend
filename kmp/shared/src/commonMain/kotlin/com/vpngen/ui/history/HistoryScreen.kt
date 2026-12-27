package com.vpngen.ui.history

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Download
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.vpngen.ui.theme.*

data class HistoryItemUi(
    val id: Int,
    val filename: String,
    val vpnType: String,
    val createdAt: String,
    val expiresAt: String
)

@Composable
fun HistoryScreen(
    items: List<HistoryItemUi>,
    onDownloadClick: (fileId: Int) -> Unit
) {
    Column(
        modifier = Modifier.fillMaxSize().background(DarkBg).padding(16.dp)
    ) {
        Text("Historique des 7 derniers jours", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextPrimary)
        Text("Les fichiers restent téléchargeables sans décompter vos quotas journaliers.", fontSize = 12.sp, color = TextSecondary, modifier = Modifier.padding(bottom = 16.dp))

        if (items.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text("Aucun fichier généré récemment", color = TextSecondary)
            }
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(items) { item ->
                    Card(
                        colors = CardDefaults.cardColors(containerColor = SurfaceDark),
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Row(
                            modifier = Modifier.padding(14.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(item.filename, color = TextPrimary, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                Spacer(modifier = Modifier.height(4.dp))
                                Row {
                                    Text(item.vpnType.uppercase(), color = CyberCyan, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                                    Text(" • Expire le ${item.expiresAt}", color = TextSecondary, fontSize = 11.sp)
                                }
                            }
                            IconButton(
                                onClick = { onDownloadClick(item.id) },
                                colors = IconButtonDefaults.iconButtonColors(containerColor = CardBorder)
                            ) {
                                Icon(Icons.Default.Download, contentDescription = "Télécharger", tint = NeonGreen)
                            }
                        }
                    }
                }
            }
        }
    }
}
