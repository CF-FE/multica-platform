"""Run one trusted adapter per original registration. No polling or new credentials."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

# Explicit, reviewed host binding. Business input never selects a module.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from production_cycle.fanren import SCENES, local_result, route


def main(root, release, mode, args):
    if mode == "audio":
        if args[:1] not in (["inspect"], ["inspect-result"]):
            raise ValueError("legacy audio retired; use audio-cycle inspect REGISTRATION_UUID")
        mode, args = "inspect-result", args[1:]
    if mode in ("after", "inspect-result"):
        registration, = args
        policy = json.loads((root / "pilot.json").read_bytes())
        with sqlite3.connect((root / "source.sqlite3").as_uri()+"?mode=ro", uri=True) as db:
            if mode == "inspect-result":
                db.execute("BEGIN")
                print(json.dumps(local_result(db, registration, policy), ensure_ascii=False))
                return
            mode = route(db, registration, policy)
        if mode is None or mode == "audio":
            return
        args = ["after", registration]
    if mode != "cover":
        raise ValueError("unsupported adapter")
    sys.argv = ["cover-cycle", *args]
    sys.path[:0] = [str(release / "fanren-cover"), str(root / "cycle")]
    import cover_cycle
    result = cover_cycle.cli(root)
    if result is not None:
        print(cover_cycle.canonical(result))


if __name__ == "__main__":
    os.umask(0o077)
    release = Path(__file__).resolve().parents[1]
    try:
        main(release.parents[1], release, sys.argv[1], sys.argv[2:])
    except (ValueError, KeyError, IndexError, TypeError, sqlite3.Error,
            OSError, subprocess.SubprocessError) as exc:
        message = str(exc)[:220] if isinstance(exc, ValueError) else type(exc).__name__
        sys.exit("production-cycle: " + message)
