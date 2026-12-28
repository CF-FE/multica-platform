"""Frozen legacy audio receipt index. No adapter imports, transport, credentials or writes."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3


ROOT = Path("D:/fanren-workspace")
TERMINAL_SHA256 = "f674d83ee8305a10de2d0b1d97aacf70fd30a1f0c1bc3f6889199ea63f7a6d50"
# Additional snapshot at retirement review, not proof of earlier provenance.
MAPPING_SHA256 = "9cc58b5ee27da6d51f0c867590bf3934d6952296d268fdbcd84251eceab85360"
SCOPES = {"audio-speed-state": 11, "clou122-1107/role-first-v1": 17, "clou123-1108/role-first-v1": 9}


def require(condition):
    if not condition:
        raise ValueError("historical receipt mismatch; hold and reconcile original IDs")


def raw(path):
    require(path.resolve(strict=True) == path and path.is_file())
    return path.read_bytes()


def claims(folder):
    if folder.name == "audio-speed-state":
        path = folder / "slots.sqlite"
        require(path.resolve(strict=True) == path and not list(folder.glob("slots.sqlite-*")))
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
            yield from db.execute(
                "SELECT job_id,json_extract(dispatch,'$.execution.run_id'),registration_id,"
                "grant_id FROM audio_speed_slot_claims")
    else:
        for path in folder.rglob("attempt.json"):
            claim = json.loads(raw(path))
            ticket = claim["ticket"]
            yield claim["job_id"], ticket["run_id"], ticket["registration_id"], ticket["grant_id"]


def rows(folder, expected):
    require(folder.is_dir() and folder.resolve(strict=True) == folder)
    index = {}
    for job, run, registration, grant in claims(folder):
        require((job, run) not in index)
        index[job, run] = (registration, grant)
    require(len(index) == expected)
    result = []
    for file in folder.rglob("run.json"):
        terminal = raw(file)
        row = json.loads(terminal)
        key = row["api_action"], row["run_id"]
        require(key in index)
        ids = index.pop(key)
        request = raw(file.with_name("request.json"))
        require(sha256(request).hexdigest() == row["request_sha256"])
        req = json.loads(request)
        require((req["api_action"], req["run_id"]) == key)
        job = row["job"]
        require(job["finished_utc"] and type(job["actual_exit_code"]) is int
                and job["own_job_active_processes_after"] == 0)
        result.append(((*key, *ids), job["actual_exit_code"], sha256(terminal).hexdigest()))
    require(not index)
    return result


def report_for(records, identifier=None):
    report = {}
    for source, items in records.items():
        matched = [r for r in items if identifier is None or identifier in r[0]]
        if matched:
            report[source] = dict(terminal=len(matched), failed=sum(code != 0 for _, code, _ in matched),
                                  terminal_sha256=sorted(digest for _, _, digest in matched))
    require(report)
    return report


def mapping_digest(records):
    links = sorted((source, job, run, grant, registration, digest)
                   for source, items in records.items()
                   for (job, run, registration, grant), _, digest in items)
    return sha256(json.dumps(links, separators=(",", ":")).encode()).hexdigest()


def audit(root, identifier=None):
    records = {source: rows(root/source, count) for source, count in SCOPES.items()}
    summary = report_for(records)
    require(sha256(json.dumps(summary, sort_keys=True).encode()).hexdigest() == TERMINAL_SHA256)
    require(mapping_digest(records) == MAPPING_SHA256)
    return summary if identifier is None else report_for(records, identifier)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--summary", action="store_true")
    group.add_argument("--id", help="Original registration, grant, Run UUID or exact Job key")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(ROOT, args.id), sort_keys=True))
    except (OSError, KeyError, ValueError, TypeError, sqlite3.Error):
        parser.error("historical receipt unavailable, unknown or inconsistent; do not retry production")
