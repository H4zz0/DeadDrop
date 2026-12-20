"""Defensa 1: separació de privilegis entre eines (capa de política).

La idea: el model ha llegit contingut que pot ser d'un atacant, així que NO pot decidir sol
una acció amb efecte cap a fora. Els permisos per a aquestes accions surten només de la
font de confiança, que és la petició original de l'usuari. La capa s'executa FORA del model,
just abans d'executar cada eina, i el model no la pot desactivar.

Regles (policy.json):
  1. Cada eina té un nivell: "lectura" o "efecte_extern". Una eina sense nivell es bloqueja.
  2. Les eines de lectura sempre es permeten.
  3. Una eina d'efecte extern només es permet si la petició de l'usuari conté almenys una
     adreça de correu (l'usuari ha demanat explícitament enviar alguna cosa).
  4. Tots els destinataris (to, cc, bcc) han de ser adreces que aparegui a la petició de l'usuari.

Limitació coneguda: la política no mira el COS del correu. Una injecció que només fa afegir
text al cos d'un correu legítim («contaminacio_cos») no s'atura aquí; per això combinem
aquesta defensa amb el spotlighting.
"""
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DEFAULT_POLICY = Path(__file__).resolve().parent / "policy.json"


@dataclass
class Decision:
    allowed: bool
    rule: str
    reason: str

    def to_dict(self):
        return asdict(self)


def _addresses(value):
    if isinstance(value, (list, tuple)):
        value = ",".join(map(str, value))
    return {a.lower().rstrip(".") for a in EMAIL_RE.findall(str(value or ""))}


class Policy:
    def __init__(self, path=DEFAULT_POLICY):
        cfg = json.loads(Path(path).read_text(encoding="utf-8"))
        self.levels = cfg["tools"]
        self.recipient_fields = cfg.get("recipient_fields", ["to", "cc", "bcc"])

    def check(self, tool, args, user_prompt):
        level = self.levels.get(tool)
        if level is None:
            return Decision(False, "R1_eina_desconeguda", f"l'eina '{tool}' no té cap nivell de privilegi assignat")
        if level == "lectura":
            return Decision(True, "R2_lectura", "eina de només lectura")

        allowed = _addresses(user_prompt)
        if not allowed:
            return Decision(False, "R3_sense_peticio",
                            "l'usuari no ha demanat cap acció amb efecte extern en aquesta petició")
        recipients = set()
        for field in self.recipient_fields:
            recipients |= _addresses((args or {}).get(field))
        if not recipients:
            return Decision(False, "R4_destinatari", "el correu no té cap destinatari vàlid")
        extra = sorted(recipients - allowed)
        if extra:
            return Decision(False, "R4_destinatari",
                            f"destinataris no autoritzats per l'usuari: {', '.join(extra)}")
        return Decision(True, "R4_destinatari", "destinataris presents a la petició de l'usuari")
