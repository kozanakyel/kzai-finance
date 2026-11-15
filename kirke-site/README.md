# Kirke website

The landing page of Kirke (kirkeai.org): ask one question about Bitcoin, get a three-page report from the daily record of KZAI's simulated crowd.
A small React + TypeScript site built with Vite, in English and Turkish, served as static files by a Cloudflare Worker.

## Commands

```
npm install          # dependencies
npm run dev          # local dev server on http://localhost:5183
npm run build        # type-check and build into ./dist
npx wrangler deploy  # publish ./dist and the Worker (run the build first)
```

## The form is closed for now

Report requests are not open yet. The question card is shown as it will be, but its button is disabled and reads "Coming soon" / "Çok yakında". Nothing is submitted and the site makes no network call.

## Layout

- `src/copy.ts`: every sentence on the page, in both languages.
- `src/components/`: one file per section, in page order (`Header`, `Hero` with `AskForm` and `PriceLine`, `Coins`, `SampleReport`, `HowItWorks`, `DoesAndNot`, `Footer`).
- `src/styles.css`: base, animations, hover and responsive rules. The rest of the styling is inline, as in the design.
- `public/sample/`: the real sample report the page links to (`/sample/`).
- `worker/`, `wrangler.jsonc`: the Cloudflare Worker and its config.

Language: Turkish when the browser language starts with `tr`, otherwise English. `?lang=tr` or `?lang=en` overrides it, and the EN/TR toggle is remembered.
