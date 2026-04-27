from copy import deepcopy

from sft_rollout.type import Trajectory, Step, ToolCall

from typing import Literal, Dict, List

def generate_tools_value(trajectory: Trajectory, **kwargs) -> Dict:
    tools: List[Dict] = trajectory.tools
    for tool in tools:
        if "$schema" in tool["function"]["parameters"]:
            del tool["function"]["parameters"]["$schema"]
    return tools

def generate_messages_value(trajectory: Trajectory, **kwargs) -> List[Dict]:
    messages: List[Dict] = []
    for step in trajectory.traj:
        if step.role == "system": 
            messages.append({
                "role": "system",
                "content": step.content
            })
        elif step.role == "user":
            messages.append({
                "role": "user",
                "content": step.content
            })
        elif step.role == "assistant":
            message = {
                "role": "assistant",
                "reasoning_content": step.agent_output.llm_output.think,
                "content": step.content,
            }
            if step.agent_output.llm_output.tool_calls:
                message["tool_calls"] = [tool_call.model_dump() for tool_call in step.agent_output.llm_output.tool_calls]
            messages.append(message)
        elif step.role == "tool":
            for tool_result in step.env_output.tool_results:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_result.tool_call.tool_id,
                    "content": tool_result.tool_result,
                })
    return messages

def get_query_source(trajectory: Trajectory, **kwargs) -> str:
    question = trajectory.question
    if question.metadata and "scope" in question.metadata:
        return "DeepCodeBench，https://huggingface.co/datasets/Qodo/deep_code_bench"
    else:
        return "Synthesized"

def get_rounds(trajectory: Trajectory, **kwargs) -> int:
    return trajectory.traj[-1].step

async def trajectory2panguml_2_0(trajectory: Trajectory , from_model: Literal["deepseek", "glm-5"], thinking: bool) -> Dict:
    panguml_2_0 = {
        "version": "2.0",
        "meta_info": {},
        "tools": [],
        "messages": []
    }

    # tools -> tools
    tools = generate_tools_value(trajectory=trajectory)
    panguml_2_0["tools"] = tools

    # trajectory -> messages
    messages = generate_messages_value(trajectory=trajectory)
    panguml_2_0["messages"] = messages

    # meta_info
    ## unique_info
    unique_info = deepcopy(trajectory.question.model_dump())
    unique_info.pop("instance_id", "")
    panguml_2_0["meta_info"] = {
        "teacher": "glm-5",
        "query_source": get_query_source(trajectory=trajectory),
        "response_generate_time": "2026-03-18",
        "response_update_time": "2026-03-18",
        "owner": "00939346",
        "language": "en",
        "category": "code",
        "rounds": get_rounds(trajectory=trajectory),
        "unique_info": unique_info
    }

    return panguml_2_0