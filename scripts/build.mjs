#!/usr/bin/env node
/**
 * 빌드 없이 동작하는 정적 사이트의 배포 폴더(dist/) 만들기.
 * - 루트의 공개본(index.html) · 블라인드본(blind.html, blind.pdf) · 공통 자산을 dist/로 복사한다.
 * - npm run build 를 실행하면 prebuild 로 scripts/test_site.py(금지어 0건 assert 포함)가 먼저 돈다.
 * - 실행: npm run build   (또는 node scripts/build.mjs)
 */
import { cpSync, existsSync, mkdirSync, rmSync, statSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(root, 'dist');

const FILES = [
  'index.html',
  'blind.html',
  'blind.pdf',
  '404.html',
  'og.html',
  'og.png',
  'robots.txt',
  'sitemap.xml',
  '_headers',
  'LICENSE',
];
const DIRS = ['assets'];

const missing = [...FILES, ...DIRS].filter((name) => !existsSync(join(root, name)));
if (missing.length) {
  console.error(`[build] missing deploy files: ${missing.join(', ')}`);
  console.error('[build] blind.pdf/og.png 는 먼저 `npm run assets` 로 생성하세요.');
  process.exit(1);
}

rmSync(dist, { recursive: true, force: true });
mkdirSync(dist, { recursive: true });
for (const f of FILES) cpSync(join(root, f), join(dist, f));
for (const d of DIRS) cpSync(join(root, d), join(dist, d), { recursive: true });

let total = 0;
for (const f of FILES) total += statSync(join(dist, f)).size;
console.log(`[build] dist/ ready — ${FILES.length} files + ${DIRS.length} directories, ${(total / 1024).toFixed(1)} KB (root files)`);
console.log('[build] deploy: wrangler pages deploy dist --project-name beomyong-portfolio --branch main');
