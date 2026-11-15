# Kirke website

The site of Kirke (kirkeai.org): Kirke Weekly, a weekly research letter on Bitcoin whose own source is the daily record of KZAI's simulated crowd, set beside real on-chain, ETF, derivatives and macro data. Visitors can also leave a question with their email.
A small React + TypeScript site built with Vite, in English, served by a Cloudflare Worker that also shows finished reports from R2.

## Commands

```
npm install              # dependencies
npm run dev              # local dev server on http://localhost:5183 (pages only, no /api)
npm run build            # type-check and build into ./dist
npm run preview:worker   # build, then the Worker and the pages together on http://localhost:8787
```

## Deploy

A push to `main` deploys by itself: Cloudflare Workers Builds is connected to this repository, runs `npm run build`, then `npx wrangler deploy` for the Worker `kirke-site` on kirkeai.org and www.kirkeai.org. The Worker's one secret, `KIRKE_API_KEY`, is set on Cloudflare and survives deploys.

## Pages

- `/`: what Kirke is, a link to the latest issue, the question form.
- `/weekly`: the list of issues, newest first.
- `/weekly/1`: an issue. Each issue is a finished, static page: `public/weekly/{n}.html`.
- `/haftalik` and `/haftalik/1`, the old addresses, redirect permanently to `/weekly` and `/weekly/1` (`public/_redirects`).
- `/unsubscribe?token=...`: the link under every mail. The page has one button; nothing changes until it is pressed.

To publish an issue: put its page at `public/weekly/{n}.html` (a full HTML document; keep the small `site-nav` links to `/` and `/weekly` above and below the sheet, as in issue 1) and add it to the top of the list in `src/issues.ts`. The home page and `/weekly` read that list.

## The question form

The form posts JSON to the site's own Worker: `POST /api/requests` with `{question, email, lang, weekly_opt_in, consent}`. The Worker checks it (same origin, JSON, at most 4 KB, five posts a minute per visitor, question 10 to 600 characters, a plausible email, consent) and forwards it to the desk's API at `api.kirkeai.org/requests` with the shared key. Nothing is answered automatically: the desk stores the question, mails "we have your question", and a person reads it.

What the form says for each answer: 201 the question arrived; 409 this email already has an open question; 429 `full_today` the desk has its five questions for today (any other 429 is the Worker's own per-minute limit); 503 the desk is closed, or the Worker has no key; 422 the fields are wrong; anything else, and a failed connection, get their own sentence. No queue position, no delivery day, no promise of a report.

## Layout

- `src/copy.ts`: every sentence on the pages.
- `src/issues.ts`: the issues of the weekly.
- `src/components/`: the home page, one file per section in page order (`Header`, `Hero` with `AskForm` and `PriceLine`, `LatestIssue`, `HowItWorks`, `Coins`, `DoesAndNot`, `Footer`), then `Weekly` (the list of issues) and `Unsubscribe`.
- `src/styles.css`: base, animations, hover and responsive rules. The rest of the styling is inline, as in the design.
- `public/weekly/`: the issues.
- `worker/index.ts`: the only script. It serves a finished report from the `kirke-reports` bucket at `/r/{code}/{id}` (with its PDF and chart images), takes the desk's report files into the bucket at `/api/files/...` with the shared key, and forwards the question form (`/api/requests`) and the unsubscribe button (`/api/unsubscribe`) to the desk's API at api.kirkeai.org.
- `wrangler.jsonc`: the Worker's config: custom domains, the R2 binding, the rate limit.

Language: the site and the weekly are in English. The question form has one language choice, English or Turkish, for the language the question is written in; it is sent as `lang` (`en` or `tr`).
