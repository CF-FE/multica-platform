"""CLOU-166. Install immutable adapters, switch all three launchers with one file."""
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    check(path.resolve() == path and path.is_file(), f"not a physical file: {path}")
    return path.read_bytes()


def safe_relative(value):
    return (isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_./-]+", value)
            and all(part not in ("", ".", "..") for part in value.split("/")))


def load_site(path):
    """Only a platform-maintained sibling file may supply launcher and adapter bindings."""
    def unique(pairs):
        check(len(dict(pairs)) == len(pairs), "duplicate site setting")
        return dict(pairs)
    site = json.loads(read(path), object_pairs_hook=unique)
    check(type(site["schema"]) is int and site["schema"] == 1, "unknown site schema")
    check(isinstance(site["files"], list) and isinstance(site["project_files"], dict)
          and isinstance(site["dependencies"], dict) and isinstance(site["original"], dict),
          "invalid site manifest")
    for key in ("root", "python"):
        check(site[key].startswith("/") and safe_relative(site[key][1:]), "unsafe launcher path")
    for pin in (site["baseline"], site["previous"], site["candidate"],
                *site["original"].values(), *site["dependencies"].values()):
        check(re.fullmatch("[0-9a-f]{64}", pin), "invalid site pin")
    names = [*site["files"], *site["project_files"]]
    check(len(names) == len(set(names)) and site["private_input"] in site["files"],
          "duplicate or missing adapter input")
    check(set(site["original"]) == {"run", "audio-cycle", "cover-cycle"} and site["dependencies"],
          "incomplete legacy launcher binding")
    for name in (*names, *site["project_files"].values(), *site["dependencies"]):
        check(safe_relative(name), "unsafe adapter path")
    return site


SITE = load_site(HERE/"mac-work.json")
ROOT = Path(SITE["root"])
PYTHON = SITE["python"]
PREVIOUS = (SITE["previous"] + "\n").encode()
ORIGINAL = SITE["original"]
DEPS = SITE["dependencies"]


def assemble(site, deployment, projects, private):
    """Use the original ordered manifest. Never import a module to inspect a candidate."""
    files = {n: read(private if n == site["private_input"] else deployment/n)
             for n in site["files"]}
    for name, source in site["project_files"].items():
        files[name] = read(projects/source)
    check(release_id(files.items()) == site["candidate"], "candidate differs from reviewed site manifest")
    return files


def candidate():
    return assemble(SITE, HERE.parent, HERE.parents[2], HERE.parent/SITE["private_input"])


def compare_active(site, root, deployment, projects):
    """Read-only comparison. The baseline input is never staged into a new release."""
    base = root/"production"
    first = read(base/"active")
    current = first.decode().strip()
    check(current in (site["baseline"], site["candidate"]), "unregistered active release")
    folder = base/current
    names = [*site["files"], *site["project_files"]]
    actual = {n: read(folder/n) for n in names}
    check(release_id(actual.items()) == current, "active release digest mismatch")
    for path in folder.rglob("*"):
        check(not path.is_symlink() and (path.is_dir() or path.relative_to(folder).as_posix() in actual),
              "unexpected active release entry")
    proposed = assemble(site, deployment, projects, folder/site["private_input"])
    check(first == read(base/"active"), "active release changed during inspection")
    return dict(active=current, candidate=site["candidate"], count=len(names),
                changed=[n for n in actual if proposed[n] != actual[n]])


def put(path, body, mode=0o600):
    check(path.resolve() == path, "unexpected link")
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            os.fchmod(fd, mode)
            out.write(body)
            out.flush()
            os.fsync(fd)
        os.replace(temp, path)
        check(read(path) == body, "readback failed")
    finally:
        Path(temp).unlink(missing_ok=True)


def release_id(items):
    digest = sha256()
    for name, content in items:
        digest.update(name.encode())
        digest.update(sha256(content).digest())
    return digest.hexdigest()


def launcher(name, original):
    # Bind the release once per call. Legacy is also the interrupted-install fallback.
    select = b'IFS= read -r selected < "$root/production/active"'
    entry = b'"$root/production/$selected/production_cycle/entry.py"'
    if name == "run":
        marker = b'        FANREN_CYCLE_INNER=1 "$root/run" "$@" || exit $?\n'
        block = (b'        if ! '+select+b'; then echo "Check original continuation receipt" >&2; exit 0; fi\n'
                 b'        if [ "$selected" != legacy ]; then\n'
                 b'            "$python" -I -B '+entry+b' after "$audio_registration" >&2 || '
                 b'echo "Check original continuation: $audio_registration" >&2\n'
                 b'            exit 0\n        fi\n')
    else:
        marker = b'root='+str(ROOT).encode()+b'\n'
        block = (select+b' || exit 1\nif [ "$selected" != legacy ]; then\n'
                 b'    exec '+PYTHON.encode()+b' -I -B '+entry+b' '+name.split("-")[0].encode()
                 +b' "$@"\nfi\n')
    check(original.count(marker) == 1, "launcher anchor changed")
    result = original.replace(marker, marker+block)
    subprocess.run(["/bin/sh", "-n"], input=result, check=True)
    return result


