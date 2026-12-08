import { readFile } from "node:fs/promises";
import { resolve } from "node:path";

/**
 * Fonts for satori-generated OG images.
 *
 * Uses Pretendard (static OTF) from the pinned `pretendard` npm package so
 * Hangul titles render correctly. satori cannot read woff2, and the web font
 * (Google Sans Code) has no Hangul glyphs, hence the separate source.
 * OG images are prerendered at build time, so reading from node_modules is safe.
 */
const FONT_DIR = resolve(
  process.cwd(),
  "node_modules/pretendard/dist/public/static"
);

export const OG_FONT_FAMILY = "Pretendard";

let cache: Promise<[Buffer, Buffer]> | undefined;

export async function loadOgFonts() {
  cache ??= Promise.all([
    readFile(resolve(FONT_DIR, "Pretendard-Regular.otf")),
    readFile(resolve(FONT_DIR, "Pretendard-Bold.otf")),
  ]);
  const [regular, bold] = await cache;
  return [
    {
      name: OG_FONT_FAMILY,
      data: regular,
      weight: 400 as const,
      style: "normal" as const,
    },
    {
      name: OG_FONT_FAMILY,
      data: bold,
      weight: 700 as const,
      style: "normal" as const,
    },
  ];
}
