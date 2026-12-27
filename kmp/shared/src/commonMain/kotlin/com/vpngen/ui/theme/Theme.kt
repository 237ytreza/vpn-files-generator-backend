package com.vpngen.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val DarkBg = Color(0xFF0B0F19)
val SurfaceDark = Color(0xFF111827)
val CardBorder = Color(0xFF1F2937)
val NeonGreen = Color(0xFF10B981)
val CyberCyan = Color(0xFF06B6D4)
val AlertOrange = Color(0xFFF97316)
val TextPrimary = Color(0xFFF9FAFB)
val TextSecondary = Color(0xFF9CA3AF)

private val DarkColorScheme = darkColorScheme(
    primary = NeonGreen,
    secondary = CyberCyan,
    tertiary = AlertOrange,
    background = DarkBg,
    surface = SurfaceDark,
    onPrimary = Color.Black,
    onBackground = TextPrimary,
    onSurface = TextPrimary
)

@Composable
fun VpnAppTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = DarkColorScheme,
        typography = Typography(),
        content = content
    )
}
