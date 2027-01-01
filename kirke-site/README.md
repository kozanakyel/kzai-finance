# Kirke website

The site of Kirke (kirkeai.org), a behavioural finance research publication: *Real markets. Simulated investors. Behavioural finance.* Kirke studies real on-chain, ETF, derivatives and macro data beside the daily record of KZAI's society of simulated investors, and publishes Kirke Weekly, a behavioural finance research letter. Visitors can also leave a question with their email, and ask for a seat at Kirke Studio (invite only).
A small React + TypeScript site built with Vite, in English, served by a Cloudflare Worker that also serves the weekly and the answers from R2.

## Commands

Node 22. The commands are the same on Linux, macOS and Windows.

```
npm install              # dependencies
npm run dev              # local dev server on http://localhost:5183 (pages only, no /api; the weekly is read from kirkeai.org)
npm run build            # type-check the app and the Worker, build into ./dist, pre-render the pages
npm run preview:worker   # build, then the Worker and the pages together on http://localhost:8787 (a local bucket)
```

`preview:worker` reads the Worker's keys (`KIRKE_API_KEY`, `TURNSTILE_SECRET` when set) from the one `.env` at the repo root; there is no `.env` or `.dev.vars` in this folder.

`npm run preview:worker` uses a local, empty copy of the bucket, so the weekly list is empty there. It runs `wrangler dev --no-infer-origin-from-routes`: without that flag wrangler dev shows the Worker the address http://kirkeai.org, and the Worker's http-to-https redirect sends every request away.

The build pre-renders the app's pages (`scripts/prerender.mjs`, from `src/entry-server.tsx`): `dist/index.html`, `weekly.html`, `how-it-works.html`, `studio.html` and `privacy.html` carry their text, so a reader without JavaScript, a crawler or an agent reads them; the browser then hydrates them. `unsubscribe.html` is drawn in the browser.

## Deploy

A push to `main` that changes `kirke-site/` deploys it: `.github/workflows/deploy-kirke-site.yml` at the repo root runs `npm run build`, then `npx wrangler deploy` for the Worker `kirke-site` on kirkeai.org and www.kirkeai.org, then sends the Worker's secrets (`KIRKE_API_KEY`, `TURNSTILE_SECRET`) from the repo's `PROD_ENV` secret. A name left empty there is not sent, and the value on Cloudflare stays.

## Pages

- `/`: what Kirke is, the question form, the newsroom band, the latest issue (its first three pages fanned out, or its title card when the pages are not in the bucket). The Worker writes the newest issue's number, week and title into the pre-rendered page.
- `/weekly`: the list of issues, newest first, read from `/weekly/index.json`.
- `/how-it-works`: the method: the procedure from two sources to a published letter (Figure 1, also in the Kirke README as `docs/readme/kirke-method.png`), the sceptic agent's tests, one real week put to a test (Figure 2), what the method cannot show, and how readers' questions are answered. Keep it in step with `kirke/agents/letter`, `kirke/agents/sceptic` and `kirke/app/crowd`.
- `/studio`: Kirke Studio, the chat with Kirke, invite only: the pitch, a real Studio turn, the features, two phone screens and the waitlist form (`src/components/Studio.tsx`). The form posts `{email, note}` to the Worker's `POST /api/studio-access`, which forwards it to the desk's `/studio/waitlist`; the owner approves guests inside Studio. Its pictures are `public/studio/*.webp`.
- `/privacy`: we keep the question and the email only to reply; no cookies; how to stop the mails and have them deleted. Linked under the form and in the footer.
- `/weekly/{n}`, `/weekly/{n}/report.pdf` and `/weekly/{n}/page-{1,2,3}.jpg`: an issue, its PDF and the images of its first three pages, from the bucket (`weekly/{n}/index.html`, `report.pdf`, `page-1.jpg`...). The desk adds the page images at publish time. The Worker writes the issue's canonical link, Open Graph and Twitter tags and a JSON-LD Article into its head on the way out (title and dek from `weekly/index.json`); the stored file is not changed. `/weekly/latest` redirects to the newest issue; `/weekly/{n}.html` to `/weekly/{n}`.
- `/robots.txt`, `/sitemap.xml` (home, `/weekly`, `/how-it-works`, `/studio`, `/privacy` and every issue, with its date), `/llms.txt` (what Kirke is, the issues, the question desk) and `/llms-full.txt` (the newest issue as plain text): written by the Worker.
- Any other address: the 404 page, with status 404.
- `/weekly/drafts/{secret}` and `/a/{code}/{secret}` (each with `/report.pdf`): a draft of an issue, and the answer to one question. Unlisted: only their link opens them, and they are sent with `X-Robots-Tag: noindex`, `Cache-Control: private, no-store` and no referrer.
- `/haftalik` and `/haftalik/1`, the old addresses, redirect permanently to `/weekly` and `/weekly/1` (`public/_redirects`).
- `/unsubscribe?token=...`: the link under every mail. The page has one button; nothing changes until it is pressed.

