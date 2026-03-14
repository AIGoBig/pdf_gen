#!/bin/bash
nohup .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload > log.txt 2>&1 &
echo "Uvicorn service started in background on 0.0.0.0:8000 using .venv Python."
