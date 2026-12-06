// The heading face (Space Grotesk) is bundled like Plex: one @font-face in css/display-font.css, from a local woff2 that exists,
// its SIL OFL 1.1 licence shipped beside it, and no remote URL in that stylesheet.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const web = resolve(dirname(fileURLToPath(import.meta.url)), "../../web");
const css = readFileSync(resolve(web, "css/display-font.css"), "utf8");

test("one Space Grotesk face, from an existing local woff2", () => {
  const faces = [...css.matchAll(/@font-face\s*{([^}]*)}/g)].map((m) => m[1]);
  assert.equal(faces.length, 1);
  assert.match(faces[0], /font-family:\s*"Space Grotesk"/);
  const url = faces[0].match(/url\("([^"]+)"\)/)[1];
  assert.equal(url, "../fonts/SpaceGrotesk-Variable.woff2");
  assert.equal(readFileSync(resolve(web, "css", url)).subarray(0, 4).toString("latin1"), "wOF2");
});

test("its OFL licence ships, and the page links the stylesheet without any remote URL", () => {
  assert.match(readFileSync(resolve(web, "fonts/SpaceGrotesk-OFL.txt"), "utf8"), /SIL Open Font License, Version 1\.1/);
  assert.doesNotMatch(css, /https?:\/\//i);
  assert.match(readFileSync(resolve(web, "index.html"), "utf8"), /<link rel="stylesheet" href="css\/display-font\.css">/);
});
