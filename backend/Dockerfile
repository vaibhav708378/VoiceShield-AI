FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/voiceshield/.cache/huggingface

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 voiceshield

WORKDIR /workspace
COPY backend/requirements.txt /workspace/backend/requirements.txt
COPY ai-engine/requirements.txt /workspace/ai-engine/requirements.txt
RUN pip install --no-cache-dir -r /workspace/backend/requirements.txt \
    && pip install --no-cache-dir -r /workspace/ai-engine/requirements.txt

COPY backend /workspace/backend
COPY ai-engine /workspace/ai-engine
COPY risk-engine /workspace/risk-engine
COPY security /workspace/security

RUN mkdir -p /home/voiceshield/.cache/huggingface \
    && chown -R voiceshield:voiceshield /workspace /home/voiceshield
USER voiceshield
WORKDIR /workspace/backend

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]