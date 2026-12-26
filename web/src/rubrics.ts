// Rubrics and front matter: the same channel, the same files and the same
// rules as Android's Rubrics.kt. Apparatus the print carries outside the verse
// text - the Clementine Vulgate's Canticum speakers, acrostic letters and
// Prologus lines (vul), Zohrab's Ezekiel section rubrics (zoh), the Bakar's
// lection marks, kathisma headings and colophons (bak), and the Sirach
// prologues of the KJV 1611 (kjv) and Ali Bey 1665 (kie), which stand above
// Sirach 1:1 and are never a chapter of their own.
//
// The files are app/src/main/assets/rubrics_<id>.json, copied byte for byte
// to data/ by tools/build_web_data.py --aux. Keys are in each translation's
// OWN numbering: book 0-based, chapter and verse 1-based.
//
// Pure: no fetch, no DOM. rubrics.test.ts runs it against the real files.

/** Translation id -> its rubric file. Mirrors Rubrics.kt FILES; add a line
 *  there AND here to ship more (rubrics.test.ts checks the two agree). */
export const RUBRIC_FILES: Record<string, string> = {
  vul: "rubrics_vul.json",
  zoh: "rubrics_zoh.json",
  bak: "rubrics_bak.json",
  kjv: "rubrics_kjv.json",
  kie: "rubrics_kie.json",
  rv: "rubrics_rv.json",
};

/** A label longer than this is prose (a prologue), not a rubric label
 *  (Rubrics.LONG). Counted in UTF-16 units, as Kotlin's String.length. */
export const LONG = 120;

/** "book:chapter:verse" -> labels opening that verse; ">book:chapter:verse"
 *  -> labels after it; ">book:chapter:end" -> after the chapter's last verse. */
export type RubricData = Record<string, string[]>;

interface BakarRow {
  book: number;
  chapter: number;
  verse: number;
  text: string;
}

/** Parse one rubric file as Rubrics.kt does: an array is the Bakar's row
 *  list ({book, chapter 0-based, verse, kind, text}), an object is keyed
 *  {"b:c:v": [[offset, label], ...]}. Throws on any other shape - a file that
 *  cannot be read must not look like a file with no rubrics. */
export function parseRubrics(raw: unknown): RubricData {
  const out: RubricData = {};
  const add = (k: string, t: string) => (out[k] ??= []).push(t);
  if (Array.isArray(raw)) {
    for (const r of raw as BakarRow[]) {
      if (typeof r?.book !== "number" || typeof r.chapter !== "number" || typeof r.verse !== "number" || typeof r.text !== "string") {
        throw new Error("rubric row malformed: " + JSON.stringify(r));
      }
      const bc = String(r.book) + ":" + String(r.chapter + 1);
      // The print sets these BETWEEN verses: verse 0 = before verse 1,
      // -1 = after the chapter's last verse, N = after verse N.
      add(r.verse === 0 ? bc + ":1" : r.verse === -1 ? ">" + bc + ":end" : ">" + bc + ":" + String(r.verse), r.text);
    }
    return out;
  }
  if (raw === null || typeof raw !== "object") throw new Error("rubric file is neither an array nor an object");
  for (const [k, v] of Object.entries(raw as Record<string, unknown>)) {
    if (!Array.isArray(v)) throw new Error("rubric " + k + ": not a list");
    for (const e of v) {
      if (!Array.isArray(e) || typeof e[0] !== "number" || typeof e[1] !== "string") throw new Error("rubric " + k + ": entry malformed");
      add(k, e[1]);
    }
  }
  return out;
}

const key = (book: number, c: number, v: number) => String(book) + ":" + String(c) + ":" + String(v);

/** Labels opening this verse, in text order; null when none. */
export function labelsAt(d: RubricData | null | undefined, book: number, c: number, v: number): string[] | null {
  const l = d?.[key(book, c, v)];
  return l === undefined || l.length === 0 ? null : l;
}

/** Labels printed after this verse (and after the chapter's end when `last`);
 *  null when none. */
export function afterAt(d: RubricData | null | undefined, book: number, c: number, v: number, last: boolean): string[] | null {
  if (d == null) return null;
  const here = d[">" + key(book, c, v)] ?? [];
  const end = last ? (d[">" + String(book) + ":" + String(c) + ":end"] ?? []) : [];
  const all = [...here, ...end];
  return all.length === 0 ? null : all;
}

/** True when a verse's labels are front matter (any row is prose): then
 *  short rows are headings and long rows are paragraphs in the reading font.
 *  Otherwise they are small labels joined on one line. */
export function isFrontMatter(labels: string[]): boolean {
  return labels.some((t) => t.length > LONG);
}
