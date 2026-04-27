# 背景
有一个关于代码仓库的问题
{question}
这个问题对应的代码仓库的路径在{repo_mirror_folder}

已经针对这个问题用agent框架采样了多条轨迹，并且对这些轨迹进行了评价
评价规则：
用模型判断轨迹中agent最后的回答trajectory["traj"][-1]["content"]是否召回了trajectory["question"]["facts"]中的几个事实点
评估结果在每个judge_result["answer_recall"]["recall_result"]中，给出了每个事实点是correct、incorrect还是irrelevant，judge_result["answer_recall"]["recall_result"]结构是一个字典（judge_result["answer_recall"]["recall_result"][facts_numer]="correct"/"incorrect"/"irrelevant"）
然后通过recall = (number of correct) / (number of facts)计算出召回率，结果保存在judge_result["answer_recall"]["recall"]
当recall<0.8时就认为对应的轨迹回答失败

已经将失败的轨迹保存在目录{failed_trajectory_folder}，每个轨迹是一个json文件
对应的每个轨迹有一个评价结果，评价结果保存路径为{failed_judge_result_folder}，同一条轨迹的轨迹文件和评价结果文件是同名的json

# 其他信息
1. trajectory、judge_result的所有的结构定义在/data/zhouhang/sft_rollout/sft_rollout/type中
2. trajectory["question"]中保存了问题、问题答案、事实点、问题类型等信息
3. 事实点trajectory["question]["facts"]实际上是问题答案trajectory["question"]["answer"]的拆分
4. trajectory["traj"]中包含了整个agent的轨迹，因此内容会很长，不要一次性全部输出或读取
5. trajectory["traj"][-1]["content"]是agent最后的回答
6. judge_result["answer_recall"]["judge_recall_messages"][-1]["reasoning_content"]是评价模型的思考过程

# 任务
判断一下为什么我采样的这几条轨迹失败，召回率没有达到0.8以上
在进行判断时，你必须带着审视的眼光，**结合答案和facts**、**结合agent轨迹**、**结合代码仓库**、**结合评价模型的输出**判断每个轨迹为什么失败
给出每个轨迹的失败原因，如果有多个失败原因用&符号分隔

失败原因通过下面表格列出，并给出了相应的例子
| 失败原因名称 | 例子 |
| --- | --- |
| 答案不唯一，agent回答角度不同 | 比如答案可以通过多个文件来证明，agent回答中列举的文件答案中列举的文件不是同一批；答案可以从A方面回答，同样也可以从B方面回答 |
| agent未找到关键文件 | agent的轨迹中没有找到或找错了关键的文件导致回答错误 |
| agent找对关键文件但回答错误 | agent找对了关键文件，但是没有理解关键文件或遗失了文件中的关键信息导致回答错误；agent找对了关键文件，但是回答不符合逻辑 |
| facts错误，与代码仓不符 | 结合代码仓判断，发现是facts的描述错误而不是模型回答错误 |
| 评价模型错误 | agent实际上回答正确，但是评价模型判断错误 |
| 其他 | 因为其他原因导致轨迹失败 |

注意，上面表格中给出的例子只是用来给你理解失败原因，帮助你选择正确的失败原因，要结合具体情况选择正确的失败原因

# 输出
将每条轨迹的失败原因和相应解释以markdown格式写入{failed_task_folder}/failed_reason文件中，格式保存为.md文件，并且文件名和对应的轨迹的文件名保持一致

## 解释要求
1. 答案不唯一，agent回答角度不同：给出facts中答案对应的代码仓信息，同时给出agent回答中涉及的关键信息，对比两者的回答角度，给出两个回答角度都可以作为问题答案的原因
2. agent未找到关键文件：给出答案中给出的关键文件，给出agent回答中涉及的关键文件，给出agent缺少或找错了哪些关键文件
3. agent找对关键文件但回答错误：给出模型回答错误涉及的关键文件，并解释为什么模型找到了关键文件但是回答错了，是哪里理解错了
4. facts错误，与代码仓不符：给出哪些facts错了，并以代码仓为依据给出facts哪里错误
5. 评价模型错误：给出对应的facts和agent的回答，为什么评价模型判断错了，评价模型是怎么理解的
6. 其他：给出对应的解释

## 格式要求
1. 第一行**必须**先输出失败原因名称，必须**和表格中的失败原因名称保持严格一致**，如果有多个失败原因则用&符号分隔。然后空一行。之后写出详细的解释，必要的时候给出相应的代码片段
2. 输出必须为中文，用逻辑清晰、易懂的语言给出解释

第一行失败原因的输出示例：

示例1：
facts错误，与代码仓不符

示例2：
agent找对关键文件但回答错误&agent轨迹不符合逻辑