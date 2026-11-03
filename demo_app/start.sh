#!/bin/sh
# Container entry point for the hosted demo: start Ollama, pull the model in the background
# (about 1-2 minutes; the page shows it as loading), then start the web page.
ollama serve > /tmp/ollama.log 2>&1 &
(sleep 3 && ollama pull qwen3:4b > /tmp/pull.log 2>&1) &
exec /venv/bin/streamlit run demo_app/app.py \
  --server.port 7860 --server.address 0.0.0.0 --server.headless true \
  --browser.gatherUsageStats false
