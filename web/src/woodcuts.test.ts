// Run: node --experimental-strip-types src/woodcuts.test.ts (Node 24).
import { registerHooks } from "node:module";

// data.ts uses Vite's extensionless import for its runtime dependency.
const hook = registerHooks({
  resolve(specifier, context, nextResolve) {
    return nextResolve(specifier === "./rubrics" ? "./rubrics.ts" : specifier, context);
  },
});
const { titleOnly, woodcutOffset } = await import("./data.ts");
hook.deregister();

let bad = 0;

function eq(label: string, got: number | boolean | null, want: number | boolean | null): void {
  const ok = got === want;
  if (!ok) bad += 1;
  console.log((ok ? "PASS " : "FAIL ") + label + (ok ? "" : "  got " + got + " want " + want));
}

eq("bare address", woodcutOffset(["1:1"], 1, 1), 0);
eq("positive offset", woodcutOffset(["1:1:17"], 1, 1), 17);
eq("explicit zero", woodcutOffset(["1:1:0"], 1, 1), null);
eq("leading zero", woodcutOffset(["1:1:017"], 1, 1), null);
eq("largest signed 32-bit offset", woodcutOffset(["1:1:2147483647"], 1, 1), 2147483647);
eq("offset too large", woodcutOffset(["1:1:2147483648"], 1, 1), null);
eq("1:10 does not match 1:1", woodcutOffset(["1:10", "1:10:17"], 1, 1), null);
eq("first valid entry wins", woodcutOffset(["1:1:17", "1:1"], 1, 1), 17);
eq("bare entry can win", woodcutOffset(["1:1", "1:1:17"], 1, 1), 0);
eq("skip invalid duplicate", woodcutOffset(["1:1:0", "1:1:17"], 1, 1), 17);
eq("undefined index", woodcutOffset(undefined, 1, 1), null);

// Verse 1 only a title, the picture at the start of verse 2 (Luther Psalm 21).
eq("title, picture on verse 2", titleOnly([21], ["21:2"], 21, 1), true);
eq("verse 2 itself is no title", titleOnly([21], ["21:2"], 21, 2), false);
eq("chapter not listed", titleOnly([21], ["104:2"], 104, 1), false);
eq("title of two verses, picture on verse 3", titleOnly([51], ["51:3"], 51, 1), true);
eq("no picture on verse 2 or 3", titleOnly([21], ["21:4"], 21, 1), false);
eq("picture inside verse 2", titleOnly([21], ["21:2:9"], 21, 1), false);
eq("nothing loaded", titleOnly(undefined, undefined, 21, 1), false);

process.exitCode = bad ? 1 : 0;
