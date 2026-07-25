# KZAI Finance — Value Proposition Canvas (Visual)

> **What this is:** the Strategyzer Value Proposition Canvas for KZAI, rendered visually so it reads at a glance in GitHub and the VS Code Markdown preview.
> **Companion to:** [ROADMAP.md §9](ROADMAP.md#9-business-evaluation--value-proposition-canvas--6-month-outlook) (single-file summary) · **Docs hub:** [README.md](README.md)
> **Primary segment:** serious retail / prosumer crypto traders & investors. *(Secondary, later: research desks, funds, exchanges via API.)*
>
> The two halves must **fit**: the right side (customer) is discovered, the left side (KZAI) is designed to match it. [§4 Fit tracker](#4-fit-tracker--what-we-cover-what-we-dont-yet) is where we score that match and update it as new research notes arrive.

---

## 1. The canvas at a glance

The value map (what KZAI builds) sits opposite the customer profile (what the trader needs). Read each row as a **fit pair** — the KZAI cell on the left exists to answer the customer cell on the right.

| 🟦 **VALUE MAP** — what KZAI delivers | ⇄ | 🟩 **CUSTOMER PROFILE** — the prosumer trader |
| :-- | :--: | :-- |
| **🎯 Gain Creators**<br/>• Herding gauge + trap probability + market-maker incentive<br/>• Statistically validated engine (fat tails, volatility clustering)<br/>• "Build your own market" population playground | ⇄ | **★ Gains** (desired)<br/>• Explainable "who's positioned where, who gets trapped"<br/>• Early warning on crowded trades<br/>• Confidence scores they can size risk with |
| **💼 Products & Services**<br/>• Daily Bloomberg-style report (MD/PDF, cited)<br/>• Interactive simulation dashboard<br/>• Track-record page (hit rate + calibration) | ⇄ | **◆ Customer Jobs**<br/>• Understand *why* the market moves, not just direction<br/>• Get institutional-grade research on a retail budget<br/>• Decide with clear invalidation conditions |
| **🩹 Pain Relievers**<br/>• Public track record vs honest baselines (anti-black-box)<br/>• Every claim carries an invalidation condition + risk note<br/>• Scenario probabilities instead of one absolute call | ⇄ | **✖ Pains**<br/>• Black-box signal services with no verifiable accuracy<br/>• FOMO / panic cause their worst losses<br/>• Simplistic sentiment (positive=buy fails near resistance) |

---

## 2. The fit — how the two halves connect

```mermaid
flowchart LR
    subgraph VM["🟦 VALUE MAP — KZAI"]
        direction TB
        GC["🎯 Gain Creators<br/>herding gauge · trap probability<br/>validated engine · playground"]
        PS["💼 Products & Services<br/>daily cited report · dashboard<br/>track-record page"]
        PR["🩹 Pain Relievers<br/>public track record vs baselines<br/>invalidation conditions · scenarios"]
    end
    subgraph CP["🟩 CUSTOMER PROFILE — prosumer trader"]
        direction TB
        GN["★ Gains<br/>explainable positioning<br/>trap warnings · usable confidence"]
        GJ["◆ Jobs<br/>understand *why* · cheap research<br/>decide with invalidation"]
        PN["✖ Pains<br/>black-box signals · FOMO/panic<br/>simplistic sentiment"]
    end
    GC -. creates .-> GN
    PS -. enables .-> GJ
    PR -. relieves .-> PN

    classDef vmap fill:#1e3a8a,stroke:#3b82f6,color:#ffffff;
    classDef cprof fill:#14532d,stroke:#22c55e,color:#ffffff;
    class GC,PS,PR vmap;
    class GN,GJ,PN cprof;
```

**Fit thesis:** the trader's single strongest pain — *"no verifiable accuracy, everything is a black box"* — is answered by KZAI's single strongest differentiator — *the public, calibrated track record vs honest baselines*. That is exactly why the [ROADMAP](ROADMAP.md) builds the validation layer (Phase 3A) **first**, before any polish or monetization.

---

## 3. Detailed content

### 3.1 Customer profile (discovered — the trader)

| ◆ Jobs (functional / emotional / social) | ✖ Pains (ranked) | ★ Gains (desired) |
| :-- | :-- | :-- |
| Understand *why* the market moves, not just which way | **1.** Signal services are black boxes with no verifiable accuracy | Explainable insight: who is doing what, who gets trapped |
| Avoid being the exit liquidity (bull/bear traps) | **2.** FOMO and panic cause their worst losses | Early warning on crowded trades + trap probability |
| Manage risk around news / volatility events | **3.** Sentiment tools are simplistic (positive=buy fails near resistance) | Context-aware reads (sentiment × market phase × positioning) |
| Get institutional-quality research without a Bloomberg budget | **4.** Information overload from feeds, influencers, dashboards | One daily, structured, cited report with clear invalidation |
| Trust the tool they pay for (emotional/social) | **5.** Everyone claims accuracy; no one shows a track record | Public, honest track record vs baselines |

### 3.2 Value map (designed — KZAI)

| 💼 Products & Services | 🩹 Pain Relievers | 🎯 Gain Creators |
| :-- | :-- | :-- |
| Daily Bloomberg-style report (MD/PDF, cited) | Public track record with calibration + honest baselines (vs XGBoost, always-UP, persistence) — the anti-black-box | Herding gauge + trap probability + market-maker incentive view |
| Interactive simulation dashboard (population, MM, game theory, herding, scenarios) | Every claim carries an invalidation condition and risk warning | Statistically validated engine (fat tails, volatility clustering) — a "realism score" no competitor shows |
| Track-record page (hit rate, calibration) | Scenario-based probabilities instead of one absolute prediction | Population playground: users test their own market assumptions (M2) |
| Population engine playground + GA-calibrated parameters (M2–M3) | Behavioral framing helps users recognize their own FOMO/panic | Calibrated confidence scores users can actually size risk with |

---

## 4. Fit tracker — what we cover, what we don't (yet)

> This is the **recurring evaluation table**. When new research notes arrive, we ask of each idea: *does it strengthen an existing fit, open a new one, or is it out of scope?* — and update the Status column. Legend: ✅ covered · 🟡 partial · ⬜ roadmap/not yet.

| Customer pain / desired gain | KZAI answer | Status | Where |
| :-- | :-- | :--: | :-- |
| Black-box, no verifiable accuracy | Public track record vs baselines + calibration | ✅ | Phase 3A (M1) |
| Being exit liquidity / traps | Herding gauge + trap probability + MM incentive | ✅ | Phase 2 + herding fields (M1) |
| Understand *why* the market moves | 6 personality agents + population pressure + game theory | ✅ | Phase 2 (done) |
| Institutional research on a budget | Daily cited MD/PDF report | ✅ | Phase 1 (done) |
| Decide with clear invalidation | `invalidation_condition` + `risk_warning` in every result | ✅ | Phase 2 (done) |
| Statistically credible simulation | Stylized-facts metrics + realism score vs real BTC | 🟡 | metrics M1, validated engine M2 |
| Simplistic sentiment | Context stats (regime/vol) feed prompts; full interpreter later | 🟡 | context M1, interpreter backlog |
| Usable, calibrated confidence | Confidence buckets vs observed accuracy | 🟡 | evaluator M1, tighter after track record grows |
| Test my own market assumptions | Population engine playground | ✅ | shipped M2 ([plan 008](plans/008-engine-playground.md) — `5_Population_Engine.py`) |
| Trust improves with a long record | Automated daily runs → 30/60+ day record | ⬜ | M3 |
| Realistic AI-participant dynamics | AI-trading-agent bots + human↔AI feedback loop | ⬜ | M4 |
| Mobile access | React Native / Flutter on shared API | ⬜ | post-gate (M5+) |
| Recognize my own behavioral mistakes (FOMO/panic) | Behavioral self-mirror: score the user's recent decisions vs the 7-bias taxonomy | ⬜ | backlog (post-M1); taxonomy validated by MS MSVA guide |

**Explicitly out of scope (by design):** selling buy/sell signals, personalized financial advice, guaranteed returns, HFT/execution. KZAI sells *simulation, research, and reports* — "not financial advice" everywhere.

---

## 5. Product evolution gates

Each surface is a bet; advance only when its trigger fires. Cost stays near zero until demand is proven.

```mermaid
flowchart LR
    A["🖥️ Streamlit demo<br/>M1–M4 · ~$0 (free hosting, Supabase free tier)"]
    B["🔌 FastAPI AI server<br/>auth + paid tier · M5+ · small VPS"]
    C["📱 Mobile app<br/>React Native / Flutter · shared API"]
    D["📝 Research write-up / blog<br/>free marketing + credibility"]
    A -->|">20 engaged users OR payment interest"| B
    B -->|"retention proven on web"| C
    A -->|"validation results published"| D
```

**Monetization experiments already possible on Streamlit:** waitlist form, gated "premium report" page, Stripe payment link.

---

## 6. Six-month business outlook

```mermaid
timeline
    title KZAI Business Progress (Aug 2026 → Jan 2027)
    M1 Aug : Foundation shipped : App demo-able to first testers
    M2 Sep : Engine realism proven : Playground = shareable wow demo
    M3 Oct : Automation + calibration : Credibility assets forming
    M4 Nov : Public launch + decision gate : Documented hit rate vs baselines
    M5 Dec : API server + paid pilot (if gate passed) : First registered users
    M6 Jan : Revenue experiment + multi-asset : First payers or documented pivot
```

| Month | Business milestone | KPI targets |
| :-- | :-- | :-- |
| **M1** (Aug) | Foundation shipped; app demo-able to first testers | ≥10 persisted simulation days · app pages functional · LLM cost < $5/mo |
| **M2** (Sep) | Engine realism demonstrated; playground is a shareable demo | Kurtosis > 0 and positive abs-ACF reproduced · 5 external testers give feedback |
| **M3** (Oct) | Automation on; calibration beats hand-tuning | ≥30 automated track-record days · calibrated θ wins out-of-sample · GA dashboard live |
| **M4** (Nov) | **Public demo + research write-up; decision gate** | Public app live · ≥60 track-record days · ≥25 demo users · documented hit rate vs baselines |
| **M5** (Dec) | If gate passed: API server + auth + premium-report waitlist | ≥50 registered users OR ≥10 waitlist signups · daily-run uptime > 95% |
| **M6** (Jan) | First revenue experiment + multi-asset (ETH, PAXG already supported) | First paying users OR documented pivot · 2–3 assets simulated daily |

**Standing risks & mitigations:** (1) *storytelling without validation* → solved by build order (validation first); (2) *endless engine-building without a public artifact* → app ships Month 1, launch forced in M4; (3) *GA overfitting* → walk-forward gate in M3; (4) *LLM cost creep* → cost policy in [ROADMAP §4](ROADMAP.md#4-llm-cost-policy-hard-rules), KPI tracks $/month; (5) *solo-dev burnout* → each month has a shippable exit; the plan degrades gracefully.

---

*For informational purposes only. Not financial advice.*
