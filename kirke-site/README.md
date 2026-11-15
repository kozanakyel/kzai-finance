# Kirke website

The landing page of Kirke (kirkeai.org): ask one question about Bitcoin, get a three-page report from the daily record of KZAI's simulated crowd.
A small React + TypeScript site built with Vite, in English and Turkish, served by a Cloudflare Worker that also shows finished reports from R2.

## Commands

```
npm install          # dependencies
npm run dev          # local dev server on http://localhost:5183
npm run build        # type-check and build into ./dist
```

## Deploy

A push to `main` deploys by itself: Cloudflare Workers Builds is connected to this repository, runs `npm run build`, then `npx wrangler deploy` for the Worker `kirke-site` on kirkeai.org and www.kirkeai.org. The Worker's one secret, `KIRKE_API_KEY`, is set on Cloudflare and survives deploys.

## The form is closed for now

Report requests are not open yet. The question card is shown as it will be, but its button is disabled and reads "Coming soon" / "Çok yakında". Nothing is submitted and the page makes no network call.

## Layout

- `src/copy.ts`: every sentence on the page, in both languages.
- `src/components/`: one file per section, in page order (`Header`, `Hero` with `AskForm` and `PriceLine`, `Coins`, `SampleReport`, `HowItWorks`, `DoesAndNot`, `Footer`).
- `src/styles.css`: base, animations, hover and responsive rules. The rest of the styling is inline, as in the design.
- `public/sample/`: the real sample report the page links to (`/sample/`).
- `worker/index.ts`: the only script. It serves a finished report from the `kirke-reports` bucket at `/r/{code}/{id}` (with its PDF and chart images), takes the desk's report files into the bucket at `/api/files/...` with the shared key, and forwards the form to the desk's API at api.kirkeai.org.
- `wrangler.jsonc`: the Worker's config: custom domains, the R2 binding, the rate limit.

Language: Turkish when the browser language starts with `tr`, otherwise English. `?lang=tr` or `?lang=en` overrides it, and the EN/TR toggle is remembered.
