# Security

KZAI and Kirke are research projects. They hold no customer or payment data, but they do run
public sites (kzai.org, kirkeai.org), APIs (api.kzai.org, api.kirkeai.org), an MCP server
(mcp.kzai.org) and an invite-only chat (studio.kirkeai.org).

## Reporting a vulnerability

Please write to **security@kzai.org** (or hello@kzai.org) and do not open a public issue.
Include what you found, where, and how to reproduce it. You will get an answer within a few days.

Please do not:

- run automated scans or load tests against the live services,
- try to read other people's data (questions, emails, Studio chats),
- spend someone else's model or API budget (for example through Kirke Studio or the question form).

## Scope

In scope: the code in this repository and the services listed above.
Out of scope: third-party services the project uses (Cloudflare, Resend, model providers, Treg),
and findings that need a stolen account or physical access.

## Secrets

No real keys are kept in this repository. `.env` and `.env.prod` are gitignored; `.env.example`
lists the names only. If you think a secret was committed, please report it the same way.
