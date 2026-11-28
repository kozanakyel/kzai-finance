// Build-time only (scripts/prerender.mjs): the home page and /weekly as HTML, so that a reader without
// JavaScript, a crawler or an agent gets the text. The browser then hydrates the same tree (main.tsx).
import { StrictMode } from 'react';
import { renderToString } from 'react-dom/server';
import { App, type Page } from './App';

export function render(page: Page): string {
  return renderToString(
    <StrictMode>
      <App page={page} />
    </StrictMode>,
  );
}