def audit(root, entry):
    policy = json.loads(read(root/"pilot.json"))
    cover = json.loads(read(root/"cover/policy.json"))
    check((policy["project_id"], policy["workspace_id"], policy["lead_id"]) ==
          (cover["project"], cover["workspace"], cover["lead"]), "identity drift")
    counts = {}
    with sqlite3.connect((root/"source.sqlite3").as_uri()+"?mode=ro", uri=True) as db:
        for registration, scene in db.execute(
                "SELECT id,json_extract(snapshot,'$.scene') FROM fanren_outcome_units"):
            mode = entry.route(db, registration, policy)
            if mode:
                check(entry.SCENES[scene] == mode, "route mismatch")
                from production_cycle.fanren import successor_id
                successor_id(db, registration)
            counts[mode or "skipped"] = counts.get(mode or "skipped", 0)+1
        for name in ("outbox", "fanren_outcome_outbox"):
            counts[name] = db.execute(f"SELECT count(*) FROM {name} WHERE receipt IS NULL").fetchone()[0]
    with sqlite3.connect((root/"cover/slots.sqlite3").as_uri()+"?mode=ro", uri=True) as db:
        counts["slots"] = dict(db.execute("SELECT state,count(*) FROM slots GROUP BY state"))
    return counts


def deploy(root, action):
    if root == ROOT and action in ("rollback", "restore-previous"):
        raise RuntimeError("previous Mac writer lacks Guard enforcement; stop new work and deploy a guarded fix")
    files = candidate()  # Missing or changed inputs must fail before creating a stage or lock.
    base = root/"production"
    check(base.resolve() == base and root.resolve() == root, "linked release root")
    stage = action == "stage"
    if stage:
        base.mkdir(mode=0o700, exist_ok=True)
    check(base.is_dir() and base.stat().st_uid == os.getuid() and not base.stat().st_mode & 0o077,
          "missing or unsafe release directory")
    with (base/".lock").open("a" if stage else "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name, digest in DEPS.items():
            check(sha256(read(root/name)).hexdigest() == digest, "dependency changed: "+name)
        if root == ROOT and action in ("enable", "verify"):
            check(sha256(read(root/"audio-speed-bridge/audio_speed_slots.py")).hexdigest()
                  == "f6bd98f6a134e502410eca177ac858d8cb325fb2b0015adab2829da54ebe1156",
                  "verify the installed Mac managed dispatch callback before activation")
        revision = release_id(files.items())
        release = base/revision
        active = base/"active"
        if stage and not active.exists():
            for name, digest in ORIGINAL.items():
                check(sha256(read(root/name)).hexdigest() == digest, "unknown launcher")
            put(active, b"legacy\n")
        current = read(active)
        target = (revision+"\n").encode()
        check(current in (b"legacy\n", PREVIOUS, target), "different release active")
        if action == "rollback" and (base/PREVIOUS.decode().strip()).exists():
            action = "restore-previous"
        if current == PREVIOUS or action == "restore-previous":
            previous = base/PREVIOUS.decode().strip()
            # Validate the outgoing manifest before the one-way cutover.
            digest = release_id((name, read(previous/name)) for name in files)
            check(digest == previous.name, "previous release changed")
        for n,v in files.items():
            p = release/n
            if stage and not p.exists() and current != target:
                check(p.resolve() == p, "linked release")
                p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                put(p,v)
            check(read(p) == v, "release drift: "+n)
            if n.endswith(".json"):
                json.loads(v)
            else:
                compile(v, n, "exec")
        wrappers = {}
        for name,digest in ORIGINAL.items():
            backup = base/("original-"+name)
            now = read(root/name)
            if stage and not backup.exists() and sha256(now).hexdigest() == digest:
                put(backup, now)
            old = read(backup)
            check(sha256(old).hexdigest() == digest, "invalid launcher backup")
            new = launcher(name, old)
            check(now in (old,new), "concurrent launcher change")
            if current in (target, PREVIOUS) or action in ("verify","enable","restore-previous"):
                check(now == new, "incomplete wrapper installation")
            wrappers[name] = old,new,now
        # Audit in a fresh interpreter so a cached checkout module cannot mask a broken release.
        counts = json.loads(subprocess.check_output(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "_audit", str(root), revision],
            timeout=30))
        if action == "verify":
            check(current == target, "engine not active")
        if action == "restore-previous":
            check(current in (target, PREVIOUS) and read(active) == current, "unexpected active release")
            check(not counts["outbox"] and not counts["fanren_outcome_outbox"], "pending source receipt")
            put(active, PREVIOUS)
        if action in ("enable", "rollback") and current != (target if action=="enable" else b"legacy\n"):
            check(not counts["outbox"] and not counts["fanren_outcome_outbox"], "pending source receipt")
            check(read(active) == current, "concurrent switch")
            put(active, target if action=="enable" else b"legacy\n")
        if action in ("stage", "rollback"):
            for name,(old,new,now) in wrappers.items():
                wanted = old if action=="rollback" else new
                check(read(root/name) == now, "concurrent replacement")
                if wanted != now:
                    put(root/name, wanted, 0o700)
        return dict(candidate=revision, active=read(active).decode().strip(), **counts)


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["compare"]:
        print(json.dumps(compare_active(SITE, ROOT, HERE.parent, HERE.parents[2])))
        sys.exit(0)
    if len(sys.argv) == 4 and sys.argv[1] == "_audit":
        import importlib.util
        root, identifier = Path(sys.argv[2]), sys.argv[3]
        check(len(identifier) == 64 and all(c in "0123456789abcdef" for c in identifier), "invalid revision")
        module = root/"production"/identifier/"production_cycle/entry.py"
        spec = importlib.util.spec_from_file_location("engine_entry", module)
        entry = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(entry)
        print(json.dumps(audit(root, entry)))
        sys.exit(0)
    check(sys.argv[1:] in (["stage"], ["enable"], ["verify"], ["rollback"], ["audit"], ["restore-previous"]), "bad action")
    print(json.dumps(deploy(ROOT, sys.argv[1]), sort_keys=True))
