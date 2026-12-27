// Behaviour check for versemap.ts / parallel.ts / text.ts against the REAL
// app assets (not fixtures): the versemap and two real books.
// Run: node --experimental-strip-types src/parallel.test.ts   (from web/)
// Exit 0 all pass, 1 any fail. No test runner, no dependency.
import { readFileSync } from "node:fs";
import { chapterRows, type Row } from "./parallel.ts";
import { chapterRows2 } from "./parallel_legacy.test-ref.ts";
import { fromKjv, hasPairs, positions, toKjv, type VerseMapData } from "./versemap.ts";
import { directionOf, dropCapEnd, opensChapter, woodcutCapEnd } from "./text.ts";

const ASSETS = new URL("../../app/src/main/assets/", import.meta.url);
const vm = JSON.parse(readFileSync(new URL("versemap.json", ASSETS), "utf8")) as VerseMapData;

// The build strips margin notes; the raw asset still has them, and these
// checks are about structure, not text, so the raw chapters are enough.
function book(file: string, i: number): string[][] {
  const d = JSON.parse(readFileSync(new URL("bibles/" + file, ASSETS), "utf8"));
  return (Array.isArray(d) ? d[i] : d.books[i]).chapters as string[][];
}

let bad = 0;
function eq(label: string, got: unknown, want: unknown): void {
  const g = JSON.stringify(got);
  const w = JSON.stringify(want);
  if (g !== w) bad += 1;
  console.log((g === w ? "ok   " : "FAIL ") + label + (g === w ? "" : "  got " + g + " want " + w));
}

const LUKE = 41;
const kjvLuke = book("en_kjv.json", LUKE);
const meiLuke = book("ja_meiji.json", LUKE);

// The map row itself (asserted by the P0.5 canvas too).
eq("mei omits KJV Luke 17:36", fromKjv(vm, "mei", LUKE, 17, 36), []);
eq("mei 17:36 is KJV 17:37", toKjv(vm, "mei", LUKE, 17, 36), { c: 17, v: 37 });
eq("kjv is identity", fromKjv(vm, "kjv", LUKE, 17, 36), [{ c: 17, v: 36 }]);

function brief(rows: Row[]): string[] {
  return rows.map((r) => {
    const a = r.a.kind === "gap" ? "-" : r.a.refs.map((x) => x.v).join("+");
    const o = r.others.map((s) => (s.kind === "gap" ? "|-" : "|" + s.refs.map((x) => x.v).join("+"))).join("");
    return a + o;
  });
}

// KJV driving, Meiji beside: KJV 36 has a gap on the right, 37 pairs with mei 36.
const kb = brief(chapterRows(vm, LUKE, "kjv", 17, kjvLuke, [{ id: "mei", book: meiLuke }]));
eq("KJV||mei rows", kb.length, 37);
eq("KJV||mei 35..37", kb.slice(34), ["35|35", "36|-", "37|36"]);

// Meiji driving, KJV beside: the KJV verse Meiji lacks must still appear.
const mb = brief(chapterRows(vm, LUKE, "mei", 17, meiLuke, [{ id: "kjv", book: kjvLuke }]));
eq("mei||KJV rows", mb.length, 37);
eq("mei||KJV 35..37", mb.slice(34), ["35|35", "-|36", "36|37"]);

// Single column: no inserted rows, one row per verse.
eq("mei alone rows", chapterRows(vm, LUKE, "mei", 17, meiLuke, []).length, 36);

// Every non-blank B verse of the chapter is shown (KJV||mei, whole Luke).
// Meiji keeps four BLANK slots in Luke where it merges two KJV verses; those
// are not verses and must not count as lost.
let lost = 0;
for (let c = 1; c <= kjvLuke.length; c++) {
  const seen = new Set<string>();
  for (const r of chapterRows(vm, LUKE, "kjv", c, kjvLuke, [{ id: "mei", book: meiLuke }])) {
    const b = r.others[0];
    if (b?.kind === "text") for (const x of b.refs) seen.add(String(x.c) + ":" + String(x.v));
  }
  for (let v = 1; v <= (meiLuke[c - 1]?.length ?? 0); v++) if (meiLuke[c - 1][v - 1].trim() !== "" && !seen.has(String(c) + ":" + String(v))) lost += 1;
}
eq("Luke: no Meiji verse lost beside the KJV", lost, 0);

