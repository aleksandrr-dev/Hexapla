# -*- coding: utf-8 -*-
"""Spoken form of a Thorlaksbiblia 1644 verse, for narration. 0 tokens.

    python tools/thorlaks_spoken.py --residue          # NT: what is left unexpanded
    python tools/thorlaks_spoken.py --verse 42 0 0     # book chapter verse, 0-indexed
    python tools/thorlaks_spoken.py --selftest

The asset is a DIPLOMATIC transcription: it keeps the printer's abbreviations
(z/⁊ = og, ñ = nn, hñ = hann, s̄ = sem, ū = um, ꝑ/ß = f ...). A TTS reads
those as letters or skips them, so narration needs the expanded word. This
module is the ONE place that expansion lives; the displayed text is never
touched (align_words maps spoken tokens back to the displayed ones).

⚠ v0, 2026-10-21. The word table is derived from the NT's own word counts
and verse contexts (John 1:3 «ß þ giorder» = fyrir það gjörðir; «so ē» =
svo sem; «þ̄ sig» = fyrir sig). Spelling is NOT modernised (Ord stays Ord,
Gude stays Gude): only abbreviations and type sorts are resolved. Whether
the 1644 spelling read as written is acceptable is an EAR question.
⛔ `--residue` is the gate: a word still carrying a mark after `spoken()` is
a word the TTS will mangle. Its count is the instrument, never a sample.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ASSET = (Path(__file__).parent.parent / "app" / "src" / "main" / "assets"
         / "bibles" / "is_thorlaks.json")

# Whole-word abbreviations (compared after NFC, case-folded on the first
# letter only; trailing punctuation is kept by the caller).
WORDS = {
    "z": "og", "⁊": "og", "j": "í",
    "ꝥ": "það", "þ": "það", "ꝥt": "það", "þt": "það", "ꝥta": "þetta",
    "ꝥr": "þeir", "þr": "þeir", "ꝥra": "þeirra", "þra": "þeirra",
    "ꝥre": "þeirre", "ꝥss": "þess", "ꝥsser": "þessir", "ꝥssu": "þessu",
    "ꝥssare": "þessare",
    "s̄": "sem", "sm̄": "sem", "sm̃": "sem", "s̃": "sem", "ʒ̄": "sem",
    "ē": "sem", "ẽ": "sem", "õ": "sem", "kōner": "komner", "hiā": "hia", "ā": "sem", "ã": "sem", "ō": "sem",
    "ꝑ": "fyrir", "þ̄": "fyrir", "ß": "fyrir", "ß'": "fyrir", "ß̃": "fyrir",
    "hñ": "hann", "hn̄": "hann", "hn": "hann", "hñs": "hans", "hn̄s": "hans",
    "hns": "hans", "hm̄": "honum", "hm̃": "honum", "hm": "honum",
    "þm̄": "þeim", "þm̃": "þeim", "þm": "þeim",
    "mz": "með", "mʒ": "með",
    "v'": "var", "vʳ": "var", "v°": "var", "v^r": "var", "vʼr": "var",
    "þi'": "þier", "þi°": "þier",
    "ept'": "epter", "ept°": "epter", "eptʳ": "epter", "ept^r": "epter",
    "fyr'": "fyrer", "fyr°": "fyrer",
    "yp'": "yfer", "ypʼ": "yfer", "yf'": "yfer", "all'": "aller",
    "yß'": "yfer", "yßʳ": "yfer",   # FY8 2026-12-28: the f-sort of the same word, Gen 46:4, Acts 11:28
    # the last five residue words, one each (2026-10-21, by verse context):
    # Rom 8:32 «gaf hñ ⁊t þ oss» (út), 1 Tim 6:20 «vardueit ꝥ·», Heb 9:11
    # «þ́ hñ sle», 2 Pet 1:18 «ꝥssa Raust», 1 John 2:18 «Antachristur kiem⁊»
    "⁊t": "út", "ꝥ·": "það", "þ́": "það", "ꝥssa": "þessa", "kiem⁊": "kiemur",
    # ★ VOWEL-LESS forms whose bar the transcription did not carry (2026-10-21).
    # The residue gate could not see them: no mark survives, yet the TTS
    # spells them out. Ruled by verse context, one line each:
    # s/sm Gen 1:7 «Votnum sm voru», 1:26 «Skridkuikendū s hrærast»; fm =
    # sm on the f-for-ſ pages (2 Cor 8:19 «fm þ off verdur»); þñ Gen 2:3
    # «blezade þñ, siounda Dag»; sk Gen 13:9 «þa sk eg ßara»; þv Matt 8:30
    # «Eñ þv v° langt burt», Mark 6:5; hr Matt 4:16 «z hr s satu», Luke 4:29,
    # John 1:19 «þa hr Judar sendu». Left as printed (ambiguous): ð, t, Mn, þ·.
    "s": "sem", "sm": "sem", "fm": "sem",
    "jñ": "inn", "jnn": "inn", "jn": "inn",
    "hñm": "honum", "hnm": "honum", "hnn": "hann",
    "þñ": "þann", "þss": "þess", "mñ": "menn", "kñ": "kann",
    "sk": "skal", "þv": "þar", "hr": "þeir",
    "va'": "var", "þeg'": "þegar",
    # a lone b / c is a marginal-reference sigil (Gen 21:31 «Stadur b
    # Bersaba», 32:2 «stad c Mahanaim»): not spoken
    "b": "", "c": "",
}

# FY23 2026-12-29: the raised hook (' ʼ ° ^) stands for er / ar / ur. The generic rule only
# DROPPED it (Brod' = «Brod», Fad' = «Fad»), and three whole words were wrong: vi' was «við»,
# mi' «mig», þ' «það»; by the sentence they are vier, mier, þar (19, 11 and 28 of 30 places).
# One entry per form of Genesis and the New Testament, each read in its sentence. Key: small
# letters, hook written ', doubt dots out. ENDS_NEXT = the same form before one certain word.
ENDS = {
    "yd'": 'ydar', "yð'": 'yðar', "ydv'": 'ydar', "yd'ʳ": 'ydar', "brod'": 'broder', "fram'": 'framar',
    "ßram'": 'framar', "fram'r": 'framar', "fad'": 'fader', "syn'": 'syner', "þack'": 'þacker', "nockr'": 'nockrer',
    "læresueinarn'": 'læresueinarner', "marg'": 'marger', "dyrn'": 'dyrnar', "si'": 'sier', "sí'": 'sier', "vnd'": 'under',
    "þss'": 'þesser', "þess'": 'þesser', "son'": 'sonar', "son'r": 'sonar', "mijn'": 'mínar', "sak'": 'saker',
    "gior'": 'giorer', "elsk'": 'elskar', "jard'": 'jardar', "mi'ð": 'mier', "vi'r": 'vier', "eb'": 'eber',
    "heñ'r": 'hennar', "heñ'": 'hennar', "fædd'": 'fædder', "fœdd'": 'fædder', "þijn'": 'þíner', "bæn'": 'bæner',
    "hi'": 'hier', "þriatijg'": 'þriatíger', "fimtig'": 'fimtiger', "ßim̄tijg'": 'fimmtíger', "sextijg'": 'sextíger', "siotijg'": 'siotíger',
    "þienar'": 'þienarar', "hrædd'": 'hrædder', "sijn'": 'sínar', "hand'": 'handar', "ræsnar'": 'ræsnarar', "þ'til": 'þar til',
    "adr'": 'adrer', "aðr'": 'aðrer', "prest'": 'prestar', "yferbodar'": 'yferbodarar', "simon'": 'simonar', "allr'": 'aller',
    "v'eiñ": 'var einn', "lærefuein'": 'læresueinar', "læresuein'": 'læresueinar', "læresveinu'": 'læresueinar', "send'": 'sender', "hin'": 'hiner',
    "þ'r": 'þar', "þi'r": 'þier', "þi's": 'þier', "vor'": 'vorar', "gyding'": 'gydingar', "gyding'r": 'gydingar',
    "þre'": 'þeirre', "brœdurn'": 'brædurna', "brædurn'": 'brædurna', "v'de": 'verde', "hrop'": 'hropar', "einkieñing'": 'einkienningar',
    "fiarhirdar'": 'fiarhirdarar', "fiarhird'": 'fiarhirdar', "mijkelshaatt'": 'míkelshaattar', "komn'": 'komner', "þ'ʳ": 'þar', "bundn'": 'bundner',
    "hñs'": 'hans', "stiornurn'": 'stiornurnar', "tialldbwd'": 'tialldbúdar', "og'þijn": 'og þín', "mi's": 'mier', "vlßalld'r": 'ulfalldar',
    "iard'": 'iardar', "foorn'": 'foorner', "sonū'ßremst": 'sonum fremst', "stad'r": 'stadar', "ambaatt'": 'ambaattar', "ertug'": 'ertugar',
    "lend'": 'lendar', "tham'": 'thamar', "heyr'": 'heyrer', "spæsagn'": 'spæsagner', "draum'": 'draumar', "yß'r": 'yfer',
    "yf'r": 'yfer', "frioßgū'": 'friofgum', "iosn'meñ": 'iosnarmenn', "þion'": 'þionar', "pening'": 'peningar', "fodurs'syner": 'fodurs syner',
    "ßarn'": 'farner', "liß'": 'lifer', "dugnad'": 'dugnadar', "ßund'": 'fundar', "best'": 'bester', "ßyr'": 'fyrer',
    "fyr's": 'fyrer', "þiodern'": 'þiodernar', "dæturn'": 'dæturnar', "læknararn'": 'læknararner', "dagarn'": 'dagarner', "endad'": 'endader',
    "pf'": 'yfer', "ys'": 'yfer', "diofulod'": 'diofuloder', "v'langt": 'var langt', "borgarenn'": 'borgarennar', "eingl'": 'einglar',
    "eingl'r": 'einglar', "eingl'ar": 'einglar', "helg'": 'helgar', "eydeleggingareñ'": 'eydeleggingarennar', "þ'ad": 'þar ad', "v'i": 'var i',
    "þ'edr": 'þar edur', "hi'þier": 'hier þier', "tilreidu'": 'tilreidum', "hiardareñ'": 'hiardarennar', "vtgeingn'": 'utgeingner', "svar'þu": 'svarar þu',
    "openber'þig": 'openberar þig', "gal'": 'galar', "stund'": 'stundar', "ordrom'": 'ordromur', "v'eg": 'var eg', "varþ'": 'var þar',
    "m̄edtekr": 'medtekur', "ssm̄": 'sem', "m̄ũu": 'munu', "frãm̄": 'fram', "vijngardzm̄unu": 'víngardzmunu', "m̄ueigis": 'mueigis', "kynsm̄e": 'kynseme', "kynsm̄iñ": 'kynseminn', "skynsm̄e": 'skynseme', "skadsm̄e": 'skadseme', "myskuñsm̄e": 'myskunnseme', "m̄ga": 'mga',
    "attkuijsl": 'ættkuísl', "oꝛaaduanda": 'oraaduanda', "v'vanr": 'var vanur', "v'vanꝛ": 'var vanur', "allstadv'": 'allstadar', "allstad'": 'allstadar', "synd'": 'synder', "skriptlærd'": 'skriptlærder', "huv'": 'huort',
    "þuerbrotn'": 'þuerbrotner', "þ'ss": 'þess', "þr'ræfe": 'þeir ræfe', "ref'": 'refar', "fugl'": 'fuglar', "hñ'": 'honum',
    "veralld'": 'veralldar', "epi'": 'epter', "hegning'": 'hegningar', "v''": 'var', "v''nu": 'var nu', "þu'giorer": 'þu giorer',
    "yf'einū": 'yfer einum', "mi'eñ": 'mier enn', "hund'": 'hundar', "þv''j": 'þar í', "sað'": 'saðer', "hu'eru": 'huar eru', "einhu'stad'": 'einhuorstadar', "hu'i'": 'huorier', "hu'ria": 'huoria', "hu'tueggia": 'huorutueggia', "hu'ū": 'huorium',
    "v'j": 'var í', "v'hart": 'var hart', "þ'jñ": 'þar inn', "mi'ei": 'mier ei', "vʳ'": 'var', "strjdzmeñern'": 'strídzmennerner',
    "strijdsmeñern'": 'strídsmennerner', "toku'ad": 'toku ad', "eluad'": 'eluader', "heyrdū'z": 'heyrdum og', "dam'": 'damer', "ritningarn'": 'ritningarnar',
    "hird'": 'hirder', "tru'": 'truer', "forbodad'": 'forbodader', "sum'": 'sumer', "þi'j": 'þier í', "stodug'": 'stoduger',
    "hæl'v": 'hælar', "heit'ꝰ": 'heitur', "flutt'": 'flutter', "scig'": 'seiger', "haml'": 'hamlar', "oꝑsæk'": 'ofsæker',
    "eckiurn'": 'eckiurnar', "vppstign'": 'uppstignar', "skyrd'": 'skyrder', "borg'v": 'borgar', "allr'v": 'allrar', "þ'v": 'þar',
    "sākūduñ'": 'sankundunnar', "sãkunduñ'r": 'sankundunnar', "good'": 'gooder', "rotnun'": 'rotnunar', "forsmaanar'": 'forsmaanarar', "efasam'": 'efasamar',
    "til.yd'": 'til ydar', "tilyd'": 'til ydar', "rœng'": 'rængar', "eñing'": 'enningar', "gang'": 'ganger', "vott'": 'vottar',
    "von'ʳ": 'vonar', "vpprisuñ'r": 'upprisunnar', "spurning'r": 'spurningar', "þ'epter": 'þar epter', "hætt'r": 'hættar', "vi''": 'vier',
    "vindarn'": 'vindarner', "einhūstad'": 'einhuorstadar', "skipuerjarn'": 'skipuerjarner', "kirr'": 'kirrer', "bandingiarn'": 'bandingiarner', "sialß'sin": 'sialfs sin',
    "riettlæt's": 'riettlæter sem', "þt'": 'það', "deydd'ð": 'deydder', "hag'": 'hagar', "all's": 'aller', "giord'": 'giorder',
    "mötmæl'": 'mötmæler', "kuistern'": 'kuisterner', "jñplantad'": 'innplantader', "þyrst'": 'þyrster', "steit'": 'steiter', "vppfylld'": 'uppfyllder',
    "ritning'": 'ritningar', "frid'": 'fridur', "huggad'": 'huggader',
    "verd'": 'verder', "truareñ'": 'truarennar', "ordn'": 'ordner', "kallan'": 'kallanar', "fordiarf'": 'fordiarfar',
    "naudþurpt'": 'naudþurptar', "kon'": 'konar', "var'": 'varer', "eilijfd'": 'eilífdar', "vantruareñ'": 'vantruarennar', "meñern'": 'mennerner',
    "breñeforn'": 'brenneforner', "krøptug'": 'kröptuger', "hefur'leidt": 'hefur leidt', "v'ded": 'verded', "giør'": 'giörer', "skelfd'": 'skelfder',
    "v'dur": 'verdur', "v'dr": 'verdur', "v'rda": 'verda', "dæm'": 'dæmer', "hefuiskiepnurn'": 'hefuiskiepnurnar', "brod'r": 'broder',
    "full'r": 'fullar', "riettuiss'": 'riettuisser', "ydr'": 'ydar', "v'r": 'var', "þr'": 'þier',
    "þ'": 'þar', "vi'": 'vier', "mi'": 'mier',
}
ENDS_NEXT = {
    ("hu'", 'mz'): 'huar', ("ydr'", 'fedꝛ'): 'ydrer', ("ydr'", 'kallan'): 'ydrar', ("þijn'", 'z'): 'þínar', ("siñ'", 'hægre'): 'sinnar', ("vor'", 'þsse'): 'vora',
    ("þr'", 'til'): 'þeir', ("þr'", 'sau'): 'þeir', ("þr'", 'þ'): 'þier', ("þ'", 'almeñeligt'): 'það', ("þ'", 'þa'): 'það', ("v'r", 'itrudũ'): 'vier',
}

# FY29 2026-12-29: the stroke over a vowel at the end of a word or before a vowel is spoken m; in these
# words it is n (mū = mun, sō = son, mūud = munud, jordā = jordan): the n form stands written out elsewhere.
N_WORDS = set("""
aarō allshættadā alltarēu allā almwgā almwgē arnō austā auē backāum basūade basūur bethdagō bethhorō betrūar blessā blessāen
blodēu bloodēu blygdā blygdū borgēa brūastad chislō cāaneos dagē dathā deigē dileā drottē dā eglō eigenkōu eigiñkōu eigē
einsamā ekrō eldstolpā elizaphā enguā enā eyūa fiallēu fim̄tā fiortā fiorūa folkēu forlangā forlijkā forlijkū forlijkūar
framā fram̄brūa fram̄vndā frelsūar fyllingūa geingē greinarmū grunduallā halldē halßā harpūa heidrūar heimuglegāa hesbō hiedā
hondēa horūarmeñ hreinsūar hrosā huggū huornē hāa hū hūang hūange idrā jafnā jaketā jardarkringlūa jauā jordā jordāar jordē
jordēa kauptū keisarāe kiertestikūa kiseō konā kuolldē kynsloodūum labā landēu langā laū leō liuguitnā logmælēu lothā lwdrāa
lækiūum læresueinaā lādēu medā morgūen morgūeñ mosē musterēu myskū myskūar māade māasse māude mū mūe mūer mūu mūud mūum m̄ūu
nedā noglegā ochrā odrumeigē ofā ohaglegā onguā ongvā oßā paskāa phenī pijkūa portkōa predikā prælkūar ranglætēu reidubūer
reinstā rem̄ā riettskyckaðā rijkēu salmōe samkū samā sebulō sextā sierhū sihō sijdā simeō simrō simō siphrō siphtā siþā siō
skeinkiarā skiolūa skodūar skodūarbraud skurßūa skyckūar skyckūeñ skynsemdēa soddā stadē stodūum sumā suolūa sydā sō sōa sōu
tarsē tolūa trunadartraustēu trūa tuoßalldā vanskopū vanskyckā vatnēu verdlaū veydehoppūa veyfūar veyßūar vndergeingē vndā
votnē vpprisūa vtlē vtualningūe vtā ydrā yfergnæfanlegā ßramā ønguā þadā þiēustu þiōa þiōade þiōudu þiōustu þrettā þrælkūar
""".split())
_LEVEL = str.maketrans("ãẽĩõũ", "āēīōū")
# FY29: the hook over u in hu' is the sign for er: hu' = huor (the text writes huor 815 times, huer 22).
HUOR = re.compile(r"^(ein|sier|ster|vm|þ|)([Hh])[uv](?:\^r|['ʼ’°^ʳ])")

DATIVE = {"í", "i", "af", "frá", "fra", "hjá", "hia", "með", "med", "að", "ad", "mót", "mot", "úr", "vr", "ur"}

# Type sorts and marks inside a word.
SORTS = [
    ("ñ", "nn"), ("Ñ", "Nn"), ("ꝑ", "f"), ("ß", "f"), ("ſ", "s"),
    ("ꝛ", "ur"), ("ꝰ", "ur"), ("ʳ", "er"), ("œ", "æ"), ("Œ", "Æ"),
    ("ø", "ö"), ("Ø", "Ö"), ("ij", "í"), ("ꜳ", "á"), ("ʒ", "z"),
    # w is the 1644 sort for ú (Hws = hús, wt = út, Tialldbwd = tjaldbúð);
    # Piper reads a bare w as «v».
    ("w", "ú"), ("W", "Ú"),
]
# Vowel + nasal bar: final = vowel+m (ollū = ollum, kō = kom), medial before
# a vowel or b/p = +m, else +n (Gydingalāds = Gydingalands).
NASAL = {"ā": "a", "ē": "e", "ī": "i", "ō": "o", "ū": "u", "ũ": "u",
         "ã": "a", "ẽ": "e", "õ": "o", "ỹ": "y", "ȳ": "y"}
DROP = set("·•¶°^'ʼ()ªº…~+") | set("ᵃᵇᶜᵈᵉᵍᵛᶠⁿˢ")
MARK = re.compile(r"[ñÑꝑßſꝛꝰʳꝥ⁊ʒ·•°^'ʼªºᵃᵇᶜᵈᵉᵍᵛⁿˢ̀-ͯ"
                  + "".join(NASAL) + "]")


# FY41 2026-12-30: 1,100 short signs that reached the voice as bare letters (þta, þssa, ö, þ·, skt ...).
# SHORT41 = whole words, HEAD41 = the head of a word, NEAR41 = one place by its two neighbours. Key: doubt
# dots and points out. Each form was read in its sentences; where the sentence leaves a doubt it is not here.
SHORT41 = {
    "þta": "þetta", "þtta": "þetta", "þsta": "þetta", "þ": "það", "ö": "sem", "ṗ": "fyrir", "þs": "þess",
    "skt": "skallt", "sklt": "skallt", "sktu": "skalltu", "skltu": "skalltu", "skl": "skal", "sklu": "skulu", "sklud": "skulud",
    "mn": "enn", "nn": "enn", "mñs": "manns", "hñz": "hans", "hñar": "hennar", "hñe": "henne", "hñu": "henne", "hñi": "henne",
    "gñgu": "geingu", "gñgꝛ": "geingur", "þñi": "þeim", "þñan": "þennan", "þnañ": "þennann", "þñañ": "þennann", "þñgad": "þanngad",
    "sñ": "sinn", "mjn": "mín", "sjn": "sín", "rvm": "rúm", "Rvms": "rúms", "þñr": "þeirra", "þr̄": "þeir", "mñu": "munu", "mñe": "manne", "mñnũ": "monnum", "mñunū": "monnunum", "mñen": "mannenn", "mñiñ": "manninn", "hss": "þess",
    "d": "", "e": "", "g": "", "k": "", "r": "", "n": "",   # a lone small letter is the sign of a marginal note
    "mjñ": "minn", "þß": "fyrir", "ß": "fyrir", "þssr": "þessar", "þtra": "þeirra", "sktsiuk": "sottsiuk", "þhu'": "huor", "þdz": "það",
    "ÞNn": "enn", "ÞNN": "enn", "ÞG": "og", "ÞVar": "þuar", "ÞVi": "þui", "ÞViad": "þuiad", "ÞJer": "þier",
    # FY42: capitals after an initial, and signs whose dot or point hid them
    "nv": "nu", "NV": "nu", "ÞV": "þu", "NN": "enn", "Nñ": "enn", "Rn": "enn", "GVD": "Gud", "GVDS": "Guds", "HJñ": "hinn", "MN": "enn",
    "hm̄": "honum", "hm̃": "honum", "þm": "þeim", "þm̄": "þeim", "þm̃": "þeim", "s̄'": "sem", "s̄": "sem", "ſ̄": "sem", "m̄m̄": "monnum", "mð": "med",
    "s̄hñ": "sem hann", "ßñ": "fann", "kñt": "kannt", "þrır": "þrir", "þı": "þui", "mtd": "med", "rpp": "upp", "sr": "sem", "p̃": "fyrir", "Ɛpterlijking": "Epterlijking", "gteckjñ": "geck inn", "giecĸ": "gieck", "huadhñ": "huadann", "Atarotḥ": "Ataroth", "Iosepḩ": "Joseph", "aßinlagask": "æfenlaga skal", "æßinlagask": "æfenlaga skal", "lathñ": "lat hann", "seliahnn": "selia hann",
    "þfinña": "fyrir finna", "hreinsð": "hreinsed", "semþr": "sem þeir", "nofkud": "nockud", "stax": "strax", "gtæte": "gæte", "rdsinz": "rdsins", "þiðj": "þid í", "Nadrą": "Nadra", "tðia": "þridia", "tdia": "þridia",
}
CE41 = {   # the print shows a c (broken e) in a word that can only have e: spoken with e, the text keeps the c. Looked at 2026-12-30.
    "Scinasta": "Seinasta",
    "inc": "ine",
    "creru": "ereru",
    "þiacð": "þiaeð",
    "Spekcñ": "Spekeñ",
    "Spamcñ": "Spameñ",
    "alcñ": "aleñ",
    "Psalmabokenc": "Psalmabokene",
    "Hordoc": "Hordoe",
    "dæcd": "dæed",
    "sprokseticd": "sproksetied",
    "sameigcñleger": "sameigeñleger",
    "logcd": "loged",
    "Lydurcñ": "Lydureñ",
    "þarcd": "þared",
    "Sofnudurcñ": "Sofnudureñ",
    "gicckst": "gieckst",
    "Vtuelicd": "Vtuelied",
    "meigcñ": "meigeñ",
    "sinc": "sine",
    "nac": "nae",
    "Fyrergicf": "Fyrergief",
    "asetningc": "asetninge",
    "tileꝑncd": "tileꝑned",
    "framc": "frame",
    "crianda": "erianda",
    "lcyndur": "leyndur",
    "gicek": "gieck",
    # FY43: the same in more words, found by the sentence and by the same word with e elsewhere
    "Almeñclegu": "Almeñelegu",
    "Eyarcñar": "Eyareñar",
    "Ficnade": "Fienade",
    "Friofguncna": "Friofgunena",
    "Fyrergicfning": "Fyrergiefning",
    "Herbrgeissucin": "Herbrgeissuein",
    "Hicrod": "Hierod",
    "Hœdungarecñar": "Hœdungareeñar",
    "Koparhcinga": "Koparheinga",
    "Kornskicrunar": "Kornskierunar",
    "Kuciktu": "Kueiktu",
    "Kuicinunar": "Kuieinunar",
    "Lærcmædur": "Læremædur",
    "Lærejucinana": "Lærejueinana",
    "Læresucina": "Læresueina",
    "Læresucinar": "Læresueinar",
    "Læresucinarner": "Læresueinarner",
    "Læresucinnī": "Læresueinnī",
    "Læresucinū": "Læresueinū",
    "Læresucirn": "Læresueirn",
    "Phariscara": "Phariseara",
    "Phariscareñ": "Phariseareñ",
    "Phariscos": "Phariseos",
    "Saducci": "Saducei",
    "Siacð": "Siaeð",
    "Siocñ": "Sioeñ",
    "Spameñcna": "Spameñena",
    "Tucir": "Tueir",
    "Vantruarcñar": "Vantruareñar",
    "Vatnkicred": "Vatnkiered",
    "allarcidu": "allareidu",
    "ci": "ei",
    "cige": "eige",
    "cina": "eina",
    "cingeñ": "eingeñ",
    "cirnamest": "eirnamest",
    "cirneñ": "eirneñ",
    "citt": "eitt",
    "ciñ": "eiñ",
    "crud": "erud",
    "eigc": "eige",
    "endurgollcid": "endurgolleid",
    "friofguncna": "friofgunena",
    "gcingu": "geingu",
    "gicck": "gieck",
    "gicf": "gief",
    "gicfa": "giefa",
    "gicfid": "giefid",
    "gicgn": "giegn",
    "helsleigcd": "helsleiged",
    "hict": "hiet",
    "hictu": "hietu",
    "hræddcr": "hrædder",
    "huglcida": "hugleida",
    "lict": "liet",
    "lictu": "lietu",
    "mañc": "mañe",
    "okicndu": "okiendu",
    "porlict": "porliet",
    "rictelega": "rietelega",
    "rictt": "riett",
    "scigia": "seigia",
    "siac": "siae",
    "sic": "sie",
    "sicr": "sier",
    "siducniu": "sidueniu",
    "skiem̄clegs": "skiem̄elegs",
    "sucipad": "sueipad",
    "sucipudu": "sueipudu",
    "tucir": "tueir",
    "varducit": "vardueit",
    "varduciter": "vardueiter",
    "varducitt": "vardueitt",
    "vmskiptclega": "vmskiptelega",
    "vpprciser": "vppreiser",
    "þeyc": "þeye",
}
HEAD41 = [(re.compile(a), b) for a, b in (
    (r"^Þh(?=ar)", "Ph"),
    (r"^([Þþ])ss(?=[aeiuūk])", r"\1ess"), (r"^([Þþ])rr(?=[ae])", r"\1eirr"), (r"^([Mm])ñ(?=[aeis]|unū|nũ|tals)", r"\1ann"),
    (r"^([Ss])kvr", r"\1kur"), (r"^([Ss])kj(?=r)", r"\1kij"), (r"^([Þþßꝑ])(?=g[ií]e[fßꝑ]|hyggi|heit)", "fyrir"),
    (r"^(þ)(?=ßara$)", "fyrir"), (r"^[þßꝑ](?=b[ij]oda|b[ij]ud|fare|farast|færa?)", "fyrir"))]
NEAR41 = {
    ('Medhialp', 'þ', 'Mañeñ'): 'fyrir',
    ('', 'Huornþñ', 'Kuist'): 'Huorn þann',
    ('kiemur', 'Kornskierutñ', 'meñ'): 'Kornskieruti',
    ('', 'Mskurneñ', 'er'): 'Umskurnenn',
    ('e', 'u', 'eñ'): '',
    ('', 'NR', 'er'): 'Enn',
    ('ollum', 'A', 'M'): 'Amen',
    ('A', 'M', 'E'): '',
    ('M', 'E', 'N'): '',
    ('E', 'N', ''): '',
    ('sagde', 'R', 'vid'): '',
    ('hun', 'ꝺ', 'blijfur'): '',
    ('bæde', 'F', 'Fodꝛ'): '',
    ('vt', "j'", 'fyrstu'): 'í',
    ('Holld', 'þ', 'ō'): 'það',
    ('huorium', 'e', 'er'): 'er',
    ('si', 'e', 'so'): 'sem',
    ('Stad', 's', 'hiet'): 'sem',
    ('z', 'e', 'giorer'): 'er',
    ('þta', 'e', 'skier'): 'er',
    ('þ', 'e', 'u'): 'eru',
    ('j', 'e', 'giorst'): 'er',
    ('Bethel', 'æ', 'vestre'): 'aa',
    ('Ai', 'æ', 'eistre'): 'aa',
    ('saman', 'æ', 'þeim'): 'aa',
    ('voru', 'æ', 'Egiptalande'): 'aa',
    ('vox', 'æ', 'Okrunum'): 'aa',
    ('alner', 'æ', 'þa'): 'aa',
    ('Stolpa', 'æ', 'þremur'): 'aa',
    ('sijn', 'æ', 'mille'): 'aa',
    ('s̄', 'æ', 'DROTTeñ'): 'aa',
    ('vier', 'æ', 'Skip'): 'aa',
    ('hñ', 'æ', ''): 'aa',
    ('leida', 'ä', 'þu'): 'aa',
    ('komed', 'v', 'til'): 'var',
    ('Verollden', 'v', 'skipt'): 'var',
    ('þar', 'v', 'eingenn'): 'var',
    ('giora', 'v', 'þinn'): 'vid',
    ('Zipors', 'v', 'j'): 'var',
    ('sem', 'v', 'son'): 'var',
    ('hñ', 'v', 'lypte'): 'var',
    ('Madꝛ', 'v', 'þar'): 'var',
    ('rijki', 'v', 'nalægt'): 'er',
    ('Johañis', 'v', 'hun'): 'var',
    ('Þad', 'v', 'j'): 'var',
    ('þier', 'v', 'hinumeigeñ'): 'var',
    ('hñ', 'v', 'jnsiglað'): 'var',
    ('Þuiad', 'v', 'er'): 'vier',
    ('eg', 'v^', 'a'): 'var',
    ('Þionustumeñerner', 'z', 'Vatnid'): 'sem',
    ('Peturs', 'z', 'Jesus'): 'sem',
    ('Borded', 'þ', 'mier'): 'fyrir',
    ('', 'Þ', "ß'"): 'þar',
    ('', 'Þ', 'skallt'): 'þu',
    ('geingu', 'þ', 'Pharaonem'): 'fyrir',
    ('staded', 'þ', 'Mose'): 'fyrir',
    ('gack', 'þ', 'Pharaonem'): 'fyrir',
    ('sagde', 'þ', 'Mosen'): 'fyrir',
    ('Aaron', 'þ', 'Pharaonem'): 'fyrir',
    ('þig', 'þ', 'mier'): 'fyrir',
    ('Dyraña', 'þ', 'Samkundu'): 'fyrir',
    ('þui', 'þ', 'DROTTni'): 'fyrir',
    ('geingu', 'þ', 'Mosen'): 'fyrir',
    ('þar', 'þ', 'vera'): 'fyrir',
    ('eins', 'þ', 'ydꝛ'): 'fyrir',
    ('Her', 'þ', 'voru'): 'þar',
    ('Naad', 'þ', 'þijnū'): 'fyrir',
    ('Aasianer', 'þ', 'ollū'): 'fyrir',
    ('Barna', 'þ', 'þeir'): 'þui',
    ('offꝛ', 'þ', 'aß'): 'þar',
    ('bæde', 'þ', 'Israels'): 'fyrir',
    ('mig', 'þ', 'ydar'): 'fyrir',
    ('ganga', 'þ', 'þssu'): 'fyrir',
    ('holped', 'þ', 'DROttiñ'): 'fyrir',
    ('lægiast', 'þ', 'þier'): 'fyrir',
    ('Folke', 'þ', 'oss'): 'fyrir',
    ('Þar', 'þ', 'vilium'): 'fyrir',
    ("vte'", 'þ', 'Dyrunū'): 'fyrir',
    ('er', 'þ', 'kuñgiorer'): 'það',
    ('þar', 'þ', 'slo'): 'þui',
    ('allt', 'þ', 'þr'): 'það',
    ('skulu', 'm̄', 'þuo'): 'menn',
    ('er', 'm̄', 'hann'): 'med',
    ('þu', 'mm', 'lijßsins'): 'mier',
    ('þm̄', 'ð', 'ei'): 'sem',
    ('Hormung', 'ð', 'ydur'): 'sem',
    ('Riettlætesins', 'ð', 'ad'): 'sem',
    ('eige', 'rvm', 'meir'): 'rúm',
    ('Og', "þ'v'", 'eingeñ'): 'þar var',
    ('stendꝛ', "þ'j", 'DROTTins'): 'þar í',
    ('skier', 'þj', 'þa'): 'það í',
    ('þier', 'Þf', 'þaug'): 'þuiad',
    ('Samkundur', 't', 'Verdlaunen'): 'og',
    ('Dag', 't', 'Nott'): 'og',
    ('Gud', 't', 'Fader'): 'og',
    ('Sionernar', 't', 'Openberingar'): 'og',
    ('Þolenmæde', 't', 'Taknū'): 'og',
    ('wt', 't', 'vtgießeñ'): 'og',
    ('Hooraner', 't', 'Blygdunarleijse'): 'og',
    ('a', 'f', 'einũ'): 'af',
    ('bundeñ', 'm', 'huoriū'): 'a',
    ('riettlætan', 'þ', 'mier'): 'fyrir',
    ('wt', 'þ', 'Stadiñ'): 'fyrir',
    ('Hwssins', 'þ', 'þr'): 'þar',
    ('nockud', 'þ', 'aß'): 'þar',
    ('ferdast', 'þ', 'j'): 'þar',
    ('kiemꝛ', 'þ', 'ßra'): 'þar',
    ('gñgꝛ', 'þ', 'ßra'): 'þar',
    ('z', 'þs', 'Folksins'): 'þys',
    ('Land', 'nn', 'til'): 'inn',
    ('oss', 'ñ', 'j'): 'inn',
    ('til', 'þn', 'Solumaña'): 'þeirra',
    ('', 'Ð', 'þui'): 'Med',
    ('ydꝛ', 'e', 'hinu'): 'fyrir',
    ('Brodur', 'M', 'Silßurpeninga'): 'þusund',
    ('', 'E', 'sm̄'): 'enn',
    ('þt', 'Eⁿ', 'Gud'): 'enn',
    ('Sara', 'j', 'þm̄'): 'í',
    ('suelgia', 'J', 'Blod'): 'í',
    ('Þorp', 'j', ''): 'í',
    ('þa', 'j', 'vmskipte'): 'í',
    ('z', "b'", 'ßram̄'): 'ber',
    ('so', "b'", 'ad'): 'bar',
    ('þrar', 'ð', 'stoðug'): 'sem',
    ('þu', 'ð', 'Teikn'): 'fyrir',
    ('þr', 'ð', 'giora'): 'sem',
    ('Eg', 'DR', 'DROTTIN'): '',
    ('til', 'DR', 'DTTiñs'): '',
    ('liet', 'DR', 'DROTTiñ'): '',
    ('Gud', 'ds', 'ydars'): '',
    ('giæfi', 'hñn', 'Auoxt'): 'honum',
    ('sa', 'Lñn', 'klædeñ'): 'Lijn',
    ('til', 'hrs', 'Vertu'): 'hans',
    ('', 'Sd', 'sm̄'): 'So',
    ('oss', 'þn', 'skamt'): 'þann',
    ('Mijn', 'Lg', 'vil'): 'Log',
    ('so', 'ñ', 'ßramāda'): 'inn',
    ('', 'ñ', 'Sem'): 'enn',
    ('', 'L', 'ka'): 'Lijka',
    ('L', 'ka', 'so'): '',
    ('þijns', 'e', 'nara'): 'Þienara',
    ('e', 'nara', 'mz'): '',
    ('sama', 'D', 'va'): 'Dyra',
    ('D', 'va', 'aß'): '',
    ('morg', 'rg', 'þr'): '',
    ('', 'E', 'vil'): '',
    ('', 'u', 'skallt'): 'þu',
}


def _near(w):
    return re.sub(r"[·,.;:?!()…]", "", w)


def _short(core, prev, nxt):
    c = _near(core)
    if c == "G":
        return "Og", True
    r = NEAR41.get((_near(prev), c, _near(nxt)))
    if r is None:
        r = SHORT41.get(c, SHORT41.get(c[:1].lower() + c[1:]) if c not in "DEGKRN" else None)
    if r is not None:
        return (r[:1].upper() + r[1:] if c[:1].isupper() else r), True
    if c in CE41:
        return CE41[c], False
    for a, b in HEAD41:
        if a.search(c):
            r = a.sub(b, c)
            return (r[:1].upper() + r[1:] if c[:1].isupper() else r), False
    return None, False


def _hook(w):
    return re.sub(r"[,.;:?!()\[\]•…·]", "", re.sub(r"[ʼ°^]", "'", w)).lower()


def _word(w, nxt="", prev=""):
    lead = re.match(r"^[(\[]*", w).group(0)
    m = re.match(r"^(.*?)([,.;:?!)\]•…]*)$", w[len(lead):])
    core, tail = m.group(1), m.group(2)
    key = core[:1].lower() + core[1:]
    key = key.replace("ʼ", "'")   # vaʼ / eptʼ are the v' / ept' keys
    # FY20 2026-12-29: the doubt mark · on a sign (sm̄·, hm̄·, þm·) hid it from the table (smm, hmm)
    if key not in WORDS and len(key.replace("·", "")) > 1 and key.replace("·", "") in WORDS:
        key = key.replace("·", "")
    done = False
    if re.search(r"[^\W\d_]", core):
        r41, done = _short(core, prev, nxt)
        if done:
            return r41 + re.sub("[•·]", "", tail)
        if r41:
            core = r41
            key = core[:1].lower() + core[1:]
    if key in WORDS:
        rep = WORDS[key]
        if core[:1].isupper():
            rep = rep[:1].upper() + rep[1:]
        return rep + tail.replace("•", "")
    if key[:2] != "ß'":
        h = _hook(core)
        rep = ENDS_NEXT.get((h, _hook(nxt).rstrip("'"))) or ENDS.get(h)
        if rep:
            return (rep[:1].upper() + rep[1:] if core[:1].isupper() else rep) + tail.replace("•", "")
    if HUOR.search(core):
        core = re.sub(r"rrr", "rr", HUOR.sub(r"\1\2uor", core)); key = core[:1].lower() + core[1:]
    # FY34 2026-12-30: the short sign for «med» at the HEAD of a word (mztaka = medtaka, a mzal = a medal)
    core = re.sub(r"^([Mm])[zʒ](?=[^\W\d_])", r"\1ed", core)
    nasal_n = re.sub(r"[·?]", "", core).lower().translate(_LEVEL) in N_WORDS
    # FY12 2026-12-28: the tailed sign at the HEAD of a word (ß'giefeñ = fyrirgiefenn,
    # ß'lyta = fyrirlyta). ß'sta (Lev 23:40) is the one where it stands for «fyr».
    out = "fyrsta" if key == "ß'sta" else re.sub(r"^ß'(?=\w\w)", "fyrir", key) if key.startswith("ß'") else core
    for a, b in SORTS:
        out = out.replace(a, b)
    # combining macron/tilde on a consonant (hm̄, ßram̄) = doubled letter
    out = re.sub(r"([^\W\d_])[̄̃]",
                 lambda g: g.group(1) * 2 if g.group(1).lower() not in "aeiouy"
                 else g.group(1) + "n", out)
    chars = list(out)
    res = []
    for i, ch in enumerate(chars):
        if ch.lower() in NASAL or ch in NASAL:
            base = NASAL.get(ch.lower(), ch)
            base = base.upper() if ch.isupper() else base
            nxt = chars[i + 1].lower() if i + 1 < len(chars) else ""
            if not nasal_n and (not nxt or nxt in "aeiouyáéíóúæöbpm"):
                res.append(base + "m")
            else:
                res.append(base + "n")
        else:
            res.append(ch)
    out = "".join(c for c in "".join(res) if c not in DROP)
    # u/v are one letter in 1644: initial V before a consonant is U (Vpphafe,
    # vtan, vm); Piper otherwise says «vaf-pavi» (Whisper, 2026-10-21).
    out = re.sub(r"^([Vv])(?=[^aeiouyáéíóúýæöAEIOUY\W])",
                 lambda g: "U" if g.group(1) == "V" else "u", out)
    # i/j likewise: initial j before a consonant is i (jllt = illt, jnn = inn)
    out = re.sub(r"^([Jj])(?=[^aeiouyáéíóúýæöAEIOUY\W])",
                 lambda g: "I" if g.group(1) == "J" else "i", out)
    out = unicodedata.normalize("NFC", re.sub(r"[̀-ͯ]", "", out)) \
        if re.search(r"[̄̃̆̇̌]", out) else out
    return out + tail.replace("•", "")


# FY31 2026-12-29: Piper (espeak) spells or splits a word set in capitals: OG = "o-gje",
# DROTTInn = "drott inn", DROTtins = "d-r-ott ins". After the opening letter such a word is
# lower case for the voice. Names in two parts (BethEl, KiriathArba) keep their capitals.
def _caps(g):
    w = g.group(0)
    if not (re.search(r"[A-ZÁÉÍÓÚÝÞÆÖØÐ]{2}", w) or w[-1].isupper() or w[:8].lower() == "benjamin"):
        return w
    w = w[0] + w[1:].lower()
    w = re.sub(r"(?<=.)v(?![aeiouyáéíóúýæöø])", "u", w)            # GVD, NV, ÞV
    return re.sub(r"(?<=[^aeiouyáéíóúýæöø])j(?![aeiouyáéíóúýæöø])", "i", w)   # DROTTJN, DROTTNJ


# FY32 2026-12-29: a chapter opening whose drawn letter our text leaves open («·G DROTTIn
# sagde»). For the voice only the letter is put back where a blind look at the woodcut and
# the sentence give the same one, or (no picture) only one word fits. The text stays as it is.
OPENINGS = [(re.compile("^" + a), b) for a, b in (
    (r"G medtok\b", "Eg medtok"), (r"G·?(?= )", "Og"), (r"g(?= þeir)", "Og"), (r"[Ee]sse(?=r? )", "Þesse"), (r"Essar\b", "Þessar"),
    (r"Etta\b", "Þetta"), (r"Egar\b", "Þegar"), (r"Viad\b", "Þuiad"), (r"Osua\b", "Josua"), (r"Oses\b", "Moses"),
    (r"Em·?(?= (?:Jabin|Josua|þ ))", "Sem"), (r"Eim(?= halßa)", "Þeim"), (r"[ÆÆæ]r(?= )", "Nær"), (r"Jrn\b", "Eirn"),
    (r"(?:NN|NR|Rn|n)(?= )", "Enn"), (r"Jer\b", "Þier"), (r"Ier\b", "Þier"), (r"Eyre\b", "Heyre"), (r"O(?= )", "So"),
    (r"A(?= hiñ þridie)", "Sa"), (r"A(?= )", "Þa"), (r"Pter\b", "Epter"), (r"ethita", "Hethita"), (r"ũ·(?= suarade)", "Hann"),
    (r"ebaioth", "Nebaioth"), (r"añ(?= vard)", "Hann"), (r"ú(?= hñ)", "Nu"), (r"u(?= skallt)", "Þu"), (r"u(?= þad)", "Nu"),
    (r"skallt(?= ecke)", "Þu skallt"), (r"ú(?= Saal)", "Su"), (r"ñs\b", "Hans"), (r"ñ(?= sier)", "Hann"), (r"ben\b", "Ruben"),
    (r"iñ(?= aattunde)", "Hinn"), (r"obah\b", "Nobah"), (r"iortꝛ", "Hiortur"), (r"Añ(?= sama)", "Þann"), (r"Ar(?= er)", "Þar"),
    (r"ydan\b", "Sydan"), (r"Lutskipte\b", "Hlutskipte"), (r"Lutßall\b", "Hlutfall"), (r"Jñ(?= (?:ßiorde|sioūde))", "Hinn"),
    (r"azar(?=Gadda|Sual)", "Hazar"), (r"umta\b", "Humta"), (r"apharaim", "Hapharaim"), (r"elkath", "Helkath"),
    (r"Aatburdur", "Saa Atburdur"), (r"(?=Þeim (?:sama )?[Tt]ijma|Þeim tuttugasta|Þridia Manade|Þessū sama)", "A "),
    (r"uar(?= þier)", "Huar"), (r"roosinen", "Hroosinen"), (r"un(?= sagde)", "Hun"), (r"sie(?= þad nockud)", "Ef sie"),
    (r"(?=þa ad nu aller|Jericho var|Jsraels Born [ßf]orgripu|þetta er þad|eß ad þier snued|Josua sō Nun)", "Enn "))]


def _opening(v):
    m = re.match(r"[· ]*·[· ]*|(?=G )", v)
    if m:
        for a, b in OPENINGS:
            if a.match(v[m.end():]):
                return a.sub(b, v[m.end():], count=1)
    return v


def spoken(verse):
    v = unicodedata.normalize("NFC", verse)
    v = re.sub(r"\s+", " ", v).strip()
    v = _opening(v)
    # FY8 2026-12-28: a bracket set without a space hid the sign beside it from
    # the word table (Acts 1:2 «vtualid)ß' Heilagañ»). One letter bracketed
    # inside a word (su(n)durskiptur) stays one word.
    v = re.sub(r"(?<=\w)\(([a-z])\)(?=\w)", r"\1", v)
    v = re.sub(r"(?<=[^\s(])\((?=\w)", " (", v)
    v = re.sub(r"\)(?=\w)", ") ", v)
    # FY29: hu' = huar (where, why) in two places, all others are huor (who, each)
    v = re.sub(r"(eige hu)'(?= hñ meige)|(Ordsokeñ hu)'(?= ·)", lambda g: (g.group(1) or g.group(2)) + "ar", v)
    # FY32 2026-12-29 (review CX1): the name of the Lord set in capitals, printed apart, run
    # together with its neighbour, or with IJ; IVda = Juda. For the voice only.
    v = re.sub(r"\bDR (?=DROTT)", "", v)
    v = re.sub(r"\bDR DTT", "DROTT", v)
    v = re.sub(r"\bDR[ ·](?=O?TT?[IiEN])", "DR", v)
    v = re.sub(r"\bDRTIN\b", "DROTTIN", v)
    v = re.sub(r"\bDROT ?· ?(?=eñ|ne\b)", "DROTT", v)
    v = re.sub(r"\bDROTT·ñ", "DROTTiñ", v)
    v = re.sub(r"\bDRO·(?=Tins)", "DROT", v)
    v = re.sub(r"\b(DRO|DROT|DROTT)[ .·](?=T|t|[IiJ][nNñ]|ni\b)", r"\1", v)
    v = re.sub(r"\bGu ds\b", "Guds", v).replace("Gu, de.", "Gude.").replace("Gu· einunum", "Greinunum")
    v = re.sub(r"\bDROTTIJN(S?)\b", r"DROTTIN\1", v)
    v = re.sub(r"\bnuDROTT", "nu DROTT", v)
    v = re.sub(r"\b(DROTTI(?:ñ|nn))(?=ydar\b)", r"\1 ", v)
    v = re.sub(r"\b[IJ]Vda", "Juda", v)
    raw = v.split(" ")
    words = [_word(w, raw[i + 1] if i + 1 < len(raw) else "", raw[i - 1] if i else "") for i, w in enumerate(raw)]
    # hñ after a dative preposition is «honum» (John 1:4 «J hñ var Lifid» =
    # Í honum var lífið). A heuristic: an ear question, not a ruling.
    for i in range(1, len(words)):
        if words[i] in ("hann", "Hann") and words[i - 1].lower() in DATIVE:
            words[i] = "honum"
    # FY29: a morgū = a morgun (morning); morgū Blindum = morgum (many)
    for i, w in enumerate(raw):
        if re.sub(r"\W", "", w).lower().translate(_LEVEL) == "morgū" and i \
                and re.sub(r"\W", "", raw[i - 1]).lower() in ("a", "aa", "á", "huorn", "eda", "edꝛ", "edur", "eñ") \
                and not re.match(r"morgū ærū", " ".join(raw[i:i + 2])):
            words[i] = re.sub("m(?=\\W*$)", "n", words[i])
    return re.sub(r"[^\W\d_]{2,}", _caps, re.sub(r"\s+", " ", " ".join(w for w in words if w)).strip())


def _nt():
    b = json.loads(ASSET.read_text(encoding="utf-8"))
    # Every book that holds verses (Genesis ships since s46), not just the NT.
    return b, [i for i, bk in enumerate(b)
               if any(v.strip() for ch in bk["chapters"] for v in ch)]


VOWEL = set("aeiouyáéíóúýæöAEIOUYÁÉÍÓÚÝÆÖ")


def residue():
    """⚠ Two classes, both counted: a surviving MARK, and a VOWEL-LESS word
    (sm, hñm, jñ - a bar the transcription lost leaves no mark at all, so
    the mark test alone passed 2,406 of them on 2026-10-21)."""
    b, nt = _nt()
    from collections import Counter
    left, nwords, nverses = Counter(), 0, 0
    for bi in nt:
        for ch in b[bi]["chapters"]:
            for v in ch:
                if not v.strip():
                    continue
                nverses += 1
                for w in spoken(v).split():
                    nwords += 1
                    core = re.sub(r"[^\w]", "", w)
                    if MARK.search(w) or (core and not set(core) & VOWEL):
                        left[w] += 1
    tot = sum(left.values())
    print(f"{len(nt)} books: {nverses} verses, {nwords} spoken words; {tot} words "
          f"({len(left)} distinct) carry a mark or no vowel "
          f"({100 * tot / max(nwords, 1):.2f} %)")
    for w, n in left.most_common(60):
        print(f"  {n:5d}  {w}")
    return 0 if nverses else 2


def selftest():
    cases = [
        ("I Vpphafe var Ord, og þad Ord var hia Gude, z Orded var Gud.",
         "I Upphafe var Ord, og þad Ord var hia Gude, og Orded var Gud."),
        ("Aller Hluter eru. ß þ giorder", "Aller Hluter eru. fyrir það giorder"),
        ("hñ gaf þm̄ Magt", "hann gaf þeim Magt"),
        ("z ß' Gude, ßyrer", "og fyrir Gude, fyrer"),
        ("(huoria hñ hafde vtualid)ß' Anda", "huoria hann hafde utualid) fyrir Anda"),
        ("ydur)s̄ su(n)durskiptur yß' þijn", "ydur) sem sundurskiptur yfer þín"),
        ("ß'giefeñ, ß'lyta ß'sta", "fyrirgiefenn, fyrirlyta fyrsta"),
        ("yß' horß' ß'", "yfer horf fyrir"),
        ("sm̄· hm̄·, þm· vard", "sem honum, þeim vard"),
        ("ollū Bornū", "ollum Bornum"),
        ("so ē Saude", "so sem Saude"),
        ("Gydingalāds", "Gydingalands"),
        ("Fad° miñ, vi' hoßum, trued mi' ecke", "Fader minn, vier hofum, trued mier ecke"),
        ("Þʼ voru þr' til þra, sagde hu' sa", "Þar voru þeir til þeirra, sagde huor sa"),
        ("Eñ þu mūt siae, hū mū elska siñ Sō, a Morgū, morgū Bornū", "Enn þu munt siae, hun mun elska sinn Son, a Morgun, morgum Bornum"),
        ("Hu' hñ hu'iū hu't hu'neñ einhu'stad° hu're Huʳ hu' mz", "Huor hann huorium huort huornenn einhuorstadar huorre Huor huar með"),
        ("hefꝛ eige hu' hñ meige", "hefur eige huar hann meige"),
        ("v^r fram'r· ß' þþ.", "var framar fyrir þþ."),
        ("I Vpphafe vtan vm Vin", "I Upphafe utan um Vin"),
        ("OG DROTTInn, ÞAr DROttne ÞV BethEl", "Og Drottinn, Þar Drottne Þu BethEl"),
        ("DROTTNJ sagde BenJamin", "Drottni sagde Benjamin"),
    ]
    bad = 0
    for src, want in cases:
        got = spoken(src)
        ok = got == want
        bad += not ok
        print(("ok  " if ok else "BAD ") + repr(got) + ("" if ok else f" != {want!r}"))
    # known-bad control: a raw verse must FAIL the residue mark test
    raw_marked = bool(MARK.search("hñ gaf þm̄"))
    print(("ok  " if raw_marked else "BAD ") + "control: raw abbreviations are seen by MARK")
    bad += not raw_marked
    return 1 if bad else 0


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--residue", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--verse", nargs=3, type=int)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.verse:
        b, _ = _nt()
        bi, ci, vi = a.verse
        v = b[bi]["chapters"][ci][vi]
        print(v)
        print(spoken(v))
        return 0
    return residue()


if __name__ == "__main__":
    sys.exit(main())
