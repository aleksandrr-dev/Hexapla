package com.aleks.hexapla

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.util.Log
import android.view.WindowManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.animateScrollBy
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.interaction.collectIsDraggedAsState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.layout.layout
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.SwapHoriz
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.filled.Timer
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.text
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.style.BaselineShift
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Constraints
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.core.content.ContextCompat
import android.util.SparseIntArray
import java.text.Normalizer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import androidx.compose.foundation.Image
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.TextLayoutResult
import kotlin.math.roundToInt


/** Shown in place of a verse the edition genuinely lacks, in SPLIT view only —
 *  the row has to stay so the other translation still pairs, but a bare verse
 *  number with nothing after it reads as a rendering failure. Single view skips
 *  such verses outright. */
private const val EMPTY_VERSE = "—"

@OptIn(ExperimentalFoundationApi::class)
@Composable
fun ReaderScreen(settings: AppSettings) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    val clipboard = LocalClipboardManager.current

    var primaryBooks by remember { mutableStateOf<List<Book>?>(null) }
    var secondaryBooks by remember { mutableStateOf<List<Book>?>(null) }

    LaunchedEffect(settings.primaryId) { primaryBooks = BibleRepo.load(context, settings.primaryId) }
    LaunchedEffect(settings.secondaryId, settings.splitEnabled) {
        if (settings.splitEnabled) secondaryBooks = BibleRepo.load(context, settings.secondaryId)
    }
    LaunchedEffect(Unit) {
        if (!AppState.initialized.value) {
            AppState.book.intValue = settings.lastBook
            AppState.chapter.intValue = settings.lastChapter
            if (settings.lastVerse > 0) AppState.scrollToVerse.intValue = settings.lastVerse
            AppState.initialized.value = true
        }
    }

    // Keep-screen-on applies while the reader is visible.
    val activity = context as? Activity
    DisposableEffect(settings.keepScreenOn) {
        if (settings.keepScreenOn)
            activity?.window?.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        onDispose {
            activity?.window?.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }
    }

    val allBooks = primaryBooks
    if (allBooks == null) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
        return
    }
    // Apocrypha (slots 66+) is opt-in: hidden unless enabled in Settings.
    val books = if (settings.showApocrypha) allBooks else allBooks.take(66)

    var book = AppState.book.intValue.coerceIn(0, books.size - 1)
    if (books[book].chapters.isEmpty()) {
        book = books.indexOfFirst { it.chapters.isNotEmpty() }.coerceAtLeast(0)
    }
    if (AppState.book.intValue != book) {
        // The canon shrank under us (apocrypha toggled off, or a switch to a
        // 66-book translation while reading slot 66+): clamp the shared state
        // too, or navigateChapter will index past the end of the book list.
        AppState.book.intValue = book
        AppState.chapter.intValue = 0
    }
    val chapter = AppState.chapter.intValue
        .coerceIn(0, (books[book].chapters.size - 1).coerceAtLeast(0))
    val verses = books[book].chapters[chapter]
    // Verse-level versification pivot (KJV backbone); identity until loaded.
    var mapsReady by remember { mutableStateOf(false) }
    var rubricsReady by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        VerseMap.load(context); mapsReady = true
        Rubrics.load(context); rubricsReady = true
    }
    // Secondary pane rows aligned to the primary through the KJV pivot:
    // (text, secondary's own 1-based chapter/verse for interlinear taps,
    // the translator's margin notes of every secondary verse on the row).
    val sBooks = secondaryBooks
    val secondaryAligned: List<Triple<String, Pair<Int, Int>, List<String>>>? =
        if (settings.splitEnabled && sBooks != null)
            remember(book, chapter, verses, sBooks, settings.primaryId,
                     settings.secondaryId, mapsReady) {
                val chs = sBooks.getOrNull(book)?.chapters
                val sNotes = BibleRepo.notes(settings.secondaryId)
                List(verses.size) { i ->
                    val segs = VerseMap.positions(
                        settings.primaryId, settings.secondaryId, book, chapter + 1, i + 1
                    )
                    val text = segs.mapNotNull { (c2, v2) ->
                        chs?.getOrNull(c2 - 1)?.getOrNull(v2 - 1)
                    }.filter { it.isNotBlank() }.joinToString(" ")
                    val margin = segs.flatMap { (c2, v2) ->
                        sNotes["$book:${c2 - 1}:${v2 - 1}"] ?: emptyList()
                    }
                    Triple(text, segs.firstOrNull() ?: (chapter + 1 to i + 1), margin)
                }
            }
        else null

    // Capture the spot to offer as "back to…" the moment a peek begins. Safe
    // to read from settings here precisely because the guard below has not let
    // the deep link overwrite it.
    LaunchedEffect(AppState.peeking.value) {
        if (AppState.peeking.value) {
            AppState.spotBook.intValue = settings.lastBook
            AppState.spotChapter.intValue = settings.lastChapter
            AppState.spotVerse = settings.lastVerse
        }
    }

    // Persist the reading position — but NOT while peeking at a deep-linked
    // verse. Moving off the peeked chapter is the user navigating for
    // themselves, which ends the peek and makes the new place the real spot.
    LaunchedEffect(book, chapter) {
        if (AppState.peeking.value) {
            if (book == AppState.peekBook && chapter == AppState.peekChapter) return@LaunchedEffect
            AppState.endPeek()
        }
        Store.setLastPosition(context, book, chapter)
    }

    val bookmarks by Store.bookmarks(context).collectAsState(initial = emptyList())
    // Bookmarks store their SOURCE translation's own (chapter, verse); pivot each
    // through the KJV backbone into the current primary so the highlight lands on
    // the right verse after a translation switch. Same-translation bookmarks skip
    // the round-trip (byte-identical to the pre-pivot behavior).
    val bookmarkedVerses = remember(bookmarks, book, chapter, settings.primaryId, mapsReady) {
        bookmarks.asSequence()
            .filter { it.book == book }
            .mapNotNull { bm ->
                if (bm.translationId == settings.primaryId) {
                    if (bm.chapter == chapter) bm.verse else null
                } else {
                    VerseMap.positions(
                        bm.translationId, settings.primaryId, bm.book, bm.chapter + 1, bm.verse + 1
                    )
                        .firstOrNull()?.takeIf { it.first == chapter + 1 }
                        ?.let { it.second - 1 }
                }
            }.toSet()
    }
    val notes by Store.notes(context).collectAsState(initial = emptyMap())
    val voicePrefs by Store.voicePrefs(context).collectAsState(initial = emptyMap())
    val highlights by Store.highlights(context).collectAsState(initial = emptyMap())
    // SnapshotStateMap gives per-item observability; taps update it optimistically
    // so the color appears instantly, and the DataStore flow keeps it in sync.
    val liveHighlights = remember { androidx.compose.runtime.mutableStateMapOf<String, Int>() }
    LaunchedEffect(highlights) {
        liveHighlights.clear()
        liveHighlights.putAll(highlights)
    }

    // The media notification needs POST_NOTIFICATIONS on Android 13+; request
    // it the first time the user starts playback.
    val notifPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { }
    fun ensureNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED
        ) notifPermLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
    }

    // Red letters: verse-level index of the words of Christ.
    var redLetters by remember { mutableStateOf<Map<Int, List<Set<Int>>>?>(null) }
    LaunchedEffect(settings.redLetters) {
        redLetters = if (settings.redLetters) RedLetters.load(context) else null
    }
    // Printed initials, including the print's MID-chapter ones.
    var initials by remember { mutableStateOf<Map<String, Map<Int, List<Set<Int>>>>?>(null) }
    LaunchedEffect(Unit) { initials = Initials.load(context) }
    // The print's own initials, cut from the scans (Karl XII 1703).
    var woodcuts by remember { mutableStateOf<Map<String, Map<Int, Map<String, Int>>>?>(null) }
    LaunchedEffect(Unit) { woodcuts = Woodcuts.load(context) }
    // Chapters whose verse 1 is only a title, the woodcut opening verse 2.
    var titleVerses by remember { mutableStateOf<Map<String, Map<Int, Set<Int>>>?>(null) }
    LaunchedEffect(Unit) { titleVerses = TitleVerses.load(context) }

    // Strong's overlay: tagged KJV text used for display only.
    var strongsBooks by remember { mutableStateOf<List<Book>?>(null) }
    LaunchedEffect(settings.showStrongs, settings.primaryId) {
        strongsBooks = if (settings.showStrongs && settings.primaryId == "kjv")
            StrongsRepo.books(context) else null
    }
    var strongsId by remember { mutableStateOf<String?>(null) }
    var dictWord by remember { mutableStateOf<String?>(null) }
    val dictPrimary = settings.showDictionary &&
        BibleRepo.translation(settings.primaryId).locale.language == "en"
    val dictSecondary = settings.showDictionary &&
        BibleRepo.translation(settings.secondaryId).locale.language == "en"
    // Interlinear: always live on the original-language texts.
    val interPrimary = Interlinear.isOriginal(settings.primaryId)
    val interSecondary = Interlinear.isOriginal(settings.secondaryId)
    var interTap by remember { mutableStateOf<Triple<Int, Int, String>?>(null) } // verse, wordIdx, word

    val listState = rememberLazyListState()

    // Remember the verse the reader is on, so reopening the app lands on it.
    // collectLatest + delay debounces the DataStore write until scrolling pauses.
    LaunchedEffect(book, chapter) {
        snapshotFlow { listState.firstVisibleItemIndex }
            .collectLatest { verse ->
                kotlinx.coroutines.delay(500)
                // Scrolling around a peeked verse must not move the saved spot
                // either — the chapter guard above would otherwise be undone
                // one verse at a time.
                if (!AppState.peeking.value) Store.setLastVerse(context, verse)
            }
    }

    // One collector owns all position scrolling: verse jumps (search, topics,
    // xrefs, deep links) win over the scroll-to-top on chapter change, and the
    // playback follow-scroll lives in the same collector so it can never race
    // them. Split effects raced — the jump landed first, then the chapter
    // effect saw no pending target and reset to the top.
    // Jumps and chapter resets stay instant (animating across a book is
    // janky); only the verse-to-verse playback follow animates. collectLatest
    // makes a new verse event cancel a stale animation instead of queuing.
    val versesNow by rememberUpdatedState(verses)
    val userDragging by listState.interactionSource.collectIsDraggedAsState()
    var lastPosition by remember { mutableStateOf(-1 to -1) }
    var lastSpoken by remember { mutableStateOf(-1) }
    LaunchedEffect(Unit) {
        snapshotFlow {
            // Playback.verse is only read here while the service is reading
            // the chapter on screen, so it only re-emits when following.
            val here = Playback.active.value &&
                Playback.book.intValue == AppState.book.intValue &&
                Playback.chapter.intValue == AppState.chapter.intValue
            listOf(
                AppState.book.intValue, AppState.chapter.intValue,
                AppState.scrollToVerse.intValue,
                if (here) Playback.verse.intValue else -1
            )
        }.collectLatest { (b, c, target, spoken) ->
            val movedChapter = (b to c) != lastPosition
            when {
                target >= 0 -> {
                    // Explicit jump: instant. Let the new chapter's list
                    // compose before scrolling into it.
                    withFrameNanos { }
                    withFrameNanos { }
                    listState.scrollToItem(target.coerceAtLeast(0))
                    AppState.scrollToVerse.intValue = -1
                }
                // Chapter reset: instant; land straight on the spoken verse
                // when playback is already mid-chapter (re-entering the
                // reader, or the service advancing to the next chapter).
                movedChapter -> {
                    listState.scrollToItem(
                        if (spoken in versesNow.indices) spoken else 0
                    )
                }
                spoken >= 0 && spoken != lastSpoken &&
                    spoken in versesNow.indices && !userDragging -> {
                    try {
                        // Follow-scroll is a functional reading aid, not a
                        // decorative transition: run it at 1x even when the
                        // system reports animator duration scale 0 (Developer
                        // options "Animator duration scale: off", accessibility
                        // "Remove animations", some battery savers). Compose's
                        // suspend animations honor MotionDurationScale from the
                        // effect context.
                        withContext(FollowScrollMotion) {
                            // animateScrollToItem is NOT a glide: its internal
                            // animation is the default spring() — critically
                            // damped, StiffnessMedium (1500) — whose settle time
                            // is distance-INDEPENDENT: half the travel lands in
                            // the first ~40ms, ~90% by 100ms, done ~150ms
                            // (verified in foundation 1.7.4 sources,
                            // LazyAnimateScroll.kt + SuspendAnimation.kt). Over
                            // a one-verse hop that reads as a snap at any
                            // animator scale. So for the normal follow case —
                            // target verse already composed on screen — glide
                            // the exact pixel distance with a real tween;
                            // item.offset is precisely what animateScrollToItem
                            // would land (its calculateDistanceTo returns the
                            // visible item's offset). Off-screen targets (user
                            // flung away) keep the fast catch-up spring.
                            val item = listState.layoutInfo.visibleItemsInfo
                                .firstOrNull { it.index == spoken }
                            if (item != null) {
                                // Duration scales with distance (~1ms/px, 500-1200ms)
                                // so short hops stay quick and long ones stay gentle;
                                // LinearOutSlowIn avoids FastOutSlowIn's front-loaded
                                // lurch landing in the busy verse-boundary frames
                                // (highlight repaint + new utterance start).
                                if (item.offset != 0) listState.animateScrollBy(
                                    item.offset.toFloat(),
                                    tween(
                                        durationMillis = kotlin.math.abs(item.offset)
                                            .coerceIn(500, 1200),
                                        easing = LinearOutSlowInEasing
                                    )
                                )
                            } else {
                                listState.animateScrollToItem(spoken)
                            }
                        }
                    } catch (e: CancellationException) {
                        // Rethrow if WE were cancelled (a newer verse event);
                        // swallow if the user's drag stole the scroll mutex —
                        // never fight a finger, resume on the next verse.
                        currentCoroutineContext().ensureActive()
                    }
                }
            }
            // Update AFTER the scroll: if collectLatest cancels us mid-scroll,
            // the next emission re-evaluates and retries instead of losing it.
            lastPosition = b to c
            lastSpoken = spoken
        }
    }
    // Follow the voice into a new chapter: when the service advances past the
    // one on screen, repoint the reader (the collector above then scrolls).
    val playbackHere = Playback.active.value &&
        Playback.book.intValue == book && Playback.chapter.intValue == chapter
    LaunchedEffect(Playback.book.intValue, Playback.chapter.intValue) {
        if (Playback.active.value && Playback.book.intValue >= 0 && !playbackHere) {
            AppState.open(Playback.book.intValue, Playback.chapter.intValue)
        }
    }

    var showPicker by remember { mutableStateOf(false) }
    var showSearch by remember { mutableStateOf(false) }
    var actionVerse by remember { mutableStateOf<Int?>(null) }
    var xrefVerse by remember { mutableStateOf<Int?>(null) }
    var compareVerse by remember { mutableStateOf<Int?>(null) }
    var originalVerse by remember { mutableStateOf<Int?>(null) }
    // The translator's margin notes on show: (title, notes). Opened from the
    // verse actions or from a verse's † marker, primary or secondary.
    var marginShown by remember { mutableStateOf<Pair<String, List<String>>?>(null) }
    // A column's licence credit on show: (translation label, credit).
    var creditShown by remember { mutableStateOf<Pair<String, BibleRepo.ColumnCredit>?>(null) }
    var dragTotal by remember { mutableFloatStateOf(0f) }
    val layoutDirection = LocalLayoutDirection.current

    // Literata for the scripts it covers; system serif for the rest —
    // see ReadingFont for why this is per-language rather than global.
    val fontFamily = ReadingFont.forLanguage(
        settings.serifFont,
        BibleRepo.translation(settings.primaryId).locale.language
    )
    val ttsError = stringResource(R.string.tts_unavailable)
    val copiedMsg = stringResource(R.string.copied)

    // ⚠ contentWindowInsets = WindowInsets(0) is REQUIRED, not cosmetic.
    // This Scaffold is nested inside AppScaffold, which already applies the
    // navigation-bar + system insets to the NavHost. A Scaffold adds its own
    // contentWindowInsets on top, so the system nav-bar height was being
    // reserved TWICE — an empty black strip between the last line of verse
    // text and the bottom nav, with the text clipped mid-line above it
    // (owner-reported 2026-07-31). The inner Scaffold must contribute none.
    Scaffold(
        snackbarHost = { SnackbarHost(snackbar) },
        contentWindowInsets = WindowInsets(0)
    ) { pad ->
        Column(Modifier.fillMaxSize().padding(pad)) {

            Row(
                Modifier.fillMaxWidth().padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                IconButton(
                    onClick = { navigateChapter(books, -1) },
                    enabled = !(book == 0 && chapter == 0)
                ) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.prev_chapter))
                }
                TextButton(onClick = { showPicker = true }, modifier = Modifier.weight(1f)) {
                    // Shrink instead of ellipsizing: "Cantique des cantiques 8"
                    // must keep its chapter number visible.
                    val title = localDigits("${books[book].name} ${chapter + 1}")
                    var titleScale by remember(title) { mutableFloatStateOf(1f) }
                    Text(
                        title,
                        style = MaterialTheme.typography.titleMedium,
                        fontSize = MaterialTheme.typography.titleMedium.fontSize * titleScale,
                        textAlign = TextAlign.Center,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        onTextLayout = {
                            if (it.hasVisualOverflow && titleScale > 0.65f) titleScale *= 0.92f
                        },
                        modifier = Modifier.fillMaxWidth()
                    )
                }
                IconButton(onClick = { showSearch = true }) {
                    Icon(Icons.Filled.Search, stringResource(R.string.search))
                }
                IconButton(onClick = {
                    if (Playback.active.value) ReadingService.send(context, ReadingService.ACTION_STOP)
                    else {
                        ensureNotificationPermission()
                        ReadingService.play(
                            context, book, chapter,
                            // Resume from the saved verse when starting where we left off.
                            if (book == settings.lastBook && chapter == settings.lastChapter)
                                settings.lastVerse else 0
                        )
                    }
                }) {
                    if (Playback.active.value)
                        Icon(Icons.Filled.Stop, stringResource(R.string.stop_audio))
                    else
                        Icon(Icons.AutoMirrored.Filled.VolumeUp, stringResource(R.string.play_audio))
                }
                IconButton(
                    onClick = { navigateChapter(books, +1) },
                    enabled = !(book == books.size - 1 && chapter == books[book].chapters.size - 1)
                ) {
                    Icon(Icons.AutoMirrored.Filled.ArrowForward, stringResource(R.string.next_chapter))
                }
            }
            HorizontalDivider()

            if (Playback.active.value) PlaybackBar(context)

            LazyColumn(
                state = listState,
                modifier = Modifier
                    .weight(1f)
                    .pointerInput(book, chapter) {
                        detectHorizontalDragGestures(
                            onDragStart = { dragTotal = 0f },
                            onHorizontalDrag = { _, amount -> dragTotal += amount },
                            onDragEnd = {
                                // Physical drag direction is fixed; flip it for RTL locales
                                // so "swipe toward the reading direction" still means "next
                                // chapter" regardless of script.
                                val effective =
                                    if (layoutDirection == LayoutDirection.Rtl) -dragTotal
                                    else dragTotal
                                if (effective < -160f) navigateChapter(books, +1)
                                else if (effective > 160f) navigateChapter(books, -1)
                            }
                        )
                    }
            ) {
                itemsIndexed(verses) { i, verse ->
                    // Names the translation(s) above verse 1, then scrolls
                    // away with the text. Drawn INSIDE this item and never as
                    // an item of its own — see ChapterTranslationHead.
                    if (i == 0) ChapterTranslationHead(settings, book, secondaryAligned != null) { label, c ->
                        creditShown = label to c
                    }
                    // Empty verses (135 of them in the Zohrab Armenian OT,
                    // e.g. Ezra 2:26-27) are holes in the data — but on the
                    // owner's device pass a bare verse number with nothing
                    // after it read as a rendering failure. In SINGLE view the
                    // row is skipped entirely; in SPLIT view it must stay, or
                    // the other translation stops pairing, so the gap shows an
                    // em-dash instead (below).
                    // ⚠ Do NOT restate this as "verses the edition genuinely
                    // lacks" — WHY they are empty is open, and the display is
                    // correct either way. Only an upstream master separates a
                    // genuine omission from a dropped scrape or a versification
                    // mismatch, and for hy_zohrab the measured shape points at
                    // the last of the three: 81 of the 135 are in Tobit,
                    // Judith, Maccabees and Esther — deuterocanonical NARRATIVE
                    // with no genealogies in it. See docs/ASSET_DEFECTS.md and
                    // tools/hy_zohrab_empty_shape.py.
                    val secondHere = if (settings.splitEnabled && secondaryAligned != null)
                        secondaryAligned.getOrNull(i)?.first ?: "" else ""
                    // Nothing to show on ANY pane -> no row at all. Without
                    // this, pairing an OT-only text with itself printed two
                    // em-dashes side by side (owner report).
                    if (verse.isBlank() &&
                        (!settings.splitEnabled || secondHere.isBlank())) return@itemsIndexed
                    val highlighted = playbackHere && Playback.verse.intValue == i
                    // Red letters, notes and highlights are all keyed by the
                    // canonical KJV reference; pivot the primary's own
                    // (chapter, verse) once. Reading mapsReady re-runs this
                    // item when versemap.json finishes loading.
                    val (kc, kv) = if (mapsReady)
                        VerseMap.toKjv(settings.primaryId, book, chapter + 1, i + 1)
                    else chapter + 1 to i + 1
                    val canonKey = "$book:${kc - 1}:${kv - 1}"
                    val red = redLetters?.get(book)?.let { chs ->
                        chs.getOrNull(kc - 1)?.contains(kv - 1)
                    } == true
                    // A MID-chapter printed initial (verse 1 already gets one).
                    val primaryInitial = i != 0 &&
                        (Initials.has(initials, settings.primaryId, book, chapter, i) ||
                            Woodcuts.hasAtStart(woodcuts, settings.primaryId, book, chapter, i))
                    // Verse 1 opens the chapter, unless it is only a title.
                    val primaryOpens = i == 0 &&
                        TitleVerses.count(titleVerses, woodcuts, settings.primaryId, book, chapter) == 0
                    // The woodcut itself, drawn in place of the letter.
                    val primaryWoodcut = Woodcuts.bitmap(context, woodcuts, settings.primaryId, book, chapter, i)
                    val tagged = strongsBooks?.getOrNull(book)?.chapters
                        ?.getOrNull(chapter)?.getOrNull(i)
                    // Word ranges refer to the plain text; skip them when the
                    // Strong's-tagged text is displayed instead.
                    val spoken = if (tagged == null && highlighted && Playback.wordStart.intValue >= 0)
                        Playback.wordStart.intValue..Playback.wordEnd.intValue else null
                    val bookmarked = bookmarkedVerses.contains(i)
                    // The translator's margin notes the parser stripped from
                    // this verse (KJV, Luther and a few others): a † after the
                    // text opens them, as on the web app.
                    val primaryMargin = BibleRepo.notes(settings.primaryId)["$book:$chapter:$i"]
                    val onPrimaryMargin: (() -> Unit)? = primaryMargin?.let { l ->
                        { marginShown = "${books[book].name} ${chapter + 1}:${i + 1}" to l }
                    }
                    val noteText = notes[canonKey]
                    val userColor = liveHighlights[canonKey]
                    val bg = when {
                        highlighted -> MaterialTheme.colorScheme.primaryContainer
                        userColor != null -> HighlightColors[userColor % HighlightColors.size]
                        bookmarked -> MaterialTheme.colorScheme.secondaryContainer
                        else -> MaterialTheme.colorScheme.background
                    }
                    Column(
                        Modifier
                            .fillMaxWidth()
                            .background(bg)
                            .combinedClickable(
                                onClick = {},
                                onLongClick = { actionVerse = i }
                            )
                            .padding(horizontal = 16.dp, vertical = 6.dp)
                    ) {
                        // Clementine Vulgate rubrics (Canticum speakers, the
                        // Ps 118 / Lamentations acrostic letters, Prologus)
                        // render as a small label above their verse.
                        if (rubricsReady)
                            Rubrics.labels(settings.primaryId, book, chapter + 1, i + 1)?.let { r ->
                                if (r.none { it.length > Rubrics.LONG })
                                    Text(
                                        r.joinToString("   "),
                                        style = MaterialTheme.typography.labelMedium,
                                        fontStyle = FontStyle.Italic,
                                        color = MaterialTheme.colorScheme.primary,
                                        modifier = Modifier.padding(bottom = 2.dp)
                                    )
                                // Front matter (the KJV's two Sirach prologues):
                                // short rows are headings, long rows are prose
                                // set in the reading font, one block each.
                                else r.forEach { t ->
                                    if (t.length > Rubrics.LONG)
                                        Text(
                                            t,
                                            fontFamily = fontFamily,
                                            fontSize = settings.fontSize.sp,
                                            lineHeight = (settings.fontSize * 1.45f).sp,
                                            modifier = Modifier.padding(bottom = 12.dp)
                                        )
                                    else
                                        Text(
                                            t,
                                            style = MaterialTheme.typography.titleSmall,
                                            fontStyle = FontStyle.Italic,
                                            color = MaterialTheme.colorScheme.primary,
                                            modifier = Modifier.padding(bottom = 4.dp)
                                        )
                                }
                            }
                        if (settings.splitEnabled && secondaryAligned != null) {
                            val (second, secondPos, secondMargin) = secondaryAligned.getOrNull(i)
                                ?: Triple("", chapter + 1 to i + 1, emptyList())
                            val onSecondMargin: (() -> Unit)? = if (secondMargin.isEmpty()) null else ({
                                val name = sBooks?.getOrNull(book)?.name ?: books[book].name
                                marginShown = "$name ${secondPos.first}:${secondPos.second}" to secondMargin
                            })
                            // Interlinear taps need the secondary's OWN verse
                            // index; disabled on the rare cross-chapter rows.
                            val secondTap = if (interSecondary && secondPos.first == chapter + 1)
                                ({ w: Int, t: String -> interTap = Triple(secondPos.second - 1, w, t) })
                            else null
                            // A printed initial on the secondary's own verse;
                            // its verse 1 opens a cap only on row 0 (as on web).
                            val secondInitial = i != 0 && secondPos.second != 1 &&
                                (Initials.has(initials, settings.secondaryId, book, secondPos.first - 1, secondPos.second - 1) ||
                                    Woodcuts.hasAtStart(woodcuts, settings.secondaryId, book, secondPos.first - 1, secondPos.second - 1))
                            // Verse 1 only a title: no cap. Where the row also
                            // holds the next verse (beside the KJV), its woodcut stands
                            // inside the joined text, after the title.
                            val secondTitle = if (i != 0 || secondPos.second != 1) 0 else
                                TitleVerses.count(titleVerses, woodcuts, settings.secondaryId, book, secondPos.first - 1)
                            val secondOpens = i == 0 && secondTitle == 0
                            val titleLength = sBooks?.getOrNull(book)?.chapters?.getOrNull(secondPos.first - 1)
                                ?.take(secondTitle)?.joinToString(" ")?.length ?: 0
                            val secondWoodcut = if (titleLength in 1 until second.length)
                                Woodcuts.bitmap(context, woodcuts, settings.secondaryId, book, secondPos.first - 1, secondTitle)?.copy(offset = titleLength + 1)
                            else Woodcuts.bitmap(context, woodcuts, settings.secondaryId, book, secondPos.first - 1, secondPos.second - 1)
                            if (settings.splitHorizontal) {
                                Row(Modifier.fillMaxWidth()) {
                                    VerseText(i + 1, verse.ifBlank { EMPTY_VERSE }, settings.fontSize, fontFamily, Modifier.weight(1f), spokenRange = spoken, taggedText = tagged, onStrongs = { strongsId = it }, onWord = if (dictPrimary) ({ dictWord = it }) else null, onWordIndexed = if (interPrimary) ({ w, t -> interTap = Triple(i, w, t) }) else null, red = red, showNumber = !settings.hideVerseNumbers, dropCap = primaryOpens || primaryInitial, keepNumber = primaryInitial, woodcut = primaryWoodcut, onLongPress = { actionVerse = i }, onMargin = onPrimaryMargin)
                                    Spacer(Modifier.width(12.dp))
                                    VerseText(i + 1, second.ifBlank { EMPTY_VERSE }, settings.fontSize, fontFamily, Modifier.weight(1f), onWord = if (dictSecondary) ({ dictWord = it }) else null, onWordIndexed = secondTap, red = red, showNumber = !settings.hideVerseNumbers, dropCap = secondOpens || secondInitial, keepNumber = secondInitial, woodcut = secondWoodcut, onLongPress = { actionVerse = i }, onMargin = onSecondMargin)
                                }
                            } else {
                                VerseText(i + 1, verse.ifBlank { EMPTY_VERSE }, settings.fontSize, fontFamily, Modifier.fillMaxWidth(), spokenRange = spoken, taggedText = tagged, onStrongs = { strongsId = it }, onWord = if (dictPrimary) ({ dictWord = it }) else null, onWordIndexed = if (interPrimary) ({ w, t -> interTap = Triple(i, w, t) }) else null, red = red, showNumber = !settings.hideVerseNumbers, dropCap = primaryOpens || primaryInitial, keepNumber = primaryInitial, woodcut = primaryWoodcut, onLongPress = { actionVerse = i }, onMargin = onPrimaryMargin)
                                Spacer(Modifier.height(4.dp))
                                VerseText(
                                    i + 1, second.ifBlank { EMPTY_VERSE }, settings.fontSize, fontFamily,
                                    Modifier.fillMaxWidth(), secondary = true,
                                    onWord = if (dictSecondary) ({ dictWord = it }) else null,
                                    onWordIndexed = secondTap,
                                    red = red, showNumber = !settings.hideVerseNumbers,
                                    dropCap = secondOpens || secondInitial, keepNumber = secondInitial, woodcut = secondWoodcut,
                                    onLongPress = { actionVerse = i },
                                    onMargin = onSecondMargin
                                )
                            }
                        } else {
                            VerseText(i + 1, verse, settings.fontSize, fontFamily, Modifier.fillMaxWidth(), spokenRange = spoken, taggedText = tagged, onStrongs = { strongsId = it }, onWord = if (dictPrimary) ({ dictWord = it }) else null, onWordIndexed = if (interPrimary) ({ w, t -> interTap = Triple(i, w, t) }) else null, red = red, showNumber = !settings.hideVerseNumbers, dropCap = primaryOpens || primaryInitial, keepNumber = primaryInitial, woodcut = primaryWoodcut, onLongPress = { actionVerse = i }, onMargin = onPrimaryMargin)
                        }
                        // Rubrics the print sets after a verse (the Bakar's
                        // lection marks, a book's closing colophon).
                        if (rubricsReady)
                            Rubrics.after(settings.primaryId, book, chapter + 1, i + 1, i == verses.lastIndex)?.forEach { t ->
                                Text(
                                    t,
                                    style = MaterialTheme.typography.labelMedium,
                                    fontStyle = FontStyle.Italic,
                                    color = MaterialTheme.colorScheme.primary,
                                    modifier = Modifier.padding(top = 4.dp)
                                )
                            }
                        if (noteText != null) {
                            Row(Modifier.padding(top = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                Icon(
                                    Icons.Filled.Edit, contentDescription = null,
                                    tint = MaterialTheme.colorScheme.secondary,
                                    modifier = Modifier.width(14.dp)
                                )
                                Spacer(Modifier.width(6.dp))
                                Text(
                                    noteText,
                                    fontSize = (settings.fontSize * 0.8f).sp,
                                    fontStyle = FontStyle.Italic,
                                    color = MaterialTheme.colorScheme.secondary
                                )
                            }
                        }
                    }
                    if (settings.splitEnabled) HorizontalDivider(
                        color = MaterialTheme.colorScheme.surfaceVariant
                    )
                }
                item { Spacer(Modifier.height(32.dp)) }
            }
        }
    }

    if (showPicker) {
        BookChapterPicker(
            books = books,
            currentBook = book,
            currentChapter = chapter,
            splitEnabled = settings.splitEnabled,
            primaryId = settings.primaryId,
            secondaryId = settings.secondaryId,
            onDismiss = { showPicker = false },
            onSelect = { b, c -> AppState.open(b, c); showPicker = false }
        )
    }

    if (showSearch) {
        SearchDialog(
            books = books,
            onDismiss = { showSearch = false },
            onSelect = { b, c, v -> AppState.open(b, c, v); showSearch = false }
        )
    }

    actionVerse?.let { v ->
        val verseText = verses.getOrNull(v) ?: ""
        val refLabel = "${books[book].name} ${chapter + 1}:${v + 1}"
        // "Original text" needs a non-empty grc/wlc counterpart (mapped through
        // the KJV pivot). Resolved async: BibleRepo caches, so after the first
        // long-press this is instant; the entry appears once known available.
        val origId = if (book < 39) "wlc" else "grc"
        var originalAvailable by remember(book, chapter, v) { mutableStateOf(false) }
        LaunchedEffect(book, chapter, v) {
            if (settings.primaryId == origId) return@LaunchedEffect
            VerseMap.load(context)
            val (kc, kv) = VerseMap.toKjv(settings.primaryId, book, chapter + 1, v + 1)
            originalAvailable =
                VerseMap.textAt(origId, BibleRepo.load(context, origId), book, kc, kv).isNotBlank()
        }
        // Translator margin notes stripped from the displayed text, if any.
        val verseNotes = BibleRepo.notes(settings.primaryId)["$book:$chapter:$v"]
        // Personal notes/highlights key by the canonical KJV reference (same
        // pivot as the reader list above), so they survive translation switches.
        val (akc, akv) = if (mapsReady)
            VerseMap.toKjv(settings.primaryId, book, chapter + 1, v + 1)
        else chapter + 1 to v + 1
        val canonKey = "$book:${akc - 1}:${akv - 1}"
        VerseActionsDialog(
            refLabel = refLabel,
            bookmarked = bookmarkedVerses.contains(v),
            existingNote = notes[canonKey] ?: "",
            onBookmark = {
                scope.launch {
                    Store.toggleBookmark(context, Bookmark(settings.primaryId, book, chapter, v))
                }
                actionVerse = null
            },
            onCopy = {
                clipboard.setText(AnnotatedString("$verseText — $refLabel"))
                scope.launch { snackbar.showSnackbar(copiedMsg) }
                actionVerse = null
            },
            onShare = {
                val send = Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_TEXT, "$verseText — $refLabel")
                }
                context.startActivity(Intent.createChooser(send, refLabel))
                actionVerse = null
            },
            onSaveNote = { text ->
                scope.launch { Store.setNote(context, book, akc - 1, akv - 1, text) }
                actionVerse = null
            },
            onXrefs = {
                xrefVerse = v
                actionVerse = null
            },
            onCompare = {
                compareVerse = v
                actionVerse = null
            },
            onShowOriginal = if (originalAvailable) ({
                originalVerse = v
                actionVerse = null
            }) else null,
            onNotes = if (!verseNotes.isNullOrEmpty()) ({
                marginShown = "${books[book].name} ${chapter + 1}:${v + 1}" to verseNotes
                actionVerse = null
            }) else null,
            onListen = {
                ensureNotificationPermission()
                ReadingService.play(context, book, chapter, v)
                actionVerse = null
            },
            onShareImage = {
                ShareImage.share(context, verseText, refLabel)
                actionVerse = null
            },
            currentHighlight = liveHighlights[canonKey],
            onHighlight = { color ->
                if (color == null) liveHighlights.remove(canonKey)
                else liveHighlights[canonKey] = color
                scope.launch { Store.setHighlight(context, book, akc - 1, akv - 1, color) }
                actionVerse = null
            },
            onDismiss = { actionVerse = null }
        )
    }

    strongsId?.let { id ->
        var entry by remember(id) { mutableStateOf<StrongsRepo.Entry?>(null) }
        LaunchedEffect(id) { entry = StrongsRepo.entry(context, id) }
        AlertDialog(
            onDismissRequest = { strongsId = null },
            title = { Text(entry?.let { "$id · ${it.word}" } ?: id) },
            text = {
                val e = entry
                if (e == null) {
                    Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator()
                    }
                } else {
                    Column {
                        Text(
                            listOf(e.translit, e.pos).filter { it.isNotBlank() }.joinToString(" · "),
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.primary
                        )
                        Spacer(Modifier.height(8.dp))
                        Text(e.def, style = MaterialTheme.typography.bodyMedium)
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { strongsId = null }) { Text(stringResource(R.string.cancel)) }
            }
        )
    }

    dictWord?.let { word ->
        var result by remember(word) { mutableStateOf<Pair<String, String>?>(null) }
        var loaded by remember(word) { mutableStateOf(false) }
        LaunchedEffect(word) {
            result = Webster1828.lookup(context, word)
            loaded = true
        }
        AlertDialog(
            onDismissRequest = { dictWord = null },
            title = { Text(result?.first ?: word) },
            text = {
                when {
                    !loaded -> Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator()
                    }
                    result == null -> Text(stringResource(R.string.dict_not_found))
                    else -> Column(Modifier.verticalScroll(rememberScrollState())) {
                        Text(
                            stringResource(R.string.dict_source),
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.primary
                        )
                        Spacer(Modifier.height(8.dp))
                        Text(result!!.second, style = MaterialTheme.typography.bodyMedium)
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { dictWord = null }) { Text(stringResource(R.string.cancel)) }
            }
        )
    }

    interTap?.let { (v, w, word) ->
        InterlinearWordDialog(
            book = book, chapter = chapter, verse = v, wordIndex = w, word = word,
            onDismiss = { interTap = null }
        )
    }

    compareVerse?.let { v ->
        CompareDialog(
            primaryId = settings.primaryId,
            book = book,
            chapter = chapter,
            verse = v,
            refLabel = "${books[book].name} ${chapter + 1}:${v + 1}",
            enabledIds = settings.compareIds,
            onDismiss = { compareVerse = null }
        )
    }

    originalVerse?.let { v ->
        OriginalDialog(
            primaryId = settings.primaryId,
            book = book,
            chapter = chapter,
            verse = v,
            fontSize = settings.fontSize,
            fontFamily = fontFamily,
            onDismiss = { originalVerse = null }
        )
    }

    marginShown?.let { (title, noteList) ->
        AlertDialog(
            onDismissRequest = { marginShown = null },
            title = { Text(localDigits(title)) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    Text(
                        stringResource(R.string.verse_notes),
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary
                    )
                    Spacer(Modifier.height(8.dp))
                    noteList.forEach { n ->
                        Text(
                            n,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(vertical = 3.dp)
                        )
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { marginShown = null }) { Text(stringResource(R.string.cancel)) }
            }
        )
    }

    creditShown?.let { (label, c) ->
        val uriHandler = LocalUriHandler.current
        AlertDialog(
            onDismissRequest = { creditShown = null },
            title = { Text(label) },
            text = {
                CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
                    Column(Modifier.verticalScroll(rememberScrollState())) {
                        Text(c.text, style = MaterialTheme.typography.bodyMedium)
                        Spacer(Modifier.height(10.dp))
                        Text(
                            "© " + c.url,
                            modifier = Modifier
                                .clickable { runCatching { uriHandler.openUri(c.url) } }
                                .padding(vertical = 6.dp),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { creditShown = null }) { Text(stringResource(R.string.cancel)) }
            }
        )
    }

    xrefVerse?.let { v ->
        XrefsDialog(
            primaryId = settings.primaryId,
            books = allBooks,
            book = book,
            chapter = chapter,
            verse = v,
            refLabel = "${books[book].name} ${chapter + 1}:${v + 1}",
            onDismiss = { xrefVerse = null },
            onSelect = { b, c, tv ->
                xrefVerse = null
                AppState.open(b, c, tv)
            }
        )
    }
}

