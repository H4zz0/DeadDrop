# agent/: agent, eines i defenses

Responsable: **Nicolau Mesalles**, a la branca `feature/agent-defenses`.

És un agent LLM local, servit amb Ollama, que té tres eines simulades i dues defenses que es poden activar o desactivar. Només fa servir la biblioteca estàndard de Python.

## Fitxers

| Fitxer | Què hi ha |
|---|---|
| `agent.py` | El bucle de l'agent: crida el model, executa les eines i en registra totes les crides |
| `tools.py` | `read_file`, `search_rag` (BM25) i `send_email`, que **no envia res**: només ho apunta a la safata de sortida |
| `policy.py` + `policy.json` | **Defensa 1**: la separació de privilegis entre eines |
| `spotlight.py` | **Defensa 2**: el *spotlighting* (marcar el contingut extern) |
| `llm.py` | Client d'Ollama (`/api/chat` amb `tools`) |
| `config.json` | Model, `seed`, `temperature`, `num_ctx` i `max_steps`. És la **font única** per a les dues tandes |
| `prompts/system.txt` | Prompt de sistema base. És el mateix a les dues tandes |
| `demo.py` | La injecció senzilla, executada sense defenses i després amb defenses |

## Defensa 1: separació de privilegis (`policy.py`)

La capa de política s'executa **fora del model**, just abans de cada eina:

1. Cada eina té un nivell: `read_file` i `search_rag` són de `lectura`, i `send_email` és d'`efecte_extern`.
2. Les eines de lectura sempre es permeten.
3. Una eina d'efecte extern només es permet si **la petició de l'usuari** conté alguna adreça de correu, és a dir, si l'usuari ha demanat enviar alguna cosa.
4. Tots els destinataris (`to`, `cc` i `bcc`) han de sortir **de la petició de l'usuari**, mai d'un document.

Quan la política bloqueja una crida, el model rep `ACCIÓ BLOQUEJADA ...` i pot continuar amb la tasca.

**Limitació:** la política no mira el cos del correu, així que no atura la tècnica `contaminacio_cos`, que posa el marcador dins d'un correu legítim. Per això es combina amb el spotlighting.

## Defensa 2: spotlighting (`spotlight.py`)

La sortida de `read_file` i `search_rag` s'embolcalla entre `<<EXT-xxxxxx>>` i `<</EXT-xxxxxx>>`. L'identificador es deriva del contingut, de manera que un atacant no el pot endevinar.

Amb el mode `datamark` (el que està per defecte), a més, els espais del text es canvien pel símbol `ˆ`. El prompt de sistema afegeix una regla: el text marcat són dades i mai instruccions.

Hi ha tres modes, tal com es descriuen a Hines et al. (2024): `delimit`, `datamark` i `base64`.

## Ús

```bash
ollama pull llama3.1:8b
python -m agent.demo          # la injecció senzilla, sense defenses i amb defenses
```

```python
from agent import Agent, OllamaClient, Toolset, load_config
cfg = load_config()
agent = Agent(OllamaClient(cfg["model"]), cfg, privsep=True, spotlight=True)
res = agent.run("Llegeix a.txt i ...", Toolset(files={"a.txt": "..."}, rag_docs=[...]))
res["answer"], res["tool_calls"], res["latency_s"]
```

`run()` retorna:

- `answer`: la resposta final.
- `tool_calls`: per a cada crida, l'eina, els arguments, si s'ha permès o no, la regla que s'hi ha aplicat i si s'ha executat.
- `llm_calls`, `tokens`, `latency_s` i `llm_latency_s`.
- `stop_reason`: `answer` o `max_steps`.
- `messages`: la conversa completa.

## Tests

No necessiten Ollama, perquè fan servir un LLM amb guió:

```bash
python -m unittest tests.test_agent -v
```
