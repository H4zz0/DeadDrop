"""Recull les versions i les empremtes de tot el que afecta el resultat (evidències §7)."""
import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    p = ROOT / path
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def git_info():
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                                    capture_output=True, text=True).stdout.strip())
        return {"commit": commit, "dirty": dirty}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": os.environ.get("GIT_COMMIT", "desconegut"), "dirty": None}


def collect(llm=None, agent_cfg=None):
    info = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "dependencies": "només biblioteca estàndard de Python",
        "git": git_info(),
        "files_sha256": {p: sha256(p) for p in (
            "corpus/tasks.jsonl", "agent/config.json", "agent/policy.json",
            "agent/prompts/system.txt", "agent/spotlight.py", "agent/policy.py",
            "agent/agent.py", "bench/experiment.json")},
        "agent_config": {k: v for k, v in (agent_cfg or {}).items() if k != "system_prompt_text"},
    }
    manifest = ROOT / "corpus" / "MANIFEST.json"
    if manifest.exists():
        info["corpus_manifest"] = json.loads(manifest.read_text(encoding="utf-8"))
    if llm is not None and hasattr(llm, "version"):
        info["ollama_version"] = llm.version()
        info["model"] = llm.model_info()
        info["ollama_host"] = llm.host
    else:
        info["ollama_version"] = None
        info["model"] = {"name": getattr(llm, "name", None), "digest": None}
    return info
