// Data access for the built `data/` tree. `fetch` + parse, nothing else:
// no IndexedDB, no service worker, no offline logic — those are P4
// (WEB_APP_PLAN.md § 3) and do not belong in the scaffold.
//
// All URLs are relative to `import.meta.env.BASE_URL`, which Vite fills in
// from `base` in vite.config.ts ("/"). Hard-coding a path here
// instead would work under `npm run dev` and 404 on Pages.

import type { Book, BooksIndex, Manifest } from "./types";
import type { VerseMapData } from "./versemap";
import type { GenIndex, LibriVoxIndex } from "./audio";
import type { RawLexicon } from "./strongs";
import { parseRubrics, RUBRIC_FILES, type RubricData } from "./rubrics";

/** A failed fetch or an unparseable payload. Carries the HTTP status so the
 *  caller can tell a 404 (no such translation) from a 500 (broken deploy). */
export class DataError extends Error {
  readonly url: string;
  readonly status: number;

  constructor(url: string, status: number, message: string) {
    super(message);
    this.name = "DataError";
    this.url = url;
    this.status = status;
  }
}

// Keyed by absolute URL, so two translations with a same-named book file do
// not collide. Values are promises, not resolved data: two components asking
// for the manifest at first paint share one request, not two.
const cache = new Map<string, Promise<unknown>>();

// The deploy puts the app at <site>/app/ and the data at <site>/data/ — a
// SIBLING of the app, not inside it (.github/workflows/pages.yml). So every
// "data/..." path resolves one level above BASE_URL. The scaffold resolved it
// inside, and /Hexapla/app/data/manifest.json was a live 404 on 2026-09-24.
function url(path: string): string {
  const base = import.meta.env.BASE_URL;
  const app = base.endsWith("/") ? base : base + "/";
  return app.replace(/[^/]+\/$/, "") + path;
}

async function fetchJson<T>(path: string): Promise<T> {
  const href = url(path);
  const hit = cache.get(href);
  if (hit !== undefined) return hit as Promise<T>;
  const pending = (async (): Promise<T> => {
    const res = await fetch(href);
    if (!res.ok) {
      throw new DataError(href, res.status, "fetch " + href + " failed: HTTP " + String(res.status));
    }
    return (await res.json()) as T;
  })();
  cache.set(href, pending);
  // A failed load must not be cached as a permanent failure — the reader may
  // be offline for a second and come back.
  pending.catch(() => cache.delete(href));
  return pending;
}

/** `data/manifest.json` — the translation list and the licence credit text. */
export function loadManifest(): Promise<Manifest> {
  return fetchJson<Manifest>("data/manifest.json");
}

/** `data/<id>/books.json` — book names and per-chapter verse counts. */
export function loadBooksIndex(translation: string): Promise<BooksIndex> {
  return fetchJson<BooksIndex>("data/" + translation + "/books.json");
}

/** `data/<id>/<bookIndex>.json` — one book. `bookIndex` is 0-based. */
export function loadBook(translation: string, bookIndex: number): Promise<Book> {
  return fetchJson<Book>("data/" + translation + "/" + String(bookIndex) + ".json");
}

/** `data/<id>/all.json` - every book's chapters in one file, for search only
 *  (tools/build_web_data.py). Not memoised: the caller keeps the one copy. */
export async function loadAllChapters(translation: string): Promise<string[][][]> {
  const href = url("data/" + translation + "/all.json");
  const res = await fetch(href);
  if (!res.ok) throw new DataError(href, res.status, "fetch " + href + " failed: HTTP " + String(res.status));
  return (await res.json()) as string[][][];
}

/** `data/versemap.json` — the versification map (versemap.ts). */
export function loadVersemap(): Promise<VerseMapData> {
  return fetchJson<VerseMapData>("data/versemap.json");
}

/** `data/initials.json` — printed initials, `{id: {"<book>": [[0-based
 *  verses] per chapter]}}` in each translation's OWN versification
 *  (tools/harvest_initials.py; Android `Initials`). */
export type InitialsData = Record<string, Record<string, number[][]>>;
export function loadInitials(): Promise<InitialsData> {
  return fetchJson<InitialsData>("data/initials.json");
}

/** `data/woodcuts.json` — the print's own initials cut from the scans
 *  (tools/build_woodcut_assets.py), `{id: {"<book>": ["c:v", "c:v:offset", ...]}}`, 1-based,
 *  in the translation's own versification; each key has an image at
 *  {@link woodcutUrl}. Android reads the same files from assets/woodcuts/. */
export type WoodcutData = Record<string, Record<string, string[]>>;

