# Kirke website

The site of Kirke (kirkeai.org): Kirke Weekly, a weekly research letter on Bitcoin whose own source is the daily record of KZAI's simulated crowd, set beside real on-chain, ETF, derivatives and macro data. Visitors can also leave a question with their email.
A small React + TypeScript site built with Vite, in English, served by a Cloudflare Worker that also serves the weekly and the answers from R2.

## Commands

```
npm install              # dependencies
npm run dev              # local dev server on http://localhost:5183 (pages only, no /api; the weekly is read from kirkeai.org)
npm run build            # type-check and build into ./dist
npm run preview:worker   # build, then the Worker and the pages together on http://localhost:8787 (a local bucket)
```

`npm run preview:worker` uses a local, empty copy of the bucket; `node scripts/move-issue-1.mjs --local` puts issue 1 in it.

## Deploy

A push to `main` deploys by itself: Cloudflare Workers Builds is connected to this repository, runs `npm run build`, then `npx wrangler deploy` for the Worker `kirke-site` on kirkeai.org and www.kirkeai.org. The Worker's one secret, `KIRKE_API_KEY`, is set on Cloudflare and survives deploys.

## Pages

- `/`: what Kirke is, a link to the latest issue, the question form.
- `/weekly`: the list of issues, newest first, read from `/weekly/index.json`.
- `/weekly/{n}` and `/weekly/{n}/report.pdf`: an issue and its PDF, from the bucket (`weekly/{n}/index.html`, `report.pdf`). `/weekly/latest` redirects to the newest issue; `/weekly/{n}.html` to `/weekly/{n}`.
- `/weekly/drafts/{secret}` and `/a/{code}/{secret}` (each with `/report.pdf`): a draft of an issue, and the answer to one question. Unlisted: only their link opens them, and they are sent with `X-Robots-Tag: noindex`, `Cache-Control: private, no-store` and no referrer.
- `/haftalik` and `/haftalik/1`, the old addresses, redirect permanently to `/weekly` and `/weekly/1` (`public/_redirects`).
- `/unsubscribe?token=...`: the link under every mail. The page has one button; nothing changes until it is pressed.

Issues are not published from this repository. Kirke's desk writes a draft to the bucket, the owner reads it, and on his word the desk copies it to `weekly/{n}/` and puts it at the top of `weekly/index.json` (`publish_issue` in the desk's `app/documents/store.py`). The site shows it at once; no deploy is needed. Nothing under `runs/` (the desk's record of each run) is ever served.

## The question form

The form posts JSON to the site's own Worker: `POST /api/requests` with `{question, email, lang, weekly_opt_in, consent}`. The Worker checks it (same origin, JSON, at most 4 KB, five posts a minute per visitor, question 10 to 600 characters, a plausible email, consent) and forwards it to the desk's API at `api.kirkeai.org/requests` with the shared key. Nothing is answered automatically: the desk stores the question, mails "we have your question", and a person reads it.

What the form says for each answer: 201 the question arrived; 409 this email already has an open question; 429 `full_today` the desk has its five questions for today (any other 429 is the Worker's own per-minute limit); 503 the desk is closed, or the Worker has no key; 422 the fields are wrong; anything else, and a failed connection, get their own sentence. No queue position, no delivery day, no promise of a report.

## Layout

- `src/copy.ts`: every sentence on the pages.
- `src/issues.ts`: the list of issues, fetched from `/weekly/index.json` and shared by the home page and `/weekly`.
- `src/components/`: the home page, one file per section in page order (`Header`, `Hero` with `AskForm` and `PriceLine`, `LatestIssue`, `HowItWorks`, `Coins`, `DoesAndNot`, `Footer`), then `Weekly` (the list of issues) and `Unsubscribe`.
- `src/styles.css`: base, animations, hover and responsive rules. The rest of the styling is inline, as in the design.
- `scripts/move-issue-1.mjs`: moves issue 1, which was a static page here (`public/weekly/1.html`), into the bucket. Run once; then the file can go.
- `worker/index.ts`: the only script. It serves the weekly, its drafts and the answers from the `kirke-reports` bucket (and the old reports at `/r/{code}/{id}`), takes the desk's files into the bucket at `/api/files/...` with the shared key (keys under `weekly/`, `answers/`, `runs/` and `u/` only), and forwards the question form (`/api/requests`) and the unsubscribe button (`/api/unsubscribe`) to the desk's API at api.kirkeai.org.
- `wrangler.jsonc`: the Worker's config: custom domains, the R2 binding, which paths run the script first, the rate limit.

Language: the site and the weekly are in English. The question form has one language choice, English or Turkish, for the language the question is written in; it is sent as `lang` (`en` or `tr`).
