# Imatge del banc de proves: només Python estàndard, sense dependències externes.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONIOENCODING=utf-8

WORKDIR /app
COPY corpus ./corpus
COPY agent ./agent
COPY bench ./bench
COPY tests ./tests

ENTRYPOINT ["python", "-m", "bench.run"]
CMD ["--backend", "ollama"]
