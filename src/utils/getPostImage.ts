import type { ImageMetadata } from "astro";
import type { CollectionEntry } from "astro:content";
import { getAssetPath } from "./withBase";

export type PostImage =
  { kind: "asset"; src: ImageMetadata } | { kind: "url"; src: string } | null;

// Every image stored next to posts, so relative Markdown image paths can be
// resolved to optimisable assets at build time.
const localImages = import.meta.glob<{ default: ImageMetadata }>(
  "/src/content/posts/**/*.{png,jpg,jpeg,webp,avif,gif,svg}",
  { eager: true }
);

function resolveRelative(fromFile: string, rel: string): string {
  const parts = `/${fromFile}`.split("/").slice(0, -1);
  for (const seg of rel.split("/")) {
    if (seg === "" || seg === ".") continue;
    if (seg === "..") parts.pop();
    else parts.push(seg);
  }
  return parts.join("/");
}

function fromString(src: string, filePath: string | undefined): PostImage {
  if (/^https?:\/\//.test(src)) return { kind: "url", src };
  if (src.startsWith("/")) return { kind: "url", src: getAssetPath(src) };
  if (filePath) {
    const resolved = resolveRelative(filePath, decodeURI(src));
    const asset = localImages[resolved];
    if (asset) return { kind: "asset", src: asset.default };
  }
  return null;
}

/**
 * Picks a thumbnail for a post: its `ogImage` when set, otherwise the first
 * image in the body. Returns null when neither exists, so callers render a
 * text placeholder instead.
 */
export function getPostImage(post: CollectionEntry<"posts">): PostImage {
  const { ogImage } = post.data;
  if (ogImage) {
    if (typeof ogImage === "string") {
      const img = fromString(ogImage, post.filePath);
      if (img) return img;
    } else {
      return { kind: "asset", src: ogImage };
    }
  }

  const body = post.body ?? "";
  const md = body.match(/!\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/);
  const html = body.match(/<img\s[^>]*src=["']([^"']+)["']/i);
  const first = [md, html]
    .filter((m): m is RegExpMatchArray => m !== null)
    .sort((a, b) => (a.index ?? 0) - (b.index ?? 0))[0];

  return first ? fromString(first[1], post.filePath) : null;
}
