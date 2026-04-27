from pydantic import BaseModel

from typing import Dict, Any

class Action(BaseModel):
    function_name: str
    arguments: Dict[str, Any]