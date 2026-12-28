"""One-way cutover of the Mac legacy audio adapters. Retain offline receipts and cover."""
import fcntl
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from hashlib import sha256

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from install import ROOT, SITE, PYTHON, check, put, read, release_id

NAMES = tuple(n for n in SITE["files"] if not n.startswith("fanren-audio/"))
ARCHIVE = "retired-audio-" + SITE["baseline"][:16]
STOP = "Legacy audio retired. Reconcile with audio-cycle inspect REGISTRATION_UUID."
PINS = {
    "run": "c50a603c6225813115b40128c613b12d8405fa6d13f538b2cdfa6ece4b3ea18d",
    "audio-cycle": "122abcfc2b05774717793e48b6d9d593f0b655135e14cffc591dd3cca52adb58",
    "recover-decision": "49778c90cee27bd7672c9b0dc659b3c8af26e768a81b2e2336859cb28e7b7c3c",
    "cycle/audio_cycle.py": SITE["dependencies"]["cycle/audio_cycle.py"],
    "decision-recovery-v1/recover_decision.py": "8e06cc608054dd295eb605c290cf6b2740bab3c903ff647fa5ca85fa5d6967ea",
    "audio-speed-bridge/audio_speed_bridge.py": "eeb17851082ef426b646c11808014c9617feef75a592823ac616c398e65396bd",
}


def digest(path):
    return sha256(read(path)).hexdigest()


def ledger(root):
    path = root/"source.sqlite3"
    check(path.resolve(strict=True) == path, "redirected ledger")
    with sqlite3.connect(path.as_uri()+"?mode=ro", uri=True) as db:
        db.execute("BEGIN")
        check(db.execute("PRAGMA quick_check").fetchone() == ("ok",), "invalid ledger")
        for name in ("outbox", "fanren_outcome_outbox"):
            check(not db.execute(f"SELECT 1 FROM {name} WHERE receipt IS NULL LIMIT 1").fetchone(),
                  "pending receipt")
        ids = [r[0] for r in db.execute("SELECT id FROM fanren_outcome_units ORDER BY id")]
        uses = db.execute("SELECT count(*) FROM fanren_audio_authorization_uses").fetchone()[0]
        return ids, uses, sha256(db.serialize()).hexdigest()


def inspect_all(entry, ids):
    results = {}
    for reg in ids:
        raw = subprocess.check_output([PYTHON, "-IB", entry, "inspect-result", reg], timeout=20)
        row = json.loads(raw)
        check(row["registration_id"] == reg, "wrong receipt")
        results[reg] = row
    return results


def sources():
    files = {name: read(HERE.parent/name) for name in NAMES}
    check(release_id(files.items()) == SITE["readonly"], "unexpected release")
    return files


def replacements(original, revision, root):
    check(all(sha256(original[n]).hexdigest() == pin for n, pin in PINS.items()), "launcher drift")
    stop = f"#!/bin/sh\necho '{STOP}' >&2\nexit 2\n"
    stub = f'raise SystemExit("{STOP}")\n'.encode()
    result = {name: stub for name in PINS if name.endswith(".py")}
    result["recover-decision"] = stop.encode()
    result["audio-cycle"] = (f'#!/bin/sh\nset -eu\numask 077\n'
        f'exec "{PYTHON}" -IB "{root}/production/{revision}/production_cycle/entry.py" audio "$@"\n').encode()
    run = original["run"].decode()
    start = run.index('        if [ -x "$root/cover-cycle"')
    end = run.index('        exit 0\n', start)
    run = run[:start] + '        echo "Legacy fallback disabled" >&2\n' + run[end:]
    run = run.replace("audio-speed-ticket|", "")
    result["run"] = run.encode()
    for key in ("run", "audio-cycle", "recover-decision"):
        subprocess.run(["/bin/sh", "-n"], input=result[key], check=True)
    return result