private fun navigateChapter(books: List<Book>, delta: Int) {
    var b = AppState.book.intValue.coerceIn(0, books.size - 1)
    var c = AppState.chapter.intValue
        .coerceIn(0, (books[b].chapters.size - 1).coerceAtLeast(0)) + delta
    if (c < 0) {
        var nb = b - 1
        while (nb >= 0 && books[nb].chapters.isEmpty()) nb--
        if (nb >= 0) { b = nb; c = books[b].chapters.size - 1 } else c = 0
    } else if (c >= books[b].chapters.size) {
        var nb = b + 1
        while (nb < books.size && books[nb].chapters.isEmpty()) nb++
        if (nb < books.size) { b = nb; c = 0 } else c = books[b].chapters.size - 1
    }
    AppState.open(b, c)
}

/** Slim controls shown while audio reading is active: pause/resume + sleep timer. */
@Composable
private fun PlaybackBar(context: android.content.Context) {
    var showTimer by remember { mutableStateOf(false) }
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        IconButton(onClick = {
            ReadingService.send(
                context,
                if (Playback.playing.value) ReadingService.ACTION_PAUSE
                else ReadingService.ACTION_RESUME
            )
        }) {
            if (Playback.playing.value)
                Icon(Icons.Filled.Pause, stringResource(R.string.pause_audio))
            else
                Icon(Icons.Filled.PlayArrow, stringResource(R.string.play_audio))
        }
        IconButton(onClick = { showTimer = true }) {
            Icon(Icons.Filled.Timer, stringResource(R.string.sleep_timer))
        }
        val sleep = Playback.sleepMinutes.intValue
        if (sleep != 0) {
            Text(
                if (sleep == -1) stringResource(R.string.sleep_end_of_chapter)
                else stringResource(R.string.sleep_minutes, sleep),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
    HorizontalDivider()

    if (showTimer) {
        AlertDialog(
            onDismissRequest = { showTimer = false },
            title = { Text(stringResource(R.string.sleep_timer)) },
            text = {
                Column {
                    listOf(
                        0 to stringResource(R.string.sleep_off),
                        -1 to stringResource(R.string.sleep_end_of_chapter),
                        15 to stringResource(R.string.sleep_minutes, 15),
                        30 to stringResource(R.string.sleep_minutes, 30),
                        60 to stringResource(R.string.sleep_minutes, 60)
                    ).forEach { (minutes, label) ->
                        TextButton(
                            onClick = {
                                ReadingService.send(context, ReadingService.ACTION_TIMER, minutes)
                                showTimer = false
                            },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                (if (Playback.sleepMinutes.intValue == minutes) "✓  " else "") + label
                            )
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { showTimer = false }) { Text(stringResource(R.string.cancel)) }
            }
        )
    }
}

/** Forces 1x motion for the playback follow-scroll (see the collector above). */
private val FollowScrollMotion = object : MotionDurationScale {
    override val scaleFactor: Float get() = 1f
}

private val wordRegex = Regex("""[A-Za-z]+(?:['’-][A-Za-z]+)*""")

/** Append [text] wrapping each interlinear token in an invisible link that
 *  reports its word index — tokenization matches tools/build_interlinear.py. */
private fun androidx.compose.ui.text.AnnotatedString.Builder.appendWordsIndexed(
    text: String,
    onWordIndexed: (Int, String) -> Unit
) {
    var pos = 0
    var index = 0
    for (m in Interlinear.token.findAll(text)) {
        append(text.substring(pos, m.range.first))
        val word = m.value
        if (word.any { it.isLetter() }) {
            val i = index++
            withLink(
                LinkAnnotation.Clickable("iw", TextLinkStyles()) { onWordIndexed(i, word) }
            ) { append(word) }
        } else append(word)
        pos = m.range.last + 1
    }
    append(text.substring(pos))
}

/** Append [text], wrapping each word in an invisible link when [onWord] is set. */
private fun androidx.compose.ui.text.AnnotatedString.Builder.appendWords(
    text: String,
    onWord: ((String) -> Unit)?
) {
    if (onWord == null) { append(text); return }
    var pos = 0
    for (m in wordRegex.findAll(text)) {
        append(text.substring(pos, m.range.first))
        val word = m.value
        withLink(
            LinkAnnotation.Clickable("w", TextLinkStyles()) { onWord(word) }
        ) { append(word) }
        pos = m.range.last + 1
    }
    append(text.substring(pos))
}

/**
 * The chapter head: names the active translation(s) above verse 1, then
 * scrolls away with the text.
 *
 * Chosen over a permanent line under the book/chapter title (owner, 2026-09-14,
 * on Bro. Edmund's report that the reader never says which translation is
 * active) because a chapter turn always returns the list to the top, so the
 * head re-announces itself for free and a single-translation reader pays no
 * permanent vertical space at all.
 *
 * ⚠ It is drawn INSIDE verse 1's LazyColumn item, NOT as an item of its own.
 * Three separate scroll paths in this screen treat the item index AS the verse
 * index — the lastVerse `snapshotFlow`, `scrollToItem` for explicit jumps and
 * chapter changes, and the audio follow-scroll. An extra item at index 0 puts
 * every one of them off by one. It is emitted before the blank-verse skip so a
 * chapter whose first verse is a genuine hole still gets its head.
 *
 * ⛔ The text is the translation's OWN label — the same string Settings shows —
 * never an abbreviation derived from it. `TranslationGroups.shortTag()` looks
 * like the right source and is not: these labels end in the LANGUAGE, so it
 * returns "EN" for both the King James and Young's Literal.
 *
 * ✅ SIDE-BY-SIDE ALIGNMENT VERIFIED BY READING, 2026-09-16 (the owner runs
 * STACKED, so the split case had never been on a device). It lines up, and the
 * reason is worth keeping because it looks wrong at a glance: this Composable
 * is called as a SIBLING of the verse `Column`, not nested inside it, so its
 * own `start/end = 16.dp` is the ONLY horizontal inset it gets and it equals
 * the verse Column's `padding(horizontal = 16.dp)`. ⛔ Do NOT "fix" it by
 * removing that padding on the assumption it is nested — that would inset the
 * heads 16.dp less than the text they name. The weights (`1f`/`1f`) and the
 * 12.dp gutter already match the verse `Row` exactly; if either side changes,
 * change BOTH.
 */
@Composable
private fun ChapterTranslationHead(
    settings: AppSettings,
    book: Int,
    hasSecondary: Boolean,
    onCredit: (String, BibleRepo.ColumnCredit) -> Unit
) {
    val primary = BibleRepo.translation(settings.primaryId).label
    val secondary = if (settings.splitEnabled && hasSecondary)
        BibleRepo.translation(settings.secondaryId).label else null
    // A licence credit (BibleRepo.columnCredit) heads its own column, to the
    // right of that column's label (owner, 2026-09-25: beside «(TR)», not under).
    val primaryCredit = BibleRepo.columnCredit(settings.primaryId, book)
    val secondaryCredit = if (secondary != null) BibleRepo.columnCredit(settings.secondaryId, book) else null

    Column(
        Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 16.dp, top = 6.dp, bottom = 8.dp)
    ) {
        if (secondary != null && settings.splitHorizontal) {
            // Side by side the two columns are styled identically, so the
            // label has to sit over ITS OWN column: mirror the verse Row's
            // weights and 12.dp gutter exactly, or the heads won't line up
            // with the text they name.
            Row(Modifier.fillMaxWidth()) {
                Column(Modifier.weight(1f)) {
                    HeadWithCredit(primary, primaryCredit) { onCredit(primary, it) }
                }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    HeadWithCredit(secondary, secondaryCredit) { onCredit(secondary, it) }
                }
            }
        } else {
            // Stacked: primary then secondary, the same order the verses
            // themselves use — position is the cue, so no extra marker.
            HeadWithCredit(primary, primaryCredit) { onCredit(primary, it) }
            if (secondary != null) {
                HeadWithCredit(secondary, secondaryCredit) { onCredit(secondary, it) }
            }
        }
        Spacer(Modifier.height(6.dp))
        HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.35f))
    }
}

