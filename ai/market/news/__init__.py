"""ai.market.news — the BTC arena's inputs: prices, the daily newspaper and sentiment (plan 014).

The cron creates the paper forward-only for the day that just closed
(``daily_newspaper_chain.py``); the crowd chain only reads it back.
"""
