"""Thorlaks published page ids and Volume 2 intake records.

Ranges incorporate s18z24/V2_out/driver_v2_books.diff and V2_BOOKS.tsv.
Starts, seeds, kits and holds come from V2_PAGEMAP.tsv, V2_SEEDS.tsv,
QUESTIONS.tsv and V2_SCREENS_PAGES.tsv. Only status OK seeds are included.
"""
import re


def page_id(page, volume=1):
    return f"v2p{int(page):03d}" if volume == 2 else f"p{page}"


def is_v2(page):
    return re.fullmatch(r"v2p[0-9]{3}", str(page)) is not None


def stage_page(page):
    """Legacy staging CLIs receive bare page numbers."""
    return str(page) if is_v2(page) else f"p{page}"


def kit_page(page):
    return f"p{int(page[3:])}" if is_v2(page) else str(page)


VERIFIED_V2 = (
    ('isaiah', 8, 57),
    ('jeremiah', 59, 112),
    ('lamentations', 113, 118),
    ('ezekiel', 120, 168),
    ('daniel', 184, 198),
    ('hosea', 199, 206),
    ('joel', 207, 210),
    ('amos', 211, 216),
    ('obadiah', 217, 218),
    ('jonah', 219, 220),
    ('micah', 221, 225),
    ('nahum', 226, 227),
    ('habakkuk', 228, 230),
    ('zephaniah', 231, 233),
    ('haggai', 234, 235),
    ('zechariah', 236, 244),
    ('malachi', 245, 247),
    ('judith', 249, 260),
    ('wisdomofsolomon', 262, 275),
    ('tobit', 276, 284),
    ('sirach', 287, 324),
    ('baruch', 325, 331),
    ('1maccabees', 332, 359),
    ('2maccabees', 359, 378),
    ('additionstoesther', 379, 381),
    ('susanna', 382, 383),
    ('belandthedragon', 383, 385),
    ('prayerofazariah', 385, 387),
    ('prayerofmanasseh', 387, 387),
)
V2_BOOKS = {
    'isaiah': 'Isaiah',
    'jeremiah': 'Jeremiah',
    'lamentations': 'Lamentations',
    'ezekiel': 'Ezekiel',
    'daniel': 'Daniel',
    'hosea': 'Hosea',
    'joel': 'Joel',
    'amos': 'Amos',
    'obadiah': 'Obadiah',
    'jonah': 'Jonah',
    'micah': 'Micah',
    'nahum': 'Nahum',
    'habakkuk': 'Habakkuk',
    'zephaniah': 'Zephaniah',
    'haggai': 'Haggai',
    'zechariah': 'Zechariah',
    'malachi': 'Malachi',
    'judith': 'Judith',
    'wisdomofsolomon': 'Wisdom of Solomon',
    'tobit': 'Tobit',
    'sirach': 'Sirach',
    'baruch': 'Baruch',
    '1maccabees': '1 Maccabees',
    '2maccabees': '2 Maccabees',
    'additionstoesther': 'Additions to Esther',
    'susanna': 'Susanna',
    'belandthedragon': 'Bel and the Dragon',
    'prayerofazariah': 'Prayer of Azariah',
    'prayerofmanasseh': 'Prayer of Manasseh',
}
OPEN_V2 = {
    8: 'isaiah',
    59: 'jeremiah',
    113: 'lamentations',
    120: 'ezekiel',
    184: 'daniel',
    199: 'hosea',
    207: 'joel',
    211: 'amos',
    217: 'obadiah',
    219: 'jonah',
    221: 'micah',
    226: 'nahum',
    228: 'habakkuk',
    231: 'zephaniah',
    234: 'haggai',
    236: 'zechariah',
    245: 'malachi',
    249: 'judith',
    262: 'wisdomofsolomon',
    276: 'tobit',
    287: 'sirach',
    325: 'baruch',
    332: '1maccabees',
    359: '2maccabees',
    379: 'additionstoesther',
    382: 'susanna',
    383: 'belandthedragon',
    385: 'prayerofazariah',
    387: 'prayerofmanasseh',
}
LOCAL_HOLDS_V2 = {
    173: 're-read needed (or owner: preface out of scope)',
    183: 're-read needed (or owner: preface out of scope)',
    197: 'ruling (record as printed)',
    198: 'chapter carry from v2p197',
    # 218 lifted dz184 2026-12-09: _work/_scratch/dz184/RULING_v2p218.md (R1 20 [printed «10»], R2 two-book split)
    # 229/230 lifted dz212 2026-12-10: stitch --coordinate-book habakkuk (printed III n = KJV 2:n+4, IV = KJV 3; dz2 ruling)
    # 234 lifted dz217 2026-12-10: the HARD was the t56 crop row drop (line40, 1:7 absent in both t56 reads; dz10 «Haggai crop check»); re-read on fresh kit _dz217_v2p234_fw (dz172 v2p056 precedent)
    248: 'owner (read or skip)',
    252: 'intake chunk screen HARD',
    285: 're-read needed',
    288: 'intake chunk screen HARD',
    289: 'intake chunk screen HARD',
    300: 'intake chunk screen HARD',
    303: 'intake chunk screen HARD',
    304: 'intake chunk screen HARD',
    309: 'intake chunk screen HARD',
    312: 'intake chunk screen HARD',
    323: 'ruling (heading convention)',
    324: 'chapter carry from v2p323',
    328: 'intake chunk screen HARD',
    333: 'intake chunk screen HARD',
    348: 'intake chunk screen HARD',
    362: 'intake chunk screen HARD',
    363: 'intake chunk screen HARD',
    377: 'intake chunk screen HARD',
    379: 'tail versification and witness scope',
    380: 'tail versification and witness scope',
    381: 'tail versification and witness scope',
    382: 'tail versification and witness scope',
    383: 'tail versification and witness scope',
    384: 'tail versification and witness scope',
    385: 'tail versification and witness scope',
    386: 'tail versification and witness scope',
    387: 'tail versification and witness scope',
}
# K481 (dz188 2026-12-09, S/dz184/RULING_v2p218.md R5): DECLARED last scripture row of a two-book page. The sort gate
# profiles only rows lineNN <= this in both reads (the rows after it are the next book's preface, not shipped, R2).
# Set ONLY by a ruling.
SCRIPTURE_LAST_ROW_V2 = {218: 22, 233: 37}  # 233: dz217 fable R2-233
BOUNDARY_V2 = frozenset({
    6, 7, 8, 22, 24, 36, 51, 54, 56, 57, 58, 59, 68, 97,
    98, 112, 113, 118, 119, 120, 137, 168, 169, 170, 171, 172, 173, 174,
    175, 176, 177, 178, 179, 180, 181, 182, 183, 184, 197, 198, 199, 206,
    207, 210, 211, 216, 217, 218, 219, 220, 221, 225, 226, 227, 228, 229,
    230, 231, 233, 234, 235, 236, 244, 245, 247, 248, 249, 252, 260, 261,
    262, 264, 268, 275, 276, 284, 285, 286, 287, 288, 289, 294, 295, 297,
    300, 303, 304, 306, 308, 309, 312, 314, 317, 318, 323, 324, 325, 328,
    331, 332, 333, 348, 359, 361, 362, 363, 377, 378, 379, 380, 381, 382,
    383, 384, 385, 386, 387,
})

