import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import netlify from '@netlify/vite-plugin'

// https://vite.dev/config/
// The Netlify plugin emulates the `/api/*` proxy function and the redirects
// from netlify.toml in `npm run dev`. It reads the function's environment
// from process.env, so the two KZAI_* variables of a local, gitignored
// `.env` are copied there here — in the Node config process only. Nothing
// without a VITE_ prefix ever reaches the client bundle.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'KZAI_')
  for (const key of ['KZAI_API_KEY', 'KZAI_API_BASE']) {
    if (env[key] && !process.env[key]) process.env[key] = env[key]
  }
  return {
    plugins: [
      react(),
      tailwindcss(),
      // Only the pieces this site uses: the proxy function and the redirects.
      // The edge-functions emulator needs Deno and crashes the dev server
      // on machines without it.
      netlify({
        edgeFunctions: { enabled: false },
        blobs: { enabled: false },
        database: { enabled: false },
        images: { enabled: false },
      }),
    ],
  }
})
