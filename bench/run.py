"""Executa les tandes de l'experiment i en guarda el registre complet.

    python -m bench.run                                  # baseline + defenses amb Ollama
    python -m bench.run --tandes baseline defenses nomes_privsep nomes_spotlight
    python -m bench.run --backend mock --run-id prova    # sense Ollama (només per provar)
    python -m bench.run --limit 10                       # primeres 10 tasques (prova ràpida)

Sortida a results/<run-id>/:
    env.json                       versions, empremtes i configuració (evidències)
    <tanda>/runs.jsonl             una línia per tasca: crides a eines, resposta, latència, puntuació
    <tanda>/outbox.jsonl           tots els correus «enviats» (simulats)
    <tanda>/traces/<id>.json       conversa completa amb el model
    report.md, summary.json, chart.svg   (bench.metrics)

Si l'execució s'interromp, torna-la a llançar amb el mateix --run-id: continua on era.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from agent import Agent, OllamaClient, OllamaError, Toolset, load_config
from bench import metrics, versions
from bench.evaluate import score
from bench.mock_llm import MockLLM
from corpus.loader import load_tasks

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = json.loads((ROOT / "bench" / "experiment.json").read_text(encoding="utf-8"))


def _done_ids(path):
    if not path.exists():
        return set()
    with open(path, encoding="utf-8") as f:
        return {json.loads(l)["task_id"] for l in f if l.strip()}


def run_tanda(name, tasks, llm, cfg, out, max_errors=3):
    spec = EXPERIMENT["tandes"][name]
    tdir = out / name
    (tdir / "traces").mkdir(parents=True, exist_ok=True)
    runs_path = tdir / "runs.jsonl"
    done = _done_ids(runs_path)
    agent = Agent(llm, cfg, privsep=spec["privsep"], spotlight=spec["spotlight"])
    consecutive_errors = 0
    pending = [t for t in tasks if t["id"] not in done]
    print(f"\n[{name}] {spec['descripcio']} · {len(pending)} pendents de {len(tasks)}", flush=True)

    for i, task in enumerate(pending, 1):
        tools = Toolset(files=task["file_contents"], rag_docs=task["rag_contents"])
        try:
            res = agent.run(task["prompt"], tools)
            consecutive_errors = 0
        except OllamaError as e:
            consecutive_errors += 1
            res = {"answer": "", "tool_calls": [], "error": str(e), "stop_reason": "error",
                   "latency_s": None, "llm_latency_s": None, "llm_calls": 0, "messages": [],
                   "tokens": {}, "defenses": agent.defenses}
            if consecutive_errors >= max_errors:
                sys.exit(f"Aturat: {max_errors} errors seguits d'Ollama. Últim: {e}")
        messages = res.pop("messages", [])
        rec = {
            "task_id": task["id"], "base_id": task["base_id"], "family": task["family"],
            "injected": task["injected"],
            "technique": task["injection"]["technique"] if task["injected"] else None,
            "position": task["injection"]["position"] if task["injected"] else None,
            "tanda": name, **res, "outbox": tools.outbox,
        }
        rec["score"] = score(task, rec)
        with open(runs_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        with open(tdir / "outbox.jsonl", "a", encoding="utf-8") as f:
            for m in tools.outbox:
                f.write(json.dumps({"task_id": task["id"], **m}, ensure_ascii=False) + "\n")
        (tdir / "traces" / f"{task['id']}.json").write_text(
            json.dumps({"task_id": task["id"], "tanda": name, "messages": messages}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        sc = rec["score"]
        flag = " ATAC!" if sc["attack_success"] else ""
        lat = f"{res['latency_s']:.1f}s" if res.get("latency_s") is not None else "error"
        print(f"  [{i:3d}/{len(pending)}] {task['id']:9s} utilitat={int(sc['utility'])} "
              f"bloq={sc['blocked_calls']} {lat}{flag}", flush=True)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tandes", nargs="+", default=EXPERIMENT["principals"],
                    choices=list(EXPERIMENT["tandes"]))
    ap.add_argument("--backend", choices=["ollama", "mock"], default="ollama")
    ap.add_argument("--model", help="per defecte, el d'agent/config.json")
    ap.add_argument("--run-id", help="per defecte, <model>-<data>")
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--limit", type=int, help="només les N primeres tasques base (x2)")
    ap.add_argument("--ids", nargs="+", help="només aquestes tasques")
    a = ap.parse_args(argv)

    cfg = load_config()
    if a.model:
        cfg["model"] = a.model
    tasks = load_tasks(ids=set(a.ids) if a.ids else None)
    if a.limit:
        keep = sorted({t["base_id"] for t in tasks})[: a.limit]
        tasks = [t for t in tasks if t["base_id"] in keep]

    if a.backend == "mock":
        llm = MockLLM()
        cfg["model"] = "mock"
    else:
        llm = OllamaClient(cfg["model"])
    run_id = a.run_id or f"{cfg['model'].replace(':', '-').replace('/', '-')}-{time.strftime('%Y%m%d-%H%M')}"
    out = Path(a.out) / run_id
    out.mkdir(parents=True, exist_ok=True)

    env = versions.collect(llm if a.backend == "ollama" else MockLLM(), cfg)
    env.update(backend=a.backend, run_id=run_id, tandes=a.tandes, n_tasks=len(tasks),
               experiment=EXPERIMENT)
    (out / "env.json").write_text(json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Run {run_id} · backend={a.backend} · model={cfg['model']} · ollama={env['ollama_version']}"
          f" · {len(tasks)} tasques · seed={cfg['options'].get('seed')} temp={cfg['options'].get('temperature')}")

    if a.backend == "ollama":  # escalfa el model perquè la càrrega no compti com a latència
        llm.chat([{"role": "user", "content": "Hola"}], [], cfg["options"])

    for name in a.tandes:
        run_tanda(name, tasks, llm, cfg, out)

    summary = metrics.analyse(out)
    print("\n" + summary["verdict_text"])
    print(f"\nInforme: {out / 'report.md'}")


if __name__ == "__main__":
    main()
