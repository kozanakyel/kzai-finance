"""A throwaway Postgres: its own folder, its own port, removed at the end. Nothing here reads DATABASE_URL."""
from __future__ import annotations

import glob
import os
import shutil
import socket
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager


def binaries() -> str | None:
    """The folder with initdb and pg_ctl, newest version first; None when Postgres is not installed."""
    found = sorted(glob.glob("/usr/lib/postgresql/*/bin"))
    return found[-1] if found else os.path.dirname(shutil.which("initdb") or "") or None


@contextmanager
def temp_postgres() -> Iterator[Callable[[str, str], str]]:
    """Yields ``address(role, database)``."""
    folder = tempfile.mkdtemp(prefix="model-inputs-pg-")
    as_user: dict = {}
    if os.geteuid() == 0:             # Postgres refuses to run as root
        shutil.chown(folder, "postgres")
        as_user = {"user": "postgres", "cwd": folder}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    def run(tool: str, *args: str) -> None:
        subprocess.run([f"{binaries()}/{tool}", "-D", f"{folder}/data", *args], check=True,
                       stdout=subprocess.DEVNULL, **as_user)

    run("initdb", "-U", "kzai", "-A", "trust", "-E", "UTF8", "--no-sync")
    run("pg_ctl", "-w", "-l", f"{folder}/log", "-o",
        f"-p {port} -c listen_addresses=127.0.0.1 -c unix_socket_directories= -c fsync=off", "start")
    try:
        yield lambda role, db: f"postgresql://{role}@127.0.0.1:{port}/{db}"
    finally:
        run("pg_ctl", "-m", "immediate", "stop")
        shutil.rmtree(folder, ignore_errors=True)
