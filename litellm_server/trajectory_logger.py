import os
import asyncio
import uuid
import json
import hashlib

from pathlib import Path
from litellm.integrations.custom_logger import CustomLogger
from litellm.types.utils import ModelResponse
from local_api_logger import log_completion
from typing import Dict, List, Tuple, Any

USER = os.environ.get("USER", None)

class TrajectoryLogger(CustomLogger):
    def __init__(self, trajectory_temp_save_folder: str):
        self.trajectory_temp_save_folder = Path(trajectory_temp_save_folder)
        self.trajectory_file_map = {}        # 用于建立trajectory前缀标记和对应的文件名的关系
    
    def get_message_str(self, messages: List[Dict]) -> str:
        messages_str = json.dumps(messages, ensure_ascii=False, sort_keys=True, separators=(',', ':')).replace(" ", "")
        return messages_str

    def update_success_trajectory_map(self, history_messages: List[Dict], tools: List[Dict], assistant_message: Dict):
        prefix_messages, has_assistant = self.get_messages_prefix(history_messages)
        if not has_assistant:
            prefix_messages = [*prefix_messages, assistant_message]
        prefix_messages_str = self.get_message_str(prefix_messages)
        prefix_messages_hash = hashlib.sha512(prefix_messages_str.encode()).hexdigest()
        messages = [*history_messages, assistant_message]
        messages_str = self.get_message_str(messages)
        messages_hash = hashlib.sha512(messages_str.encode()).hexdigest()
        trajectory_file_name = self.trajectory_file_map.get(prefix_messages_hash, None)
        if trajectory_file_name:
            with open(str(self.trajectory_temp_save_folder / trajectory_file_name), "r", encoding="utf-8") as f:
                trajectory = json.load(f)
            trajectory["messages"] = messages
            if "error" in trajectory:
                del trajectory["error"]
            with open(str(self.trajectory_temp_save_folder / trajectory_file_name), "w", encoding="utf-8") as f:
                json.dump(trajectory, f, indent=4, ensure_ascii=False)
            del self.trajectory_file_map[prefix_messages_hash]
            self.trajectory_file_map[messages_hash] = trajectory_file_name
        else:
            traj_id = uuid.uuid4().hex
            trajectory = {
                "tools": tools,
                "messages": messages,
                "traj_id": traj_id
            }
            trajectory_file_name = f"{traj_id}.json"
            self.trajectory_file_map[messages_hash] = trajectory_file_name
            with open(str(self.trajectory_temp_save_folder / trajectory_file_name), "w", encoding="utf-8") as f:
                json.dump(trajectory, f, indent=4, ensure_ascii=False)

    def update_failure_trajectory_map(self, history_messages: List[Dict], error: str):
        prefix_messages, has_assistant = self.get_messages_prefix(history_messages)
        if not has_assistant:       # 第一次请求就出错，还没存呢
            return
        prefix_messages_str = self.get_message_str(prefix_messages)
        prefix_messages_hash = hashlib.sha512(prefix_messages_str.encode()).hexdigest()
        trajectory_file_name = self.trajectory_file_map.get(prefix_messages_hash, None)
        if trajectory_file_name:
            with open(str(self.trajectory_temp_save_folder / trajectory_file_name), "r", encoding="utf-8") as f:
                trajectory = json.load(f)
            trajectory["error"] = error
            with open(str(self.trajectory_temp_save_folder / trajectory_file_name), "w", encoding="utf-8") as f:
                json.dump(trajectory, f, indent=4, ensure_ascii=False)

    def get_messages_prefix(self, messages: List[Dict]) -> Tuple[List[Dict], bool]:
        for i in range(len(messages)-1, -1, -1):
            if messages[i]["role"] == "assistant":
                break
        if i == 0:
            return messages, False
        else:
            return messages[:i+1], True

    def format_assistant_message(self, assistant_message: Dict, model: str) -> Dict:
        message = {"role": "assistant"}
        if model == "glm-5":
            if hasattr(assistant_message, "content"):
                message["content"] = assistant_message.content if assistant_message.content else ""
            if hasattr(assistant_message, "reasoning_content"):
                message["reasoning_content"] = assistant_message.reasoning_content if assistant_message.reasoning_content else ""
            if hasattr(assistant_message, "tool_calls"):
                if assistant_message.tool_calls is not None:
                    message["tool_calls"] = [
                        {
                            "id": tool_call.id,
                            "type": "function",
                            "function": {
                                "name": tool_call.function.name,
                                "arguments": tool_call.function.arguments
                            }
                        } for tool_call in assistant_message.tool_calls
                    ]
        return message

    def log_success_event(self, kwargs, response_obj: ModelResponse, start_time, end_time):
        log_completion(
            model=kwargs.get("model", "unkonwn"),
            request_data={
                "model": kwargs.get("model", "unkonwn"),
                "temperature": None,
                "stream": True,
                "messages": kwargs.get("input", []),
                "extra_body": {"thinking": kwargs.get("thinking", None)},
            },
            response_data=response_obj.model_dump(),
            user=USER,
            success=True
        )
        completion_input_dict = kwargs.get("additional_args", {}).get("complete_input_dict")
        history_messages = completion_input_dict.get("messages", [])
        system_prompt = history_messages[0].get("content", "")
        if "You are a title generator" in system_prompt:
            return
        tools = completion_input_dict.get("tools", [])
        model = completion_input_dict.get("model", "unkonwn")
        assistant_message = self.format_assistant_message(response_obj.choices[0].message, model)
        self.update_success_trajectory_map(history_messages, tools, assistant_message)        

    def log_failure_event(self, kwargs, response_obj, start_time, end_time):
        completion_input_dict = kwargs.get("additional_args", {}).get("completion_input_dict")
        history_messages = completion_input_dict.get("messages", [])
        self.update_failure_trajectory_map(history_messages, kwargs.get("traceback_exception", "Unknown error"))
    
    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        self.log_success_event(kwargs, response_obj, start_time, end_time)
    
    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        self.log_failure_event(kwargs, response_obj, start_time, end_time)