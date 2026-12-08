import type { CollectionEntry } from "astro:content";
import { slugifyStr } from "./slugify";

export type Series = {
  name: string;
  slug: string;
  posts: CollectionEntry<"posts">[];
};

function byOrder(a: CollectionEntry<"posts">, b: CollectionEntry<"posts">) {
  const ao = a.data.seriesOrder ?? Number.MAX_SAFE_INTEGER;
  const bo = b.data.seriesOrder ?? Number.MAX_SAFE_INTEGER;
  if (ao !== bo) return ao - bo;
  return a.data.pubDatetime.getTime() - b.data.pubDatetime.getTime();
}

/**
 * Groups already-filtered posts by their `series` frontmatter. Posts within a
 * series are ordered by `seriesOrder`, then by publish date. Series are
 * ordered by their most recently published post, newest first.
 */
export function getSeriesList(posts: CollectionEntry<"posts">[]): Series[] {
  const groups = new Map<string, CollectionEntry<"posts">[]>();
  for (const post of posts) {
    const name = post.data.series;
    if (!name) continue;
    groups.set(name, [...(groups.get(name) ?? []), post]);
  }

  const latest = (s: Series) =>
    Math.max(...s.posts.map(p => p.data.pubDatetime.getTime()));

  return [...groups.entries()]
    .map(([name, items]) => ({
      name,
      slug: slugifyStr(name),
      posts: [...items].sort(byOrder),
    }))
    .sort((a, b) => latest(b) - latest(a));
}

/** 1-based position of a post inside its series (explicit order wins). */
export function getSeriesIndex(
  series: Series,
  post: CollectionEntry<"posts">
): number {
  return (
    post.data.seriesOrder ?? series.posts.findIndex(p => p.id === post.id) + 1
  );
}

export const pad2 = (n: number) => String(n).padStart(2, "0");
