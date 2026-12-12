import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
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
