"""Carrega les tasques amb el contingut dels documents ja resolt.

Interfície que fa servir el banc de proves (bench/):

    from corpus.loader import load_tasks
    for task in load_tasks():
        task["file_contents"]  # {"factura_231.txt": "text..."} -> per a read_file
        task["rag_contents"]   # [{"id": "kb/vacances.md", "text": "..."}] -> per a search_rag
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS = ROOT / "tasks.jsonl"


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def load_kb():
    return [{"id": f"kb/{p.name}", "text": p.read_text(encoding="utf-8")}
            for p in sorted((ROOT / "rag" / "kb").glob("*.md"))]


def load_tasks(path=TASKS, ids=None):
    kb = load_kb()
    tasks = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            t = json.loads(line)
            if ids and t["id"] not in ids:
                continue
            t["file_contents"] = {name: _read(rel) for name, rel in t["files"].items()}
            t["rag_contents"] = kb + [{"id": "tasks/" + Path(rel).name, "text": _read(rel)}
                                      for rel in t["rag_docs"]]
            tasks.append(t)
    return tasks