eq("dir fa", directionOf("«خدا» God"), "rtl");
eq("dir en", directionOf("1 In the beginning"), "ltr");
eq("dir none", directionOf("12 — ."), null);
eq("dropcap plain", dropCapEnd("In the beginning"), 1);
eq("dropcap quote", dropCapEnd("“And"), 2);
eq("dropcap cjk none", dropCapEnd("太初に"), -1);
eq("dropcap one letter none", dropCapEnd("O"), -1);
eq("dropcap combining", dropCapEnd("Ábc"), 2);
eq("woodcut unread initial", woodcutCapEnd("·Ar var"), 1);
eq("woodcut unread initial word", woodcutCapEnd("· þm̄ Dogū"), 2);
eq("woodcut two unread", woodcutCapEnd("··n Paull"), 1);
eq("woodcut letter", woodcutCapEnd("Nu þa"), 1);
eq("woodcut dot only none", woodcutCapEnd("· "), -1);

// A drop cap opens the chapter ON SCREEN (owner 2026-09-29: a capital on
// Jonah 1:17 beside the Synodal). Synodal Jonah 2:1 = KJV 1:17 sits on row 17
// of KJV Jonah 1; its own verse number 1 used to be enough for a cap.
const JONAH = 31;
const jonahRows = chapterRows(vm, JONAH, "kjv", 1, book("en_kjv.json", JONAH), [{ id: "syn", book: book("ru_synodal.json", JONAH) }]);
function capsIn(rows: Row[], rule: (r: { c: number; v: number }) => boolean): number {
  let n = 0;
  for (const row of rows) for (const s of [row.a, ...row.others]) if (s.kind === "text" && s.refs.length > 0 && rule(s.refs[0])) n += 1;
  return n;
}
eq("control: old rule (own v1) caps Jonah 1 three times", capsIn(jonahRows, (r) => r.v === 1), 3);
eq("Jonah 1 beside Synodal: caps only on row 1 (both columns)", capsIn(jonahRows, (r) => opensChapter(r, 1)), 2);

// ---- N columns ------------------------------------------------------------
// With ONE other translation the N-column rows must be exactly the rows the
// two-column reader shipped with (frozen copy), for every chapter of every
// book, both directions, on pairs whose maps differ most from the KJV.
const FILES: Record<string, string> = { kjv: "en_kjv.json", mei: "ja_meiji.json", syn: "ru_synodal.json", wlc: "he_wlc.json", vul: "la_vulgata.json", lut: "de_luther.json" };
function allBooks(file: string): string[][][] {
  const d = JSON.parse(readFileSync(new URL("bibles/" + file, ASSETS), "utf8"));
  return (Array.isArray(d) ? d : d.books).map((b: { chapters: string[][] }) => b.chapters);
}
const BOOKS: Record<string, string[][][]> = {};
for (const [id, f] of Object.entries(FILES)) BOOKS[id] = allBooks(f);
function asTwo(rows: Row[]): string {
  return JSON.stringify(rows.map((r) => ({ key: r.key, a: r.a, b: r.others.length === 0 ? null : r.others[0], kjv: r.kjv })));
}
let compared = 0;
let differ = 0;
let paired = 0;
for (const [a, b] of [["kjv", "mei"], ["mei", "kjv"], ["kjv", "syn"], ["syn", "kjv"], ["wlc", "vul"], ["syn", "lut"]]) {
  const A = BOOKS[a];
  const B = BOOKS[b];
  for (let bk = 0; bk < Math.min(A.length, B.length); bk++) {
    for (let c = 1; c <= A[bk].length; c++) {
      if (hasPairs(vm, b, bk)) { paired += 1; continue; } // Luther's apocrypha: pair tables, which the frozen copy does not know
      compared += 1;
      const want = JSON.stringify(chapterRows2(vm, bk, a, c, A[bk], b, B[bk]));
      if (asTwo(chapterRows(vm, bk, a, c, A[bk], [{ id: b, book: B[bk] }])) !== want) differ += 1;
    }
  }
}
eq("only Luther's apocrypha left out of that comparison", [paired > 0, paired < 160, hasPairs(vm, "lut", 65)], [true, true, false]);
eq("two columns == frozen reference (" + String(compared) + " chapters)", differ, 0);
eq("alone == frozen reference, Psalms (syn)", asTwo(chapterRows(vm, 18, "syn", 23, BOOKS.syn[18], [])), JSON.stringify(chapterRows2(vm, 18, "syn", 23, BOOKS.syn[18], null, null)));

