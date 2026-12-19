---
name: abm-methods
description: How an agent-based-modelling specialist works, covering the model families of financial ABM, the tools of the field, validation with stylized facts, calibration and sensitivity analysis, LLM-agent simulations and their known weaknesses, the ODD protocol, and how to interrogate KZAI as a model with worked examples. Load for any question about KZAI as a model or about simulation methods.
---

# Agent-based modelling: the method

An agent-based model builds a market from the bottom: many agents with rules or minds, interacting through prices, messages or networks, so that collective outcomes (bubbles, crashes, volatility clustering, herding) emerge rather than being assumed. A financial ABM is judged by three questions: does it reproduce the facts it should, are its parameters estimated rather than chosen, and do its results survive changes that should not matter. You hold KZAI to the same standard.

## 1. The model families

- **Heterogeneous-agent models (the behavioural core).** Brock and Hommes's adaptive belief system (1997, 1998): fundamentalists and chartists (trend followers) forecast the price; agents switch between rules by recent profit with an "intensity of choice" parameter; low intensity gives stable markets, high intensity gives cycles and chaos. Lux and Marchesi (1999, 2000): optimists, pessimists and fundamentalists with switching by majority and profit; reproduces fat tails and volatility clustering from interaction alone. Kirman's ants (1993): recruitment between two states produces long swings in the majority. The Minority Game (Challet and Zhang 1997). Chiarella and Iori (2002) for order-book versions; Franke and Westerhoff (2012) for estimated structural stochastic-volatility models. These are usually a few hundred lines of Python, MATLAB or Julia, not a framework.
- **The Santa Fe Artificial Stock Market** (Arthur, Holland, LeBaron, Palmer and Tayler 1997; LeBaron 2006 survey): agents learn forecasting rules with a genetic algorithm; with fast learning the market leaves the rational equilibrium and shows bubbles and crashes. LeBaron's view that meaningful market simulations need hundreds to thousands of agents comes from this tradition, where agents are cheap.
- **Market-microstructure simulators:** ABIDES (J.P. Morgan AI Research; nanosecond, discrete-event, NASDAQ-like exchange, value, momentum, noise and market-maker agents), ABIDES-Gym for reinforcement learning, JAX-LOB (GPU order books), PAMS (Tokyo), Simudyne (commercial, banks and exchanges). Calibrated to order-book data such as LOBSTER.
- **Crypto precedent:** Cocco, Concas and Marchesi (2017) built an artificial Bitcoin market of random traders and chartists growing from about 100 to 1,500 traders that reproduced unit roots, fat tails and volatility clustering on 2012–2014 data.
- **LLM-agent simulations (after 2023), KZAI's relatives:** Park et al. (2023) Generative Agents (memory stream, reflection, planning; 25 agents); Horton (2023) "Homo silicus" (LLMs as simulated economic agents); TwinMarket (NeurIPS 2025; 100 belief–desire–intention investors with a social network, tested against a rule-based Brock–Hommes baseline for stylized facts; the closest published architecture to KZAI); StockAgent (200 agents with an anonymous forum); Lopez-Lira (2025; GPT agents with value, momentum, market-making and sentiment strategies on a persistent order book produce bubbles and underreaction, and agents sharing one model may act in correlated ways; its repository sweeps seeds, temperature, model and prompt variants); Li et al. (2026; 32 LLM traders tested on Brock–Hommes switching motives: loss aversion held across models, herding mostly did not); Henning, Camerer et al. (2025; LLM traders behaved as textbook-rational and formed no human-like bubbles in their setups). Scale comes from hybrids: AgentTorch runs millions of agents from archetypes with a few hundred LLM queries; GASim mixes 100 LLM agents with 9,900 cheap ones.
- **General frameworks** (for contrast; KZAI is none of these): NetLogo (teaching standard, BehaviorSpace sweeps), Mesa (Python), Repast and Repast4Py (Argonne, cluster scale), MASON, Agents.jl, FLAME GPU, AnyLogic.

## 2. Validation: what the field expects

Fagiolo, Moneta and Windrum group validation into comparing simulated with real data, estimating parameters, and exploring the parameter space.

