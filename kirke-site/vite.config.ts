import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

// Some pages are real files: the weekly issues (public/haftalik/1.html, served at
// /haftalik/1) and the old sample report (public/sample/index.html, at /sample/).
// The build and Cloudflare serve them at those addresses; the dev server would
// answer with the app's own index.html, so point it at the files.
const staticPagesInDev = (): Plugin => ({
  name: 'static-pages-in-dev',
  configureServer(server) {
    // Typed by hand: the project does not carry @types/node.
    server.middlewares.use((req: { url?: string }, _res: unknown, next: () => void) => {
      if (req.url === '/sample' || req.url === '/sample/') req.url = '/sample/index.html';
      if (req.url && /^\/haftalik\/\d+$/.test(req.url)) req.url += '.html';
      next();
    });
  },
});

export default defineConfig({
  plugins: [react(), staticPagesInDev()],
  server: { port: 5183 },
});