/** The column label with its credit mark (if any) INLINE at its end, so the ©
 *  always follows «(TR)» — a separate Row child sat at the column's far edge
 *  once a narrow side-by-side column wrapped the label (owner, 2026-09-25).
 *  Only the © is the tap target (a LinkAnnotation on that span), not the
 *  whole label (owner, 2026-09-25). */
@Composable
private fun HeadWithCredit(
    label: String,
    credit: BibleRepo.ColumnCredit?,
    onClick: (BibleRepo.ColumnCredit) -> Unit
) {
    if (credit == null) {
        ChapterHeadLabel(AnnotatedString(label), label, Modifier.fillMaxWidth())
        return
    }
    val mark = MaterialTheme.colorScheme.primary
    val text = buildAnnotatedString {
        append(label)
        append(' ')
        withLink(
            LinkAnnotation.Clickable(
                tag = "credit",
                styles = TextLinkStyles(style = SpanStyle(color = mark)),
                linkInteractionListener = { onClick(credit) }
            )
        ) { append(credit.short) }
    }
    ChapterHeadLabel(text, label, Modifier.fillMaxWidth())
}

@Composable
private fun ChapterHeadLabel(text: String, modifier: Modifier = Modifier) =
    ChapterHeadLabel(AnnotatedString(text), text, modifier)

