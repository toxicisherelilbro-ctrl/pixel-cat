package com.example.chad

import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlin.math.abs
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.random.Random

/** Control the cat from outside: cat.cheer() / cat.jump() */
class CatController {
    internal var jumpTick by mutableIntStateOf(0)
    internal var cheerTick by mutableIntStateOf(0)
    fun jump() { jumpTick++ }
    fun cheer() { cheerTick++ }
}

private enum class Eyes { Open, Blink, Happy }

private val BODY = listOf(
    "..##........##..", "..###......###..", "..############..", "..############..",
    "..############..", "..############..", "..############..", "..############..",
    "...##########...", "....########....", "...##########...", "..############..",
    "..############..", "..############.."
)
private val LEGS = listOf(
    listOf("..#####..#####..", "...####..####..."), // standing
    listOf("..#####..#####..", "...####........."), // step A
    listOf("..#####..#####..", ".........####...")  // step B
)
private val TAIL = listOf(
    listOf(14 to 13, 15 to 13, 15 to 12, 15 to 11),
    listOf(14 to 13, 15 to 13, 16 to 12, 16 to 11),
    listOf(14 to 13, 15 to 13, 16 to 13, 17 to 12)
)
private val TAIL_ORDER = intArrayOf(0, 1, 2, 1)

private val CatBody = Color(0xFF050507)
private val EarInner = Color(0xFF3A3A44)
private val Nose = Color(0xFFFF8FB1)
private val Whisker = Color(0xFFCFE3FF)

private fun DrawScope.drawCat(eyes: Eyes, legs: Int, tail: Int, bodyColor: Color, eyeColor: Color) {
    val s = size.width / 22f
    val ox = 3
    fun px(x: Int, y: Int, c: Color) =
        drawRect(c, Offset((x + ox) * s, y * s), Size(s + 0.6f, s + 0.6f))

    // body
    BODY.forEachIndexed { y, row -> row.forEachIndexed { x, c -> if (c == '#') px(x, y, bodyColor) } }
    LEGS[legs].forEachIndexed { i, row -> row.forEachIndexed { x, c -> if (c == '#') px(x, 14 + i, bodyColor) } }
    TAIL[tail].forEach { (x, y) -> px(x, y, bodyColor) }

    // inner ears
    px(3, 1, EarInner); px(12, 1, EarInner)

    // eyes (left centre 4,5 – right centre 11,5)
    for (cx in intArrayOf(4, 11)) {
        when (eyes) {
            Eyes.Open -> for (dx in -1..1) for (dy in -1..1) if (dx != 0 || dy != 0) px(cx + dx, 5 + dy, eyeColor)
            Eyes.Blink -> for (dx in -1..1) px(cx + dx, 5, eyeColor)
            Eyes.Happy -> { px(cx - 1, 5, eyeColor); px(cx, 4, eyeColor); px(cx + 1, 5, eyeColor) }
        }
    }

    // nose + whiskers
    px(7, 7, Nose); px(8, 7, Nose)
    for (x in -2..1) { px(x, 7, Whisker.copy(alpha = .8f)); px(15 - x, 7, Whisker.copy(alpha = .8f)) }
    for (x in -1..2) { px(x, 9, Whisker.copy(alpha = .6f)); px(15 - x, 9, Whisker.copy(alpha = .6f)) }
}

/** Static cat (e.g. for an avatar). */
@Composable
fun PixelCatAvatar(modifier: Modifier = Modifier, body: Color, eye: Color) {
    Canvas(modifier.aspectRatio(22f / 16f)) { drawCat(Eyes.Open, 0, 0, body, eye) }
}

/** Walking, blinking, tail-wagging cat. Fills the width and roams inside it. */
@Composable
fun WalkingCat(
    modifier: Modifier = Modifier,
    controller: CatController = remember { CatController() },
    size: Dp = 110.dp,
    roam: Boolean = true
) {
    val density = LocalDensity.current
    val time by produceState(0L) { while (true) withFrameMillis { value = it } }

    BoxWithConstraints(modifier.fillMaxWidth().height(size + 40.dp)) {
        val maxX = with(density) { (maxWidth - size).toPx() }
        val x = remember { Animatable(0f) }
        val jumpY = remember { Animatable(0f) }
        var facingRight by remember { mutableStateOf(true) }
        var walking by remember { mutableStateOf(false) }
        var happy by remember { mutableStateOf(false) }

        // wander around
        LaunchedEffect(roam, maxX) {
            if (maxX <= 0f) return@LaunchedEffect
            x.snapTo(x.value.coerceIn(0f, maxX).takeIf { it > 0f } ?: (maxX / 2))
            while (roam) {
                delay(Random.nextLong(1500, 4000))
                val target = Random.nextFloat() * maxX
                facingRight = target > x.value
                walking = true
                val distDp = abs(target - x.value) / density.density
                x.animateTo(target, tween((distDp * 12).toInt().coerceAtLeast(400), easing = LinearEasing))
                walking = false
            }
        }

        // jump
        LaunchedEffect(controller.jumpTick) {
            if (controller.jumpTick == 0) return@LaunchedEffect
            val h = -with(density) { 30.dp.toPx() }
            jumpY.animateTo(h, tween(180, easing = FastOutSlowInEasing))
            jumpY.animateTo(0f, tween(240, easing = FastOutLinearInEasing))
        }

        // happy reaction
        LaunchedEffect(controller.cheerTick) {
            if (controller.cheerTick == 0) return@LaunchedEffect
            happy = true
            controller.jump()
            delay(1600)
            happy = false
        }

        val blink = time % 3800 < 140
        val eyes = if (happy) Eyes.Happy else if (blink) Eyes.Blink else Eyes.Open
        val legs = if (walking) 1 + ((time / 170) % 2).toInt() else 0
        val tail = TAIL_ORDER[((time / (if (happy) 110 else 260)) % 4).toInt()]
        val bob = if (walking) abs(sin(time / 85.0)).toFloat() * -4f else sin(time / 380.0).toFloat() * -3f
        val bobPx = with(density) { bob.dp.toPx() }

        Canvas(
            Modifier
                .align(Alignment.BottomStart)
                .offset { IntOffset(x.value.roundToInt(), (jumpY.value + bobPx).roundToInt()) }
                .size(size, size * (16f / 22f))
                .clickable(remember { MutableInteractionSource() }, indication = null) { controller.cheer() }
        ) {
            // glow
            drawCircle(
                Brush.radialGradient(listOf(Color(0x665AAAFF), Color.Transparent)),
                radius = this.size.width * 0.6f,
                center = Offset(this.size.width / 2, this.size.height * 0.6f)
            )
            withTransform({ if (!facingRight) scale(-1f, 1f, pivot = center) }) {
                drawCat(eyes, legs, tail, CatBody, Color.White)
            }
        }
    }
}
