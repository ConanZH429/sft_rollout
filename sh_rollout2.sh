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
VERSION="['deepcodebench', 'v1']"

# Agent配置
AGENT_NAME="Actor"
# AGENT_LLM_PROVIDER="DeepSeek"                 # Actor 模型供应商
# AGENT_LLM_MODEL="deepseek-v3.2"      # LLM 的 model
AGENT_LLM_PROVIDER="Minimax"                 # Actor llm 模型
AGENT_LLM_MODEL="MiniMax-M2.5"      # LLM 的model
AGENT_LLM_BASE_URL='https://az.gptplus5.com/v1'
AGENT_LLM_API_KEY=""

AGENT_LLM_TEMPERATURE=1.0            # temperature
AGENT_LLM_STREAM=false
AGENT_LLM_ORI_MESSAGE=true
AGENT_LLM_FUSE_REASONING=true

TOOLS_GROUP="OpenCode"
AGENT_TOOLS="['glob', 'grep', 'read', 'list']"

# environment配置
ENV="Local"
PLATFORM="linux"                   # 平台
REPO_FOLDER="/data/zhouhang/repos"
MIRROR_FOLDER="/data/mirror_rollout2"

# rollout配置
CURRENT_DATETIME_COMPACT=$(date +"%Y-%m-%d_%H-%M-%S")
EXPERIMENT_NAME=$CURRENT_DATETIME_COMPACT
EXPERIMENT_NAME="mixadd_minimax-m2.5_tool2_0317"
SAVE_FOLDER="rollout/$EXPERIMENT_NAME"  # sh中路径分隔符用/

JUDGE_RECALL=true
RETIMES=1                           # 重复rollout次数
MAX_STEP=100                          # 最大步数
ROLLOUT_PARALLEL_N=30                # rollout 并行数
N_PER_DATA=16                         # 每个数据 rollout 几条样本
RECALL_THRESHOLD=0.8
PASS_NUM_PER_DATA=2
RESUME_JUDGE_RESULTS="['deepcodebench_minimax-m2.5_tool2_0313', 'v1_minimax-m2.5_tool2_0313', 'mixadd_minimax-m2.5_tool2_0317']"

python rollout.py --config-name local_rollout \
    llm@agent.llm="$AGENT_LLM_PROVIDER" \
    env="$ENV" \
    env.platform="$PLATFORM" \
    env.repo_folder="$REPO_FOLDER" \
    env.mirror_folder="$MIRROR_FOLDER" \
    datasets="$DATASETS" \
    datasets.split="$SPLIT" \
    datasets.args.repo="$REPO" \
    datasets.args.max_num="$MAX_NUM" \
    datasets.args.down_sample="$DOWN_SAMPLE" \
    datasets.args.version="$VERSION" \
    agent.llm.base_url="$AGENT_LLM_BASE_URL" \
    agent.llm.api_key="$AGENT_LLM_API_KEY" \
    agent.llm.model="$AGENT_LLM_MODEL" \
    agent.llm.args.temperature="$AGENT_LLM_TEMPERATURE" \
    agent.llm.args.stream="$AGENT_LLM_STREAM" \
    agent.args.ori_message="$AGENT_LLM_ORI_MESSAGE" \
    agent.args.fuse_reasoning="$AGENT_LLM_FUSE_REASONING" \
    agent.name="$AGENT_NAME" \
    tools@agent.tools="$TOOLS_GROUP" \
    agent.tools.tools="$AGENT_TOOLS" \
    rollout.retime="$RETIMES" \
    rollout.max_step="$MAX_STEP" \
    rollout.parallel_n="$ROLLOUT_PARALLEL_N" \
    rollout.save_folder="$SAVE_FOLDER" \
    rollout.n_per_data="$N_PER_DATA" \
    rollout.judge_recall="$JUDGE_RECALL" \
    rollout.recall_threshold="$RECALL_THRESHOLD" \
    rollout.pass_num_per_data="$PASS_NUM_PER_DATA" \
    rollout.resume_judge_results="$RESUME_JUDGE_RESULTS"
    # --cfg job

# sh中执行脚本时用 ./shell_rollout.sh > log.txt 2>&1