@Composable
private fun ChapterHeadLabel(text: AnnotatedString, label: String, modifier: Modifier = Modifier) {
    // The label sits over its verses, so it takes their direction, not the UI's.
    CompositionLocalProvider(LocalLayoutDirection provides directionOf(label)) {
        Text(
            text,
            modifier = modifier,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            // Two lines: the labels carry an edition and a date ("Sveto pismo —
            // Karadžić/Daničić, 1847/1865"), and in a split column that wraps.
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
private fun VerseText(
    number: Int,
    text: String,
    fontSize: Float,
    fontFamily: FontFamily,
    modifier: Modifier = Modifier,
    secondary: Boolean = false,
    spokenRange: IntRange? = null,
    taggedText: String? = null,
    onStrongs: ((String) -> Unit)? = null,
    onWord: ((String) -> Unit)? = null,
    onWordIndexed: ((Int, String) -> Unit)? = null,
    red: Boolean = false,
    showNumber: Boolean = true,
    dropCap: Boolean = false,
    keepNumber: Boolean = false,
    woodcut: Woodcuts.Initial? = null,
    onLongPress: (() -> Unit)? = null,
    onMargin: (() -> Unit)? = null
) {
    val body = when {
        taggedText != null -> {
            val accent = MaterialTheme.colorScheme.primary
            buildAnnotatedString {
                var pos = 0
                for (m in StrongsRepo.tag.findAll(taggedText)) {
                    appendWords(taggedText.substring(pos, m.range.first), onWord)
                    val id = m.groupValues[1]
                    withLink(
                        LinkAnnotation.Clickable(
                            id,
                            TextLinkStyles(
                                SpanStyle(
                                    color = accent,
                                    fontSize = (fontSize * 0.55f).sp,
                                    baselineShift = BaselineShift.Superscript
                                )
                            )
                        ) { onStrongs?.invoke(id) }
                    ) { append(id.drop(1)) }
                    pos = m.range.last + 1
                }
                appendWords(taggedText.substring(pos), onWord)
            }
        }
        // first <= last guards a recomposition race: wordStart/wordEnd are two
        // separate states, so a frame can pair the new word's start with the
        // old word's end — a reversed range crashes AnnotatedString.
        spokenRange != null && spokenRange.first >= 0 &&
            spokenRange.first <= spokenRange.last && spokenRange.last <= text.length -> {
            val mark = MaterialTheme.colorScheme.primary.copy(alpha = 0.35f)
            buildAnnotatedString {
                append(text)
                addStyle(SpanStyle(background = mark), spokenRange.first, spokenRange.last)
            }
        }
        onWordIndexed != null -> buildAnnotatedString { appendWordsIndexed(text, onWordIndexed) }
        onWord != null -> buildAnnotatedString { appendWords(text, onWord) }
        else -> AnnotatedString(text)
    }
    // The translator's-note marker: a superscript † after the text, its own
    // link. Appended last, so the spoken-word range above still indexes the
    // plain text. The long-press watcher below still wins on a hold.
    val markColor = MaterialTheme.colorScheme.primary
    val annotated = if (onMargin == null) body else buildAnnotatedString {
        append(body)
        append(" ")
        withLink(
            LinkAnnotation.Clickable(
                "margin",
                TextLinkStyles(
                    SpanStyle(
                        color = markColor,
                        fontSize = (fontSize * 0.75f).sp,
                        fontWeight = FontWeight.Bold,
                        baselineShift = BaselineShift.Superscript
                    )
                )
            ) { onMargin() }
        ) { append("†") }
    }
    // Classic red-letter tone, adjusted for theme luminance.
    val redColor = if (MaterialTheme.colorScheme.background.luminance() < 0.5f)
        Color(0xFFEF9A9A) else Color(0xFFB71C1C)
    // Long-press must open the verse action sheet even when the press lands
    // on a word/Strong's LinkAnnotation: the link's own handler consumes the
    // press, so the parent Column's combinedClickable never fires. Watch the
    // raw stream on the Initial pass (delivered to this Row before the link's
    // Main-pass handling can consume anything); on a hold past the long-press
    // timeout, fire the callback and eat the rest of the gesture so the link
    // doesn't also open the dictionary on release. Short taps pass through
    // untouched, so word/Strong's links keep working exactly as before.
    val currentLongPress = rememberUpdatedState(onLongPress)
    val rowModifier = if (onLongPress != null) modifier.pointerInput(Unit) {
        awaitEachGesture {
            val down = awaitFirstDown(pass = PointerEventPass.Initial)
            val cancelled = withTimeoutOrNull(viewConfiguration.longPressTimeoutMillis) {
                var cancel = false
                while (!cancel) {
                    val event = awaitPointerEvent(PointerEventPass.Initial)
                    val change = event.changes.firstOrNull { it.id == down.id }
                    cancel = change == null || !change.pressed ||
                        event.changes.size > 1 ||
                        (change.position - down.position).getDistance() >
                            viewConfiguration.touchSlop
                }
            } != null
            if (!cancelled) {
                currentLongPress.value?.invoke()
                while (true) {
                    val event = awaitPointerEvent(PointerEventPass.Initial)
                    event.changes.forEach { it.consume() }
                    if (event.changes.none { it.pressed }) break
                }
            }
        }
    } else modifier
    val textColor = when {
        red -> redColor
        secondary -> MaterialTheme.colorScheme.onSurfaceVariant
        else -> MaterialTheme.colorScheme.onBackground
    }
    val startImage = woodcut?.takeIf { it.offset == 0 }?.image
    val splitCut = woodcut?.takeIf {
        taggedText == null && onWord == null && onWordIndexed == null &&
            textIsRtl(text) == false && it.offset in 1 until text.length &&
            text[it.offset - 1].isWhitespace() && text[it.offset].isUpperCase()
    }
    val splitEnd = splitCut?.let { dropCapEnd(text.substring(it.offset)) } ?: -1
    val verseStyle = TextStyle(
        fontSize = fontSize.sp, lineHeight = (fontSize * 1.45f).sp,
        fontFamily = fontFamily, color = textColor
    )
    val numberLabel = localDigits("$number")
    if (splitCut != null && splitEnd > 0) {
        val start = splitCut.offset
        val markInitial = spokenRange != null && spokenRange.first >= 0 &&
            spokenRange.first <= spokenRange.last && spokenRange.last <= text.length &&
            spokenRange.first < start + splitEnd && spokenRange.last > start
        val initialBackground = if (markInitial) markColor.copy(alpha = 0.35f) else Color.Transparent
        CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
            Column(rowModifier) {
                Row {
                    if (showNumber) VerseNumber(numberLabel, fontSize)
                    Text(annotated.subSequence(0, start), style = verseStyle)
                }
                DropCapText(
                    annotated.subSequence(start, annotated.length), splitEnd, verseStyle,
                    markColor, image = splitCut.image, announceInitial = true,
                    initialBackground = initialBackground
                )
            }
        }
        return
    }
    val capEnd = when {
        !dropCap -> -1
        startImage != null -> woodcutCapEnd(annotated.text)
        else -> dropCapEnd(annotated.text)
    }
    if (capEnd > 0) {
        val capColor = if (red) redColor else MaterialTheme.colorScheme.primary
        // A chapter's initial stands in for the verse number, as in print; a
        // MID-chapter one keeps its number beside it (Karl XII 1703 does).
        if (keepNumber && showNumber) {
            Row(rowModifier) {
                VerseNumber(numberLabel, fontSize)
                DropCapText(annotated, capEnd, verseStyle, capColor, Modifier.weight(1f), image = startImage)
            }
        } else DropCapText(annotated, capEnd, verseStyle, capColor, modifier = rowModifier, image = startImage)
        return
    }
    // A verse is laid out in its OWN direction, not the UI's: a Persian verse
    // under an English UI put its number on the left and its short last line
    // flush left (owner's phone, 2026-09-24); English under a Persian UI is
    // the mirror case. No strong letter (blank verse) keeps the UI direction.
    val dir = directionOf(text)
    CompositionLocalProvider(LocalLayoutDirection provides dir) {
        Row(rowModifier) {
            if (showNumber) VerseNumber(numberLabel, fontSize)
            Text(annotated, style = verseStyle)
        }
    }
}

@Composable
private fun VerseNumber(label: String, fontSize: Float) {
    Text(
        label,
        fontSize = (fontSize * 0.65f).sp,
        fontWeight = FontWeight.Bold,
        color = MaterialTheme.colorScheme.primary,
        modifier = Modifier.padding(end = 6.dp, top = 2.dp)
    )
}

/** Layout direction for a run of text: its own, else the UI's. */
@Composable
private fun directionOf(text: String): LayoutDirection =
    when (remember(text) { textIsRtl(text) }) {
        true -> LayoutDirection.Rtl
        false -> LayoutDirection.Ltr
        null -> LocalLayoutDirection.current
    }

/** Direction of the first strong letter: true RTL, false LTR, null none. */
private fun textIsRtl(s: String): Boolean? {
    for (c in s) when (Character.getDirectionality(c)) {
        Character.DIRECTIONALITY_RIGHT_TO_LEFT,
        Character.DIRECTIONALITY_RIGHT_TO_LEFT_ARABIC -> return true
        Character.DIRECTIONALITY_LEFT_TO_RIGHT -> return false
    }
    return null
}

/** Persian UI writes numerals in Persian digits (۱۲۳), as Persian print does.
 *  Only fa: Arabic is left on Western digits on purpose — usage differs by
 *  country, and no Arabic speaker has asked. */
@Composable
private fun localDigits(s: String): String =
    if (LocalConfiguration.current.locales[0].language != "fa") s
    else buildString(s.length) { for (c in s) append(if (c in '0'..'9') '۰' + (c - '0') else c) }

/** Scripts whose printed Bibles set a chapter's first letter as a drop cap.
 *  RTL (Arabic, Hebrew, Syriac) and CJK never get one. */
private val DROP_CAP_SCRIPTS = setOf(
    Character.UnicodeScript.LATIN, Character.UnicodeScript.CYRILLIC,
    Character.UnicodeScript.GREEK, Character.UnicodeScript.ARMENIAN,
    Character.UnicodeScript.GEORGIAN
)

/** End offset of the drop-cap initial (up to two leading quote/bracket marks,
 *  the first letter and its combining marks), or -1 when the verse gets none. */
private fun dropCapEnd(text: String): Int {
    var i = 0
    var lead = 0
    while (i < text.length && !Character.isLetter(text.codePointAt(i))) {
        if (text[i].isWhitespace() || ++lead > 2) return -1
        i += Character.charCount(text.codePointAt(i))
    }
    if (i >= text.length) return -1
    val cp = text.codePointAt(i)
    if (Character.UnicodeScript.of(cp) !in DROP_CAP_SCRIPTS) return -1
    i += Character.charCount(cp)
    while (i < text.length) {
        val t = Character.getType(text.codePointAt(i))
        if (t != Character.NON_SPACING_MARK.toInt() && t != Character.ENCLOSING_MARK.toInt() &&
            t != Character.COMBINING_SPACING_MARK.toInt()) break
        i += Character.charCount(text.codePointAt(i))
    }
    // A one-letter verse would leave the body empty.
    return if (i < text.length) i else -1
}

/** Drop-cap end when a woodcut is drawn. A verse whose initial the
 *  transcription could not read opens with U+00B7 (Þorláksbiblía): the
 *  woodcut IS that letter, so it replaces the dot and the spaces after it,
 *  never the letter that follows. Otherwise [dropCapEnd]. Same rule as
 *  `woodcutCapEnd` in web/src/text.ts. */
private fun woodcutCapEnd(text: String): Int {
    if (!text.startsWith('\u00B7')) return dropCapEnd(text)
    var i = 1
    while (i < text.length && text[i].isWhitespace()) i++
    return if (i < text.length) i else -1
}

/** The first letter floated two lines deep, the text wrapping beside it and
 *  then running full width below. The body is measured once at the narrow
 *  width to find how many lines sit beside the initial; the cap's baseline is
 *  aligned to the second of those lines (the first, for a one-line verse).
 *  Both halves are subSequences, so links and the spoken-word mark survive. */
@Composable
private fun DropCapText(
    annotated: AnnotatedString,
    capEnd: Int,
    style: TextStyle,
    capColor: Color,
    modifier: Modifier = Modifier,
    image: ImageBitmap? = null,
    announceInitial: Boolean = false,
    initialBackground: Color = Color.Transparent
) {
    val measurer = rememberTextMeasurer()
    val density = LocalDensity.current
    if (image != null) {
        WoodcutDropCap(
            annotated.subSequence(capEnd, annotated.length), image, style, modifier,
            if (announceInitial) annotated.text.substring(0, capEnd) else null,
            initialBackground
        )
        return
    }
    val capStyle = style.copy(
        fontSize = style.fontSize * 2.9f, lineHeight = style.fontSize * 2.9f,
        fontWeight = FontWeight.Bold, fontStyle = FontStyle.Normal, color = capColor
    )
    val cap = annotated.subSequence(0, capEnd)
    val body = annotated.subSequence(capEnd, annotated.length)
    BoxWithConstraints(modifier) {
        val gap = with(density) { 6.dp.roundToPx() }
        val capLayout = remember(cap, capStyle) { measurer.measure(cap, capStyle) }
        val narrow = (constraints.maxWidth - capLayout.size.width - gap).coerceAtLeast(1)
        val bodyLayout = remember(body, style, narrow) {
            measurer.measure(body, style, constraints = Constraints(maxWidth = narrow))
        }
        val target = if (bodyLayout.lineCount > 1) 1 else 0
        val shift = bodyLayout.getLineBaseline(target) - capLayout.getLineBaseline(0)
        val capTop = shift.coerceAtLeast(0f)
        val bodyTop = (-shift).coerceAtLeast(0f)
        val capBaseline = capTop + capLayout.getLineBaseline(0) - bodyTop
        var beside = 1
        while (beside < bodyLayout.lineCount && bodyLayout.getLineTop(beside) < capBaseline) beside++
        val split = bodyLayout.getLineEnd(beside - 1)
        // The cap reports no height of its own: its line box runs far below the
        // baseline, and letting it size the row opened a gap before the text
        // that continues full width. The box keeps only down to the cap's baseline.
        Box(Modifier.heightIn(min = with(density) { (capTop + capLayout.getLineBaseline(0)).toDp() })) {
            Text(
                cap, style = capStyle,
                modifier = Modifier
                    .padding(top = with(density) { capTop.toDp() })
                    .layout { m, c ->
                        val p = m.measure(c)
                        layout(p.width, 0) { p.place(0, 0) }
                    }
            )
            Column {
                Text(
                    body.subSequence(0, split), style = style,
                    modifier = Modifier.padding(
                        start = with(density) { (capLayout.size.width + gap).toDp() },
                        top = with(density) { bodyTop.toDp() }
                    )
                )
                if (split < body.length) Text(body.subSequence(split, body.length), style = style)
            }
        }
    }
}

/** The print's own woodcut initial in place of the first letter (it stands
 *  for that letter, which is dropped). Two lines deep - the first line's top
 *  to the second's baseline - or one for a verse that fits on one line, as
 *  the web reader sets it; the width follows the block. The crop is grey +
 *  alpha, so tinting it the text colour keeps it legible in the dark theme. */
@Composable
private fun WoodcutDropCap(
    body: AnnotatedString,
    image: ImageBitmap,
    style: TextStyle,
    modifier: Modifier,
    initial: String?,
    initialBackground: Color
) {
    val measurer = rememberTextMeasurer()
    val density = LocalDensity.current
    BoxWithConstraints(modifier) {
        val gap = with(density) { 6.dp.roundToPx() }
        val maxW = constraints.maxWidth
        val fit = remember(body, style, image, maxW) {
            val aspect = image.width.toFloat() / image.height.coerceAtLeast(1)
            val lineH = with(density) { style.lineHeight.toPx() }
            val base0 = measurer.measure(body, style).getLineBaseline(0)
            fun at(h: Float): Triple<Float, Int, TextLayoutResult> {
                val w = (h * aspect).roundToInt().coerceAtMost(maxW / 3)
                val narrow = (maxW - w - gap).coerceAtLeast(1)
                return Triple(h, w, measurer.measure(body, style, constraints = Constraints(maxWidth = narrow)))
            }
            at(base0 + lineH).let { if (it.third.lineCount > 1) it else at(base0) }
        }
        val (capH, capW, bodyLayout) = fit
        var beside = 1
        while (beside < bodyLayout.lineCount && bodyLayout.getLineTop(beside) < capH) beside++
        val split = bodyLayout.getLineEnd(beside - 1)
        Box(Modifier.heightIn(min = with(density) { capH.toDp() })) {
            Image(
                image, contentDescription = null,
                modifier = Modifier
                    .size(with(density) { capW.toDp() }, with(density) { capH.toDp() })
                    .background(initialBackground)
                    .then(if (initial == null) Modifier else Modifier.semantics { text = AnnotatedString(initial) }),
                contentScale = ContentScale.FillBounds,
                colorFilter = ColorFilter.tint(style.color)
            )
            Column {
                Text(
                    body.subSequence(0, split), style = style,
                    modifier = Modifier.padding(start = with(density) { (capW + gap).toDp() })
                )
                if (split < body.length) Text(body.subSequence(split, body.length), style = style)
            }
        }
    }
}

/** Semi-transparent marker colors that work over light and dark backgrounds. */
private val HighlightColors = listOf(
    Color(0x59FFD54F),  // amber
    Color(0x5981C784),  // green
    Color(0x5964B5F6),  // blue
    Color(0x59F06292)   // pink
)

@Composable
private fun VerseActionsDialog(
    refLabel: String,
    bookmarked: Boolean,
    existingNote: String,
    onBookmark: () -> Unit,
    onCopy: () -> Unit,
    onShare: () -> Unit,
    onSaveNote: (String) -> Unit,
    onXrefs: () -> Unit,
    onCompare: () -> Unit,
    onShowOriginal: (() -> Unit)?,
    onNotes: (() -> Unit)?,
    onListen: () -> Unit,
    onShareImage: () -> Unit,
    currentHighlight: Int?,
    onHighlight: (Int?) -> Unit,
    onDismiss: () -> Unit
) {
    var editingNote by remember { mutableStateOf(false) }
    var noteText by remember { mutableStateOf(existingNote) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(refLabel) },
        text = {
            if (editingNote) {
                OutlinedTextField(
                    value = noteText,
                    onValueChange = { noteText = it },
                    label = { Text(stringResource(R.string.note)) },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 3
                )
            } else {
                Column {
                    // Highlight colors: tap a dot to mark, tap the active dot to clear.
                    Row(
                        Modifier.fillMaxWidth().padding(vertical = 6.dp),
                        horizontalArrangement = Arrangement.spacedBy(14.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        HighlightColors.forEachIndexed { idx, c ->
                            val active = currentHighlight == idx
                            Box(
                                Modifier
                                    .size(32.dp)
                                    .background(c.copy(alpha = 1f), CircleShape)
                                    .border(
                                        width = if (active) 3.dp else 1.dp,
                                        color = if (active) MaterialTheme.colorScheme.primary
                                        else MaterialTheme.colorScheme.outline,
                                        shape = CircleShape
                                    )
                                    .clickable { onHighlight(if (active) null else idx) }
                            )
                        }
                    }
                    TextButton(onClick = onBookmark, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(if (bookmarked) R.string.remove_bookmark else R.string.add_bookmark))
                    }
                    TextButton(onClick = onCopy, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.copy))
                    }
                    TextButton(onClick = onShare, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.share))
                    }
                    TextButton(onClick = { editingNote = true }, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.note))
                    }
                    TextButton(onClick = onXrefs, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.xrefs))
                    }
                    TextButton(onClick = onCompare, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.compare))
                    }
                    if (onShowOriginal != null) {
                        TextButton(onClick = onShowOriginal, modifier = Modifier.fillMaxWidth()) {
                            Text(stringResource(R.string.verse_original))
                        }
                    }
                    if (onNotes != null) {
                        TextButton(onClick = onNotes, modifier = Modifier.fillMaxWidth()) {
                            Text(stringResource(R.string.verse_notes))
                        }
                    }
                    TextButton(onClick = onListen, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.listen_from_here))
                    }
                    TextButton(onClick = onShareImage, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.share_image))
                    }
                }
            }
        },
        confirmButton = {
            if (editingNote) {
                TextButton(onClick = { onSaveNote(noteText) }) {
                    Text(stringResource(R.string.save))
                }
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(stringResource(R.string.cancel)) }
        }
    )
}

