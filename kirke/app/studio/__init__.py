"""Kirke Studio: the owner's web chat with Kirke (the kirke-studio container, studio.kirkeai.org).

    app.py       FastAPI: the API, the SSE stream, files, the built web app (studio/dist)
    auth.py      the owner only: Cloudflare Access JWT checked in the app
    turn.py      one turn: budget mode -> model, the turn's RunState, bookkeeping after
    budget.py    the month's spend across Kirke, the mode (normal, eco, deepseek, stop)
    memory.py    memory_items: index in every turn, full-text search on demand
    history.py   the history the model sees: the latest summary and the turns after it; compaction
    tools.py     Kirke's tools in Studio, its sub-agents (KZAI, research) and the board's cards
    research.py  the research sub-agent's web, fetch and Treg MCP capabilities
    types.py     what the sub-agents and cards return

The agents are agents/kirke, agents/kzai and agents/research; their models are the roles studio,
kzai, research and summarizer in config/models.yaml. The weekly issue and the other workflows are
not touched.
"""
