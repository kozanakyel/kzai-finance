"""Kirke from the command line.

    python main.py worker               stay up: questions (read, acknowledge, daily list), the night mail and the Sunday weekly draft
    python main.py questions            the questions left on the site that wait for a person
    python main.py close 7              a question has been dealt with, without an answer
    python main.py digest               mail the owner the new questions now (the worker does it once a day)
    python main.py answer 7 [--note ..] the agents answer question 7; the owner gets the draft to read
    python main.py weekly [--note ..]   draft the weekly issue now (last full Sunday-to-Saturday week)
    python main.py runs                 the latest runs and their state
    python main.py publish 12           the weekly draft of run 12 becomes the next issue on kirkeai.org/weekly
    python main.py reprint weekly/drafts/<secret> [--force]   print that stored draft page and store only its report.pdf
    python main.py send 15              mail the answer of run 15 to the person who asked
    python main.py discard 15           drop a draft
    python main.py trace 15             the run's Langfuse trace: link, agents, tool calls, model calls, tokens
    python main.py daily-mail 2026-11-22 [--coin eth] [--dry-run]   the night mail for a closed KZAI day now, every coin
                                                       or one (--dry-run prints it, sends nothing)
    python main.py chat [--conversation 3] [--list]    talk to Kirke (owner only); every turn is kept in the database
    python main.py playground [--agent chat] [--port 7932]   any agent in a browser, on this machine only (127.0.0.1)
    python main.py studio [--port 8200]               Kirke Studio, the owner's web chat (app/studio)
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date, timedelta

from app.config.settings import settings
from app.infra import http
from app.infra.db import session as db
from app.intake import questions
from app.shared.errors import DeskError
from app.shared.logger import ascii_safe


def say(*parts: object) -> None:
    print(ascii_safe(" ".join(str(p) for p in parts)))


def show(outcome: dict) -> None:
    say(f"run {outcome['run_id']} ({outcome['kind']}): {outcome['status']}")
    if outcome.get("title"):
        say("   ", outcome.get("tier"), "|", outcome["title"])
    for key, value in (outcome.get("stored") or {}).items():
        say(f"    {key}: {value}")
    if outcome.get("error"):
        say("    error:", outcome["error"])
    for note in outcome.get("notes") or []:
        say("    note:", note)
    cost = outcome.get("cost") or {}
    for row in cost.get("runs", []):
        say(f"    {row['agent']:<16} {row['model']:<30} {row['requests']:>2} req {row['input_tokens']:>8} in "
            f"{row['output_tokens']:>6} out  ${row['cost_usd']:.4f}")
    if cost:
        say(f"    total ${cost.get('total_usd', 0):.4f}")


async def cmd_worker(args: argparse.Namespace) -> None:
    """What the server keeps up: look, act on what is due (app/workflows SCHEDULE), sleep, look again."""
    from app.workflows import SCHEDULE, run_round

    say(f"worker up: every {settings.worker_every_seconds}s; weekly draft {'on' if settings.weekly_auto else 'off'}; "
        f"night mail {'from ' + settings.daily_mail_from_utc + ' UTC' if settings.daily_mail_auto else 'off'}; "
        f"workflows: {', '.join(step.name for step in SCHEDULE)}")
    while True:
        try:
            await run_round(say, show)
        except Exception as exc:  # noqa: BLE001 - the worker outlives a bad round
            say("worker round failed:", type(exc).__name__, exc)
        await asyncio.sleep(settings.worker_every_seconds)


async def cmd_questions(args: argparse.Namespace) -> None:
    rows = await questions.open_questions()
    if not rows:
        say("no question is waiting")
    for row in rows:
        guard = row["guard"]
        reading = f"{guard.get('in_scope')}/{guard.get('kind')}/{guard.get('answer_size')}" if guard.get("ok") else "not read yet"
        say(f"{row['id']:>4}  {row['received_at']:%Y-%m-%d %H:%M}  {row['lang']}  {row['email']}  [{reading}]"
            f"{'' if row['acknowledged'] else '  (not acknowledged yet)'}")
        say("      ", row["question"])


async def cmd_close(args: argparse.Namespace) -> None:
    request = await questions.close(args.request)
    say(f"request {request.id} closed")


async def cmd_digest(args: argparse.Namespace) -> None:
    from app.workflows.agentic.intake.flow import handle_received
    from app.workflows.deterministic.digest.flow import send_digest_if_due

    handled = await handle_received()
    listed = await send_digest_if_due(force=True)
    say(f"{handled['read']} read, {handled['acknowledged']} acknowledged; " + (f"a list of {listed} was mailed" if listed else "nothing new to mail"))


async def cmd_answer(args: argparse.Namespace) -> None:
    from app.workflows.agentic.answer.flow import answer

    show(await answer(args.request, instructions=args.note))


async def cmd_weekly(args: argparse.Namespace) -> None:
    from app.workflows.agentic.weekly.flow import run_weekly

    start = date.fromisoformat(args.start) if args.start else None
    end = date.fromisoformat(args.end) if args.end else None
    show(await run_weekly(start, end, instructions=args.note, form=args.form))


_PLAIN = str.maketrans({chr(0xB7): "|", chr(0xB1): "+/-", chr(0x2212): "-", chr(0xD7): "x"})   # the mail's signs, for a Windows console


async def cmd_daily_mail(args: argparse.Namespace) -> None:
    from app.kzai.coins import symbol_of
    from app.workflows.deterministic.daily_mail.flow import send_daily_mail
    from app.shared.clock import today

    day = date.fromisoformat(args.day) if args.day else today() - timedelta(days=1)
    symbol = symbol_of(args.coin) if args.coin else None
    done = await send_daily_mail(day, symbol, dry_run=args.dry_run)
    say(f"night mail {day} {symbol or 'all'}: {done['status']}" + (f" (run {done['run_id']})" if done.get("run_id") else ""))
    say("subject:", done["subject"].translate(_PLAIN))
    if args.dry_run:
        say("")
        for line in done["mail"]["text"].splitlines():
            say(line.translate(_PLAIN))
        say("")


async def cmd_runs(args: argparse.Namespace) -> None:
    from app.workflows.agentic.common import latest_runs

    for row in await latest_runs(args.limit):
        cost = (row.cost or {}).get("total_usd")
        say(f"{row.id:>4}  {row.kind:<7} {row.status:<10} {row.tier or '':<15} {row.window_start}..{row.window_end}  "
            f"{'$%.2f' % cost if cost is not None else '':>7}  {row.title or row.error or ''}")


async def cmd_trace(args: argparse.Namespace) -> None:
    """A run's Langfuse trace: its link and what it holds (agents, tool calls, model calls, tokens)."""
    from app.infra.db.models import Run
    from app.infra.tracing import trace_summary

    async with db.session() as s:
        row = await s.get(Run, args.run_id)
    if row is None or not row.trace_id:
        say(f"run {args.run_id} has no trace")
        return
    summary = await trace_summary(row.trace_id)
    for key, value in summary.items():
        say(f"{key}: {value}")


