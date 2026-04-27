from copy import deepcopy
from .cursor import Cursor
from .openai import OpenAI
from .vllm import VLLM

async def get_llm(llm_config, **kwargs):
    args: dict = deepcopy(llm_config.args)
    args.update(dict(kwargs))
    if llm_config.SDK == "Cursor":
        return Cursor(
            api_key=llm_config.api_key,
            model=llm_config.model,
            **args
        )
    elif llm_config.SDK == "OpenAI":
        return OpenAI(
            provider=llm_config.provider,
            api_key=llm_config.api_key,
            model=llm_config.model,
            base_url=llm_config.base_url,
            **args
        )
    elif llm_config.SDK == "VLLM":
        return VLLM(
            provider=llm_config.provider,
            api_key=llm_config.api_key,
            model=llm_config.model,
            base_url=llm_config.base_url,
            **args
        )
    else:
        raise ValueError(f"{llm_config.SDK} is not supported")