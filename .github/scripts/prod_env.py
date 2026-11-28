"""Reads the PROD_ENV secret (the repo's .env.prod, pasted whole into GitHub) for the deploys.

    prod_env.py mask                       mask every value in the job's log
    prod_env.py server --require A B ...   print the part the server gets (above DEPLOY-ONLY);
                                           refuse when a required name is missing or empty
    prod_env.py get NAME                   print one value (fails when missing or empty)
    prod_env.py json NAME ...              print the named, non-empty values as JSON (worker secrets)

The server part is passed on exactly as written in the file, so docker compose reads it the way
it read the hand-written files before. Only standard library: it runs on a bare runner.
"""
from __future__ import annotations

import json
import os
import sys

MARKER = "#### DEPLOY-ONLY"


def text() -> str:
    value = os.environ.get("PROD_ENV", "")
    if not value.strip():
        sys.exit("PROD_ENV is empty: add the repo's .env.prod to GitHub > Settings > Secrets > PROD_ENV")
    return value.replace("\r\n", "\n")


def parse(source: str) -> dict[str, str]:
    """KEY=value lines; a double-quoted value may run over several lines (the SSH key)."""
    out: dict[str, str] = {}
    lines = source.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if value.startswith('"') and not (len(value) > 1 and value.endswith('"')):
            parts = [value[1:]]
            while i < len(lines):
                nxt = lines[i].rstrip()
                i += 1
                if nxt.endswith('"'):
                    parts.append(nxt[:-1])
                    break
                parts.append(nxt)
            value = "\n".join(parts)
        elif len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[key] = value
    return out


def main(argv: list[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], argv[1:]
    src = text()
    values = parse(src)
    if cmd == "mask":
        for value in values.values():
            for line in value.split("\n"):
                if len(line.strip()) >= 4:
                    print(f"::add-mask::{line.strip()}")
    elif cmd == "server":
        part = src.split(MARKER)[0].rstrip() + "\n"
        required = args[1:] if args[:1] == ["--require"] else []
        server = parse(part)
        missing = [n for n in required if not server.get(n)]
        if missing:
            sys.exit(f"PROD_ENV lacks {missing}: the server's .env is left as it is")
        sys.stdout.write(part)
    elif cmd == "get":
        value = values.get(args[0], "")
        if not value:
            sys.exit(f"PROD_ENV has no value for {args[0]}")
        sys.stdout.write(value + "\n")
    elif cmd == "json":
        print(json.dumps({n: values[n] for n in args if values.get(n)}))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
