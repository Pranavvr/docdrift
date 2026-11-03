# Hosted demo (Hugging Face Space): Ollama + qwen3:4b + the Streamlit page in demo_app/.
# Not needed to use DocDrift locally; see README "Setup".
FROM ollama/ollama:0.30.10

RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*

# Spaces run the container as a non-root user: keep models and Ollama's home readable/writable.
ENV OLLAMA_MODELS=/models OLLAMA_KEEP_ALIVE=-1 OLLAMA_NOPRUNE=1 HOME=/tmp

# Pull the model at build time so a cold start doesn't download 2.5 GB.
RUN ollama serve & sleep 5 && ollama pull qwen3:4b && chmod -R a+rwX /models

WORKDIR /app
COPY demo_app/requirements.txt demo_app/requirements.txt
RUN python3 -m venv /venv && /venv/bin/pip install --no-cache-dir -r demo_app/requirements.txt
COPY . .

EXPOSE 7860
ENTRYPOINT []
CMD ["sh", "demo_app/start.sh"]
