// src/sw.ts
/// <reference lib="webworker" />
import { precacheAndRoute } from 'workbox-precaching'
import { registerRoute } from 'workbox-routing'
import { CacheFirst } from 'workbox-strategies'
import { RangeRequestsPlugin } from 'workbox-range-requests'
import { isMediaPath, MEDIA_CACHE } from './services/mediaPaths'

declare const self: ServiceWorkerGlobalScope & { __WB_MANIFEST: unknown[] }

// App shell (JS/CSS/HTML/fonts) — precached at install so the app
// opens quickly and a brief Wi-Fi drop cannot stop a game's code from loading.
// This is a speed-up, not an offline mode: playing needs a signed-in trainer and
// a connection.
precacheAndRoute(self.__WB_MANIFEST)

// Take over the moment a new build finishes installing.
//
// Without skipWaiting, a new service worker sits in "waiting" until every tab
// controlled by the old one is closed. A headset browser keeps its tabs open
// across sessions, so a facilitator who pulls a new build and reloads keeps
// getting the OLD precached app shell — indefinitely, with no error and no
// sign anything is stale. That is exactly what makes a shipped fix look like
// it did nothing on the device.
self.addEventListener('install', () => {
  void self.skipWaiting()
})
self.addEventListener('activate', () => self.clients.claim())

// Media: cache-first, filled as clips are played. Never precached here.
// RangeRequestsPlugin lets cached media be served as 206 Partial Content, which
// iOS Safari requires for <video> playback (it refuses a 200 response to a
// Range request; Chromium/Quest tolerate it, but iPad Safari breaks).
registerRoute(
  ({ url, request }) => request.method === 'GET' && isMediaPath(url.pathname),
  new CacheFirst({
    cacheName: MEDIA_CACHE,
    plugins: [new RangeRequestsPlugin()],
  }),
)
