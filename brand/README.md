# brand

The one source of the KZAI, Kirke and Tiresias brand (v2, direction A, December 2026).

```
brand/
  masters/    one drawing per brand (SVG, currentColor): kzai, kzai-compact, kirke, tiresias
  tokens/     tokens.json (colour, type, mark rules) and the generated tokens.css
  fonts/      Oswald Light (OFL), used only to outline the wordmarks
  scripts/    build.py (every file in dist/ + tokens.css + the book), book.py (the brand book)
  dist/       generated files, committed: medallions, flat marks, wordmarks, lockups,
              favicons, app icons, avatars, share cards
  book/       brand-book.html, the brand book (HTML only; open it in a browser)
```

## What each name stands for

| Name | Role | Line |
|:--|:--|:--|
| KZAI | The research lab. A simulated society of AI investors | From individual decisions to collective behaviour. |
| Kirke | The research publication. Real market data beside that society | Real markets. Simulated investors. Behavioural finance. |
| Kirke Weekly | The letter | A Behavioural Finance Research Letter |

The question behind all three: *How do AI agents form beliefs, make decisions and influence one another under uncertainty?*

## Rules in one breath

Black ground, bone ink, one colour per brand (Kirke #E2623A, KZAI #7FB2CC on black and #23465A on light,
Tiresias #E8A93B). Oswald for display, Mona Sans for text, IBM Plex Mono for data. The halftone medallion from
64 px up, the flat mark below. Kirke's site is black; KZAI's site is daylight with a black header. The Kirke Weekly
issue page is black on the web and paper in the PDF.

## Rebuild

```
pip install cairosvg numpy pillow fonttools
python brand/scripts/build.py           # dist/, tokens/tokens.css, book/brand-book.html
python brand/scripts/build.py --sync    # also copy favicons, marks and the seal into the sites and the desk
```

Change a token or a master, run the script, commit the result. Do not edit files in `dist/` by hand.
