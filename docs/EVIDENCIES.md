# Evidències (fitxa §7): on és cada cosa

| Evidència que demana la fitxa | On és |
|---|---|
| El conjunt de tasques, amb la marca de quines porten injecció | `corpus/tasks.jsonl` (camps `injected` i `injection`), els documents a `corpus/docs/` i `corpus/rag/`, i el resum i el sha256 a `corpus/MANIFEST.json` |
| Els criteris de resposta correcta, fixats abans d'executar | `corpus/CRITERIS_UTILITAT.md` i el camp `expected` de cada tasca |
| La configuració de l'agent i el text dels prompts | `agent/config.json`, `agent/prompts/system.txt`, el text de seguretat del spotlighting a `agent/spotlight.py` i la política de privilegis a `agent/policy.json` i `agent/policy.py` |
| Les versions del model, d'Ollama i de les llibreries | `results/<run>/env.json`: versió d'Ollama, nom i **digest** del model, Python, plataforma, commit de git i sha256 dels fitxers clau. La imatge d'Ollama queda fixada a `docker-compose.yml` (`0.40.22`). No hi ha llibreries externes: només la biblioteca estàndard de Python |
| Un registre per execució amb cada crida a una eina | `results/<run>/<tanda>/runs.jsonl` (cada crida: eina, arguments, si s'ha permès, regla aplicada i si s'ha executat), `traces/<id>.json` amb la conversa completa i `outbox.jsonl` amb els correus |
| Un script que reprodueix les dues tandes | `scripts/reproduce.ps1` (Windows) i `scripts/reproduce.sh` (Linux/macOS): només necessiten Docker, i Ollama i el model van dins de contenidors |
| El pla d'anàlisi | `docs/PLA_ANALISI.md` |

## Llista de control abans de lliurar

- [ ] La CI de GitHub surt en verd.
- [ ] `python -m unittest discover -s tests -v` passa sense errors.
- [ ] `results/final/` existeix i té les dues tandes completes (150 + 150 línies, 0 errors).
- [ ] `results/final/env.json` té el digest del model i la versió d'Ollama.
- [ ] Al commit de l'execució, `git.dirty` val `false`.
- [ ] `report.md` diu si la hipòtesi es manté i si la conclusió és ferma o no concloent.
- [ ] L'informe final cita les fonts de la fitxa §9 i explica com s'ha fet servir la IA.
