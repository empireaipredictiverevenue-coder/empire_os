"""Provision an isolated PostgreSQL 18 cluster and run live ATHENA tests.

Creates a temporary loopback-only PostgreSQL 18 cluster with a scratch
``empiredb`` database, runs HELD migration 080 only inside that scratch
database, executes
``tests/test_athena_postgresql_atomic_stage_recovery.py`` and removes the
cluster afterwards. It never connects to production or an existing database.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[1]
TEST_FILE = "tests/test_athena_postgresql_atomic_stage_recovery.py"


def _find_bin(directory: str | None) -> Path:
    suffix = ".exe" if os.name == "nt" else ""
    candidates: list[Path] = []
    if directory:
        candidates.append(Path(directory))
    env_bin = os.environ.get("ATHENA_PG18_BIN")
    if env_bin:
        candidates.append(Path(env_bin))
    candidates.append(Path("/usr/lib/postgresql/18/bin"))
    for name in ("initdb", "pg_ctl"):
        found = shutil.which(name + suffix)
        if found:
            candidates.append(Path(found).parent)
    for candidate in candidates:
        if all(
            (candidate / f"{name}{suffix}").is_file()
            for name in ("initdb", "pg_ctl", "psql")
        ):
            return candidate
    raise SystemExit(
        "PostgreSQL 18 binaries not found; pass --pg-bin or set ATHENA_PG18_BIN"
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _run(args: list[str]) -> None:
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(
            f"command failed ({result.returncode}): {' '.join(args)}\n"
            f"{(result.stderr or result.stdout)[-2000:]}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pg-bin",
        default=None,
        help="directory with initdb/pg_ctl/psql from PostgreSQL 18",
    )
    parser.add_argument(
        "pytest_args",
        nargs=argparse.REMAINDER,
        help="extra arguments passed to pytest",
    )
    args = parser.parse_args()
    pytest_args = list(args.pytest_args)
    if pytest_args and pytest_args[0] == "--":
        pytest_args = pytest_args[1:]
    binary = _find_bin(args.pg_bin)
    suffix = ".exe" if os.name == "nt" else ""
    root = Path(tempfile.mkdtemp(prefix="athena_pg18_"))
    data = root / "data"
    log = root / "postgres.log"
    port = _free_port()
    started = False
    env = dict(os.environ)
    env["ATHENA_TEST_POSTGRES_ADMIN_DSN"] = (
        f"postgresql://postgres@127.0.0.1:{port}/empiredb"
    )
    exit_code = 1
    try:
        _run(
            [
                str(binary / f"initdb{suffix}"),
                "-D",
                str(data),
                "-U",
                "postgres",
                "-A",
                "trust",
                "--no-instructions",
                "-E",
                "UTF8",
            ]
        )
        start = subprocess.run(
            [
                str(binary / f"pg_ctl{suffix}"),
                "-D",
                str(data),
                "-l",
                str(log),
                "-o",
                f"-p {port} -c listen_addresses=127.0.0.1",
                "-w",
                "start",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=120,
        )
        if start.returncode:
            raise SystemExit(
                "pg_ctl start failed:\n"
                f"{log.read_text(errors='replace')[-2000:]}"
            )
        started = True
        _run(
            [
                str(binary / f"psql{suffix}"),
                "-X",
                "-v",
                "ON_ERROR_STOP=1",
                "-h",
                "127.0.0.1",
                "-p",
                str(port),
                "-U",
                "postgres",
                "-d",
                "postgres",
                "-c",
                "CREATE DATABASE empiredb;",
            ]
        )
        print(f"ISOLATED_POSTGRES_18_SCRATCH=true port={port} root={root}")
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                TEST_FILE,
                *pytest_args,
            ],
            cwd=str(REPO_ROOT),
            env=env,
        )
        exit_code = result.returncode
    finally:
        stop_ok = not started
        stop_rc: int | None = None
        if started:
            stop = subprocess.run(
                [
                    str(binary / f"pg_ctl{suffix}"),
                    "-D",
                    str(data),
                    "-m",
                    "immediate",
                    "-w",
                    "stop",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=120,
            )
            stop_rc = stop.returncode
            stop_ok = stop_rc == 0
        shutil.rmtree(root, ignore_errors=True)
        removed = not root.exists()
        if stop_ok and removed:
            print("ISOLATED_POSTGRES_18_CLUSTER_STOPPED_AND_REMOVED=true")
        else:
            print(
                "ISOLATED_POSTGRES_18_CLUSTER_CLEANUP_INCOMPLETE "
                f"stop_rc={stop_rc} removed={removed} root={root}",
                file=sys.stderr,
            )
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
