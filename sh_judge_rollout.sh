#!/usr/bin/env bash

export MSYS_BASH="C:\msys64\usr\bin\bash.exe"
export USER="zhouhang"

# 当前路径
CURRENT_WORK_DIR=$(pwd)

JUDGE_LLM_TEMPERATURE=0.0            # temperature
JUDGE_METHODS="['answer_recall']"

NAME="task-dir-run-2024"
JUDGE_PARALLEL_N=30                # judge 并行数

python judge_rollout.py --config-name judge \
    judge.llm.args.temperature="$JUDGE_LLM_TEMPERATURE" \
    judge.methods="$JUDGE_METHODS" \
    judge.parallel_n="$JUDGE_PARALLEL_N" \
    ++name="$NAME"