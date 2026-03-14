#!/bin/bash
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
echo "[dev mode] Uvicorn service started in background on 0.0.0.0:8000 using .venv Python."