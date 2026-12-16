const cachePrefix = 'maverick-skills-pwa-'
const excludedPath = /^\/(?:api|ats-api|assets)(?:\/|$)/i
const pagePath = /^\/[a-z0-9/_-]*$/i

const offlinePage = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Offline | Maverick Skills</title>
<style>
  body { margin: 0; background: #fff; color: #334155; font: 1rem/1.6 system-ui, sans-serif; }
  main { max-width: 32rem; margin: 12vh auto 0; padding: 1.5rem; }
  h1, a { color: #1e3a8a; }
  a { display: inline-flex; align-items: center; min-height: 44px; }
</style>
<main>
  <p>Maverick Skills</p>
  <h1>You’re offline</h1>
  <p>Reconnect to the internet to continue using Maverick Skills.</p>
  <a href="">Try again</a>
</main>
</html>`

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys()
    await Promise.all(keys.filter((key) => key.startsWith(cachePrefix)).map((key) => caches.delete(key)))
    await self.clients.claim()
  })())
})

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET' || request.mode !== 'navigate') return

  const url = new URL(request.url)
  if (url.origin !== self.location.origin || !pagePath.test(url.pathname) || excludedPath.test(url.pathname)) return

  event.respondWith(fetch(request, { cache: 'no-store' }).catch(() => new Response(offlinePage, {
    status: 503,
    headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' },
  })))
})
