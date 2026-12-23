import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

import { typeset } from './scripts/typeset.ts'

// https://vite.dev/config/
// In production `/api/*` is served by the Cloudflare Worker (worker/index.ts),
// which holds the API key as a secret. In `npm run dev` the Vite dev server
// stands in for it: it forwards `/api/*` to the record API and adds the
// bearer key from the repo's one gitignored `.env` at its root — in the Node config process
// only. Nothing without a VITE_ prefix ever reaches the client bundle.
// The endpoint allowlist lives in the Worker; run `npm run preview:worker`
// to exercise the real Worker locally.
export default defineConfig(({ mode, isSsrBuild }) => {
  const env = loadEnv(mode, fileURLToPath(new URL('..', import.meta.url)), 'KZAI_')
  const base = (env.KZAI_API_BASE || 'https://api.kzai.org').replace(/\/$/, '')
  const headers: Record<string, string> = {}
  if (env.KZAI_API_KEY) headers.Authorization = `Bearer ${env.KZAI_API_KEY}`
  return {
    plugins: [typeset(), react(), tailwindcss()],
    // The client build writes a manifest so scripts/prerender.mjs can
    // preload each page's chunk; the prerender step deletes it from dist.
    build: { manifest: !isSsrBuild },
    server: {
      proxy: {
        '/api': {
          target: base,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, ''),
          headers,
        },
      },
    },
  }
})
