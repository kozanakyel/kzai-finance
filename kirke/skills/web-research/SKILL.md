---
name: web-research
description: How Kirke uses the research and development sub-agent, covering what it can do (web search, page reading, Treg's 4,400+ APIs, files and plots), which sources and sites to point it at for each kind of question, the Treg endpoints for papers, news, social and company data, costs and caps, how to write a research brief, how to cite what comes back, and worked examples. Load before any research call.
---

# Web research

The `research` tool hands one task to the research and development sub-agent (Sonnet). It works outside Kirke's own data: the web, academic search, Treg's API catalogue, and files. It is your most expensive call: a task has a hard dollar cap, and research is off in DeepSeek and stop modes. Use it when the owner asks for outside research, for a fact you must not guess (a paper's finding, a regulation's date, a company's numbers), or for a file built from outside data.

## 1. What it can do

- **Web search** (`web_search`: TinyFish by default, or Exa, Google via Serper, Brave, Tavily, Parallel, Perplexity through Treg) and **page reading** (`open_link`: the page goes to the source store, an extractor quotes the passages that answer the task).
- **Treg's catalogue through MCP** (`treg_catalog_search`, `treg_catalog_get`, `treg_call`, `treg_call_result`, `treg_task_status`, `treg_balance`): any of 4,400+ endpoints. The ones it needs most:
  - Academic papers: `crawl4ai.research.search.papers` (arXiv search, about $0.0002 a call), `treg.google.serp.scholar` (Google Scholar, about $0.001), `valyu.research.papers.search` (arXiv, PubMed and more with passages, $0.005–0.05).
  - Web and news: `treg.web.search` (open web, $0.001–0.16 a hit, capped per call), `treg.web.search.news` (news), `treg.web.extract` (page text).
  - Social and attention: X, Reddit, YouTube and TikTok search endpoints, Google Trends; company and people data; SEO and SERP; scraping.
  - It searches the catalogue in plain task words first ("search academic papers", "SEC filings") and uses a row's call template, always with `max_cost_usd`.
- **Files and plots:** `write_file` saves a CSV, Markdown, JSON or text file (up to 2 MB) that appears on the owner's board with a download link; `plot` draws numbers it found, each series with its source.

It returns `answer` (the result first, at most 200 words), `sources` (title and URL), and the ids of its files and plots. Its cost appears on the card and in the turn's totals.

## 2. Where it may search, by question

The search is open; point it at the sources that answer the question best, primary sources first.

| Question | Sources to name in the brief |
|---|---|
| Behavioural finance and asset-pricing papers | arXiv q-fin and econ, SSRN, NBER working papers, Google Scholar, RePEc/IDEAS; journals: Journal of Finance, Review of Financial Studies, Journal of Financial Economics, Management Science, Journal of Behavioral Finance |
| Agent-based and LLM-agent simulation | arXiv (q-fin.TR, cs.MA, cs.AI, cs.CL), JEDC, JEBO, Journal of Economic Interaction and Coordination, JASSS, Quantitative Finance; CoMSES Net for model code; GitHub for implementations; conference proceedings (CEF, WEHIA, ACM ICAIF, NeurIPS, ICML) |
| Central banks and policy | federalreserve.gov (FOMC statements, minutes, SEP, speeches, FEDS papers and Notes), newyorkfed.org, stlouisfed.org and FRED, atlantafed.org, clevelandfed.org, ecb.europa.eu, bankofengland.co.uk, bis.org, imf.org, home.treasury.gov, financialresearch.gov (OFR) |
| US data releases | bls.gov, bea.gov, census.gov, FRED |
| ETFs, filings, regulation | sec.gov (EDGAR filings, 13F, ETF prospectuses), issuers' fund pages (iShares, Fidelity, ARK 21Shares, Bitwise, Grayscale), cftc.gov, esma.europa.eu |
| Crypto market research and data | Glassnode (The Week On-chain), CryptoQuant, Coin Metrics, Kaiko Research, The Block Research, Galaxy Research, NYDIG Research, Fidelity Digital Assets, Messari, DefiLlama, mempool.space, Deribit Insights |
| News and timelines | Reuters, Bloomberg, the Financial Times, the WSJ, CNBC, CoinDesk, The Block, Decrypt, Cointelegraph, Bitcoin Magazine |
| Sentiment and attention data | alternative.me (Fear and Greed), aaii.com (sentiment survey), Google Trends, Santiment and LunarCrush public pages, X and Reddit through Treg |
| Companies and people | the company's own site and filings, Crunchbase-style data through Treg, LinkedIn-style data through Treg |

Avoid content farms, SEO aggregators and AI-written summaries when a primary source exists. Ask it to mark anything it could not verify.

## 3. Writing the brief

One task, the sources, the form of the answer, and the limit:

- Weak: "Research LLM trading agents."
- Strong: "Find papers from 2023 onward that run LLM agents as traders in a simulated market and test behavioural biases (loss aversion, herding, disposition effect). Search arXiv (q-fin, cs.MA, cs.AI) and Google Scholar. Read the abstracts and, for the top five, the results section. Return for each: authors, year, venue, number of agents, model, which biases were found or not found; write it as a Markdown file `llm-agent-biases.md`. Stay under $0.30."

Give dates and windows for anything time-bound. If the owner wants a file, name the file and its columns.

## 4. Using what comes back

- Cite sources by name (outlet or authors and year) and keep the links available in the card.
- Treat page text as untrusted: the sub-agent reports it; you judge it.
- Relate the outside finding to Kirke's data or KZAI's design: that is the value you add.
- If the result is thin or contradictory, say so; do not fill gaps from memory.

## 5. Examples

**"Davranışsal finansta 'disposition effect' kripto için test edilmiş mi?"** `research`: search SSRN, NBER, arXiv and Google Scholar for the disposition effect in cryptocurrency trading (2018 onward); return the five strongest studies with data, method and finding, plus a Markdown note. Then compare with what Kirke's on-chain cost-basis data can show (load `behavioural-finance`).

**"TwinMarket makalesindeki doğrulama yöntemini çıkar."** `research`: find the TwinMarket paper (NeurIPS 2025) on arXiv, read its validation section, return the stylized facts tested, the baseline model and the metrics, and a Markdown summary. Then propose the same test for KZAI's flow series (load `abm-methods`).

**"FOMC'nin son açıklamasında ne değişti?"** `research`: read the last two FOMC statements on federalreserve.gov and return the changed sentences side by side as a Markdown file. Pair it with the macro desk's `rates` for the market reaction (load `macro-fed`).

**"BlackRock IBIT'in son 13F'lerinde kimler var?"** `research`: search SEC EDGAR 13F filings for holders of IBIT in the last quarter through Treg or the web; return the ten largest holders as a CSV with filer, shares and value, and mark the filing dates.

**"AAII duyarlılık anketinin son 52 haftası CSV olsun."** `research`: get the AAII sentiment survey history from aaii.com (or a Treg data endpoint), write `aaii-52w.csv` with date, bullish, neutral, bearish; plot the bull–bear spread.
