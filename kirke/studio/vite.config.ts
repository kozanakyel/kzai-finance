import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// Built into dist/, which the kirke-studio container serves (app/studio/app.py). In development the API
// is a local `python main.py studio` with STUDIO_DEV_NO_AUTH=true on port 8200.
export default defineConfig({
  plugins: [react()],
  server: { port: 5184, proxy: { '/api': 'http://127.0.0.1:8200' } },
});