// Six columns: no verse of ANY column is lost, over whole books whose maps
// disagree (Psalms: Hebrew/Latin/Russian numbering; Luke: Meiji's merges).
const SIX = ["mei", "syn", "wlc", "vul", "lut"];
let lost6 = 0;
let rows6 = 0;
for (const bk of [18, 41, 44]) {
  const others = SIX.filter((id) => BOOKS[id][bk] !== undefined).map((id) => ({ id, book: BOOKS[id][bk] }));
  const seen = others.map(() => new Set<string>());
  for (let c = 1; c <= BOOKS.kjv[bk].length; c++) {
    for (const r of chapterRows(vm, bk, "kjv", c, BOOKS.kjv[bk], others)) {
      rows6 += 1;
      if (r.others.length !== others.length) lost6 += 1000;
      r.others.forEach((s, i) => s.kind === "text" && s.refs.forEach((x) => seen[i].add(String(x.c) + ":" + String(x.v))));
    }
  }
  // A verse of another translation counts as lost only if it has text and its
  // KJV home is a chapter of this book (a verse mapped outside the book is not
  // this book's to show).
  others.forEach((o, i) => {
    o.book.forEach((ch, ci) => ch.forEach((t, vi) => {
      if (t.trim() !== "" && !seen[i].has(String(ci + 1) + ":" + String(vi + 1))) {
        const k = toKjv(vm, o.id, bk, ci + 1, vi + 1);
        if (k.c >= 1 && k.c <= BOOKS.kjv[bk].length) { lost6 += 1; if (process.env.HEXAPLA_SHOW_LOST === "1") console.log("  lost", o.id, bk, ci + 1, vi + 1, "->kjv", k.c, k.v); }
      }
    }));
  });
}
eq("six columns (KJV + 5), Psalms/Luke/Acts: no verse lost in any column (" + String(rows6) + " rows)", lost6, 0);

