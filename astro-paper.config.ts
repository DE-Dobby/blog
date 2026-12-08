import { defineAstroPaperConfig } from "./src/types/config";

export default defineAstroPaperConfig({
  site: {
    // Origin only. The /blog sub-path is set via `base` in astro.config.ts.
    url: "https://de-dobby.github.io",
    title: "Dobby.log",
    description:
      "데이터 엔지니어의 기술 블로그. 데이터 레이크하우스, Apache Iceberg, 스트리밍, 오픈소스 이야기를 기록합니다.",
    author: "DE-Dobby",
    profile: "https://github.com/DE-Dobby",
    ogImage: "default-og.jpg",
    lang: "ko",
    timezone: "Asia/Seoul",
    dir: "ltr",
    googleVerification: "L3rzfVyY1Udhcz_OX-oW23ZBemUoCxmGC7jsWaQt3AU",
  },
  posts: {
    perPage: 10,
    perIndex: 5,
  },
  features: {
    lightAndDarkMode: true,
    dynamicOgImage: true,
    showArchives: true,
    showBackButton: true,
    editPost: { enabled: false },
    search: "pagefind",
    toc: true,
  },
  socials: [
    { name: "github", url: "https://github.com/DE-Dobby", linkTitle: "GitHub" },
  ],
  shareLinks: [
    { name: "x", url: "https://x.com/intent/post?url=" },
    { name: "linkedin", url: "https://www.linkedin.com/sharing/share-offsite/?url=" },
    { name: "facebook", url: "https://www.facebook.com/sharer.php?u=" },
    { name: "mail", url: "mailto:?subject=See%20this%20post&body=" },
  ],
});