# Page id, book slug, kit, chapter before heading, first A, first B.
_SEEDS = """\
v2p008 isaiah ot_v2_t40 0 2 2
v2p009 isaiah ot_v2_t40 1 25 25
v2p010 isaiah ot_v2_t40 3 2 2
v2p011 isaiah ot_v2_t40 4 5 5
v2p012 isaiah ot_v2_t40 5 26 26
v2p013 isaiah ot_v2_t40 7 9 9
v2p014 isaiah ot_v2_t40 8 7 7
v2p015 isaiah ot_v2_t40 9 2 2
v2p016 isaiah ot_v2_t40 10 29 29
v2p017 isaiah ot_v2_t40 12 2 2
v2p018 isaiah ot_v2_t40 14 7 7
v2p019 isaiah ot_v2_t40 16 5 5
v2p020 isaiah ot_v2_t40 17 8 8
v2p021 isaiah ot_v2_t40 19 8 8
v2p022 isaiah ot_v2_t40 21 2 2
v2p023 isaiah ot_v2_t40 22 14 14
v2p024 isaiah ot_v2_t40 23 2 2
v2p025 isaiah ot_v2_t40 25 6 6
v2p026 isaiah ot_v2_t40 26 19 19
v2p027 isaiah ot_v2_t40 28 7 7
v2p028 isaiah ot_v2_t40 29 6 6
v2p029 isaiah ot_v2_t40 30 7 7
v2p030 isaiah ot_v2_t40 30 2 2
v2p031 isaiah ot_v2_t40 32 15 15
v2p032 isaiah ot_v2_t40 34 3 3
v2p033 isaiah ot_v2_t40 35 2 2
v2p034 isaiah ot_v2_t40 37 4 4
v2p035 isaiah ot_v2_t40 37 33 33
v2p036 isaiah ot_v2_t40 38 2 2
v2p037 isaiah ot_v2_t40 40 18 18
v2p038 isaiah ot_v2_t40 41 17 17
v2p039 isaiah ot_v2_t40 42 16 16
v2p040 isaiah ot_v2_t40 43 18 18
v2p041 isaiah ot_v2_t40 44 17 17
v2p042 isaiah ot_v2_t40 45 14 14
v2p043 isaiah ot_v2_t40 47 3 3
v2p044 isaiah ot_v2_t40 48 12 12
v2p045 isaiah ot_v2_t40 49 17 17
v2p046 isaiah ot_v2_t40 50 2 2
v2p047 isaiah ot_v2_t40 52 2 2
v2p048 isaiah ot_v2_t40 53 14 14
v2p049 isaiah ot_v2_t40 55 4 4
v2p050 isaiah ot_v2_t40 57 4 4
v2p051 isaiah ot_v2_t40 58 11 11
v2p052 isaiah ot_v2_t40 59 2 2
v2p053 isaiah ot_v2_t40 61 3 3
v2p054 isaiah ot_v2_t40 63 2 2
v2p055 isaiah ot_v2_d7fw 64 16 16
v2p056 isaiah ot_v2_d7fw 65 16 16
v2p057 isaiah ot_v2_t40 66 13 13
v2p059 jeremiah ot_v2_t40 0 2 2
v2p060 jeremiah ot_v2_t40 2 4 4
v2p061 jeremiah ot_v2_t40 2 32 32
v2p062 jeremiah ot_v2_t40 3 17 17
v2p063 jeremiah ot_v2_t40 4 22 22
v2p064 jeremiah ot_v2_t40 5 18 18
v2p065 jeremiah ot_v2_t40 6 13 13
v2p066 jeremiah ot_v2_t40 7 12 12
v2p067 jeremiah ot_v2_t40 7 2 2
v2p068 jeremiah ot_v2_t40 9 6 6
v2p069 jeremiah ot_v2_t40 10 7 7
v2p070 jeremiah ot_v2_t40 11 9 9
v2p071 jeremiah ot_v2_t40 12 10 10
v2p072 jeremiah ot_v2_t40 13 21 21
v2p073 jeremiah ot_v2_t40 14 18 18
v2p074 jeremiah ot_v2_t40 15 19 19
v2p075 jeremiah ot_v2_t40 16 2 2
v2p076 jeremiah ot_v2_t40 17 2 2
v2p077 jeremiah ot_v2_t40 19 3 3
v2p078 jeremiah ot_v2_t40 20 7 7
v2p079 jeremiah ot_v2_t40 21 13 13
v2p080 jeremiah ot_v2_t40 22 26 26
v2p081 jeremiah ot_v2_t40 23 21 21
v2p082 jeremiah ot_v2_t40 24 8 8
v2p083 jeremiah ot_v2_t40 25 24 24
v2p084 jeremiah ot_v2_t40 26 12 12
v2p085 jeremiah ot_v2_t40 27 14 14
v2p086 jeremiah _aside_dz44_v2p086_fw 28 2 2
v2p087 jeremiah ot_v2_t40 29 26 26
v2p088 jeremiah ot_v2_t40 30 20 20
v2p089 jeremiah ot_v2_t40 31 22 22
v2p090 jeremiah ot_v2_t40 32 8 8
v2p091 jeremiah ot_v2_t40 32 36 36
v2p092 jeremiah ot_v2_t40 33 15 15
v2p093 jeremiah ot_v2_t40 34 15 15
v2p094 jeremiah ot_v2_t40 35 16 16
v2p095 jeremiah ot_v2_t40 36 20 20
v2p096 jeremiah ot_v2_t40 37 14 14
v2p097 jeremiah ot_v2_t40 38 17 17
v2p098 jeremiah ot_v2_t40 39 14 14
v2p099 jeremiah ot_v2_t40 40 16 16
v2p100 jeremiah ot_v2_t40 42 5 5
v2p101 jeremiah ot_v2_t40 43 8 8
v2p102 jeremiah ot_v2_t40 44 18 18
v2p103 jeremiah ot_v2_t40 46 2 2
v2p104 jeremiah ot_v2_t40 46 28 28
v2p105 jeremiah ot_v2_t40 48 18 18
v2p106 jeremiah ot_v2_t40 49 3 3
v2p107 jeremiah ot_v2_t40 49 25 25
v2p108 jeremiah ot_v2_t40 50 11 11
v2p109 jeremiah ot_v2_t40 50 38 38
v2p110 jeremiah ot_v2_t40 51 17 17
v2p111 jeremiah ot_v2_t40 51 45 45
v2p112 jeremiah ot_v2_t40 52 8 8
v2p113 lamentations ot_v2_t40 0 2 2
v2p114 lamentations ot_v2_t40 1 18 18
v2p115 lamentations ot_v2_t40 2 13 13
v2p116 lamentations ot_v2_t40 3 19 19
v2p117 lamentations ot_v2_t40 4 4 4
v2p118 lamentations ot_v2_t40 5 8 8
v2p120 ezekiel ot_v2_t56 0 2 2
v2p121 ezekiel ot_v2_t56 1 26 26
v2p122 ezekiel ot_v2_t56 3 6 6
v2p123 ezekiel ot_v2_t56 4 11 11
v2p124 ezekiel _aside_dz45_v2p124_fw 5 2 2
v2p125 ezekiel ot_v2_t56 7 10 10
v2p126 ezekiel ot_v2_t56 8 7 7
v2p127 ezekiel ot_v2_t56 9 10 10
v2p128 ezekiel ot_v2_t56 11 2 2
v2p129 ezekiel ot_v2_t56 12 7 7
v2p130 ezekiel ot_v2_t56 13 8 8
v2p131 ezekiel ot_v2_t56 14 8 8
v2p132 ezekiel ot_v2_t56 15 8 8
v2p133 ezekiel ot_v2_t56 16 28 28
v2p134 ezekiel ot_v2_t56 16 54 54
v2p135 ezekiel ot_v2_t56 17 18 18
v2p136 ezekiel ot_v2_t56 18 20 20
v2p137 ezekiel ot_v2_t56 19 2 2
v2p138 ezekiel ot_v2_t56 20 26 26
v2p139 ezekiel ot_v2_t64rb 21 5 5
v2p140 ezekiel ot_v2_t56 21 36 36
v2p141 ezekiel ot_v2_t56 22 29 29
v2p142 ezekiel ot_v2_t56 23 28 28
v2p143 ezekiel ot_v2_t56 24 7 7
v2p144 ezekiel ot_v2_t56 25 7 7
v2p145 ezekiel ot_v2_t56 26 16 16
v2p146 ezekiel ot_v2_t56 27 25 25
v2p147 ezekiel ot_v2_t56 28 18 18
v2p148 ezekiel ot_v2_t56 29 17 17
v2p149 ezekiel ot_v2_t56 30 23 23
v2p150 ezekiel ot_v2_t56 31 2 2
v2p151 ezekiel ot_v2_t56 32 28 28
v2p152 ezekiel ot_v2_t56 33 19 19
v2p153 ezekiel ot_v2_t56 34 12 12
v2p154 ezekiel ot_v2_t56 35 10 10
v2p155 ezekiel ot_v2_t56 36 22 22
v2p156 ezekiel ot_v2_t56 37 11 11
v2p157 ezekiel ot_v2_t56 38 9 9
v2p158 ezekiel ot_v2_t56 39 9 9
v2p159 ezekiel ot_v2_t56 40 3 3
v2p160 ezekiel ot_v2_t56 40 32 32
v2p161 ezekiel ot_v2_t56 41 10 10
v2p162 ezekiel ot_v2_t56 42 13 13
v2p163 ezekiel ot_v2_t56 43 18 18
v2p164 ezekiel ot_v2_t64rb 44 14 14
v2p165 ezekiel ot_v2_t56 45 8 8
v2p166 ezekiel ot_v2_t56 46 6 6
v2p167 ezekiel ot_v2_t56 47 5 5
v2p168 ezekiel ot_v2_t56 48 9 9
v2p184 daniel ot_v2_t56 0 2 2
v2p185 daniel ot_v2_t56 2 4 4
v2p186 daniel ot_v2_t56 2 31 31
v2p187 daniel ot_v2_t56 3 4 4
v2p188 daniel ot_v2_t56 3 29 29
v2p189 daniel ot_v2_t56 4 24 24
v2p190 daniel ot_v2_t56 5 9 9
v2p191 daniel ot_v2_t56 6 4 4
v2p192 daniel ot_v2_t56 6 29 29
v2p193 daniel ot_v2_t56 7 24 24
v2p194 daniel ot_v2_t56 8 23 23
v2p195 daniel ot_v2_t56 9 18 18
v2p196 daniel ot_v2_t56 10 14 14
v2p197 daniel ot_v2_t56 11 13 13
v2p198 daniel ot_v2_t56 12 2 2
v2p199 hosea ot_v2_t56 0 2 2
v2p200 hosea ot_v2_t56 1 8 8
v2p201 hosea ot_v2_t56 3 2 2
v2p202 hosea ot_v2_t56 5 4 4
v2p203 hosea ot_v2_t56 7 7 7
v2p204 hosea ot_v2_t56 9 6 6
v2p205 hosea ot_v2_t56 10 15 15
v2p206 hosea ot_v2_t56 13 2 2
v2p207 joel ot_v2_t56 0 2 2
v2p208 joel ot_v2_t56 1 10 10
v2p209 joel ot_v2_t56 2 18 18
v2p210 joel ot_v2_t56 3 16 16
v2p211 amos ot_v2_t56 0 2 2
v2p212 amos ot_v2_t56 2 3 3
v2p213 amos ot_v2_t56 4 4 4
v2p214 amos ot_v2_t56 5 16 16
v2p215 amos ot_v2_t56 7 3 3
v2p216 amos ot_v2_t56 8 13 13
v2p217 obadiah ot_v2_t56 0 2 2
v2p218 obadiah ot_v2_t56 1 12 12
v2p219 jonah ot_v2_t56 0 2 2
v2p220 jonah ot_v2_t56 2 5 5
v2p221 micah ot_v2_t56 0 2 2
v2p222 micah ot_v2_t56 1 12 12
v2p223 micah ot_v2_t56 3 9 9
v2p224 micah ot_v2_t56 5 6 6
v2p225 micah ot_v2_t56 7 4 4
v2p226 nahum ot_v2_t56 0 2 2
v2p227 nahum ot_v2_t56 2 7 7
v2p228 habakkuk _dz45_v2p228_fw 0 2 2
v2p229 habakkuk ot_v2_t56 1 10 10
v2p230 habakkuk ot_v2_t56 3 15 15
v2p231 zephaniah ot_v2_t56 0 2 2
v2p232 zephaniah ot_v2_t56 1 14 14
v2p233 zephaniah ot_v2_t56 3 6 6
v2p234 haggai _dz217_v2p234_fw 0 2 2
v2p235 haggai ot_v2_t56 1 2 2
v2p236 zechariah ot_v2_t56 0 2 2
v2p237 zechariah ot_v2_t56 1 7 7
v2p238 zechariah ot_v2_t56 3 2 2
v2p239 zechariah ot_v2_t56 5 5 5
v2p240 zechariah ot_v2_t56 7 8 8
v2p241 zechariah ot_v2_t56 8 22 22
v2p242 zechariah ot_v2_t56_dz230rows 10 5 5
v2p243 zechariah ot_v2_t56 12 2 2
v2p244 zechariah ot_v2_t56 14 2 2
v2p245 malachi ot_v2_t56 0 2 2
v2p246 malachi ot_v2_t56 1 10 10
v2p247 malachi ot_v2_t56 2 2 2
v2p249 judith ot_v2_t56 0 2 2
v2p250 judith ot_v2_t56 1 2 2
v2p251 judith ot_v2_t56 3 2 2
v2p253 judith ot_v2_t56 6 15 15
v2p254 judith ot_v2_t56 7 2 2
v2p255 judith ot_v2_t56 9 2 2
v2p256 judith ot_v2_t56 10 15 15
v2p257 judith ot_v2_t56 12 5 5
v2p258 judith ot_v2_t56 13 22 22
v2p259 judith ot_v2_t56 15 6 6
v2p260 judith ot_v2_t56 16 24 24
v2p262 wisdomofsolomon ot_v2_t56 0 2 2
v2p263 wisdomofsolomon ot_v2_t56 2 10 10
v2p265 wisdomofsolomon ot_v2_t56 5 16 16
v2p266 wisdomofsolomon ot_v2_t56 7 2 2
v2p267 wisdomofsolomon ot_v2_t56 8 9 9
v2p269 wisdomofsolomon ot_v2_t56 11 19 19
v2p270 wisdomofsolomon ot_v2_t56 12 24 24
v2p271 wisdomofsolomon ot_v2_t56 14 7 7
v2p272 wisdomofsolomon ot_v2_t56 15 7 7
v2p273 wisdomofsolomon ot_v2_t56 16 15 15
v2p274 wisdomofsolomon ot_v2_t56 17 17 17
v2p275 wisdomofsolomon ot_v2_t56 18 25 25
v2p276 tobit ot_v2_t56 0 2 2
v2p277 tobit ot_v2_t56 1 10 10
v2p278 tobit ot_v2_t56 2 22 22
v2p279 tobit ot_v2_t56 4 7 7
v2p280 tobit ot_v2_t56 5 23 23
v2p281 tobit ot_v2_t56 7 6 6
v2p282 tobit ot_v2_t56 8 19 19
v2p283 tobit ot_v2_t56 10 13 13
v2p284 tobit ot_v2_t56 12 8 8
v2p287 sirach ot_v2_t56 0 2 2
v2p288 sirach ot_v2_t56 1 31 31
v2p289 sirach ot_v2_t56 3 14 14
v2p290 sirach ot_v2_t56 5 30 30
v2p291 sirach ot_v2_t56 6 21 21
v2p292 sirach ot_v2_t56 7 29 29
v2p293 sirach ot_v2_t56 9 10 10
v2p296 sirach ot_v2_t56 13 18 18
v2p298 sirach ot_v2_t56 16 22 22
v2p299 sirach ot_v2_t56 18 11 11
v2p300 sirach ot_v2_t56 20 18 18
v2p301 sirach ot_v2_t56 20 30 30
v2p302 sirach ot_v2_t56 22 5 5
v2p303 sirach ot_v2_t56 24 10 10
v2p304 sirach ot_v2_t56 24 23 23
v2p305 sirach ot_v2_t56 25 32 32
v2p307 sirach ot_v2_t56 28 15 15
v2p309 sirach ot_v2_t56 31 4 4
v2p310 sirach ot_v2_t56 33 15 15
v2p311 sirach ot_v2_t56 33 25 25
v2p312 sirach ot_v2_t56 35 2 2
v2p313 sirach ot_v2_t56 37 21 21
v2p315 sirach ot_v2_t56 39 34 34
v2p316 sirach ot_v2_t56 40 40 40
v2p319 sirach ot_v2_t56 43 35 35
v2p320 sirach ot_v2_t56 46 14 14
v2p321 sirach ot_v2_t56 46 20 20
v2p322 sirach ot_v2_t56 48 5 5
v2p323 sirach ot_v2_t56 49 19 19
v2p325 baruch ot_v2_t56 0 2 2
v2p326 baruch ot_v2_t56 2 5 5
v2p327 baruch ot_v2_t56 2 2 2
v2p328 baruch ot_v2_t56 4 4 4
v2p329 baruch ot_v2_t56 5 3 3
v2p330 baruch ot_v2_t56 6 27 27
v2p331 baruch ot_v2_t56 6 64 64
v2p332 1maccabees ot_v2_t56 0 2 2
v2p333 1maccabees ot_v2_t56 1 17 17
v2p334 1maccabees ot_v2_t56 1 63 63
v2p335 1maccabees ot_v2_t56 2 39 39
v2p336 1maccabees ot_v2_t56 3 8 8
v2p337 1maccabees ot_v2_t56 3 45 45
v2p338 1maccabees ot_v2_t56 4 23 23
v2p339 1maccabees ot_v2_t56 4 60 60
v2p340 1maccabees ot_v2_t56 5 33 33
v2p341 1maccabees ot_v2_t56 5 2 2
v2p342 1maccabees ot_v2_t56 6 35 35
v2p343 1maccabees ot_v2_t56 7 6 6
v2p344 1maccabees ot_v2_t56 7 41 41
v2p345 1maccabees ot_v2_t56 8 26 26
v2p346 1maccabees ot_v2_t56 9 27 27
v2p347 1maccabees ot_v2_t56 9 63 63
v2p348 1maccabees ot_v2_t56 10 25 25
v2p349 1maccabees ot_v2_t56 10 61 61
v2p350 1maccabees ot_v2_t56 11 4 4
v2p351 1maccabees ot_v2_t56 11 39 39
v2p352 1maccabees ot_v2_t56 11 70 70
v2p353 1maccabees ot_v2_t56 12 31 31
v2p354 1maccabees ot_v2_t56 13 9 9
v2p355 1maccabees ot_v2_t56 13 44 44
v2p356 1maccabees ot_v2_t56 14 21 21
v2p357 1maccabees ot_v2_t56 14 2 2
v2p358 1maccabees ot_v2_t56 15 35 35
v2p360 2maccabees ot_v2_t56 1 10 10
v2p362 2maccabees ot_v2_t56 3 4 4
v2p363 2maccabees ot_v2_t56 3 34 34
v2p364 2maccabees ot_v2_t56 4 25 25
v2p365 2maccabees ot_v2_t56 5 4 4
v2p366 2maccabees ot_v2_t56 5 2 2
v2p367 2maccabees ot_v2_t56 6 31 31
v2p368 2maccabees ot_v2_t56 7 26 26
v2p369 2maccabees ot_v2_t56 8 16 16
v2p370 2maccabees ot_v2_t56 9 9 9
v2p371 2maccabees ot_v2_t56 10 7 7
v2p372 2maccabees ot_v2_t56 10 2 2
v2p373 2maccabees ot_v2_t56 11 35 35
v2p374 2maccabees ot_v2_t56 12 23 23
v2p375 2maccabees ot_v2_t56 13 5 5
v2p376 2maccabees ot_v2_t56 14 7 7
v2p377 2maccabees ot_v2_t56 14 38 38
v2p378 2maccabees ot_v2_t56 15 22 22
v2p379 additionstoesther ot_v2_t56 0 2 2
v2p380 additionstoesther ot_v2_t56 2 12 12
v2p381 additionstoesther ot_v2_t56 4 13 13
v2p382 susanna ot_v2_t56 0 2 2
v2p384 belandthedragon ot_v2_t56 2 4 4
v2p386 prayerofazariah ot_v2_t56 3 41 41
"""

