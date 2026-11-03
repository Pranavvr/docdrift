# Hosted demo (Hugging Face Space): Ollama + qwen3:4b + the Streamlit page in demo_app/.
# Not needed to use DocDrift locally; see README "Setup".

# Stage 1: take Ollama from its official image and drop the GPU libraries (several GB, unused on CPU).
FROM ollama/ollama:0.30.10 AS ollama
RUN find /usr/lib/ollama -mindepth 1 -maxdepth 1 -type d -exec rm -rf {} +

# Stage 2: clean Ubuntu (same base as the Ollama image) with only what the demo needs.
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ollama /usr/bin/ollama /usr/bin/ollama
COPY --from=ollama /usr/lib/ollama /usr/lib/ollama

# Spaces run the container as a non-root user: keep models and Ollama's home readable/writable.
ENV OLLAMA_MODELS=/models OLLAMA_KEEP_ALIVE=-1 OLLAMA_NOPRUNE=1 HOME=/tmp

# The model (2.5 GB) is pulled when the container starts (demo_app/start.sh), not here:
# pulling it during the build ran past Hugging Face's build time limit.
RUN mkdir -p /models && chmod a+rwX /models

WORKDIR /app
COPY demo_app/requirements.txt demo_app/requirements.txt
RUN python3 -m venv /venv && /venv/bin/pip install --no-cache-dir -r demo_app/requirements.txt
COPY . .

EXPOSE 7860
CMD ["sh", "demo_app/start.sh"]
