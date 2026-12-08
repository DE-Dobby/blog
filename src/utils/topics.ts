/**
 * Fixed topic list. Every post must set `topic` to one of these names (or to
 * `null` for site/meta posts that belong to no topic). Anything else fails the
 * build via the content schema.
 */
export const TOPIC_NAMES = [
  "레이크하우스·테이블 포맷",
  "스트리밍·Kafka",
  "배치·처리 엔진",
  "오케스트레이션·운영",
  "AI",
  "CS 노트",
] as const;

export type TopicName = (typeof TOPIC_NAMES)[number];

/** URL slug for each topic: /posts/topic/<slug>/ */
export const TOPIC_SLUGS: Record<TopicName, string> = {
  "레이크하우스·테이블 포맷": "lakehouse",
  "스트리밍·Kafka": "streaming",
  "배치·처리 엔진": "batch",
  "오케스트레이션·운영": "orchestration",
  AI: "ai",
  "CS 노트": "cs",
};

export const TOPICS = TOPIC_NAMES.map(name => ({
  name,
  slug: TOPIC_SLUGS[name],
}));
