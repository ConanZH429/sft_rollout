import json
from typing import Dict, Any

def format_template(template: str, args: Dict[str, Any]):
    for key, value in args.items():
        if isinstance(value, (list, dict)):
            value = json.dumps(value, ensure_ascii=False, indent=2)
        template = template.replace(f"{{{key}}}", str(value))
    return template