def verify(root):
    base = root/"production"
    revision = SITE["readonly"]
    check(read(base/"active") == (revision+"\n").encode(), "unexpected pointer")
    folder = base/revision
    files = sources()
    check(all(read(folder/n) == data for n, data in files.items()), "release mismatch")
    check(all(not p.is_symlink() and (p.is_dir() or p.relative_to(folder).as_posix() in files)
              for p in folder.rglob("*")), "extra release content")
    check(not list(base.glob("*/fanren-audio")), "legacy audio still staged")
    check(digest(root/"cover-cycle") == "5c6d978e9b1b3655764bb3adec867d983893026b727319fd04a037cf3d9f0ec1", "cover launcher changed")
    backup = root/ARCHIVE
    old = {n: read(backup/n) for n in PINS}
    for n, data in replacements(old, revision, root).items():
        check(read(root/n) == data, "changed launcher "+n)
    ids, uses, fingerprint = ledger(root)
    entry = folder/"production_cycle/entry.py"
    results = inspect_all(entry, ids)
    return dict(active=revision, files=len(files), registrations=len(results), uses=uses,
                awaiting=sum(r["status"]=="awaiting_result" for r in results.values()),
                ledger=fingerprint)


def retire(root):
    base = root/"production"
    check(base.resolve() == base and base.stat().st_uid == os.getuid()
          and not base.stat().st_mode & 0o077, "unsafe release root")
    with (base/".lock").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(read(base/"active") == (SITE["baseline"]+"\n").encode(), "wrong baseline")
        previous = base/SITE["baseline"]
        names = [*SITE["files"], *SITE["project_files"]]
        check(release_id((n, read(previous/n)) for n in names) == previous.name, "baseline drift")
        original = {n:read(root/n) for n in PINS}
        revision = SITE["readonly"]
        updates = replacements(original, revision, root)
        files = sources()
        for n in files:
            if n != "production_cycle/entry.py":
                check(files[n] == read(previous/n), "unrelated change")
        before = ledger(root)
        ids = before[0]
        check(len(ids)==18 and before[1]==16, "recheck historical scope")
        receipts = inspect_all(previous/"production_cycle/entry.py", ids)
        archive = root/ARCHIVE
        legacy = [p for p in base.iterdir() if (p/"fanren-audio").is_dir()]
        check(previous in legacy and all(re.fullmatch("[0-9a-f]{64}", p.name)
              and p.resolve()==p for p in legacy), "unknown release")
        archive.mkdir(mode=0o700)
        (archive/"releases").mkdir(mode=0o700)
        for n,data in original.items():
            (archive/n).parent.mkdir(parents=True, exist_ok=True)
            put(archive/n, data)
            check(read(archive/n)==data, "backup mismatch")
        target = base/revision
        target.mkdir(mode=0o700)
        for n,data in files.items():
            (target/n).parent.mkdir(parents=True,exist_ok=True)
            put(target/n,data)
        check(inspect_all(target/"production_cycle/entry.py",ids)==receipts, "receipt drift")
        check(before==ledger(root), "ledger changed before cutover")
        # Fail closed on interruption. Never restore a writer automatically.
        for n,data in updates.items():
            check(read(root/n)==original[n], "changed while staging")
            put(root/n,data,0o600 if n.endswith(".py") else 0o700)
        check(read(base/"active") == (previous.name+"\n").encode(), "changed pointer")
        put(base/"active", (revision+"\n").encode())
        for folder in legacy:
            folder.rename(archive/"releases"/folder.name)
        result = verify(root)
        check(before==ledger(root), "ledger changed; investigate only")
        return dict(result, archived=len(legacy))


if __name__ == "__main__":
    os.umask(0o077)
    check(sys.argv[1:] in (["verify"], ["retire"]), "choose retire or verify")
    print(json.dumps(retire(ROOT) if sys.argv[1]=="retire" else verify(ROOT)))
