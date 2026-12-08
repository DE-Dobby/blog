/**
 * Estimates reading time in whole minutes for a Markdown/MDX body.
 *
 * Korean text is counted by characters (~500 chars/min), other text by words
 * (~200 words/min). Code blocks count at a slower per-line rate since readers
 * skim rather than read them word by word.
 */
const HANGUL_PER_MINUTE = 500;
const WORDS_PER_MINUTE = 200;
const CODE_LINES_PER_MINUTE = 60;

export function getReadingTime(body: string | undefined): number {
  if (!body) return 1;

  let codeLines = 0;
  const prose = body
    .replace(/^---[\s\S]*?\n---\n/, "")
    .replace(/```[\s\S]*?```/g, block => {
      codeLines += Math.max(0, block.split("\n").length - 2);
      return " ";
    })
    .replace(/<[^>]+>/g, " ") // HTML / JSX tags
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ") // images
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1") // links → text
    .replace(/^\s*(import|export)\s.*$/gm, " ") // MDX import/export
    .replace(/[#>*_`~|-]/g, " ");

  const hangul = (prose.match(/[ㄱ-ㆎ가-힣]/g) ?? []).length;
  const words = (
    prose.replace(/[ㄱ-ㆎ가-힣]/g, " ").match(/[\p{L}\p{N}]+/gu) ?? []
  ).length;

  const minutes =
    hangul / HANGUL_PER_MINUTE +
    words / WORDS_PER_MINUTE +
    codeLines / CODE_LINES_PER_MINUTE;

  return Math.max(1, Math.round(minutes));
}
