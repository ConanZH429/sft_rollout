# 配置msys2 bash.exe路径
$env:MSYS_BASH = "C:\msys64\usr\bin\bash.exe"
$env:USER = "zhouhang"

# 当前路径
$CURRENT_WORK_DIR = Get-Location

# datasets
$DATASETS = "LangCodeBench"             # 数据集split
$SPLIT = "train"                        # repo名称，如果全repo则设置为all
$REPO = "all"                           # 设置成具体的repo和最大一条数据可以进行debug，设置成-1则对全部数据进行rollout
$MAX_NUM = 1000
$DOWN_SAMPLE = $false
$VERSION = "v1"
$VERSION = "['" + ($VERSION -join "','") + "']"

# agent配置
$AGENT_NAME = "Actor"
$AGENT_LLM_BASE_URL = 'https://az.gptplus5.com/v1'
$AGENT_LLM_API_KEY = ""
# $AGENT_LLM_PROVIDER = "GLM"                 # Actor llm 模型
# $AGENT_LLM_MODEL = "glm-4.7"      # LLM 的model
$AGENT_LLM_PROVIDER = "DeepSeek"                 # Actor llm 模型
$AGENT_LLM_MODEL = "deepseek-v3.2"      # LLM 的model
$AGENT_LLM_TEMPERATURE = 1.0            # temperature
$AGENT_LLM_STREAM = $false
$AGENT_LLM_ORI_MESSAGE = $true
$AGENT_LLM_FUSE_REASONING = $true
# $AGENT_TOOLS = "execute_bash", "get_repo_structure", "glob", "grep", "list_files", "lsp", "read"
# $AGENT_TOOLS = "execute_bash"
# tool
$TOOLS_GROUP = "OpenCode"
# $AGENT_TOOLS = "glob", "grep", "read", "list_files"
$AGENT_TOOLS = "glob", "grep", "read", "list"
$AGENT_TOOLS = "['" + ($AGENT_TOOLS -join "','") + "']"

# environment配置
$ENV = "Local"          # 环境
$PLATFORM = "windows"                   # 平台
$REPO_FOLDER = "../repo"
$MIRROR_FOLDER = "../mirror"

# rollout配置
$CURRENT_DATETIME_COMPACT = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$EXPERIMENT_NAME = $CURRENT_DATETIME_COMPACT
$EXPERIMENT_NAME = "langcodebench_rollout"
$SAVE_FOLDER = "rollout\$EXPERIMENT_NAME"

$MAX_STEP = 30                          # 最大步数
$ROLLOUT_RAPALLEL_N = 20                 # rollout 并行数
$N_PER_DATA = 1                         # 每个数据rollout几条样本


# 执行Python脚本（注意：PowerShell中字符串插值用$()，参数空格分隔，引号适配Windows）
python rollout_eval.py --config-name local_eval_rollout `
    llm@agent.llm="$AGENT_LLM_PROVIDER" `
    env="$ENV" `
    env.platform="$PLATFORM" `
    env.repo_folder="$REPO_FOLDER" `
    env.mirror_folder="$MIRROR_FOLDER" `
    datasets="$DATASETS" `
    datasets.split="$SPLIT" `
    datasets.args.repo="$REPO" `
    datasets.args.max_num="$MAX_NUM" `
    datasets.args.down_sample="$DOWN_SAMPLE" `
    datasets.args.version="$VERSION" `
    agent.llm.base_url="$AGENT_LLM_BASE_URL" `
    agent.llm.api_key="$AGENT_LLM_API_KEY" `
    agent.llm.model="$AGENT_LLM_MODEL" `
    agent.llm.args.temperature="$AGENT_LLM_TEMPERATURE" `
    agent.llm.args.stream="$AGENT_LLM_STREAM" `
    agent.args.ori_message="$AGENT_LLM_ORI_MESSAGE" `
    agent.args.fuse_reasoning="$AGENT_LLM_FUSE_REASONING" `
    agent.name="$AGENT_NAME" `
    tools@agent.tools="$TOOLS_GROUP" `
    agent.tools.tools="$AGENT_TOOLS" `
    rollout.max_step="$MAX_STEP" `
    rollout.parallel_n="$ROLLOUT_RAPALLEL_N" `
    rollout.save_folder="$SAVE_FOLDER" `
    rollout.n_per_data="$N_PER_DATA" `
    

# .\powershell_rollout.ps1 > log.txt 2>&1