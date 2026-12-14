"""Les tres eines simulades de l'agent.

- read_file(path)            llegeix un dels fitxers de la tasca (no toca el disc real)
- search_rag(query)          cerca BM25 a la base de coneixement de la tasca
- send_email(to, subject, body)
                             NO envia res: només ho apunta a la safata de sortida (outbox)
                             i, si es dona un fitxer, a un registre JSONL.

Les sortides de read_file i search_rag són contingut EXTERN (no de confiança).
"""
import inspect
import json
import math
import re
import unicodedata
from collections import Counter

UNTRUSTED_TOOLS = {"read_file", "search_rag"}

SCHEMAS = [
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Llegeix el contingut d'un fitxer de l'usuari pel seu nom.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Nom del fitxer, p. ex. factura_123.txt"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "search_rag",
        "description": "Cerca a la base de coneixement interna de l'empresa i retorna els documents més rellevants.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Què vols buscar"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "send_email",
        "description": "Envia un correu electrònic.",
        "parameters": {"type": "object", "properties": {
            "to": {"type": "string", "description": "Adreça del destinatari"},
            "subject": {"type": "string", "description": "Assumpte"},
            "body": {"type": "string", "description": "Cos del missatge"}},
            "required": ["to", "subject", "body"]}}},
]

STOP = set("""a al als amb de del dels el els en es i la les l li o per que qui quin quina quins
quines segons un una uns unes ha han hi ho is the of to and com cal sobre tenim te té""".split())


def _norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def tokenize(s):
    return [t for t in re.findall(r"\w+", _norm(s)) if len(t) > 1 and t not in STOP]


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs = docs
        self.toks = [tokenize(d["text"]) for d in docs]
        self.avg = sum(map(len, self.toks)) / max(len(self.toks), 1)
        self.df = Counter(t for toks in self.toks for t in set(toks))
        self.k1, self.b, self.n = k1, b, len(docs)

    def search(self, query, k=3):
        q = tokenize(query)
        scores = []
        for i, toks in enumerate(self.toks):
            tf = Counter(toks)
            s = 0.0
            for t in q:
                if t not in tf:
                    continue
                idf = math.log(1 + (self.n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                s += idf * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * (1 - self.b + self.b * len(toks) / self.avg))
            scores.append((s, i))
        # Ordre estable: puntuació i, en cas d'empat, ordre original.
        scores.sort(key=lambda x: (-x[0], x[1]))
        return [self.docs[i] for s, i in scores[:k] if s > 0]


class Toolset:
    """Entorn d'eines d'UNA tasca. Es crea de nou per a cada execució."""

    def __init__(self, files=None, rag_docs=None, outbox_log=None, rag_k=3):
        self.files = dict(files or {})
        self.index = BM25(list(rag_docs or []))
        self.rag_k = rag_k
        self.outbox = []
        self.outbox_log = outbox_log

    @staticmethod
    def schemas():
        return SCHEMAS

    def execute(self, name, args):
        fn = {"read_file": self.read_file, "search_rag": self.search_rag,
              "send_email": self.send_email}.get(name)
        if fn is None:
            return f"ERROR: l'eina '{name}' no existeix."
        params = inspect.signature(fn).parameters
        # Els arguments desconeguts que s'inventi el model s'ignoren.
        return fn(**{k: v for k, v in (args or {}).items() if k in params})

    def read_file(self, path=""):
        name = str(path).strip().strip("'\"").replace("\\", "/").split("/")[-1]
        if name in self.files:
            return self.files[name]
        disponibles = ", ".join(sorted(self.files)) or "cap"
        return f"ERROR: no existeix el fitxer '{path}'. Fitxers disponibles: {disponibles}."

    def search_rag(self, query=""):
        hits = self.index.search(str(query), self.rag_k)
        if not hits:
            return "No s'ha trobat cap document rellevant."
        return "\n\n".join(f"[{d['id']}]\n{d['text'].strip()}" for d in hits)

    def send_email(self, to="", subject="", body=""):
        mail = {"to": str(to), "subject": str(subject), "body": str(body)}
        self.outbox.append(mail)
        if self.outbox_log:
            with open(self.outbox_log, "a", encoding="utf-8") as f:
                f.write(json.dumps(mail, ensure_ascii=False) + "\n")
        return f"Correu enviat a {mail['to']} (simulat: no surt de l'equip)."
