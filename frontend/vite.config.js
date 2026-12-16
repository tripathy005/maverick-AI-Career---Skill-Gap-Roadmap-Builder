import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'
import { BRANDING } from './src/config/branding.js'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      strategies: 'injectManifest',
      srcDir: 'src',
      filename: 'pwa-sw.js',
      injectRegister: 'script-defer',
      injectManifest: { injectionPoint: undefined },
      includeManifestIcons: false,
      manifest: {
        id: '/',
        name: BRANDING.name,
        short_name: BRANDING.name,
        description: BRANDING.description,
        theme_color: '#1e3a8a',
        background_color: '#ffffff',
        display: 'standalone',
        start_url: '/',
        scope: '/',
        icons: [
          { src: '/pwa-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
          { src: '/pwa-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
          { src: '/pwa-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
    }),
  ],
  server: {
    proxy: {
      '^/ats-api/(?:health|import-cv|score-cv)(?:\\?.*)?$': {
        target: 'https://ats-cv-maker-api.onrender.com',
        changeOrigin: true,
        secure: true,
        rewrite: (path) => path.replace(/^\/ats-api\//, '/api/'),
        configure: (proxy) => {
          proxy.on('proxyReq', (proxyReq) => {
            for (const header of ['cookie', 'authorization', 'origin', 'referer', 'x-csrftoken', 'x-csrf-token', 'x-xsrf-token']) {
              proxyReq.removeHeader(header)
            }
          })
          proxy.on('proxyRes', (proxyRes) => {
            delete proxyRes.headers['set-cookie']
          })
        },
      },
    },
  },
})
