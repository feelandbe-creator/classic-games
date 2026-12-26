// =========================================================================
// Hey, My Brain! — Service Worker (PWA 오프라인 실행)
// · 설치 시 HTML 18종 · CSS · JS · 아이콘 · OG 이미지를 모두 미리 캐시합니다.
// · HTML 내비게이션: network-first → 오프라인이면 캐시로 엽니다.
// · CSS·JS·이미지: cache-first + 백그라운드 갱신 (stale-while-revalidate)
// · 교차 출처 요청은 가로채지 않습니다. (외부 요청 없음)
// =========================================================================
'use strict';

const VERSION = '20261226c';
const CACHE_PREFIX = 'minddeck-static-';
const CACHE_NAME = CACHE_PREFIX + VERSION;

const PRECACHE = [
  './',
  'index.html',
  'about.html',
  'contact.html',
  'privacy.html',
  'freecell.html',
  'klondike.html',
  'spider.html',
  'sudoku.html',
  'minesweeper.html',
  'mahjong.html',
  'shisensho.html',
  'gomoku.html',
  'pyramid.html',
  'kakuro.html',
  'nonogram.html',
  'memory.html',
  'daily-puzzle.html',
  'guides.html',
  'manifest.json',
  'assets/styles.css',
  'assets/site.js',
  'assets/games-common.js',
  'assets/favicon.svg',
  'assets/icon-192.png',
  'assets/icon-512.png',
  'assets/apple-touch-icon.png',
  'assets/og-cover.png',
  'js/freecell.js',
  'js/klondike.js',
  'js/spider.js',
  'js/sudoku.js',
  'js/minesweeper-pool.js',
  'js/minesweeper.js',
  'js/mahjong.js',
  'js/shisensho.js',
  'js/gomoku.js',
  'js/pyramid.js',
  'js/kakuro.js',
  'js/kakuro-puzzles.js',
  'js/memory.js',
  'js/nonogram.js',
  'js/home.js',
  'js/daily-puzzle.js',
  'js/guides.js'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k.indexOf(CACHE_PREFIX) === 0 && k !== CACHE_NAME).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

function isCacheableSameOrigin(url) {
  return url.origin === self.location.origin;
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (!isCacheableSameOrigin(url)) return;

  if (req.mode === 'navigate' || (req.headers.get('accept') || '').indexOf('text/html') !== -1) {
    // HTML: 네트워크 우선, 실패하면 캐시
    event.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match(req, { ignoreSearch: true })
          .then((hit) => hit || caches.match('index.html'))
          .then((hit) => hit || new Response('오프라인 상태입니다. 인터넷 연결 후 다시 시도해 주세요.', {
            status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' }
          })))
    );
    return;
  }

  // 정적 자산: 캐시 우선 + 백그라운드 갱신
  event.respondWith(
    caches.match(req, { ignoreSearch: true }).then((cached) => {
      const network = fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