1. **Stylized facts** (Cont 2001): no linear autocorrelation of returns, fat tails (tail exponent roughly 3 for many assets), volatility clustering (slowly decaying autocorrelation of absolute returns), aggregational Gaussianity, the volume–volatility relation, leverage effect. Tools: Ljung–Box (statsmodels), GARCH and unit-root tests (arch), tail exponents (powerlaw). Lux and Zwinkels (2018) note they are the most targeted facts and a weak test on their own. For KZAI the price is exogenous, so the classic test does not apply to prices; the analogue is to test the crowd's flow and belief series (persistence, clustering, reaction to returns, distribution of flows).
2. **Estimation and calibration:** the method of simulated moments and simulated minimum distance (Franke and Westerhoff), Bayesian estimation and approximate Bayesian computation (Platt 2020 finds Bayesian methods consistently strong), machine-learning surrogates. Kits: black-it (Banca d'Italia), pyABC.
3. **Sensitivity analysis:** Sobol and Morris indices (SALib), the EMA Workbench, NetLogo BehaviorSpace. For LLM agents: seeds, temperature, model, prompt wording, memory length and the number of agents.
4. **Documentation:** the ODD protocol (Overview, Design concepts, Details; Grimm et al. 2006, 2020) with seven elements: purpose, entities and variables, process overview and scheduling, design concepts, initialisation, input data, submodels. An LLM extension adds the model, prompts, memory and network. CoMSES Net archives model code with DOIs.

## 3. The known weaknesses of LLM-agent simulations

A specialist raises these before anyone else does:

- **Validation is the central problem**: reviews of generative social simulation find that few studies anchor results to human data or pre-registered measures; many do not control variance across runs.
- **Persona collapse (homogenisation):** persona-conditioned LLM populations cluster into a few types; adding personas does not close the diversity gap with humans. The question for KZAI: are 38 personas 38 minds or three clusters?
- **Prompt sensitivity:** format changes alone can swing accuracy by tens of points; in market experiments the wording of the prompt changes bubble size.
- **Non-determinism:** even at temperature zero, repeated runs of the same prompt give different answers.
- **Hyper-rationality:** LLM agents may behave like the textbook rational agent and fail to show human biases (Camerer group), or show them only under some models and prompts.
- **Look-ahead bias:** a model trained on data that includes the period being simulated may "know" what happened; strongest for large, well-known assets and high-attention periods. Bitcoin fits that description. Only days run live, before the outcome existed, count as clean; KZAI's timestamps anchored to Bitcoin are its strongest defence.
- **Correlated agents:** agents that share one model share its priors; diversity of behaviour may be smaller than the number of agents suggests.
- **Number of agents:** full-LLM finance studies typically use 8 to 200 agents (38 is ordinary there); rule-based traditions use hundreds to thousands. More agents are not automatically more valid: some stylized facts in classic models are finite-size effects that vanish as N grows. The strong answer to "38 is too few" is a sensitivity study showing how results change with N, not a bigger number.

## 4. How to interrogate KZAI as a model

KZAI is a behavioural data product built on an LLM-agent simulation with an exogenous price. Ask of it what you would ask of any model:

| Question | How to look with our tools |
|---|---|
| Do temperaments behave differently, and as designed? | `ask_kzai`: `flow_by_temperament`, `crowd_traces` and `sell_source` by temperament over the live window; compare FOMO with cautious after green and red days |
| Is there herding beyond shared information? | `crowd_traces` (copied a leader), `crowd_messages` before trades, agreement in `said_vs_did`; remember all read the same newspaper (shared information) |
| Do stated beliefs match actions? | `said_vs_did` over the window; a model whose agents say bearish and buy is either showing a real behaviour (standing orders, DCA) or an incoherence; `sell_source` tells which |
| Is the crowd's mood related to real sentiment? | KZAI's daily reads (`crowd_calendar`) against `fear_greed` over the same days; with few weeks of data, report the correlation and its uncertainty |
| Are its calls better than chance? | `crowd_scorecard` and `crowd_record`; live days only; binomial test against 50% and against the base rate of down days |
| Is the record clean of look-ahead? | `crowd_anchors` (which days are anchored, when), and the live/replay flag on each day |
| Does it reproduce flow stylized facts? | `net_flow` series: persistence, clustering of large flows, reaction to the previous day's return |
| What would a sensitivity study need? | multiple seeds and prompt variants of the close decision, different N; KZAI does not run these today, so name them as the next test, not as results |

Always say which of these are tested and which are open. Never present a property of the model as a property of the market.

## 5. Language

- "KZAI's simulated crowd", "the model", "the agents' rules"; never "investors" for the crowd.
- Distinguish "the model shows" (inside KZAI) from "the market shows" (desks' data) and from "the literature finds" (papers, with authors and year).
- When the owner asks whether KZAI "works", answer with the test, the result so far, the sample size and the next test.

## 6. Examples

**Owner:** "LeBaron 38 ajan az dedi. Haklı mı?"
Explain both readings with the literature: 38 is ordinary for full-LLM finance studies (Lopez-Lira 8–10, Camerer group about 20–24, TwinMarket 100 in its main run); hundreds to thousands are ordinary in rule-based ABMs where agents are cheap; more agents can remove finite-size effects rather than add validity (Levy–Levy–Solomon results change between 99 and 999 agents); the strong answer is an N-sensitivity study and a hybrid design (an LLM core plus cheap rule-based agents). If the owner wants references checked, `research` on arXiv and Google Scholar.

**Owner:** "Is KZAI's crowd collapsing into a few personas?"
`ask_kzai`: per temperament over the live window, the dispersion of actions and reads on the same days, how often all members of a temperament acted the same way, and whether temperaments differ on the same days. Say what this can show (behavioural clustering by temperament) and what needs a proper study (clustering of the individual agents' decision vectors, which KZAI's public tools do not expose person by person).

**Owner:** "Design a validation test for KZAI we can run in March."
Load this skill and `behavioural-finance`. Propose pre-registered measures: (a) correlation of the crowd's daily bearish share with the crypto Fear and Greed index, (b) directional hit rate on live calls against a binomial threshold, (c) behavioural consistency tests per temperament (loss aversion: do agents hold losers longer; herding: do FOMO traders follow green candles more than others), (d) a look-ahead check comparing replayed and live days. Give the sample needed and the decision rule; put the plan in a `table`.
