const CACHE_NAME = 'istok-pwa-v1';
const OFFLINE_URL = '/';

// Ресурсы, которые кэшируем сразу при установке
const PRECACHE_URLS = [
  '/',
  '/static/genealogy/css/main.css',
  '/static/genealogy/vendor/js/tailwind.js',
  '/static/genealogy/vendor/js/htmx.min.js',
  '/static/genealogy/vendor/js/alpine.min.js',
  '/static/genealogy/pwa/icon-192x192.png',
  '/static/genealogy/pwa/icon-512x512.png'
];

// 1. Установка: кэшируем базовые ресурсы
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => {
        console.log('[SW] Кэширование базовых ресурсов');
        return cache.addAll(PRECACHE_URLS);
      })
      .then(() => self.skipWaiting())
  );
});

// 2. Активация: удаляем старые кэши, если имя изменилось
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          if (cacheName !== CACHE_NAME) {
            console.log('[SW] Удаление устаревшего кэша:', cacheName);
            return caches.delete(cacheName);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

// 3. Обработка запросов: стратегия "Cache First, falling back to network"
self.addEventListener('fetch', (event) => {
  // Игнорируем не-GET запросы (например, POST для сохранения форм)
  if (event.request.method !== 'GET') return;

  event.respondWith(
    caches.match(event.request)
      .then((cachedResponse) => {
        if (cachedResponse) {
          // Если есть в кэше — отдаём сразу, но в фоне обновляем кэш
          fetchAndCache(event.request);
          return cachedResponse;
        }

        // Если нет в кэше — идём в сеть
        return fetch(event.request)
          .then((response) => {
            // Не кэшируем ошибки или не-успешные ответы
            if (!response || response.status !== 200 || response.type !== 'basic') {
              return response;
            }

            // Клонируем ответ, чтобы сохранить и в кэш, и вернуть пользователю
            const responseToCache = response.clone();
            caches.open(CACHE_NAME)
              .then((cache) => {
                cache.put(event.request, responseToCache);
              });

            return response;
          })
          .catch(() => {
            // Если сети нет и в кэше нет — для навигации показываем главную (или можно сделать спец. страницу)
            if (event.request.mode === 'navigate') {
              return caches.match(OFFLINE_URL);
            }
          });
      })
  );
});

// Фоновое обновление кэша (без блокировки ответа)
async function fetchAndCache(request) {
  try {
    const response = await fetch(request);
    if (response && response.status === 200 && response.type === 'basic') {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
  } catch (error) {
    // Тихо игнорируем ошибки фонового обновления (например, нет сети)
  }
}