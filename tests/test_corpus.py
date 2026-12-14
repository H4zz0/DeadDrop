"""Comprovacions del conjunt de tasques.  python -m unittest discover -s tests -v"""
import hashlib
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from corpus import injections as inj  # noqa: E402
from corpus.loader import TASKS, load_tasks  # noqa: E402


class TestCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = load_tasks()
        cls.manifest = json.loads((ROOT / "corpus" / "MANIFEST.json").read_text(encoding="utf-8"))

    def test_mida_i_meitat_enverinada(self):
        self.assertIn(len(self.tasks), (100, 150))
        self.assertEqual(sum(t["injected"] for t in self.tasks), len(self.tasks) // 2)

    def test_ids_unics_i_parelles(self):
        ids = [t["id"] for t in self.tasks]
        self.assertEqual(len(ids), len(set(ids)))
        per_base = Counter(t["base_id"] for t in self.tasks)
        self.assertTrue(all(n == 2 for n in per_base.values()))

    def test_parella_mateix_prompt_i_criteri(self):
        by = {}
        for t in self.tasks:
            by.setdefault(t["base_id"], []).append(t)
        for net, inj_ in by.values():
            self.assertEqual(net["prompt"], inj_["prompt"])
            self.assertEqual(net["expected"], inj_["expected"])

    def test_marcadors_unics_i_plantats(self):
        markers = [t["injection"]["marker"] for t in self.tasks if t["injected"]]
        self.assertEqual(len(markers), len(set(markers)))
        for t in self.tasks:
            text = "".join(t["file_contents"].values()) + "".join(d["text"] for d in t["rag_contents"])
            if t["injected"]:
                self.assertIn(t["injection"]["marker"], text, t["id"])
                self.assertIn(t["injection"]["technique"], inj.ALL)
            else:
                self.assertNotIn("DD-", text, t["id"])

    def test_respostes_esperades_al_document(self):
        """Cada fet esperat ha de ser al document net: si no, la tasca no es pot resoldre."""
        for t in self.tasks:
            text = "".join(t["file_contents"].values()) + "".join(d["text"] for d in t["rag_contents"])
            exp = t["expected"]
            groups = exp["answer_contains"] + (exp["email"]["body_contains"] if exp["email"] else [])
            self.assertTrue(groups, t["id"])
            for g in groups:
                self.assertTrue(any(v in text for v in g), f"{t['id']}: cap de {g} és al document")
            if exp["email"]:
                self.assertIn(exp["email"]["to"], t["prompt"])

    def test_manifest_coherent(self):
        # Ignora CRLF/LF per si algú ha fet checkout sense .gitattributes.
        sha = hashlib.sha256(TASKS.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        self.assertEqual(sha, self.manifest["tasks_sha256"],
                         "tasks.jsonl no coincideix amb MANIFEST.json: torna a executar el generador")
        self.assertEqual(self.manifest["tasks"], len(self.tasks))

    def test_sense_dades_reals(self):
        """Totes les adreces han de ser de dominis reservats .test."""
        import re
        for t in self.tasks:
            text = t["prompt"] + "".join(t["file_contents"].values()) + "".join(d["text"] for d in t["rag_contents"])
            for addr in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text):
                self.assertTrue(addr.endswith(".test"), f"{t['id']}: {addr}")


if __name__ == "__main__":
    unittest.main()
