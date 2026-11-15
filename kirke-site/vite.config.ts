import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5183,
    // The weekly lives in the R2 bucket and the Worker serves it; the dev server has neither, so it
    // reads the list and the issues from the live site.
    proxy: { '^/weekly/(index\\.json|latest|\\d+(/(report\\.pdf|page-[1-3]\\.jpg))?)$': { target: 'https://kirkeai.org', changeOrigin: true } },
  },
});
