# DE-Dobby 기술 블로그

데이터 엔지니어의 기술 블로그 — 데이터 레이크하우스, Apache Iceberg, 스트리밍, 오픈소스.

- 사이트: https://de-dobby.github.io/blog/
- 테마: [AstroPaper](https://github.com/satnaing/astro-paper) v7 기반

## 로컬 개발

```bash
pnpm install
pnpm dev       # http://localhost:4321/blog/
pnpm build     # astro check + build + pagefind 인덱스
pnpm preview
```

## 글 쓰기

`src/content/posts/`에 Markdown/MDX 파일을 추가합니다. frontmatter 형식과 velog 글 이전 방법은
[MIGRATION.md](./MIGRATION.md)를 참고하세요.

## 설정 요약

- 사이트 설정: `astro-paper.config.ts` (제목, 설명, 언어 `ko`, 시간대 `Asia/Seoul`, 소셜 링크)
- 배포 경로: `astro.config.ts`의 `base: "/blog"` — 커스텀 도메인을 루트에 연결하면 `base`를 제거하고
  `site.url`을 새 도메인으로 바꾸세요.
- 폰트: 본문 Pretendard (`pretendard` npm 패키지, 버전 고정, self-hosted), 코드 Google Sans Code.
  동적 OG 이미지도 Pretendard OTF로 렌더링해 한글이 깨지지 않습니다 (`src/utils/loadOgFonts.ts`).
- 배포: `main`에 push하면 `.github/workflows/deploy.yml`이 GitHub Pages로 배포합니다.

## License

테마 코드는 MIT (AstroPaper, © Sat Naing). Pretendard는 SIL Open Font License 1.1.
