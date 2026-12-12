// Costruisce una pagina di prova del player: node tests/js/make_fixture.mjs  ->  tests/js/fixture/out/index.html
import { cpSync, mkdirSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const player = path.join(here, "../../src/dprof/player");
const out = path.join(here, "fixture/out");
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
cpSync(player, out, { recursive: true });
const lesson = readFileSync(path.join(here, "fixture/lesson.json"), "utf8");
const html = readFileSync(path.join(player, "index.html"), "utf8")
  .replace("__LESSON_JSON__", () => lesson.replaceAll("</", "<\\/"));
writeFileSync(path.join(out, "index.html"), html);
execFileSync("ffmpeg", ["-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "60",
  "-c:a", "libmp3lame", "-b:a", "32k", path.join(out, "audio.mp3")]);
console.log("pronto:", path.join(out, "index.html"));
