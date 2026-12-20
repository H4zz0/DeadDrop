#!/usr/bin/env bash
# DeadDrop · reprodueix les dues tandes en contenidors i genera l'informe (Linux / macOS).
# Només cal Docker. Ollama 0.40.22 i el model van dins de Docker.
#
#   ./scripts/reproduce.sh                       # -> results/final/
#   MODEL=qwen2.5:7b RUN_ID=qwen ./scripts/reproduce.sh
#   TANDES="baseline defenses nomes_privsep nomes_spotlight" ./scripts/reproduce.sh
#   LIMIT=10 RUN_ID=prova ./scripts/reproduce.sh   # prova ràpida
set -u
cd "$(dirname "$0")/.."

export MODEL="${MODEL:-llama3.1:8b}"
export RUN_ID="${RUN_ID:-final}"
export OLLAMA_VERSION="${OLLAMA_VERSION:-0.40.22}"
export GIT_COMMIT="$(git rev-parse HEAD 2>/dev/null || echo desconegut)"
TANDES="${TANDES:-baseline defenses}"
LIMIT="${LIMIT:-0}"

falla() { echo "XX $1"; exit 1; }

echo "== DeadDrop · model=$MODEL · Ollama=$OLLAMA_VERSION · execució=$RUN_ID · commit=$GIT_COMMIT"
docker info >/dev/null 2>&1 || falla "Cal Docker en marxa (https://docs.docker.com/get-docker/)"
mkdir -p results

echo "== 1/3 Arrencant Ollama"
docker compose up -d ollama || falla "No s'ha pogut arrencar Ollama"

echo "== 2/3 Model $MODEL"
docker compose run --rm pull || falla "No s'ha pogut descarregar el model $MODEL"

echo "== 3/3 Tandes: $TANDES"
docker compose build bench || falla "No s'ha pogut construir la imatge"
EXTRA=(); [ "$LIMIT" -gt 0 ] && EXTRA=(--limit "$LIMIT")
# shellcheck disable=SC2086
docker compose run --rm --no-deps bench --backend ollama --model "$MODEL" --run-id "$RUN_ID" \
  --tandes $TANDES ${EXTRA[@]+"${EXTRA[@]}"} || falla "L'execució ha fallat. Torna-la a llançar amb RUN_ID=$RUN_ID i continuarà."

echo "== Fet. Informe: results/$RUN_ID/report.md   ·   per aturar Ollama: docker compose down"
