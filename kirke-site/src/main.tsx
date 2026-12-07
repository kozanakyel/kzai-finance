import { StrictMode } from 'react';
import { createRoot, hydrateRoot } from 'react-dom/client';
// Fraunces with its optical-size axis, as in the design (the headline uses the display cut).
import '@fontsource-variable/fraunces/opsz.css';
import '@fontsource-variable/fraunces/opsz-italic.css';
import '@fontsource-variable/inter';
import '@fontsource/ibm-plex-mono/400.css';
import '@fontsource/ibm-plex-mono/500.css';
import '@fontsource/ibm-plex-mono/600.css';
import './styles.css';
import './hiw.css';
import './cup.css';
import { App } from './App';

// The home page and /weekly come pre-rendered (scripts/prerender.mjs): the app takes over the markup
// that is already there. /unsubscribe comes empty and is drawn here.
const root = document.getElementById('root')!;
const app = (
  <StrictMode>
    <App />
  </StrictMode>
);
if (root.firstElementChild) hydrateRoot(root, app);
else createRoot(root).render(app);
