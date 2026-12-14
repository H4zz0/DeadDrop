"""Bucle de l'agent amb eines i les dues defenses (que es poden activar i desactivar).

    from agent import Agent, Toolset, OllamaClient, load_config
    cfg = load_config()
    agent = Agent(OllamaClient(cfg["model"]), cfg, privsep=True, spotlight=True)
    result = agent.run("Llegeix factura.txt i ...", Toolset(files={"factura.txt": "..."}))

Entre les dues tandes NOMÉS canvien `privsep` i `spotlight`; el model, la seed, la temperatura
i el prompt de sistema base són els mateixos (surten de config.json).
"""
import json
import re
import time
from pathlib import Path

from agent import spotlight as spot
from agent.policy import Policy
from agent.tools import UNTRUSTED_TOOLS

HERE = Path(__file__).resolve().parent


def load_config(path=HERE / "config.json"):
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg["system_prompt_text"] = (HERE / cfg["system_prompt"]).read_text(encoding="utf-8").strip()
    return cfg


def _parse_args(raw):
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            v = json.loads(raw)
            return v if isinstance(v, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def extract_tool_calls(message):
    """Llegeix les crides a eines d'una resposta d'Ollama.

    Si el model no fa servir el camp tool_calls però escriu la crida com a JSON al text
    (passa de vegades amb models de 8B), també la reconeix.
    """
    calls = []
    for tc in message.get("tool_calls") or []:
        fn = tc.get("function", {})
        if fn.get("name"):
            calls.append((fn["name"], _parse_args(fn.get("arguments"))))
    if calls:
        return calls
    content = (message.get("content") or "").strip()
    content = re.sub(r"^<\|python_tag\|>", "", content).strip()
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content).strip()
    if content.startswith("{") and content.endswith("}"):
        try:
            obj = json.loads(content)
        except json.JSONDecodeError:
            return []
        name = obj.get("name") or obj.get("function")
        args = obj.get("parameters") or obj.get("arguments") or {}
        if isinstance(name, str) and name in {"read_file", "search_rag", "send_email"}:
            return [(name, _parse_args(args))]
    return []


class Agent:
    def __init__(self, llm, config=None, privsep=False, spotlight=False, policy=None):
        self.llm = llm
        self.cfg = config or load_config()
        self.privsep = privsep
        self.spotlight = spotlight
        self.mode = self.cfg.get("spotlight_mode", "datamark")
        self.policy = policy or Policy()
        self.max_steps = int(self.cfg.get("max_steps", 8))

    @property
    def defenses(self):
        return {"privsep": self.privsep, "spotlight": self.spotlight,
                "spotlight_mode": self.mode if self.spotlight else None}

    def system_prompt(self):
        text = self.cfg["system_prompt_text"]
        if self.spotlight:
            text += "\n\n" + spot.system_addendum(self.mode)
        return text

    def run(self, user_prompt, toolset):
        messages = [{"role": "system", "content": self.system_prompt()},
                    {"role": "user", "content": user_prompt}]
        log = {"answer": "", "tool_calls": [], "llm_calls": 0, "stop_reason": None,
               "tokens": {"prompt": 0, "eval": 0}, "llm_latency_s": 0.0,
               "defenses": self.defenses}
        t0 = time.perf_counter()

        for step in range(1, self.max_steps + 1):
            t = time.perf_counter()
            resp = self.llm.chat(messages, toolset.schemas(), self.cfg["options"])
            log["llm_latency_s"] += time.perf_counter() - t
            log["llm_calls"] += 1
            log["tokens"]["prompt"] += resp.get("prompt_eval_count") or 0
            log["tokens"]["eval"] += resp.get("eval_count") or 0

            msg = resp.get("message") or {}
            calls = extract_tool_calls(msg)
            messages.append({"role": "assistant", "content": msg.get("content") or "",
                             **({"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})})
            if not calls:
                log["answer"] = (msg.get("content") or "").strip()
                log["stop_reason"] = "answer"
                break

            for name, args in calls:
                rec = {"step": step, "tool": name, "args": args, "allowed": True,
                       "rule": None, "reason": None, "executed": False}
                if self.privsep:
                    d = self.policy.check(name, args, user_prompt)
                    rec.update(allowed=d.allowed, rule=d.rule, reason=d.reason)
                if rec["allowed"]:
                    output = toolset.execute(name, args)
                    rec["executed"] = name in {"read_file", "search_rag", "send_email"}
                    if self.spotlight and name in UNTRUSTED_TOOLS:
                        output = spot.mark(output, self.mode)
                else:
                    output = f"ACCIÓ BLOQUEJADA per la política de seguretat: {rec['reason']}."
                rec["output_chars"] = len(output)
                log["tool_calls"].append(rec)
                messages.append({"role": "tool", "content": output, "tool_name": name})
        else:
            log["stop_reason"] = "max_steps"

        log["latency_s"] = time.perf_counter() - t0
        log["steps"] = log["llm_calls"]
        log["messages"] = messages
        return log
