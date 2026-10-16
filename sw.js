/* =====================================================
   拾卷 · Service Worker（PWA 离线支持）
   版本：v1.0.0（2026-10-16）
   策略：
   - 预缓存：核心壳（页面 / CSS / 主 JS / 图标 / manifest）
   - 运行时：
     · 分片(chapters/)与目录索引(books.js)：网络优先，失败回退缓存（离线也能读）
     · 其它静态资源：缓存优先 + 网络回退
   - 版本升级时清理旧缓存
   ===================================================== */
const CACHE = "shijuan-v1.0.0";
const PRECACHE = [
  "./",
  "./index.html",
  "./library.html",
  "./novel.html",
  "./chapters.html",
  "./reader.html",
  "./css/style.css",
  "./js/main.js",
  "./js/novels.js",
  "./js/books.js",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-192.png",
  "./icons/icon-maskable-512.png",
  "./icons/favicon-32.png",
  "./icons/apple-touch-icon-180.png"
];

/* ---------- 安装：预缓存核心壳 ---------- */
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(PRECACHE))
      .then(() => self.skipWaiting())
  );
});

/* ---------- 激活：清理旧缓存 ---------- */
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

/* ---------- 请求策略 ---------- */
function isChapterChunk(url) {
  return url.pathname.indexOf("/chapters/") !== -1;
}
function isBooksIndex(url) {
  return url.pathname.indexOf("/js/books.js") !== -1;
}
function isPage(url) {
  return /\.(html?)$/.test(url.pathname) || url.pathname === url.origin + "/";
}

/* 网络优先，失败回退缓存（用于分片、books.js、页面导航） */
async function networkFirst(req) {
  const cache = await caches.open(CACHE);
  try {
    const fresh = await fetch(req);
    if (fresh && fresh.ok) cache.put(req, fresh.clone());
    return fresh;
  } catch (err) {
    const cached = await cache.match(req);
    if (cached) return cached;
    // 页面离线时回退到 index.html
    if (req.mode === "navigate") {
      const fallback = await cache.match("./index.html");
      if (fallback) return fallback;
    }
    throw err;
  }
}

/* 缓存优先，网络回退（用于图片/图标等静态资源） */
async function cacheFirst(req) {
  const cache = await caches.open(CACHE);
  const cached = await cache.match(req);
  if (cached) return cached;
  try {
    const fresh = await fetch(req);
    if (fresh && fresh.ok) cache.put(req, fresh.clone());
    return fresh;
  } catch (err) {
    throw err;
  }
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  // 仅处理同源 GET 请求
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // 跳过 Service Worker 自身与不太重要的请求（如字节跳动统计等外部资源不处理）
  if (url.pathname.indexOf("/sw.js") !== -1) return;

  if (isChapterChunk(url) || isBooksIndex(url) || req.mode === "navigate" || isPage(url)) {
    event.respondWith(networkFirst(req));
  } else {
    event.respondWith(cacheFirst(req));
  }
});