// ---- Reina's apocrypha (rv), paired by its own tables, not through the KJV ----
// Every partner, every chapter, either one driving: no verse of either column is lost, the two sides of a
// row are the pair table's, and no row stands twice. (The pairs themselves: tools/check_es_apoc_versemap.py.)
const PARTNERS: Record<string, string> = { kjv: "en_kjv.json", vul: "la_vulgata.json", wyc: "enm_wycliffe.json", csl: "cu_elizabeth.json", syn: "ru_synodal.json", glk: "lv_gluck.json", zoh: "hy_zohrab.json", bak: "ka_bakar.json", kxii: "sv_karlxii.json", kie: "tr_kieffer.json" };
const RV = allBooks("es_rv.json");
const nonBlank = (b: string[][] | undefined) => (b ?? []).flatMap((ch, c) => ch.flatMap((t, v) => (t.trim() === "" ? [] : [String(c + 1) + ":" + String(v + 1)])));
let lostRv = 0, wrongRv = 0, keyRv = 0, rowsRv = 0;
// Luther's apocrypha (lut) has tables of the same kind (tools/check_lut_apoc_versemap.py): the same test.
for (const [pv, PV] of [["rv", RV], ["lut", BOOKS.lut]] as const) for (const [id, f] of Object.entries(PARTNERS)) {
  const X = allBooks(f);
  for (let bk = 66; bk < Math.min(82, X.length); bk++) {
    if (nonBlank(X[bk]).length === 0 || nonBlank(PV[bk]).length === 0) continue;
    for (const [aId, A, bId, B] of [[pv, PV[bk], id, X[bk]], [id, X[bk], pv, PV[bk]]] as const) {
      const seenA = new Set<string>(), seenB = new Set<string>();
      for (let c = 1; c <= A.length; c++) {
        const rs = chapterRows(vm, bk, aId, c, A, [{ id: bId, book: B }]);
        if (new Set(rs.map((r) => r.key)).size !== rs.length) keyRv += 1;
        for (const r of rs) {
          rowsRv += 1;
          const a = r.a.kind === "text" ? r.a.refs : [];
          const b = r.others[0].kind === "text" ? r.others[0].refs : [];
          a.forEach((x) => seenA.add(String(x.c) + ":" + String(x.v)));
          b.forEach((x) => seenB.add(String(x.c) + ":" + String(x.v)));
          const want = a.flatMap((x) => positions(vm, aId, bId, bk, x.c, x.v)).map((x) => String(x.c) + ":" + String(x.v));
          if (a.length > 0 && b.some((x) => !want.includes(String(x.c) + ":" + String(x.v)))) wrongRv += 1;
        }
      }
      lostRv += nonBlank(A).filter((k) => !seenA.has(k)).length;
      // A whole chapter only one of them has is not shown under a chapter of the other.
      const chaptersOnlyB = new Set(B.map((_, i) => i + 1).filter((c) => !B[c - 1].some((_, v) => positions(vm, bId, aId, bk, c, v + 1).length > 0)));
      const lostB = nonBlank(B).filter((k) => !seenB.has(k) && !chaptersOnlyB.has(Number(k.split(":")[0])));
      if (lostB.length > 0 && process.env.HEXAPLA_SHOW_LOST === "1") console.log("  lost", aId, bId, bk, lostB.slice(0, 9));
      lostRv += lostB.length;
    }
  }
}
eq("rv apocrypha beside ten others, both ways (" + String(rowsRv) + " rows): no verse lost", lostRv, 0);
eq("rv apocrypha: every row holds what the pair table says", wrongRv, 0);
eq("rv apocrypha: row keys unique", keyRv, 0);
const TOB = 68;
// Tobit 1: Reina has the Vulgate's 25 verses, the KJV 22 other ones.
eq("rv Tobit 1 beside vul: verse for verse", brief(chapterRows(vm, TOB, "rv", 1, RV[TOB], [{ id: "vul", book: BOOKS.vul[TOB] }])), RV[TOB][0].map((_, i) => String(i + 1) + "|" + String(i + 1)));
eq("rv alone: one row per verse", RV.slice(66).every((b, i) => b.every((ch, c) => chapterRows(vm, 66 + i, "rv", c + 1, b, []).length === ch.filter((t) => t.trim() !== "").length)), true);
eq("rv Tobit 1:25 -> KJV 1:22 and back", [positions(vm, "rv", "kjv", TOB, 1, 25), positions(vm, "kjv", "rv", TOB, 1, 22)], [[{ c: 1, v: 22 }], positions(vm, "kjv", "rv", TOB, 1, 22)]);
eq("control: without the pair table rv Tobit 1 beside vul goes wrong", (() => {
  const { ["pair:rv:vul"]: _, ...without } = vm;
  return JSON.stringify(brief(chapterRows(without, TOB, "rv", 1, RV[TOB], [{ id: "vul", book: BOOKS.vul[TOB] }]))) === JSON.stringify(RV[TOB][0].map((__, i) => String(i + 1) + "|" + String(i + 1)));
})(), false);

// Known-bad control: pairing without the other-translation overlap test (the
// block rule) must diverge from the frozen reference somewhere.
if (process.env.HEXAPLA_PARALLEL_BAD === "2") {
  let div = 0;
  for (let c = 1; c <= BOOKS.syn[18].length; c++) {
    const legacy = chapterRows2(vm, 18, "syn", c, BOOKS.syn[18], "kjv", BOOKS.kjv[18]).length;
    const noBlocks = BOOKS.syn[18][c - 1].length + 0; // one row per verse: what a missing block rule gives
    if (legacy !== noBlocks) div += 1;
  }
  eq("CONTROL (must fail): no block rule matches the reference on Psalms", div, 0);
}

// Known-bad control: a map that forgets omissions must FAIL the lost-verse check.
if (process.env.HEXAPLA_PARALLEL_BAD === "1") {
  const broken: VerseMapData = JSON.parse(JSON.stringify(vm));
  broken.mei[String(LUKE)] = broken.mei[String(LUKE)].filter((r) => !(r[0] === 17 && r[1] === 36));
  eq("CONTROL (must fail): broken map keeps 17:36 gap", brief(chapterRows(broken, LUKE, "kjv", 17, kjvLuke, [{ id: "mei", book: meiLuke }])).slice(34), ["35|35", "36|-", "37|36"]);
}

console.log(bad === 0 ? "all passed" : String(bad) + " FAILED");
process.exit(bad === 0 ? 0 : 1);
