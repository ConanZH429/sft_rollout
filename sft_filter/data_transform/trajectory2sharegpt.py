import json

from sft_rollout.type import Trajectory, Step, ToolCall

from typing import List, Dict, Literal

def generate_system_value(trajectory: Trajectory, **kwargs) -> str:
    system_step = trajectory.traj[0]
    assert system_step.role == "system", "The first step in the trajectory must be system"
    system_content = system_step.content
    return system_content

def generate_tools_value(trajectory: Trajectory, **kwargs) -> Dict:
    tools: List[Dict] = trajectory.tools
    return tools

def generate_human_value(trajectory: Trajectory, **kwargs) -> str:
    user_step = trajectory.traj[1]
    assert user_step.role == "user", "The seconde step in the trajectory must be user"
    user_content = user_step.content
    return user_content

def format_tool_call_tag(tool_call: ToolCall) -> str:
    function = {
        "name": tool_call.name,
        "arguments": tool_call.arguments
    }
    return "\n".join([
        "<tool_call>",
        json.dumps(function, ensure_ascii=False),
        "</tool_call>"
    ])

def generate_gpt_value_no_thinking(step: Step, model: str, **kwargs) -> str:
    if model in ["deepseek", "glm-5"]:
        agent_output = step.agent_output
        
        think = agent_output.llm_output.think
        answer = agent_output.llm_output.answer
        
        tool_calls = agent_output.tool_calls
        tool_calls_str = "\n".join([format_tool_call_tag(tool_call) for tool_call in tool_calls])
        
        gpt_value = "\n".join([
            think,
            answer,
            tool_calls_str
        ])
        
        return gpt_value

def generate_gpt_value_thinking(step: Step, model: str, **kwargs) -> str:
    if model in ["deepseek", "glm-5"]:
        agent_output = step.agent_output
        
        think = agent_output.llm_output.think
        answer = agent_output.llm_output.answer
        
        tool_calls = agent_output.tool_calls
        tool_calls_str = "\n".join([format_tool_call_tag(tool_call) for tool_call in tool_calls])
        
        formated_think = "\n".join([
            "<think>",
            think,
            "</think>\n"
        ])
        
        gpt_value = "\n".join([
            formated_think,
            answer,
            tool_calls_str
        ])
        
        return gpt_value

def generate_observation_value(step: Step, model: str, **kwargs) -> str:
    if model in ["deepseek", "glm-5"]:
        env_output = step.env_output
    
        tool_results = env_output.tool_results
        
        tool_results_str = [tool_result.tool_result for tool_result in tool_results]
        
        observateion_value = "\n</tool_response>\n<tool_response>\n".join(tool_results_str)
        
        return observateion_value

async def trajectory2sharegpt(trajectory: Trajectory, from_model: Literal["deepseek", "glm-5"], thinking: bool) -> Dict:
    
    sharegpt = {
        "system": "",
        "tools": "",
        "conversations": []
    }
    
    # system prompt -> system value
    system_value = generate_system_value(trajectory=trajectory)
    sharegpt["system"] = system_value
    
    # tools -> tools value
    tools = generate_tools_value(trajectory=trajectory)
    sharegpt["tools"] = tools
    
    # user prompt -> human value
    human_value = generate_human_value(trajectory=trajectory)
    sharegpt["conversations"].append(
        {
            "from": "human",
            "value": human_value
        }
    )
    
    # assistant -> gpt, tool -> observation
    for step in trajectory.traj[2:]:
        assert step.role in {"assistant", "tool"}, f"The step in trajectory has wrong role: {step.role}"
        if step.role == "assistant":
            if thinking:
                gpt_value = generate_gpt_value_thinking(step, model=from_model)
            else:
                gpt_value = generate_gpt_value_no_thinking(step, model=from_model)
            sharegpt["conversations"].append(
                {
                    "from": "gpt",
                    "value": gpt_value
                }
            )
        elif step.role == "tool":
            observation_value = generate_observation_value(step, model=from_model)
            sharegpt["conversations"].append(
                {
                    "from": "observation",
                    "value": observation_value
                }
            )
    
    return sharegpt

