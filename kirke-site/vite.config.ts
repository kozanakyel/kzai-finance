import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

// The sample report is a real file, public/sample/index.html. The build and
// Cloudflare serve it at /sample/; the dev server would answer that path with
// the app's own index.html, so point it at the file.
const sampleReportInDev = (): Plugin => ({
  name: 'sample-report-in-dev',
  configureServer(server) {
    // Typed by hand: the project does not carry @types/node.
    server.middlewares.use((req: { url?: string }, _res: unknown, next: () => void) => {
      if (req.url === '/sample' || req.url === '/sample/') req.url = '/sample/index.html';
      next();
    });
  },
});

export default defineConfig({
  plugins: [react(), sampleReportInDev()],
  server: { port: 5183 },
});
