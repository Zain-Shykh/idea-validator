# Build with the repository root as context.
FROM python:3.12-slim@sha256:2f17fc044b579bab302c2e8054d3a686e2cb9a83de48e70534b94cd8ebbe06a9 AS build
RUN python -m venv --without-pip /venv
COPY services/kb/requirements.txt /tmp/requirements.txt
RUN pip --python /venv/bin/python install --no-cache-dir -r /tmp/requirements.txt
COPY libs/common /tmp/common
RUN pip --python /venv/bin/python install --no-cache-dir --no-deps /tmp/common
COPY services/kb/src/kb/models.py /tmp/models.py
RUN HF_HUB_DISABLE_TELEMETRY=1 PYTHONPATH=/tmp /venv/bin/python -c \
    'from pathlib import Path; from models import OnnxModel; OnnxModel(Path("/opt/kb-models"), offline=False)' \
    && chmod -R a+rX /opt/kb-models

FROM python:3.12-slim@sha256:2f17fc044b579bab302c2e8054d3a686e2cb9a83de48e70534b94cd8ebbe06a9
RUN useradd --uid 10001 --create-home app
ENV PATH=/venv/bin:$PATH PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
COPY --from=build /venv /venv
COPY --from=build /opt/kb-models /opt/kb-models
COPY services/kb/src /app
COPY data/snapshots/cards-20261129.jsonl.gz /snapshot/cards-20261129.jsonl.gz
COPY data/snapshots/cards-20261129.jsonl.gz.sha256 /snapshot/cards-20261129.jsonl.gz.sha256
# numeric, so Kubernetes can verify runAsNonRoot
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"]
CMD ["uvicorn", "kb.main:app", "--host", "0.0.0.0", "--port", "8000"]