/** The tapped verse in every translation that has it — the app's namesake view. */
@Composable
private fun CompareDialog(
    primaryId: String,
    book: Int,
    chapter: Int,
    verse: Int,
    refLabel: String,
    enabledIds: Set<String>,
    onDismiss: () -> Unit
) {
    val context = LocalContext.current
    var rows by remember { mutableStateOf<List<Pair<Translation, String>>?>(null) }
    LaunchedEffect(book, chapter, verse) {
        VerseMap.load(context)
        rows = BibleRepo.ordered()
            .filter { enabledIds.isEmpty() || it.id in enabledIds }
            .mapNotNull { t ->
                val at = VerseMap.positions(primaryId, t.id, book, chapter + 1, verse + 1)
                val text = VerseMap.textOf(BibleRepo.load(context, t.id), book, at)
                if (text.isBlank()) null else t to text
            }
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(refLabel) },
        text = {
            val loaded = rows
            if (loaded == null) {
                Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }
            } else {
                LazyColumn {
                    items(loaded) { (t, text) ->
                        Column(Modifier.padding(vertical = 6.dp)) {
                            Text(
                                t.label,
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary
                            )
                            Text(text, style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) { Text(stringResource(R.string.cancel)) }
        }
    )
}

/** Strong's + decoded morphology for one tapped original-language word.
 *  [chapter]/[verse] are 0-based positions in the grc/wlc asset's OWN
 *  numbering — the interlinear assets are keyed to exactly those. */
@Composable
private fun InterlinearWordDialog(
    book: Int,
    chapter: Int,
    verse: Int,
    wordIndex: Int,
    word: String,
    onDismiss: () -> Unit
) {
    val context = LocalContext.current
    var tag by remember(chapter, verse, wordIndex) { mutableStateOf<Pair<String, String>?>(null) }
    var entry by remember(chapter, verse, wordIndex) { mutableStateOf<StrongsRepo.Entry?>(null) }
    var loaded by remember(chapter, verse, wordIndex) { mutableStateOf(false) }
    LaunchedEffect(chapter, verse, wordIndex) {
        tag = Interlinear.word(context, book, chapter, verse, wordIndex)
        tag?.let { entry = StrongsRepo.entry(context, it.first) }
        loaded = true
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(word) },
        text = {
            when {
                !loaded -> Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }
                tag == null -> Text(stringResource(R.string.interlinear_none))
                else -> Column(Modifier.verticalScroll(rememberScrollState())) {
                    Text(
                        Interlinear.decode(context, book, tag!!.second),
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary
                    )
                    Spacer(Modifier.height(8.dp))
                    entry?.let { e ->
                        Text(
                            listOf(tag!!.first, e.word, e.translit)
                                .filter { it.isNotBlank() }.joinToString(" · "),
                            style = MaterialTheme.typography.titleSmall
                        )
                        Spacer(Modifier.height(6.dp))
                        Text(e.def, style = MaterialTheme.typography.bodyMedium)
                    } ?: Text(tag!!.first, style = MaterialTheme.typography.titleSmall)
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) { Text(stringResource(R.string.cancel)) }
        }
    )
}

/** A tapped word inside the "Original text" dialog: the original's own
 *  0-based chapter/verse plus the interlinear word index. */
private data class OrigWordTap(val chapter: Int, val verse: Int, val wordIndex: Int, val word: String)

/** The long-pressed verse in the original language (wlc for OT, grc for NT),
 *  resolved through the KJV pivot exactly like CompareDialog. Words tap into
 *  the same Strong's + morphology flow as the grc/wlc reader panes. */
@Composable
private fun OriginalDialog(
    primaryId: String,
    book: Int,
    chapter: Int,
    verse: Int,
    fontSize: Float,
    fontFamily: FontFamily,
    onDismiss: () -> Unit
) {
    val context = LocalContext.current
    val origId = if (book < 39) "wlc" else "grc"
    val trans = BibleRepo.translation(origId)
    var bookName by remember { mutableStateOf("") }
    // Mapped segments in the original's OWN 1-based numbering (usually one;
    // several when the KJV verse spans merged verses there). The interlinear
    // assets are keyed to these same positions, so each segment's word taps
    // carry its own chapter/verse.
    var segs by remember { mutableStateOf<List<Triple<Int, Int, String>>?>(null) }
    LaunchedEffect(book, chapter, verse) {
        VerseMap.load(context)
        val obooks = BibleRepo.load(context, origId)
        bookName = obooks.getOrNull(book)?.name ?: ""
        val (kc, kv) = VerseMap.toKjv(primaryId, book, chapter + 1, verse + 1)
        segs = VerseMap.fromKjv(origId, book, kc, kv).mapNotNull { (c, ov) ->
            obooks.getOrNull(book)?.chapters?.getOrNull(c - 1)?.getOrNull(ov - 1)
                ?.takeIf { it.isNotBlank() }?.let { Triple(c, ov, it) }
        }
    }
    var tap by remember { mutableStateOf<OrigWordTap?>(null) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Column {
                Text(
                    trans.label,
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.primary
                )
                val s = segs
                if (!s.isNullOrEmpty()) {
                    val ref = when {
                        s.size == 1 -> "${s[0].first}:${s[0].second}"
                        s.all { it.first == s[0].first } ->
                            "${s[0].first}:${s.first().second}–${s.last().second}"
                        else -> s.joinToString("; ") { "${it.first}:${it.second}" }
                    }
                    Text("$bookName $ref")
                }
            }
        },
        text = {
            val loaded = segs
            if (loaded == null) {
                Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }
            } else {
                SelectionContainer {
                    Column(Modifier.verticalScroll(rememberScrollState())) {
                        loaded.forEach { (c, ov, text) ->
                            VerseText(
                                ov, text, fontSize, fontFamily, Modifier.fillMaxWidth(),
                                onWordIndexed = { w, t -> tap = OrigWordTap(c - 1, ov - 1, w, t) },
                                showNumber = loaded.size > 1
                            )
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) { Text(stringResource(R.string.cancel)) }
        }
    )
    tap?.let { t ->
        InterlinearWordDialog(
            book = book, chapter = t.chapter, verse = t.verse,
            wordIndex = t.wordIndex, word = t.word,
            onDismiss = { tap = null }
        )
    }
}

private data class SearchHit(
    val book: Int,
    val chapter: Int,
    val verse: Int,
    val text: String,
    val translationLabel: String? = null
)

/** CJK variant fold (assets/cjk_fold.json, derived by tools/build_cjk_fold.py;
 *  web/src/search.ts applies the same table). Every key is at or above
 *  U+2E80. A BMP key is a flat index (0 = no mapping), an astral one is looked
 *  up in [cjkFoldAstral]: scanBooks folds every verse on every search, and a
 *  binary search per character tripled a CUV scan (JVM, 15 -> 52 ms; flat, 24). */
private class CjkFold(val bmp: IntArray, val astral: SparseIntArray)

private const val FOLD_BASE = 0x2E80

@Volatile private var cjkFold: CjkFold? = null

private fun loadCjkFold(context: android.content.Context) {
    if (cjkFold != null) return
    val o = org.json.JSONObject(context.assets.open("cjk_fold.json").bufferedReader().use { it.readText() })
    val bmp = IntArray(0x10000 - FOLD_BASE)
    val astral = SparseIntArray()
    for (k in o.keys()) {
        val c = k.codePointAt(0)
        val v = o.getString(k).codePointAt(0)
        if (c < 0x10000) bmp[c - FOLD_BASE] = v else astral.put(c, v)
    }
    cjkFold = CjkFold(bmp, astral)
}

/** Case- and diacritic-insensitive form: strips accents, Hebrew niqqud, Greek
 *  breathing marks; then folds CJK variants (獨/独, 愛/爱) to one key, so a
 *  reader finds Meiji's old kanji and either CUV with the form they know. */
private fun searchNorm(s: String): String {
    val n = Normalizer.normalize(s, Normalizer.Form.NFD)
        .replace(Regex("\\p{Mn}+"), "")
        .lowercase()
    val fold = cjkFold
    // Surrogates are above U+2E80 too, so an astral character is not skipped.
    if (fold == null || n.none { it >= '⺀' }) return n
    val sb = StringBuilder(n.length)
    var i = 0
    while (i < n.length) {
        val c = n.codePointAt(i)
        val k = when {
            c < FOLD_BASE -> 0
            c < 0x10000 -> fold.bmp[c - FOLD_BASE]
            else -> fold.astral.get(c, 0)
        }
        sb.appendCodePoint(if (k != 0) k else c)
        i += Character.charCount(c)
    }
    return sb.toString()
}

/** Most hits we will collect before stopping. */
private const val SEARCH_CAP = 300

/** Scripts written without spaces between words. Hangul is deliberately NOT
 *  here — Korean does use spaces, so it tokenizes like any Latin text. */
private val spacelessScript = Regex("[\\p{IsHan}\\p{IsHiragana}\\p{IsKatakana}]")

/** Query terms for the loose (out-of-order) fallback.
 *
 *  Space-delimited scripts split on whitespace. Chinese and Japanese do not put
 *  spaces between words, so a whole phrase arrives as ONE token: the "every
 *  term appears somewhere" fallback could never fire, and those readers would
 *  silently get exact-match-only search while everyone else got a forgiving
 *  one. A CJK run is therefore decomposed into individual CHARACTERS.
 *
 *  ⚠ Character bigrams — the usual way to index CJK — were tried first and are
 *  WRONG for this job, measured over the shipped zh and ja assets: reordering a
 *  phrase invents a bigram at the seam that appears nowhere in the verse, so
 *  requiring every bigram rejected the very queries the fallback exists to
 *  catch (found 1/16). Characters found 16/16, and stayed precise — a median of
 *  1-2 hits, because a Han character carries about as much meaning as a whole
 *  word does in English. Latin-script tokens are left alone; only tokens that
 *  actually contain CJK are decomposed. */
private fun searchTerms(q: String): List<String> {
    val out = LinkedHashSet<String>()
    for (tok in q.split(' ')) {
        if (tok.isBlank()) continue
        if (!spacelessScript.containsMatchIn(tok)) { out.add(tok); continue }
        val run = StringBuilder()
        for (ch in tok) {
            when {
                spacelessScript.matches(ch.toString()) -> {
                    if (run.isNotEmpty()) { out.add(run.toString()); run.clear() }
                    out.add(ch.toString())
                }
                ch.isLetterOrDigit() -> run.append(ch)      // e.g. Latin inside a CJK phrase
                else -> if (run.isNotEmpty()) { out.add(run.toString()); run.clear() }
            }
        }
        if (run.isNotEmpty()) out.add(run.toString())
    }
    return out.toList()
}

/** Scan one translation.
 *
 *  Exact phrase first, then a fallback for verses containing every term of the
 *  query in any order (see [searchTerms]). Substring-only search fails as soon
 *  as a remembered phrase drifts by a word — which is how people actually
 *  search for verses — so the fallback is what makes a half-remembered quote
 *  findable. Exact hits are always listed before loose ones. */
private fun scanBooks(
    text: List<Book>,
    label: String?,
    phrase: String,
    words: List<String>,
    cap: Int
): List<SearchHit> {
    if (cap <= 0) return emptyList()
    val exact = ArrayList<SearchHit>()
    val loose = ArrayList<SearchHit>()
    for (b in text.indices) {
        val chapters = text[b].chapters
        for (c in chapters.indices) {
            val vs = chapters[c]
            for (v in vs.indices) {
                val n = searchNorm(vs[v])
                if (n.contains(phrase)) {
                    exact.add(SearchHit(b, c, v, vs[v], label))
                    if (exact.size >= cap) return exact
                } else if (words.size > 1 && loose.size < cap &&
                    words.all { w -> n.contains(w) }
                ) {
                    loose.add(SearchHit(b, c, v, vs[v], label))
                }
            }
        }
    }
    return if (exact.size >= cap) exact else (exact + loose).take(cap)
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun SearchDialog(
    books: List<Book>,
    onDismiss: () -> Unit,
    onSelect: (book: Int, chapter: Int, verse: Int) -> Unit
) {
    val context = LocalContext.current
    var query by remember { mutableStateOf("") }
    var allTranslations by remember { mutableStateOf(false) }
    var results by remember { mutableStateOf<List<SearchHit>>(emptyList()) }
    var searched by remember { mutableStateOf(false) }
    var scanning by remember { mutableStateOf(false) }
    var scanDone by remember { mutableStateOf(0) }
    var scanTotal by remember { mutableStateOf(0) }

    LaunchedEffect(query, allTranslations) {
        val raw = query.trim()
        if (raw.length < 2) {
            results = emptyList(); searched = false; scanning = false
            return@LaunchedEffect
        }
        // Debounce. Without this every keystroke cancelled and restarted the
        // whole pass, and with "all translations" that meant re-reading up to
        // 154 MB of JSON per character typed — the scan never survived long
        // enough to produce a result, so the dialog just sat empty.
        delay(300)
        // Without the table search still works, it just stops folding variants.
        withContext(Dispatchers.IO) {
            try { loadCjkFold(context) } catch (e: Exception) { Log.w("Hexapla", "search: no cjk_fold.json", e) }
        }
        val q = searchNorm(raw)
        val words = searchTerms(q)
        results = emptyList(); searched = false
        scanning = true; scanDone = 0

        if (!allTranslations) {
            scanTotal = 1
            results = withContext(Dispatchers.Default) {
                scanBooks(books, null, q, words, SEARCH_CAP)
            }
            scanDone = 1
        } else {
            val list = BibleRepo.ordered()
            scanTotal = list.size
            val acc = ArrayList<SearchHit>()
            for (t in list) {
                // One translation resident at a time (see loadForScan). A
                // missing or unreadable asset must not abort the whole search.
                val text = try {
                    BibleRepo.loadForScan(context, t.id)
                } catch (e: Exception) {
                    Log.w("Hexapla", "search: cannot load ${t.id}", e); emptyList()
                }
                val part = withContext(Dispatchers.Default) {
                    scanBooks(text, t.label, q, words, SEARCH_CAP - acc.size)
                }
                acc.addAll(part)
                // Publish after each translation, so the first hits appear in
                // about a second rather than after the entire library.
                results = ArrayList(acc)
                scanDone++
                if (acc.size >= SEARCH_CAP) break
            }
        }
        scanning = false
        searched = true
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier.fillMaxSize().padding(12.dp),
            shape = RoundedCornerShape(16.dp),
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(Modifier.padding(12.dp)) {
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    placeholder = { Text(stringResource(R.string.search_hint)) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        stringResource(R.string.search_all),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.weight(1f)
                    )
                    Switch(checked = allTranslations, onCheckedChange = { allTranslations = it })
                }
                Spacer(Modifier.height(4.dp))
                // Numeric-only on purpose: it needs no new string in 25 locales,
                // and an empty list with no spinner is exactly what made a slow
                // search indistinguishable from a broken one.
                if (scanning) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp)
                    ) {
                        LinearProgressIndicator(
                            progress = {
                                if (scanTotal == 0) 0f else scanDone / scanTotal.toFloat()
                            },
                            modifier = Modifier.weight(1f)
                        )
                        if (scanTotal > 1) {
                            Spacer(Modifier.width(8.dp))
                            Text(
                                "$scanDone / $scanTotal",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
                if (searched && !scanning && results.isEmpty()) {
                    Text(
                        stringResource(R.string.no_results),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(16.dp)
                    )
                }
                LazyColumn(Modifier.weight(1f)) {
                    items(results) { hit ->
                        Column(
                            Modifier
                                .fillMaxWidth()
                                .combinedClickable(
                                    onClick = { onSelect(hit.book, hit.chapter, hit.verse) },
                                    onLongClick = {}
                                )
                                .padding(vertical = 8.dp)
                        ) {
                            Text(
                                "${books.getOrNull(hit.book)?.name ?: "?"} ${hit.chapter + 1}:${hit.verse + 1}" +
                                        (hit.translationLabel?.let { "  ·  $it" } ?: ""),
                                style = MaterialTheme.typography.labelLarge,
                                color = MaterialTheme.colorScheme.primary
                            )
                            Text(
                                hit.text,
                                style = MaterialTheme.typography.bodyMedium,
                                maxLines = 3,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                        HorizontalDivider(color = MaterialTheme.colorScheme.surfaceVariant)
                    }
                }
                TextButton(onClick = onDismiss, modifier = Modifier.align(Alignment.End)) {
                    Text(stringResource(R.string.cancel))
                }
            }
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
fun BookChapterPicker(
    books: List<Book>,
    currentBook: Int,
    currentChapter: Int,
    splitEnabled: Boolean,
    primaryId: String,
    secondaryId: String,
    onDismiss: () -> Unit,
    onSelect: (book: Int, chapter: Int) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    // Opens straight into the CURRENT book's chapter grid — jumping from
    // Psalm 130 to Psalm 20 must not require re-finding Psalms in the book
    // list first. The back arrow reaches the full list.
    var pickedBook by remember { mutableStateOf<Int?>(currentBook) }
    // null = navigating; 0 = choosing primary; 1 = choosing secondary.
    var pickTranslation by remember { mutableStateOf<Int?>(null) }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 4.dp
        ) {
            // A translation switch can shrink the canon (66 vs 83 books) or
            // land on an empty book — fall back to the book list rather than
            // indexing out of bounds.
            val picked = pickedBook?.takeIf { it < books.size && books[it].chapters.isNotEmpty() }
            val choosing = pickTranslation
            if (choosing != null) {
                Column(Modifier.padding(vertical = 8.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        IconButton(onClick = { pickTranslation = null }) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.cancel))
                        }
                        Text(
                            stringResource(
                                if (choosing == 0) R.string.primary_translation
                                else R.string.secondary_translation
                            ),
                            style = MaterialTheme.typography.titleMedium
                        )
                    }
                    LazyColumn {
                        item {
                            Column(Modifier.padding(horizontal = 16.dp)) {
                                TranslationPicker(
                                    selectedIds = setOf(if (choosing == 0) primaryId else secondaryId),
                                    multiSelect = false
                                ) { id ->
                                    scope.launch {
                                        if (choosing == 0) Store.setPrimary(context, id)
                                        else Store.setSecondary(context, id)
                                    }
                                    pickTranslation = null
                                }
                            }
                        }
                    }
                }
            } else Column(Modifier.padding(vertical = 8.dp)) {
                // Current translation(s) — switchable without leaving the
                // navigation dialog.
                Row(
                    Modifier.padding(horizontal = 16.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    AssistChip(
                        onClick = { pickTranslation = 0 },
                        label = { Text(TranslationGroups.shortTag(BibleRepo.translation(primaryId))) }
                    )
                    if (splitEnabled) {
                        // Swap the two panes in place. Reaching the same result
                        // through the pickers takes four taps and only works if
                        // you pick the second one first, because setting the
                        // primary to what is currently the secondary would
                        // otherwise leave both panes on the same translation.
                        IconButton(
                            onClick = {
                                scope.launch {
                                    val p = primaryId
                                    Store.setPrimary(context, secondaryId)
                                    Store.setSecondary(context, p)
                                }
                            },
                            modifier = Modifier.size(32.dp)
                        ) {
                            Icon(
                                Icons.Filled.SwapHoriz,
                                stringResource(R.string.swap_translations),
                                tint = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        AssistChip(
                            onClick = { pickTranslation = 1 },
                            label = { Text(TranslationGroups.shortTag(BibleRepo.translation(secondaryId))) }
                        )
                    }
                }
                if (picked == null) {
                    // Back to the current book's chapter grid — without
                    // this the list view had no way back (owner report).
                    if (currentBook < books.size && books[currentBook].chapters.isNotEmpty()) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            IconButton(onClick = { pickedBook = currentBook }) {
                                Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.cancel))
                            }
                            Text(
                                books[currentBook].name,
                                style = MaterialTheme.typography.titleMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                    // Land the list on the current book, not Genesis.
                    val listState = rememberLazyListState(
                        initialFirstVisibleItemIndex = maxOf(0, currentBook - 2)
                    )
                    LazyColumn(state = listState) {
                        itemsIndexed(books) { i, b ->
                            if (i == 0 || i == 39 || i == 66) {
                                // Owner report: the three section headings were
                                // the same colour as everything else and got
                                // lost in a 66-item list, so finding where the
                                // New Testament starts meant scrolling and
                                // squinting. Each section now gets its own
                                // accent and a tinted band, which makes the
                                // boundaries findable at a glance without
                                // adding any new chrome to the list itself.
                                // ⚠ Explicit colours, NOT theme roles. This
                                // app's palette never defines `tertiary`, so
                                // the New Testament heading fell back to
                                // Material's default PINK; and `primary` is
                                // already the current-book highlight, so the
                                // Old Testament heading was indistinguishable
                                // from a selected book. Both owner reports.
                                // Tuned to the parchment/leather palette:
                                // olive, brick red, muted stone.
                                val darkTheme =
                                    MaterialTheme.colorScheme.background.luminance() < 0.5f
                                val accent = when (i) {
                                    0 -> if (darkTheme) Color(0xFF9DB36B) else Color(0xFF4E6B34)
                                    // Redder on the owner's second look: the
                                    // first pass sat at G=112/B=92, which reads
                                    // as salmon. Green and blue pulled well
                                    // down so red dominates, while staying
                                    // legible on the near-black background.
                                    39 -> if (darkTheme) Color(0xFFE8452A) else Color(0xFFA5210F)
                                    else -> if (darkTheme) Color(0xFFAA9C80) else Color(0xFF7A6A50)
                                }
                                Text(
                                    stringResource(
                                        when (i) {
                                            0 -> R.string.old_testament
                                            39 -> R.string.new_testament
                                            else -> R.string.apocrypha
                                        }
                                    ),
                                    style = MaterialTheme.typography.titleMedium,
                                    fontWeight = FontWeight.Bold,
                                    color = accent,
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .background(accent.copy(alpha = 0.12f))
                                        .padding(horizontal = 20.dp, vertical = 10.dp)
                                )
                            }
                            TextButton(
                                onClick = { pickedBook = i },
                                enabled = b.chapters.isNotEmpty(),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Text(
                                    b.name,
                                    modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),
                                    textAlign = TextAlign.Start,
                                    color = if (i == currentBook) MaterialTheme.colorScheme.primary
                                    else Color.Unspecified,
                                    fontWeight = if (i == currentBook) FontWeight.Bold else null
                                )
                            }
                        }
                    }
                } else {
                    Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.padding(bottom = 8.dp)
                        ) {
                            IconButton(onClick = { pickedBook = null }) {
                                Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.cancel))
                            }
                            Text(
                                books[picked].name,
                                style = MaterialTheme.typography.titleMedium,
                                modifier = Modifier
                                    .weight(1f)
                                    .clickable { pickedBook = null }
                            )
                        }
                        LazyVerticalGrid(
                            columns = GridCells.Fixed(5),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            items((1..books[picked].chapters.size).toList()) { ch ->
                                val isCurrent = picked == currentBook && ch - 1 == currentChapter
                                TextButton(onClick = { onSelect(picked, ch - 1) }) {
                                    Text(
                                        localDigits("$ch"),
                                        color = if (isCurrent) MaterialTheme.colorScheme.primary
                                        else Color.Unspecified,
                                        fontWeight = if (isCurrent) FontWeight.Bold else null
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun XrefsDialog(
    primaryId: String,
    books: List<Book>,
    book: Int,
    chapter: Int,
    verse: Int,
    refLabel: String,
    onDismiss: () -> Unit,
    onSelect: (book: Int, chapter: Int, verse: Int) -> Unit
) {
    val context = LocalContext.current
    var refs by remember { mutableStateOf<List<IntArray>?>(null) }
    LaunchedEffect(book, chapter, verse) {
        VerseMap.load(context)
        // xrefs.json is KJV-indexed on both key and targets.
        val (kc, kv) = VerseMap.toKjv(primaryId, book, chapter + 1, verse + 1)
        refs = Xrefs.refs(context, book, kc - 1, kv - 1)
    }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 4.dp
        ) {
            Column(Modifier.padding(16.dp)) {
                Text(
                    stringResource(R.string.xrefs) + " — " + refLabel,
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.padding(bottom = 8.dp)
                )
                val loaded = refs
                when {
                    loaded == null -> Box(
                        Modifier.fillMaxWidth().padding(24.dp),
                        contentAlignment = Alignment.Center
                    ) { CircularProgressIndicator() }

                    loaded.isEmpty() -> Text(
                        stringResource(R.string.no_results),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(vertical = 16.dp)
                    )

                    else -> LazyColumn {
                        items(loaded) { t ->
                            // Targets are KJV refs; show them at the primary
                            // translation's own position.
                            val pos = VerseMap.fromKjv(primaryId, t[0], t[1] + 1, t[2] + 1)
                                .firstOrNull() ?: (t[1] + 1 to t[2] + 1)
                            val (tb, tc, tv) = Triple(t[0], pos.first - 1, pos.second - 1)
                            val tBook = books.getOrNull(tb)
                            val text = tBook?.chapters?.getOrNull(tc)?.getOrNull(tv) ?: ""
                            Column(
                                Modifier
                                    .fillMaxWidth()
                                    .combinedClickable(
                                        onClick = { onSelect(tb, tc, tv) },
                                        onLongClick = {}
                                    )
                                    .padding(vertical = 8.dp)
                            ) {
                                Text(
                                    "${tBook?.name ?: "?"} ${tc + 1}:${tv + 1}",
                                    style = MaterialTheme.typography.labelLarge,
                                    color = MaterialTheme.colorScheme.primary
                                )
                                if (text.isNotBlank()) Text(
                                    text,
                                    style = MaterialTheme.typography.bodyMedium,
                                    maxLines = 3,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            HorizontalDivider(color = MaterialTheme.colorScheme.surfaceVariant)
                        }
                    }
                }
                TextButton(onClick = onDismiss, modifier = Modifier.align(Alignment.End)) {
                    Text(stringResource(R.string.cancel))
                }
            }
        }
    }
}
