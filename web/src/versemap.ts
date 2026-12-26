// Verse-level versification map — a port of VerseMap.kt, run semantics exact.
//
// `data/versemap.json` (copied byte for byte from the app's assets) holds, per
// translation per book, runs of [kjvCh, kjvV0, kjvV1, transCh, transV0, transV1],
// ALL 1-BASED. Equal-length runs pair verse-for-verse; unequal runs are blocks
// (all their verses correspond together); transV0 > transV1 marks an omission
// (the translation has no verse for that KJV range). Anything not listed is
// identity. The KJV itself has no entry, so it is always identity.
//
// "pair:<a>:<b>" entries hold a's verses against b's DIRECTLY, same runs with b
// where the KJV stands (Reina's apocrypha, whose Tobit is the Vulgate's: a pivot
// through the KJV would lose verses). An empty list = verse for verse alike.
//
// ⚠ This file is 1-based throughout, because the data is. The 0-based world
// starts in the caller; `route.ts` owns the URL boundary, this file owns none.
//
// Pure: no imports, no fetch — `parallel.test.ts` runs it under node directly.

export type Run = [number, number, number, number, number, number];
/** translation id -> book index (0-based, as a string key) -> runs. */
export type VerseMapData = Record<string, Record<string, Run[]>>;

/** A (chapter, verse) pair, 1-based. */
export interface Ref {
  c: number;
  v: number;
}

function runs(vm: VerseMapData, id: string, book: number): Run[] | undefined {
  return vm[id]?.[String(book)];
}

/** The translation's own (c, v) -> the KJV (c, v). Identity when unmapped.
 *  Same answer as VerseMap.kt `toKjv`: a verse inside a block maps to the
 *  block's first KJV verse. */
export function toKjv(vm: VerseMapData, id: string, book: number, c: number, v: number): Ref {
  for (const r of runs(vm, id, book) ?? []) {
    if (r[3] === c && r[4] <= r[5] && v >= r[4] && v <= r[5]) {
      return r[2] - r[1] === r[5] - r[4] ? { c: r[0], v: r[1] + (v - r[4]) } : { c: r[0], v: r[1] };
    }
  }
  return { c, v };
}

/** Every KJV verse a translation's (c, v) stands for: one for a paired verse,
 *  the whole KJV side of a block for a verse inside a block. `toKjv` gives the
 *  block's first verse only, which is right for a cross-reference and wrong
 *  for a parallel view — the rest of the block would silently vanish. */
export function kjvSpan(vm: VerseMapData, id: string, book: number, c: number, v: number): Ref[] {
  for (const r of runs(vm, id, book) ?? []) {
    if (r[3] === c && r[4] <= r[5] && v >= r[4] && v <= r[5]) {
      if (r[2] - r[1] === r[5] - r[4]) return [{ c: r[0], v: r[1] + (v - r[4]) }];
      const out: Ref[] = [];
      for (let kv = r[1]; kv <= r[2]; kv++) out.push({ c: r[0], v: kv });
      return out;
    }
  }
  return [{ c, v }];
}

/** KJV (c, v) -> the translation's positions: usually one, several for
 *  merged/moved verses, EMPTY for an omission. Same as VerseMap.kt `fromKjv`. */
export function fromKjv(vm: VerseMapData, id: string, book: number, c: number, v: number): Ref[] {
  const rs = runs(vm, id, book);
  if (rs === undefined) return [{ c, v }];
  const out: Ref[] = [];
  let matched = false;
  for (const r of rs) {
    if (r[0] === c && v >= r[1] && v <= r[2]) {
      matched = true;
      if (r[4] > r[5]) continue; // omitted verse
      if (r[2] - r[1] === r[5] - r[4]) out.push({ c: r[3], v: r[4] + (v - r[1]) });
      else for (let tv = r[4]; tv <= r[5]; tv++) out.push({ c: r[3], v: tv });
    }
  }
  return matched ? out : [{ c, v }];
}

/** One translation's (c, v) -> another's positions: by their own pair table if
 *  the book has one, else through the KJV. Same as VerseMap.kt `positions`. */
export function positions(vm: VerseMapData, from: string, to: string, book: number, c: number, v: number): Ref[] {
  if (from === to && hasPairs(vm, from, book)) return [{ c, v }];
  const direct = pairPositions(vm, from, to, book, c, v);
  if (direct !== null) return direct;
  const k = toKjv(vm, from, book, c, v);
  return fromKjv(vm, to, book, k.c, k.v);
}

/** By the pair table only; null when these two have none for the book. */
export function pairPositions(vm: VerseMapData, from: string, to: string, book: number, c: number, v: number): Ref[] | null {
  const ab = "pair:" + from + ":" + to;
  if (runs(vm, ab, book) !== undefined) return kjvSpan(vm, ab, book, c, v);
  const ba = "pair:" + to + ":" + from;
  return runs(vm, ba, book) !== undefined ? fromKjv(vm, ba, book, c, v) : null;
}

export function hasPairs(vm: VerseMapData, id: string, book: number): boolean {
  return Object.keys(vm).some((k) => k.startsWith("pair:" + id + ":") && runs(vm, k, book) !== undefined);
}

/** Verses of `b` with no partner in `a`'s chapter `c`, by their pair table:
 *  each with the verse of `a` it comes after (`before` = it comes before `at`). */
export function aloneBeside(vm: VerseMapData, a: string, b: string, book: number, c: number): { ref: Ref; at: number; before: boolean }[] {
  const out: { ref: Ref; at: number; before: boolean }[] = [];
  const ab = "pair:" + a + ":" + b;
  const rs = runs(vm, ab, book);
  if (rs !== undefined) {
    // b's verses that a omits: they stand before the first later partner
    for (const ref of omissionsIn(vm, ab, book, c)) {
      let at = Infinity;
      for (const r of rs) if (r[3] === c && r[4] <= r[5] && r[2] >= r[1] && (r[0] > ref.c || (r[0] === ref.c && r[1] > ref.v))) at = Math.min(at, r[4]);
      out.push({ ref, at, before: true });
    }
    return out;
  }
  const back = runs(vm, "pair:" + b + ":" + a, book) ?? [];
  const paired = new Set(back.filter((r) => r[1] <= r[2] && r[4] <= r[5]).map((r) => r[3]));
  for (const r of back) {
    // a whole chapter without partners (Baruch 6) is not shown under another one
    if (r[0] === c && r[2] < r[1] && r[4] <= r[5] && paired.has(r[3])) for (let v = r[4]; v <= r[5]; v++) out.push({ ref: { c: r[3], v }, at: r[1], before: false });
  }
  return out;
}

/** KJV verses a translation OMITS whose run sits in the translation's chapter
 *  `c` — the rows a parallel view must insert, or the omission is invisible
 *  when this translation drives the chapter. */
export function omissionsIn(vm: VerseMapData, id: string, book: number, c: number): Ref[] {
  const out: Ref[] = [];
  for (const r of runs(vm, id, book) ?? []) {
    if (r[3] === c && r[4] > r[5]) {
      for (let kv = r[1]; kv <= r[2]; kv++) out.push({ c: r[0], v: kv });
    }
  }
  return out;
}