# dz34 2026-12-06: v2p068 added by main (intake HOLD «first numeral A 7 / B 6»): line02 glyph = printed 6
# (same figure as the known 6 on v2p067 line13; _work/_scratch/dz34/ctl_known6_known9.png), read A patched
# by dz34/fix_v2p068_readA_numeral6.py; line01 = the 9:5 tail (v2p067 catchword `hiñ ann`).
# dz44 2026-12-06: v2p086 kit -> _aside_dz44_v2p086_fw (prep_chunk --full-width): ot_v2_t40 p86 was right-edge CLIPPED on
# 52/56 rows (0-token edge-ink measure _work/_scratch/dz44/v2p086_row_edge.txt; control v2p084 3/54). Ruling dz27 s3.1 B0
# edge clause: re-prep --full-width, ONE re-read per series. Old reads in _work/_scratch/dz44/stale_v2p086_t40/.
# dz46 2026-12-07: v2p124 kit -> _aside_dz45_v2p124_fw (prep_chunk --full-width, cut by dz45): ot_v2_t56 p124 was CLIPPED
# on 12/52 rows, a contiguous head block (0-token row-edge measure _work/_scratch/dz45/v2p124_row_edge.txt; same-kit controls
# v2p125 0/54, v2p229 0/53). Ruling dz27 s3.1 B0 edge clause: ONE re-read per series. Old reads in _work/_scratch/dz46/stale_v2p124_t56/.
# dz138 2026-12-08: v2p024 seed stays 23 2 2 (driver rule: seed chapter = the chapter BEFORE the first printed heading, XXIIII line03)
# and LOCAL_HOLDS_V2[24] lifted: the HARD was line34 printed 29 for 24:20, a finding recorded as printed (dz138/NUM_receipt.md, declared-substitution notes).
# dz165 2026-12-09: LOCAL_HOLDS_V2[51] lifted: chunk3 HARD = read B declared 11 a hole in words the matcher does not parse;
# both reads: 11 not printed (59:11 text unnumbered at line33). Note added (dz165/fix_v2p051_num11_note.py); look checks line33.
# dz198 2026-12-09: v2p249 added by main (boundary page + OPEN judith, never seeded): Luther's Judith preface line00-25,
# `Iudiths Bok` line26, heading I line27, 1:1 under ornate A line28; read B line31 numeral 2 (A wrote `z`, fixed by dz198/fix_v2p249.py
# on the dz198/cmp249 blinded sort comparison = digit 2 beside two v2p250 printed 2s; lookN249 alone said z); line33 3 both.
# KJV Jdt 1:2 `And built in Ecbatane`.
# dz169 2026-12-09: v2p054 added by main (boundary page, never seeded): both reads line01 `Ver er sa sem kiemur af Edom` = KJV 63:1
# under the ornate initial (LXIII heading on v2p053 foot, dz168 look N1); read A line03 numeral 2, read B wrote `z` there; line05 3 both.
# dz174 2026-12-09: v2p057 seed 66 13 13 on the existing ot_v2_t40 reads (2026-12-04, kit single column, not d7fw): both reads
# line01 `Tin/ Si.../ Eg wtbreide Friden` = 66:12 tail (dz173 look N1), line03 numeral 13; Isaiah ends line30 (66:24), Jeremiah preface follows.
# dz172 2026-12-09: v2p056 seed 65 16 16 + LOCAL_HOLDS_V2[56] lifted (re-read = fresh kit ot_v2_d7fw, never read before): Sonnet look
# on line00-05 - head `XXV`, line01 = 65:15 tail (`Eids`), line02 `Nafne. 16 So`, line05 `17` and `18` (dz172 seed check).
# dz136 2026-12-08: v2p022 added by main (intake HOLD «chapter A 22 / B 21»; dz10 «resolved by content at 21:2»): both reads
# line01 `Esse er su byrde yfer Eydemorkena` = KJV 21:1 under the ornate initial, line03 numeral 2 = 21:2 (seed = first printed numeral, text before it = 21:1); v2p021 ends at heading XXI.
# dz231 2026-12-10: v2p242 kit pinned to ot_v2_t56_dz230rows (Fable dz229 R3 kit defect: t56 lost the 10:12-tail and 11:5/6 rows;
# dz230 cut 2 fresh rows at kit geometry, renumbered t56 line13-22 +1, line23-49 +2, map dz230/kit242_MAP.tsv; seed unchanged).
V2_SEEDS = {
    page: (book, kit, int(ch), int(a), int(b))
    for page, book, kit, ch, a, b in map(str.split, _SEEDS.splitlines())
}