/** Position in the cleaned verse (UTF-16). A bare address is a verse-opening cut. */
export function woodcutOffset(entries: string[] | undefined, c: number, v: number): number | null {
  const address = String(c) + ":" + String(v);
  for (const entry of entries ?? []) {
    if (entry === address) return 0;
    if (typeof entry !== "string" || !entry.startsWith(address + ":")) continue;
    const suffix = entry.slice(address.length + 1);
    if (!/^[1-9][0-9]*$/.test(suffix)) continue;
    const offset = Number(suffix);
    if (offset <= 2147483647) return offset;
  }
  return null;
}
export function loadWoodcuts(): Promise<WoodcutData> {
  return fetchJson<WoodcutData>("data/woodcuts.json");
}
/** `data/title_verses.json` (tools/build_title_verses.py): `{id: {"<book>":
 *  [chapter, ...]}}`, 1-based - chapters whose verse 1 is only a title. */
export type TitleVerseData = Record<string, Record<string, number[]>>;
export function loadTitleVerses(): Promise<TitleVerseData> {
  return fetchJson<TitleVerseData>("data/title_verses.json");
}

/** Verse 1 is only a title and the print's woodcut opens verse 2 (or 3, where the title fills two): verse 1 then
 *  takes no big letter and shows its number. Same rule as Android `TitleVerses`. */
export function titleOnly(chapters: number[] | undefined, cuts: string[] | undefined, c: number, v: number): boolean {
  return v === 1 && chapters?.includes(c) === true && (woodcutOffset(cuts, c, 2) === 0 || woodcutOffset(cuts, c, 3) === 0);
}
export function woodcutUrl(id: string, book: number, c: number, v: number): string {
  return url("data/woodcuts/" + id + "/" + String(book) + "_" + String(c) + "_" + String(v) + ".png");
}

/** `data/rubrics_<id>.json` — the translation's rubrics and front matter
 *  (rubrics.ts; Android `Rubrics`), or null when it ships none. */
export async function loadRubrics(id: string): Promise<RubricData | null> {
  const file = RUBRIC_FILES[id];
  if (file === undefined) return null;
  return parseRubrics(await fetchJson<unknown>("data/" + file));
}

/** `data/audio_index.json` — LibriVox sections (audio.ts LibriVoxIndex). */
export function loadLibriVoxIndex(): Promise<LibriVoxIndex> {
  return fetchJson<LibriVoxIndex>("data/audio_index.json");
}

/** `data/audio_index_gen.json` — generated narration with verse offsets. */
export function loadGenIndex(): Promise<GenIndex> {
  return fetchJson<GenIndex>("data/audio_index_gen.json");
}

/** `data/kjv_strongs/<bookIndex>.json` — the KJV with Strong's tags, as
 *  `{"<bookIndex>": chapters}` (strongs.ts). */
export async function loadStrongsBook(bookIndex: number): Promise<string[][]> {
  const k = String(bookIndex);
  const o = await fetchJson<Record<string, string[][]>>("data/kjv_strongs/" + k + ".json");
  const chapters = o[k];
  if (!Array.isArray(chapters)) throw new DataError(url("data/kjv_strongs/" + k + ".json"), 200, "kjv_strongs " + k + ": no chapters");
  return chapters;
}

/** `data/interlinear/<he|gr>/<bookIndex>.json` — one tag list per verse, in
 *  the grc/wlc text's own numbering, as `{"<bookIndex>": chapters}`
 *  (interlinear.ts). */
export async function loadInterlinear(lang: "he" | "gr", bookIndex: number): Promise<string[][]> {
  const k = String(bookIndex);
  const path = "data/interlinear/" + lang + "/" + k + ".json";
  const o = await fetchJson<Record<string, string[][]>>(path);
  const chapters = o[k];
  if (!Array.isArray(chapters)) throw new DataError(url(path), 200, "interlinear " + lang + " " + k + ": no chapters");
  return chapters;
}

/** `data/strongs_lexicon.json`, or `strongs_lexicon_<lang>.json` for a
 *  translated gloss (strongs.ts TRANSLATED). About 2 MB each: fetched only
 *  when a number is tapped. */
export function loadStrongsLexicon(lang: string | null): Promise<RawLexicon> {
  return fetchJson<RawLexicon>(lang === null ? "data/strongs_lexicon.json" : "data/strongs_lexicon_" + lang + ".json");
}

/** `data/webster/<L>.json` — Webster's 1828, one first letter (or `_other`)
 *  per file (webster.ts bucket). Fetched only when a word is tapped. */
export function loadWebster(bucket: string): Promise<Record<string, string>> {
  return fetchJson<Record<string, string>>("data/webster/" + bucket + ".json");
}

/** Drop every cached response. Exposed for tests and for a future "retry"
 *  affordance; nothing in the scaffold calls it. */
export function clearCache(): void {
  cache.clear();
}
