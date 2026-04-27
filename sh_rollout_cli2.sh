#!/usr/bin/env bash

export MSYS_BASH="C:\msys64\usr\bin\bash.exe"
export USER="zhouhang"

# 当前路径
CURRENT_WORK_DIR=$(pwd)

# 配置数据集
DATASETS="LangCodeBench"
SPLIT="train"                       # 数据集split
REPO="all"                          # repo名称，如果全repo则设置为all
MAX_NUM=-1                          # 设置成具体的repo和最大一条数据可以进行debug，设置成-1则对全部数据进行rollout
DOWN_SAMPLE=false
VERSION="['v1', 'deepcodebench']"

# Environment配置
ENV="OpenCodeCLI"
PLATFORM="linux"                   # 平台
REPO_FOLDER="/data/zhouhang/repos"
MIRROR_FOLDER="/data/mirror_rollout_cli2"
PROVIDER="litellm"
MODEL="MiniMax-M2.5"
TEMPERATURE=1.0
USER_PROMPT_MODE="ori"
OPENCODE_CONFIG_PATH="sft_rollout/enviroment/opencode_cli_environment/opencode2.json"

# Judge Agent配置
AGENT_LLM_BASE_URL='https://az.gptplus5.com/v1'
AGENT_LLM_API_KEY=""

# litellm配置
LITELLM_HOST="127.0.0.1"
LITELLM_PORT=4002

# Rollout配置
CURRENT_DATETIME_COMPACT=$(date +"%Y-%m-%d_%H-%M-%S")
EXPERIMENT_NAME=$CURRENT_DATETIME_COMPACT
EXPERIMENT_NAME="mixadd_minimax-m2.5_opencodecli_0317"
SAVE_FOLDER="rollout/$EXPERIMENT_NAME"  # sh中路径分隔符用/

JUDGE_RECALL=true
RETIMES=1
MAX_STEP=200
ROLLOUT_PARALLEL_N=40
N_PER_DATA=16
RECALL_THRESHOLD=0.8
PASS_NUM_PER_DATA=2
RESUME_JUDGE_RESULTS="['mixadd_minimax-m2.5_opencodecli_0317']"

python rollout_cli.py --config-name local_rollout_cli \
    env="$ENV" \
    env.platform="$PLATFORM" \
    env.repo_folder="$REPO_FOLDER" \
    env.mirror_folder="$MIRROR_FOLDER" \
    env.provider="$PROVIDER" \
    env.model="$MODEL" \
    env.temperature="$TEMPERATURE" \
    env.opencode_config_path="$OPENCODE_CONFIG_PATH" \
    env.user_prompt_mode="$USER_PROMPT_MODE" \
    datasets="$DATASETS" \
    datasets.split="$SPLIT" \
    datasets.args.repo="$REPO" \
    datasets.args.max_num="$MAX_NUM" \
    datasets.args.down_sample="$DOWN_SAMPLE" \
    datasets.args.version="$VERSION" \
    agent.llm.base_url="$AGENT_LLM_BASE_URL" \
    agent.llm.api_key="$AGENT_LLM_API_KEY" \
    litellm.host="$LITELLM_HOST" \
    litellm.port="$LITELLM_PORT" \
    rollout.retime="$RETIMES" \
    rollout.max_step="$MAX_STEP" \
    rollout.parallel_n="$ROLLOUT_PARALLEL_N" \
    rollout.save_folder="$SAVE_FOLDER" \
    rollout.n_per_data="$N_PER_DATA" \
    rollout.judge_recall="$JUDGE_RECALL" \
    rollout.recall_threshold="$RECALL_THRESHOLD" \
    rollout.pass_num_per_data="$PASS_NUM_PER_DATA" \
    rollout.resume_judge_results="$RESUME_JUDGE_RESULTS"