import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

// The weekly issues are real files (public/weekly/1.html, served at /weekly/1).
// Cloudflare serves them at that address; the dev server would answer with the
// app's own index.html, so point it at the files.
const staticPagesInDev = (): Plugin => ({
  name: 'static-pages-in-dev',
  configureServer(server) {
    // Typed by hand: the project does not carry @types/node.
    server.middlewares.use((req: { url?: string }, _res: unknown, next: () => void) => {
      if (req.url && /^\/weekly\/\d+$/.test(req.url)) req.url += '.html';
      next();
    });
  },
});

export default defineConfig({
  plugins: [react(), staticPagesInDev()],
  server: { port: 5183 },
});
