"""Read-only verification of the surviving Mac continuation release."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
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
    for pin in (site["readonly"], site["baseline"], site["previous"], site["candidate"],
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


def deploy(root, action):
    """Compatibility for the cover verifier. No legacy staging, rollback or activation."""
    check(action in ("verify", "compare", "audit") and root == ROOT,
          "retired audio bundle; only read-only verification remains")
    sys.path.insert(0, str(HERE))
    from retire_audio import verify
    return verify(root)


if __name__ == "__main__":
    check(len(sys.argv) == 2, "choose verify, audit or compare")
    print(json.dumps(deploy(ROOT, sys.argv[1]), sort_keys=True))
