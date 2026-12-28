"""Same content-addressed audio adapter on the operator and the production host."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REMOTE = "D:/fanren-workspace/audio-speed-runtime/role-readers"
FILES = ("role_window.py", "role_reader.py", "role_scopes.json", "audio_pace.py", "role_first.py", "role_cast.py", "win_role.py",
         "selection_plan.py", "win_assembly.py", "role_source.py", "managed_voice.py", "assembly_history.py", "audio_integrity.py", "audio_pace_policy.py")


def sources():
    pace = HERE/"pace/audio_pace.py"
    if not pace.exists() and HERE.name == "fanren-audio" and HERE.parent.name == "deployment":
        pace = HERE.parents[2]/"fanren-work/scripts/audio_pace.py"
    paths = {"assembly_history.py": HERE/"assembly/assembly_history.py", "audio_pace.py":pace,"audio_pace_policy.py":pace.with_name("audio_pace_policy.py"),
             "audio_integrity.py":HERE.parent/"production_cycle/audio_integrity.py"}
    guard = Path.home()/".config/authorization-guard"
    files = {name: paths.get(name, HERE/name).read_bytes() for name in FILES}
    for name in ("guard_writer.py", "cert.pem", "endpoint.json", "dispatch.cer"):
        files[name] = (guard/name).read_bytes()
    return files


def package():
    files = sources()
    digests = {name: sha256(data).hexdigest() for name, data in files.items()}
    revision = sha256(json.dumps(digests, sort_keys=True).encode()).hexdigest()
    return revision, digests


def command(config, issue, write=False, *, assembly=None):
    raise RuntimeError("remote role package retired; reconcile archived receipts instead")


def remote(config, issue):
    raise RuntimeError("remote reader retired; use the local receipt audit")
