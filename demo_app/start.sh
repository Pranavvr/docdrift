#!/bin/sh
# Container entry point for the hosted demo: start Ollama in the background, then the web page.
ollama serve > /tmp/ollama.log 2>&1 &
exec /venv/bin/streamlit run demo_app/app.py \
  --server.port 7860 --server.address 0.0.0.0 --server.headless true \
  --browser.gatherUsageStats false
