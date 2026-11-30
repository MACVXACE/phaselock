// W4-5: IBM Plex is bundled locally; every @font-face source is a local woff2 that exists; no remote font URLs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const web = resolve(dirname(fileURLToPath(import.meta.url)), "../../web");
const css = readFileSync(resolve(web, "css/style.css"), "utf8");

test("six Plex faces are declared, each from an existing local woff2", () => {
  const faces = [...css.matchAll(/@font-face\s*{([^}]*)}/g)].map((m) => m[1]);
  assert.equal(faces.length, 6);
  for (const f of faces) {
    const url = f.match(/url\("([^"]+)"\)/)[1];
    assert.match(url, /^\.\.\/fonts\/IBMPlex(Sans|Mono)-(Regular|Medium|SemiBold)\.woff2$/);
    const buf = readFileSync(resolve(web, "css", url));
    assert.equal(buf.subarray(0, 4).toString("latin1"), "wOF2");
  }
});

test("no remote font or stylesheet URL anywhere in the page or CSS", () => {
  const html = readFileSync(resolve(web, "index.html"), "utf8");
  for (const s of [css, html]) assert.doesNotMatch(s, /https?:\/\/[^"')\s]*(font|css)/i);
});

test("OFL licence ships with the fonts", () => {
  assert.ok(existsSync(resolve(web, "fonts/OFL.txt")));
  assert.match(readFileSync(resolve(web, "fonts/OFL.txt"), "utf8"), /SIL Open Font License, Version 1\.1/);
});
