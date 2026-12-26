// Behaviour check for rubrics.ts against the REAL shipped files.
// Run: node --experimental-strip-types src/rubrics.test.ts   (node 24 on this box)
// Known-bad control: HEXAPLA_RUBRICS_BAD=1 drops kie from the file list and
// must FAIL. Exit 0 all pass, 1 any fail.
import { readFileSync } from "node:fs";
import { LONG, RUBRIC_FILES, afterAt, isFrontMatter, labelsAt, parseRubrics } from "./rubrics.ts";

const BAD = process.env.HEXAPLA_RUBRICS_BAD === "1";
const files: Record<string, string> = { ...RUBRIC_FILES };
if (BAD) delete files.kie;
let bad = 0;
const eq = (label: string, got: unknown, want: unknown): void => {
  const g = JSON.stringify(got), w = JSON.stringify(want);
  if (g !== w) bad++;
  console.log((g === w ? "ok   " : "FAIL ") + label + (g === w ? "" : "  got " + g + " want " + w));
};
const assets = new URL("../../app/src/main/assets/", import.meta.url);
const load = (id: string) => {
  const f = files[id];
  return f === undefined ? null : parseRubrics(JSON.parse(readFileSync(new URL(f, assets), "utf8")));
};

// The web list is Android's list: parse Rubrics.kt FILES, compare both ways.
const kt = readFileSync(new URL("../../app/src/main/java/com/aleks/hexapla/Rubrics.kt", import.meta.url), "utf8");
const ktFiles = Object.fromEntries([...kt.matchAll(/"(\w+)" to "(rubrics_\w+\.json)"/g)].map((m) => [m[1], m[2]]));
eq("web list == Rubrics.kt FILES", Object.entries(files).sort(), Object.entries(ktFiles).sort());
eq("Rubrics.kt FILES parsed (not an empty match)", Object.keys(ktFiles).length >= 5, true);

// Every file parses, and holds at least one row.
for (const id of Object.keys(ktFiles)) {
  const d = load(id);
  eq(id + ": parses with rows", d !== null && Object.keys(d).length > 0, true);
}

// Sirach (slot 71) 1:1 carries front matter in both columns: heading + prose.
for (const id of ["kjv", "kie", "rv"]) {
  const l = labelsAt(load(id), 71, 1, 1);
  eq(id + " Sir 1:1 has the prologues", l !== null && l.length >= 2, true);
  eq(id + " Sir 1:1 is front matter", l !== null && isFrontMatter(l), true);
  eq(id + " Sir 1:2 has none", labelsAt(load(id), 71, 1, 2), null);
  eq(id + " Genesis 1:1 has none", labelsAt(load(id), 0, 1, 1), null);
}
// kjv: heading + prose per prologue; kie (Ali Bey): two prose paragraphs, no heading.
eq("kjv Sir 1:1 opens with a heading row", (labelsAt(load("kjv"), 71, 1, 1)?.[0].length ?? 999) <= LONG, true);
eq("kie Sir 1:1 is two prose rows", labelsAt(load("kie"), 71, 1, 1)?.map((t) => t.length > LONG), [true, true]);
eq("kjv prologue heading as built", labelsAt(load("kjv"), 71, 1, 1)?.[0], "A Prologue made by an uncertain Author");
// rv (Reina 1569): his title, then one paragraph with the spelling of the print; long s and line breaks gone.
const rv = labelsAt(load("rv"), 71, 1, 1) ?? [];
eq("rv Sir 1:1 is a heading and one prose row", rv.map((t) => t.length > LONG), [false, true]);
eq("rv preface title as printed", rv[0], "PREFACION DEL PRIMER TRADVTOR DEL LIBRO.");
eq("rv preface begins and ends as printed", [rv[1].slice(0, 41), rv[1].slice(-47)], ["MVchas y grandes cosas hansido enseñadas ", "conformando sus costumbres con la (diuina) Ley."]);
eq("rv preface keeps the printed abbreviation", rv[1].includes("tãbien à los estraños"), true);
eq("rv preface: no transcription sign left", /[ſ¬|#\[\]]|- | ,/.test(rv.join(" ")), false);
eq("a translation with no file has none", labelsAt(load("lut"), 71, 1, 1), null);

// Vulgate labels are labels, not front matter (Ps 118 Aleph).
const vul = labelsAt(load("vul"), 18, 118, 1);
eq("vul Ps 118:1 has a label", vul !== null, true);
eq("vul Ps 118:1 is not front matter", vul !== null && !isFrontMatter(vul), true);

// The Bakar's row shape: verse -1 is after the chapter's last verse only.
const bakRaw = JSON.parse(readFileSync(new URL("rubrics_bak.json", assets), "utf8")) as { book: number; chapter: number; verse: number; text: string }[];
const colo = bakRaw.find((r) => r.verse === -1)!;
const bak = load("bak");
eq("bak colophon after the last verse", afterAt(bak, colo.book, colo.chapter + 1, 999, true)?.includes(colo.text), true);
eq("bak colophon not after another verse", afterAt(bak, colo.book, colo.chapter + 1, 999, false), null);
eq("bak: every row lands somewhere", Object.values(bak ?? {}).reduce((n, l) => n + l.length, 0), bakRaw.length);

// A malformed file throws; it must not read as "no rubrics".
let threw = false;
try {
  parseRubrics({ "1:1:1": [["x", 0]] });
} catch {
  threw = true;
}
eq("malformed file throws", threw, true);

process.exit(bad ? 1 : 0);
