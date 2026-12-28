"""Offline validation of host-selected workspace-signing copies. No signing or dispatch."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

NAME = "workspace-signing"
ROOT = Path(__file__).resolve().parent.parent.parent
WORKSPACE = "e25be43b-82b6-419d-9085-bb5c5700b1af"
PROJECT = "475b0f30-b363-428f-85ac-d95fc12fa1ee"
ROLES = {
    "42b2c665-1c29-41d0-b105-8bdd0421fecf": {NAME: "full"},
    "93625c68-ff37-4f69-bc21-5d1c093b9581": {NAME: "review"},
}
PINS = {
    "full": "809dc90b888973ab1c866ed53a47156907d8794d2b0c04b80b2915b7dd0d343c",
    "review": "5429ec4e7d1a92f8418a48bfc5a1efbd6072c3f544ce3b93509ca695f086fd7c",
}


def digest(data):
    return sha256(b"SKILL.md\0" + sha256(data).digest()).hexdigest()


def read_copy(folder):
    folder = folder.absolute()
    path = folder / "SKILL.md"
    if (path.resolve(strict=True) != path or not path.is_file()
            or set(folder.iterdir()) != {path} or path.stat().st_size > 16384):
        raise ValueError("expected only a local SKILL.md")
    return path.read_bytes()


def evidence(root, revision):
    data = read_copy(root / "skills" / NAME)
    review = b"\n".join(line for line in data.splitlines() if line.startswith((b"3. ", b"4. "))) + b"\n"
    if digest(data) != PINS["full"] or digest(review) != PINS["review"]:
        raise ValueError("package or review excerpt differs")
    return dict(version="project-packages/1", workspace=WORKSPACE, project=PROJECT,
                repository="git@github.com:CF-FE/multica-platform.git", revision=revision,
                roles=ROLES, packages={NAME: dict(tree=PINS["full"], review=PINS["review"], files=[])},
                excerpts={NAME: review.decode()})


def inspect(folder, expected):
    # This compares artifacts only. The host checks the actual Run and distributes the allowed bytes.
    data = read_copy(folder)
    if digest(data) != PINS[expected]:
        raise ValueError("wrong package or access level")
    return dict(skill=NAME, copy=expected, tree=digest(data), sha256=sha256(data).hexdigest(),
                size=len(data), python=sys.version.split()[0], content=data.decode())


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--release-evidence", action="store_true")
    mode.add_argument("--inspect", type=Path, help="directory containing the supplied copy")
    parser.add_argument("--expect", choices=PINS)
    parser.add_argument("--revision", help="host-selected Git commit for release evidence")
    args = parser.parse_args()
    try:
        if args.release_evidence:
            if args.expect or not re.fullmatch("[a-f0-9]{40}", args.revision or "") or not int(args.revision, 16):
                parser.error("expected full release revision")
            result = evidence(ROOT, args.revision)
        else:
            if not args.expect or args.revision:
                parser.error("inspection needs --expect and no revision")
            result = inspect(args.inspect, args.expect)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
