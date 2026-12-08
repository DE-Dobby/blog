import type { CollectionEntry } from "astro:content";
import dayjs from "dayjs";
import utc from "dayjs/plugin/utc";
import timezone from "dayjs/plugin/timezone";
import config from "@/config";
import { resolveTimezone } from "./resolveTimezone";
import { getReadingTime } from "./readingTime";
import { getSeriesIndex, pad2, type Series } from "./series";

dayjs.extend(utc);
dayjs.extend(timezone);

/** "2026-12-08" in the post's (or site's) timezone. */
export function formatPostDate(post: CollectionEntry<"posts">): string {
  const { pubDatetime, timezone: tz } = post.data;
  return dayjs(pubDatetime)
    .tz(resolveTimezone(tz ?? config.site.timezone))
    .format("YYYY-MM-DD");
}

export function readingTimeLabel(post: CollectionEntry<"posts">): string {
  return `약 ${getReadingTime(post.body)}분`;
}

/**
 * Small uppercase label above a post title: "<series> · 03" for series posts,
 * "TIL" for posts tagged til, otherwise the first meaningful tag.
 */
export function getEyebrow(
  post: CollectionEntry<"posts">,
  seriesList: Series[]
): string | undefined {
  const series = seriesList.find(s => s.name === post.data.series);
  if (series) return `${series.name} · ${pad2(getSeriesIndex(series, post))}`;
  const tags = post.data.tags.map(t => t.toLowerCase());
  if (tags.includes("til")) return "TIL";
  return post.data.tags.find(t => t !== "others");
}
