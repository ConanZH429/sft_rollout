#!/bin/bash
cd "$(dirname "$0")"
echo "Dashboard starting at http://0.0.0.0:5678"
conda run --no-capture-output -n sft_rollout python app.py
