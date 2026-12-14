package com.glafira.mobile.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/**
 * Owner-approved GLAFIRA five-petal mark adapted from the archived source
 * snapshot bd33d6dcb2cc397b20ce04e609440509cb8d910b.
 *
 * This is a decorative brand mark, not an interactive control.
 */
@Composable
fun GlafiraFlowerLogo(
    modifier: Modifier = Modifier,
    size: Dp = 28.dp,
) {
    Canvas(
        modifier = modifier
            .size(size)
            .semantics { contentDescription = "GLAFIRA" },
    ) {
        val unit = size.toPx()
        if (unit <= 0f) return@Canvas
        val petalRadius = unit * 0.22f
        val orbit = unit * 0.17f
        repeat(5) { index ->
            val angle = (index * 72f - 90f) * PI / 180
            val petalCenter = Offset(
                x = center.x + cos(angle).toFloat() * orbit,
                y = center.y + sin(angle).toFloat() * orbit,
            )
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(
                        Color(0xFFDDF5AC),
                        Color(0xFF83BF46),
                        Color(0xFF3E6F20),
                    ),
                    center = Offset(
                        petalCenter.x - petalRadius * 0.28f,
                        petalCenter.y - petalRadius * 0.3f,
                    ),
                    radius = petalRadius * 1.7f,
                ),
                radius = petalRadius,
                center = petalCenter,
            )
            drawCircle(
                color = Color.White.copy(alpha = 0.22f),
                radius = petalRadius * 0.2f,
                center = Offset(
                    petalCenter.x - petalRadius * 0.28f,
                    petalCenter.y - petalRadius * 0.3f,
                ),
            )
        }
        drawCircle(Color(0xFFFFF3C6), radius = unit * 0.07f, center = center)
    }
}

/**
 * Small freshness marker. The accessible label is explicit so state is never
 * conveyed by color alone. Callers must pass an authoritative freshness value.
 */
@Composable
fun StatusFlower(
    isCurrent: Boolean,
    modifier: Modifier = Modifier,
    size: Dp = 12.dp,
) {
    val label = if (isCurrent) "Data current" else "Data may be stale"
    val color = if (isCurrent) Color(0xFF238343) else Color(0xFF66736A)
    Canvas(
        modifier = modifier
            .size(size)
            .semantics { contentDescription = label },
    ) {
        val petalRadius = size.toPx() / 4f
        val orbit = petalRadius
        repeat(5) { index ->
            val angle = (index * 72f - 90f) * PI / 180
            drawCircle(
                color = color,
                radius = petalRadius,
                center = Offset(
                    x = center.x + cos(angle).toFloat() * orbit,
                    y = center.y + sin(angle).toFloat() * orbit,
                ),
            )
        }
        drawCircle(Color(0xFFFFF3C6), radius = size.toPx() / 6f, center = center)
    }
}
