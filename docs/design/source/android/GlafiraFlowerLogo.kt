package com.micronizationlab.glafira

import androidx.compose.foundation.Canvas
import androidx.compose.ui.Modifier
import androidx.compose.foundation.layout.size
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/**
 * Original owner-approved GLAFIRA flower source, preserved from
 * micronizationlab/glafira-ai-hub PR #860, merge commit
 * 5985933b078fa665372d51cd5441871a0efaba5a.
 *
 * Archive/provenance reference only; this file is not part of the current
 * Android compilation source set. Do not copy, port, wrap or compile it into
 * the application until the source/provenance and license audit, architecture/
 * security review, dependency review, isolated proof-of-concept and an
 * evidence-backed owner ADR approve that specific reuse. See
 * docs/architecture/FRAMEWORK_EVALUATION_PLAN.md. The Android UI toolkit
 * remains unselected until that evaluation and owner decision are complete.
 */
@Composable
fun GlafiraFlowerLogo(size: Dp = 24.dp) {
    Canvas(Modifier.size(size)) {
        val unit = size.toPx()
        if (unit <= 0f) return@Canvas
        val petalRadius = unit * 0.22f
        val orbit = unit * 0.17f
        repeat(5) { index ->
            val angle = (index * 72f - 90f) * PI / 180
            val petalCenter = Offset(
                x = center.x + cos(angle).toFloat() * orbit,
                y = center.y + sin(angle).toFloat() * orbit
            )
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(Color(0xFFDDF5AC), Color(0xFF83BF46), Color(0xFF3E6F20)),
                    center = Offset(petalCenter.x - petalRadius * 0.28f, petalCenter.y - petalRadius * 0.3f),
                    radius = petalRadius * 1.7f
                ),
                radius = petalRadius,
                center = petalCenter
            )
            drawCircle(
                color = Color.White.copy(alpha = 0.22f),
                radius = petalRadius * 0.2f,
                center = Offset(petalCenter.x - petalRadius * 0.28f, petalCenter.y - petalRadius * 0.3f)
            )
        }
        drawCircle(Color(0xFFFFF3C6), radius = unit * 0.07f, center = center)
    }
}

@Composable
fun StatusFlower(isOnline: Boolean, size: Dp = 12.dp) {
    Canvas(Modifier.size(size)) {
        val c = if (isOnline) Color(0xFF55B84A) else Color(0xFF9A9A9A)
        val r = size.toPx() / 4f
        repeat(5) { i ->
            val angle = (i * 72f - 90f) * PI / 180
            drawCircle(
                color = c,
                radius = r,
                center = Offset(
                    x = center.x + cos(angle).toFloat() * r,
                    y = center.y + sin(angle).toFloat() * r
                )
            )
        }
        drawCircle(Color(0xFFFFFFAA), radius = size.toPx() / 6f, center = center)
    }
}