async def cmd_publish(args: argparse.Namespace) -> None:
    from app.workflows.deterministic.publish.flow import publish

    done = await publish(args.run_id)
    say(f"run {done['run_id']} is issue {done['issue']}: {done['url']}")


async def cmd_send(args: argparse.Namespace) -> None:
    from app.workflows.deterministic.publish.flow import send

    done = await send(args.run_id)
    say(f"run {done['run_id']} was mailed to {done['to']} ({done['link']})")


async def cmd_discard(args: argparse.Namespace) -> None:
    from app.workflows.deterministic.publish.flow import discard

    done = await discard(args.run_id)
    say(f"run {done['run_id']} discarded")


async def cmd_reprint(args: argparse.Namespace) -> None:
    from app.documents.reprint import reprint

    done = await reprint(args.page, force=args.force)
    say(done["pdf"])
    say(f"    {done['pages']} pages, {done['bytes']} bytes")
    say("   ", done["pdf_link"])
    if done["replaced"]:
        say("    replaced the PDF that was already stored")


async def cmd_chat(args: argparse.Namespace) -> None:
    from app.conversation.store import conversations
    from app.workflows.agentic.chat.flow import chat_turn

    if args.list:
        for row in await conversations():
            say(f"{row['id']:>4}  {row['updated_at']:%Y-%m-%d %H:%M}  {row['agent']:<6} {row['title'] or ''}")
        return
    conversation = args.conversation
    say("Kirke chat. An empty line or 'exit' ends it." + (f" Conversation {conversation}." if conversation else ""))
    while True:
        try:
            message = (await asyncio.to_thread(input, "you> ")).strip()
        except EOFError:
            break
        if not message or message.lower() in ("exit", "quit"):
            break
        done = await chat_turn(message, conversation, agent=args.agent)
        conversation = done["conversation_id"]
        say(f"kirke> {done['reply']}")
        say(f"       (conversation {conversation}, turn {done['turn']}, ${done['cost_usd']:.3f})")


