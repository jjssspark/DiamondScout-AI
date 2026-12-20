// 한 번 열면 앱 파일을 저장해 두고, 다음부터는 인터넷 없이도 연다.
// 배포 워크플로가 CACHE 이름에 커밋 번호를 붙여서, 배포할 때마다 새 캐시를 만든다.
const CACHE = "ds-recorder-v1";
const FILES = ["./", "index.html", "app.js", "logic.js", "storage.js", "style.css", "manifest.webmanifest", "icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE)
    // 브라우저 HTTP 캐시를 건너뛰고 새로 받는다 (Pages는 10분 캐시라 옛 파일이 섞일 수 있음)
    .then((cache) => cache.addAll(FILES.map((file) => new Request(file, { cache: "reload" }))))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET" || new URL(request.url).origin !== self.location.origin) return;
  event.respondWith(
    caches.match(request, { ignoreSearch: true }).then((cached) => cached ?? fetch(request)),
  );
});
