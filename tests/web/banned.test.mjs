// DESIGN §1.6 banned wording (founder decision W-4): no shipped HTML/JS/CSS/JSON text may contain these, case-insensitive, whole word.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { WEB, walk } from "./helpers.mjs";

const BANNED = [/\bcalibrated abstention\b/i, /\bfirst\b/i, /\bbeats\b/i, /\bstate of the art\b/i];
const SHIPPED = /\.(html|js|mjs|css|json)$/;

export function scan(text) {
  const hits = [];
  text.split("\n").forEach((line, i) => { for (const re of BANNED) if (re.test(line)) hits.push(`${i + 1}: ${re}`); });
  return hits;
}

test("scanner catches planted violations", () => {
  assert.equal(scan("It BEATS the field").length, 1);
  assert.equal(scan("a State of the Art method").length, 1);
  assert.equal(scan("the first of its kind").length, 1);
  assert.equal(scan("Calibrated Abstention").length, 1);
  assert.equal(scan("calibrated ecHT; firsthand; beatsy").length, 0, "whole words only");
});

test("no banned word in any shipped web/ text file", () => {
  const files = walk(WEB).filter((f) => SHIPPED.test(f));
  assert.ok(files.length >= 8, "expected the shipped files to be present");
  for (const f of files) assert.deepEqual(scan(fs.readFileSync(f, "utf8")), [], path.relative(WEB, f));
});

test("shipped files include the generated data", () => {
  for (const f of ["data/benchmark.json", "data/replay.json", "data/replay.bin", "wasm/phaselock.mjs", "wasm/phaselock.wasm"]) {
    assert.ok(fs.existsSync(path.join(WEB, f)), `${f} missing (run make web web-data)`);
  }
});
