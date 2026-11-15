"""Kirke from the command line.

    python main.py worker               stay up: read new questions, acknowledge them, mail the owner a daily list
    python main.py questions            the questions left on the site that wait for a person
    python main.py close 7              a question has been dealt with
    python main.py digest               mail the owner the new questions now (the worker does it once a day)
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from app.config.settings import settings
from app.infra import http
from app.infra.db import session as db
from app.intake import questions
from app.shared.errors import DeskError
from app.shared.logger import ascii_safe


def say(*parts: object) -> None:
    print(ascii_safe(" ".join(str(p) for p in parts)))


async def cmd_worker(args: argparse.Namespace) -> None:
    """What the server keeps up: look, act on what is due, sleep, look again."""
    say(f"worker up: every {settings.worker_every_seconds}s")
    while True:
        try:
            handled = await questions.handle_received()
            if any(handled.values()):
                say(f"questions: {handled['read']} read by the guard, {handled['acknowledged']} acknowledged")
            listed = await questions.send_digest_if_due()
            if listed:
                say(f"questions: the owner was mailed a list of {listed}")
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
    handled = await questions.handle_received()
    listed = await questions.send_digest_if_due(force=True)
    say(f"{handled['read']} read, {handled['acknowledged']} acknowledged; " + (f"a list of {listed} was mailed" if listed else "nothing new to mail"))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Kirke")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("worker", help="stay up and do what is due").set_defaults(run=cmd_worker)
    commands.add_parser("questions", help="questions that wait for a person").set_defaults(run=cmd_questions)
    commands.add_parser("digest", help="mail the owner the new questions now").set_defaults(run=cmd_digest)
    close = commands.add_parser("close", help="a question has been dealt with")
    close.add_argument("request", type=int)
    close.set_defaults(run=cmd_close)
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
