package com.vpngen.ui.profile

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.vpngen.ui.theme.*

@Composable
fun ProfileAndAdminScreen(
    userEmail: String,
    isPremium: Boolean,
    isPremiumPlus: Boolean,
    quotaUsed: Int,
    quotaLimit: Int,
    orangeQuotaUsed: Int,
    orangeQuotaLimit: Int,
    supportContact: String,
    isAdmin: Boolean,
    onUpdateInfoNote: (note: String) -> Unit,
    onUpdateContact: (contact: String) -> Unit,
    onSetUserPremium: (email: String, days: Int, isPlus: Boolean) -> Unit,
    onLogout: () -> Unit
) {
    var adminNote by remember { mutableStateOf("") }
    var adminContact by remember { mutableStateOf("") }
    var targetEmail by remember { mutableStateOf("") }
    var targetDays by remember { mutableStateOf("30") }

    Column(
        modifier = Modifier.fillMaxSize().background(DarkBg).verticalScroll(rememberScrollState()).padding(16.dp)
    ) {
        // En-tête profil
        Card(colors = CardDefaults.cardColors(containerColor = SurfaceDark), shape = RoundedCornerShape(12.dp)) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(userEmail, fontWeight = FontWeight.Bold, color = TextPrimary, fontSize = 16.sp)
                Spacer(modifier = Modifier.height(4.dp))
                val statusText = when {
                    isPremiumPlus -> "⭐ Membre Premium Plus"
                    isPremium -> "✨ Membre Premium"
                    else -> "Utilisateur Gratuit"
                }
                Text(statusText, color = if (isPremium) NeonGreen else CyberCyan, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
            }
        }

        Spacer(modifier = Modifier.height(16.dp))

        // Quotas journaliers
        Text("Vos Quotas Journaliers", color = TextPrimary, fontWeight = FontWeight.Bold, fontSize = 15.sp)
        Spacer(modifier = Modifier.height(8.dp))

        Card(colors = CardDefaults.cardColors(containerColor = SurfaceDark), shape = RoundedCornerShape(12.dp)) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text("Générations VPN standard : $quotaUsed / $quotaLimit utilisées", color = TextPrimary, fontSize = 13.sp)
                LinearProgressIndicator(
                    progress = { if (quotaLimit > 0) quotaUsed.toFloat() / quotaLimit else 1f },
                    modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
                    color = NeonGreen,
                    trackColor = CardBorder
                )

                Spacer(modifier = Modifier.height(8.dp))

                Text("Fichiers Orange Rapide : $orangeQuotaUsed / $orangeQuotaLimit utilisés", color = TextPrimary, fontSize = 13.sp)
                LinearProgressIndicator(
                    progress = { if (orangeQuotaLimit > 0) orangeQuotaUsed.toFloat() / orangeQuotaLimit else 1f },
                    modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
                    color = AlertOrange,
                    trackColor = CardBorder
                )
            }
        }

        // Support Telegram
        Spacer(modifier = Modifier.height(16.dp))
        Text("Besoin d'aide ou d'un compte Premium ?", color = TextSecondary, fontSize = 12.sp)
        Text("Contact Telegram : $supportContact", color = CyberCyan, fontWeight = FontWeight.Bold, fontSize = 14.sp)

        // SECTION ADMIN (Commandes de personnalisation)
        if (isAdmin) {
            Spacer(modifier = Modifier.height(24.dp))
            Divider(color = CardBorder)
            Spacer(modifier = Modifier.height(16.dp))

            Text("🛠️ Commandes Administrateur", color = AlertOrange, fontWeight = FontWeight.Bold, fontSize = 16.sp)

            // Modifier la note d'information
            OutlinedTextField(
                value = adminNote,
                onValueChange = { adminNote = it },
                label = { Text("Nouvelle note d'information") },
                modifier = Modifier.fillMaxWidth().padding(top = 8.dp)
            )
            Button(
                onClick = { onUpdateInfoNote(adminNote) },
                colors = ButtonDefaults.buttonColors(containerColor = AlertOrange),
                modifier = Modifier.fillMaxWidth().padding(top = 6.dp)
            ) {
                Text("Mettre à jour la note", color = Color.Black)
            }

            // Attribuer Premium
            OutlinedTextField(
                value = targetEmail,
                onValueChange = { targetEmail = it },
                label = { Text("Email utilisateur pour Premium") },
                modifier = Modifier.fillMaxWidth().padding(top = 12.dp)
            )
            Row(modifier = Modifier.fillMaxWidth().padding(top = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(
                    onClick = { onSetUserPremium(targetEmail, targetDays.toIntOrNull() ?: 30, false) },
                    colors = ButtonDefaults.buttonColors(containerColor = NeonGreen),
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Activer Premium", color = Color.Black, fontSize = 12.sp)
                }
                Button(
                    onClick = { onSetUserPremium(targetEmail, targetDays.toIntOrNull() ?: 30, true) },
                    colors = ButtonDefaults.buttonColors(containerColor = CyberCyan),
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Activer Premium+", color = Color.Black, fontSize = 12.sp)
                }
            }
        }

        Spacer(modifier = Modifier.height(24.dp))

        OutlinedButton(
            onClick = onLogout,
            colors = ButtonDefaults.outlinedButtonColors(contentColor = AlertOrange),
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Se déconnecter")
        }
    }
}