Issues are not published from this repository. Kirke's desk writes a draft to the bucket, the owner reads it, and on his word the desk copies it to `weekly/{n}/` and puts it at the top of `weekly/index.json` (`publish_issue` in the desk's `app/documents/store.py`). The site shows it at once; no deploy is needed. Nothing under `runs/` (the desk's record of each run) is ever served.

## The question form

The form posts JSON to the site's own Worker: `POST /api/requests` with `{question, email, lang, consent}`. The Worker checks it (same origin, JSON, at most 4 KB, five posts a minute per visitor, question 10 to 600 characters, a plausible email, consent) and forwards it to the desk's API at `api.kirkeai.org/requests` with the shared key. Nothing is answered automatically: the desk stores the question, mails "we have your question", and a person reads it.

What the form says for each answer: 201 the question arrived; 409 this email already has an open question; 429 `full_today` the desk has its five questions for today (any other 429 is the Worker's own per-minute limit); 503 the desk is closed, or the Worker has no key; 422 the fields are wrong; anything else, and a failed connection, get their own sentence. No queue position, no delivery day, no promise of a report.

## Layout

- `src/copy.ts`: every sentence on the pages.
- `src/issues.ts`: the list of issues, fetched from `/weekly/index.json` and shared by the home page and `/weekly`.
- `src/week.ts`: the week an issue covers ('8–14 November 2026'), shared by the app and the Worker.
- `src/components/`: the home page, one file per section in page order (`Header`, `Hero` with `AskForm` and `PriceLine`, `HowItWorks`, `LatestIssue`, `Coins`, `DoesAndNot`, `Footer`), then `Weekly` (the list of issues), `HowKirkeWorks` (`/how-it-works`), `Studio` (`/studio`), `Privacy` (`/privacy`) and `Unsubscribe`. `hiw.tsx` and `hiw.css` are the shared diagram pieces.
- `src/entry-server.tsx`, `scripts/prerender.mjs`: the build-time pre-render.
- `src/styles.css`: base, animations, hover and responsive rules. The rest of the styling is inline, as in the design.
- `public/og/kirke-og.png`: the share image (1200×630) for every page and issue.
- `worker/index.ts`: the only script, run first for every request. It sends http:// and www.kirkeai.org to https://kirkeai.org (301), puts the security headers on every page (HSTS, a Content-Security-Policy for the app and a stricter one for the pages from the bucket, `X-Frame-Options: DENY`, `Referrer-Policy`), serves the app's pages and answers 404 for anything else, writes robots.txt, the sitemap and the llms files. It serves the weekly, its drafts and the answers from the `kirke-reports` bucket (and the old reports at `/r/{code}/{id}`). It only reads the bucket: the desk writes its files straight to R2 over the S3 API. It forwards the question form (`/api/requests`) and the unsubscribe button (`/api/unsubscribe`) to the desk's API at api.kirkeai.org.
- `worker/tsconfig.json`: type-checks the Worker (part of `npm run build`).
- `wrangler.jsonc`: the Worker's config: custom domains, the R2 binding, the script runs first for every path, the rate limit.

Language: the site and the weekly are in English. The question form has one language choice, English or Turkish, for the language the question is written in; it is sent as `lang` (`en` or `tr`).