async def cmd_playground(args: argparse.Namespace) -> None:
    import uvicorn

    from app.playground.web import playground_app

    app = await playground_app(args.agent)
    say(f"playground for {args.agent} on http://127.0.0.1:{args.port} (this machine only; ctrl-c ends it)")
    await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning")).serve()


async def cmd_studio(args: argparse.Namespace) -> None:
    import uvicorn

    from app.config.settings import settings

    host = "127.0.0.1" if settings.studio_dev_no_auth else args.host
    say(f"Kirke Studio on http://{host}:{args.port}" + (" (no login: this machine only)" if settings.studio_dev_no_auth else ""))
    await uvicorn.Server(uvicorn.Config("app.studio.app:app", host=host, port=args.port, log_level="info",
                                        proxy_headers=True, forwarded_allow_ips="*")).serve()


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Kirke")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("worker", help="stay up and do what is due").set_defaults(run=cmd_worker)
    commands.add_parser("questions", help="questions that wait for a person").set_defaults(run=cmd_questions)
    commands.add_parser("digest", help="mail the owner the new questions now").set_defaults(run=cmd_digest)
    close = commands.add_parser("close", help="a question has been dealt with")
    close.add_argument("request", type=int)
    close.set_defaults(run=cmd_close)
    answer = commands.add_parser("answer", help="the agents answer a question; the owner gets the draft")
    answer.add_argument("request", type=int)
    answer.add_argument("--note", help="the owner's words for this answer")
    answer.set_defaults(run=cmd_answer)
    weekly = commands.add_parser("weekly", help="draft the weekly issue now")
    weekly.add_argument("--start", help="first day, YYYY-MM-DD (default: the last full Sunday-to-Saturday week)")
    weekly.add_argument("--end", help="last day, YYYY-MM-DD")
    weekly.add_argument("--form", choices=("classic", "letter"), help="default: settings.weekly_form")
    weekly.add_argument("--note", help="the owner's words for this issue")
    weekly.set_defaults(run=cmd_weekly)
    night = commands.add_parser("daily-mail", help="the night mail for a closed KZAI day, now")
    night.add_argument("day", nargs="?", help="the KZAI day, YYYY-MM-DD (default: yesterday, UTC)")
    night.add_argument("--coin", help="one coin only: bitcoin, ethereum or starknet (also BTC, ETH, STRK); default every coin")
    night.add_argument("--dry-run", action="store_true", help="compose it and print the subject and text; send nothing")
    night.set_defaults(run=cmd_daily_mail)
    runs = commands.add_parser("runs", help="the latest runs")
    runs.add_argument("--limit", type=int, default=20)
    runs.set_defaults(run=cmd_runs)
    reprint = commands.add_parser("reprint", help="print a stored draft page and store only its PDF")
    reprint.add_argument("page", metavar="draft", help="weekly/drafts/<secret>, or that page's address")
    reprint.add_argument("--force", action="store_true", help="replace report.pdf if it is already stored")
    reprint.set_defaults(run=cmd_reprint)
    chat = commands.add_parser("chat", help="talk to Kirke (owner only)")
    chat.add_argument("--conversation", type=int, help="go on with this conversation")
    chat.add_argument("--agent", default="chat", help="the agent to talk to (default: chat)")
    chat.add_argument("--list", action="store_true", help="the latest conversations")
    chat.set_defaults(run=cmd_chat)
    playground = commands.add_parser("playground", help="any agent in a browser, on 127.0.0.1 only")
    playground.add_argument("--agent", default="chat", help="an agent name from agents/ (default: chat)")
    playground.add_argument("--port", type=int, default=7932)
    playground.set_defaults(run=cmd_playground)
    studio = commands.add_parser("studio", help="Kirke Studio, the owner's web chat (behind Cloudflare Access)")
    studio.add_argument("--host", default="0.0.0.0")
    studio.add_argument("--port", type=int, default=8200)
    studio.set_defaults(run=cmd_studio)
    for name, handler, text in (("publish", cmd_publish, "publish a weekly draft"), ("send", cmd_send, "mail an answer"),
                                ("discard", cmd_discard, "drop a draft"), ("trace", cmd_trace, "a run's Langfuse trace")):
        command = commands.add_parser(name, help=text)
        command.add_argument("run_id", type=int, metavar="run")
        command.set_defaults(run=handler)
    return root


async def main(argv: list[str]) -> int:
    args = parser().parse_args(argv)
    try:
        await args.run(args)
        return 0
    except DeskError as exc:
        say("error:", exc)
        return 1
    finally:
        await http.close()
        await db.dispose()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
