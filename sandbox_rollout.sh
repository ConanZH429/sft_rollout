#!/usr/bin/env bash

# 配置KAFKA，设置本人的域账号
export KAFKA_TOPIC=test-swesandbox-mt-rl
export KAFKA_SUBSCRIBED_SERVICES=test-swesandbox-mt-rl
export RLLM_SEGYM_CLIENT_ID=
export KAFKA_BROKERS=7.150.14.49:80,7.150.8.168:80,7.150.11.51:80,7.150.14.111:80

# 当前路径
CURRENT_WORK_DIR=$(pwd)

# 配置数据集
DATASET_NAME=${DATASET_NAME:-DeepCodeBench}
DATASET_PATH=${DATASET_PATH:-${CURRENT_WORK_DIR}/datasets/deepcodebench}
SPLIT=${SPLIT:-train}
REPO=${REPO:-transformers}      # 设置成具体的repo和最大一条数据可以进行dubug
MAX_NUM=${MAX_NUM:-1}

# judge
JUDGE_PAEALLEL_N=${JUDGE_PAEALLEL_N:-10}        # judge并行数量
JUDGE_LLM=${JUDGE_LLM:-DeepSeek}                # judge使用的LLM
JUDGE_LLM_API_KEY=${JUDGE_LLM_API_KEY:-sk-XXX}     # judge llm使用的api_key

# agent
AGENT_NAME=${AGENT_NAME:-Action}
AGENT_LLM=${AGENT_LLM:-DeepSeek}                # agent使用的LLM
AGENT_LLM_API_KEY=${AGENT_LLM_API_KEY:-sk-XXX}     # agent llm使用的api_key

# environment
ENV_NAME=${ENV_NAME:-SandboxEnvironment}
PLATFORM=${PLATFORM:-windows}


# rollout
CURRENT_DATETIME_COMPACT=$(date +"%Y%m%d%H%M%S")
EXPERIMENT_NAME=${EXPERIMENT_NAME:-${CURRENT_DATETIME_COMPACT}}
MAX_STEP=${MAX_STEP:-30}
ROLLOUT_RAPALLEL_N=${ROLLOUT_RAPALLEL_N:-1}     # 并行生成轨迹数量
SAVE_FOLDER=${SAVE_FOLDER:-${CURRENT_WORK_DIR}/rollout/${DATASET_NAME}/${EXPERIMENT_NAME}}

python3 test_config.py --config-name sandbox_rollout \
    llm@judge.llm=${JUDGE_LLM} \
    judge.llm.api_key="${JUDGE_LLM_API_KEY}" \
    llm@agent.llm="${AGENT_LLM}" \
    agent.llm.api_key="${AGENT_LLM_API_KEY}" \
    dataset.name="${DATASET_NAME}" \
    dataset.path="${DATASET_PATH}" \
    dataset.split="${SPLIT}$" \
    dataset.args.repo="${REPO}" \
    dataset.args.max_num="${MAX_NUM}" \
    judge.parallel_n="${JUDGE_PAEALLEL_N}" \
    agent.name="${AGENT_NAME}" \
    env.name="${ENV_NAME}" \
    rollout.max_step="${MAX_STEP}" \
    rollout.parallel_n="${ROLLOUT_RAPALLEL_N}" \
    rollout.save_folder="${SAVE_FOLDER}"