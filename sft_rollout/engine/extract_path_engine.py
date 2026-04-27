import json
import asyncio
from json_repair import repair_json
from ..llm import OpenAI

class ExtractPathEngine:
    def __init__(
        self,
        parallel_n: int
    ):
        self.semaphore = asyncio.Semaphore(parallel_n)
    
    async def init_llm(self):
        llm = OpenAI(
            base_url="https://api.deepseek.com",
            api_key="",
            provider="DeepSeek",
            model="deepseek-reasoner",
            enable_thinking=False
        )
        return llm
    
    async def generate(self, dataset):
        tasks = [self.extract_path(data) for data in dataset]
        results = await asyncio.gather(*tasks)
        
        golder_path = []
        for result in results:
            golder_path.append(result)
        
        with open("deepcodebench_test.json", "w", encoding="utf-8") as f:
            json.dump(golder_path, f, indent=2, ensure_ascii=False)
    
    async def extract_path(self, data):
        async with self.semaphore:
            print(f"[extract][{data.id}] Start to extract file path.")
            llm = await self.init_llm()
            answer = data.answer
            system_prompt = """
            把英文内容中的所有的文件路径提取出来，并且用列表形式输出，每个元素为一个路径，不要输出重复的路径，若没有路径则输出一个空列表。注意，只能输出列表，禁止输出任何其他内容。\n输出示例：\n["utils/check_docstrings.py", "src/transformers/modeling_utils.py"]
            """.strip()
            user_prompt = f"这段英文内容是：\n{answer}\n\n按照要求提取所有的文件路径，并且输出一个字符串列表"
            messages = [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ]
            output = await llm.chat(
                messages=messages,
                tools=[]
            )
            path_list = json.loads(repair_json(output.answer))
            print(f"[extract][{data.id}] Extract file path done.")
            return {
                "metadata": data.metadata,
                "golden_path": path_list,
                "id": data.id,
                "answer": data.answer,
                "facts": data.facts
            }
    