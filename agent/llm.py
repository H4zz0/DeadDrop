"""Client mínim per a l'API d'Ollama (només biblioteca estàndard).

Qualsevol objecte amb el mètode `chat(messages, tools, options) -> dict` serveix com a LLM
de l'agent. La resposta ha de tenir la forma de /api/chat d'Ollama:
    {"message": {"role": "assistant", "content": "...", "tool_calls": [...]},
     "prompt_eval_count": int, "eval_count": int}
El banc de proves fa servir aquesta mateixa interfície per a l'LLM simulat (mock).
"""
import json
import os
import urllib.error
import urllib.request

DEFAULT_HOST = "http://localhost:11434"


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, model, host=None, timeout=600, keep_alive="30m"):
        self.model = model
        self.host = (host or os.environ.get("OLLAMA_HOST") or DEFAULT_HOST).rstrip("/")
        if not self.host.startswith("http"):
            self.host = "http://" + self.host
        self.timeout = timeout
        self.keep_alive = keep_alive

    def _req(self, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.host + path, data=data,
                                     headers={"Content-Type": "application/json"},
                                     method="GET" if payload is None else "POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise OllamaError(f"{path}: HTTP {e.code}: {e.read().decode('utf-8', 'replace')}") from e
        except urllib.error.URLError as e:
            raise OllamaError(f"No es pot connectar amb Ollama a {self.host}: {e.reason}") from e

    def chat(self, messages, tools, options):
        return self._req("/api/chat", {
            "model": self.model, "messages": messages, "tools": tools,
            "stream": False, "options": options, "keep_alive": self.keep_alive,
        })

    # --- informació per a les evidències ---------------------------------
    def version(self):
        return self._req("/api/version").get("version")

    def model_info(self):
        info = {"name": self.model, "digest": None, "details": None}
        for m in self._req("/api/tags").get("models", []):
            if m.get("name") == self.model or m.get("model") == self.model:
                info["digest"] = m.get("digest")
                info["details"] = m.get("details")
        return info
