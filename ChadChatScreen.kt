package com.example.chad

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.ArrowUpward
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private val Card = Color(0xFF18171C)
private val Line = Color(0xFF2B2A31)
private val Bubble = Color(0xFF26252B)
private val Mine = Color(0xFF4D4172)
private val Muted = Color(0xFF8D8B97)
private val Mint = Color(0xFF7FE3C2)

private data class Msg(val text: String, val mine: Boolean)

@Composable
fun ChadChatScreen() {
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState()
    val messages = remember { mutableStateListOf<Msg>() }
    val cat = remember { CatController() }
    var input by remember { mutableStateOf("") }
    var replyIdx by remember { mutableIntStateOf(0) }
    val replies = listOf(
        "yes adam — send photo / error,\nI fix it with you",
        "got it. tell me more, I’m listening",
        "on it. what did you try so far?"
    )

    fun botReply(text: String) = scope.launch {
        delay(700)
        messages += Msg(text, false)
        listState.animateScrollToItem(messages.size)
    }

    fun send() {
        val t = input.trim()
        if (t.isEmpty()) return
        messages += Msg(t, true); input = ""
        cat.jump()
        botReply(replies[replyIdx++ % replies.size])
    }

    fun action(label: String, answer: String) {
        messages += Msg(label, true)
        cat.cheer()
        botReply(answer)
    }

    Box(
        Modifier
            .fillMaxSize()
            .background(Brush.verticalGradient(listOf(Color(0xFF2A52B8), Color(0xFF0F4FA6), Color(0xFF0A2F6E))))
            .systemBarsPadding()
            .imePadding()
            .padding(horizontal = 16.dp, vertical = 20.dp),
        contentAlignment = Alignment.TopCenter
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Column(
                Modifier
                    .widthIn(max = 380.dp)
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(28.dp))
                    .background(Card)
                    .border(1.dp, Color(0xFF333238), RoundedCornerShape(28.dp))
                    .padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Header
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        Modifier.size(48.dp).clip(CircleShape).background(Color(0xFF10201C))
                            .border(2.dp, Color(0xFF3FA384), CircleShape),
                        contentAlignment = Alignment.Center
                    ) { PixelCatAvatar(Modifier.size(34.dp), Mint, Color(0xFF10201C)) }
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text("chad", color = Color.White, fontSize = 22.sp, fontWeight = FontWeight.Bold)
                        Text("Pixel Cat chat", color = Muted, fontSize = 14.sp)
                    }
                    Box(
                        Modifier.size(40.dp).clip(CircleShape).background(Bubble).clickable { /* close */ },
                        contentAlignment = Alignment.Center
                    ) { Icon(Icons.Default.Close, "Close", tint = Color.White, modifier = Modifier.size(20.dp)) }
                }
                Box(Modifier.fillMaxWidth().height(1.dp).background(Line))

                // Messages
                LazyColumn(
                    state = listState,
                    modifier = Modifier.heightIn(max = 340.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    item {
                        Text(
                            "yo adam,\nwhat you need?", color = Color.White,
                            fontSize = 26.sp, lineHeight = 31.sp, fontWeight = FontWeight.Bold
                        )
                    }
                    items(messages) { m ->
                        Box(
                            Modifier.fillMaxWidth(),
                            contentAlignment = if (m.mine) Alignment.CenterEnd else Alignment.CenterStart
                        ) {
                            Text(
                                m.text, color = Color.White, fontSize = 16.sp,
                                modifier = Modifier
                                    .widthIn(max = 280.dp)
                                    .clip(
                                        RoundedCornerShape(
                                            22.dp, 22.dp,
                                            if (m.mine) 8.dp else 22.dp,
                                            if (m.mine) 22.dp else 8.dp
                                        )
                                    )
                                    .background(if (m.mine) Mine else Bubble)
                                    .padding(horizontal = 18.dp, vertical = 13.dp)
                            )
                        }
                    }
                }

                // Chips (no hearts)
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Chip("Feed") { action("feed", "nom nom nom. thanks adam") }
                    Chip("Play") { action("play", "again again!!") }
                    Chip("Pet") { action("pet", "purr… don’t stop") }
                }

                // Input
                Row(
                    Modifier.fillMaxWidth()
                        .clip(CircleShape).background(Bubble)
                        .border(1.5.dp, Color(0xFF3F3E46), CircleShape)
                        .padding(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        Modifier.size(40.dp).clip(CircleShape).background(Color(0xFF33323A)).clickable { /* attach */ },
                        contentAlignment = Alignment.Center
                    ) { Icon(Icons.Default.Add, "Attach", tint = Color.White) }
                    BasicTextField(
                        value = input, onValueChange = { input = it },
                        singleLine = true,
                        textStyle = TextStyle(color = Color.White, fontSize = 18.sp),
                        cursorBrush = SolidColor(Color.White),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                        keyboardActions = KeyboardActions(onSend = { send() }),
                        modifier = Modifier.weight(1f).padding(horizontal = 12.dp),
                        decorationBox = { inner ->
                            if (input.isEmpty()) Text("Ask chad", color = Muted, fontSize = 18.sp)
                            inner()
                        }
                    )
                    Box(
                        Modifier.size(46.dp).clip(CircleShape).background(Color.White).clickable { send() },
                        contentAlignment = Alignment.Center
                    ) { Icon(Icons.Default.ArrowUpward, "Send", tint = Color.Black, modifier = Modifier.size(24.dp)) }
                }
            }

            // Walking cat under the card
            WalkingCat(Modifier.padding(top = 4.dp), controller = cat)
        }
    }
}

@Composable
private fun Chip(label: String, onClick: () -> Unit) {
    Text(
        label, color = Color.White, fontSize = 16.sp, fontWeight = FontWeight.Bold,
        modifier = Modifier
            .clip(CircleShape)
            .border(1.5.dp, Color(0xFF3A3940), CircleShape)
            .clickable(onClick = onClick)
            .padding(horizontal = 20.dp, vertical = 11.dp)
    )
}
