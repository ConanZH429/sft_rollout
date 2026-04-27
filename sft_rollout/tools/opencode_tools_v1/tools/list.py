import os
import argparse
import subprocess
from typing import Dict, Any, List

LIST_IGNORE_PATTERNS = [
    "node_modules/",
    "__pycache__/",
    ".git/",
    "dist/",
    "build/",
    "target/",
    "vendor/",
    "bin/",
    "obj/",
    ".idea/",
    ".vscode/",
    ".zig-cache/",
    "zig-out",
    ".coverage",
    "coverage/",
    "tmp/",
    "temp/",
    ".cache/",
    "cache/",
    "logs/",
    ".venv/",
    "venv/",
    "env/",
]
LIST_LIMIT = 100

def _execute_list(params: Dict[str, Any]) -> str:
    search_path: str = params.get("path") or os.getcwd()
    if not os.path.exists(search_path):
        return f"Error: Path '{search_path}' does not exist."
    if not os.path.isdir(search_path):
        return f"Error: Path '{search_path}' is not a directory."
    
    # Build ignore globs: default patterns + user-supplied
    ignore_globs = [f"!{p}*" for p in LIST_IGNORE_PATTERNS]
    user_ignore = params.get("ignore")
    if user_ignore:
        try:
            evaled_user_ignore = eval(user_ignore)
            if isinstance(evaled_user_ignore, list):
                ignore_globs.extend(f"!{p}" for p in evaled_user_ignore)
            else:
                return f"Error: Ignore parameter must be a list: {user_ignore}"
        except (ValueError, SyntaxError):
            return f"Error: Invalid ignore parameter: {user_ignore}"

    args = ["rg", "--files", "--glob=!.git/*", "--hidden"]
    for g in ignore_globs:
        args.append(f"--glob={g}")

    try:
        result = subprocess.run(
            args,
            cwd=search_path,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return "Error: list timed out"

    raw_files = result.stdout.strip().split("\n") if result.stdout.strip() else []
    files = raw_files[:LIST_LIMIT]

    # Build directory tree (matches opencode ls.ts renderDir logic)
    dirs: set = set()
    files_by_dir: Dict[str, List[str]] = {}

    for f in files:
        d = os.path.dirname(f)
        if not d:
            d = "."
        # Add all parent directories
        parts = d.split("/") if d != "." else []
        for i in range(len(parts) + 1):
            dir_path = "/".join(parts[:i]) if i > 0 else "."
            dirs.add(dir_path)
        files_by_dir.setdefault(d, []).append(os.path.basename(f))

    def render_dir(dir_path: str, depth: int) -> str:
        indent = "  " * depth
        output = ""
        if depth > 0:
            output += f"{indent}{os.path.basename(dir_path)}/\n"

        child_indent = "  " * (depth + 1)
        children = sorted(
            d for d in dirs
            if (os.path.dirname(d) or ".") == dir_path and d != dir_path
        )
        for child in children:
            output += render_dir(child, depth + 1)

        for fname in sorted(files_by_dir.get(dir_path, [])):
            output += f"{child_indent}{fname}\n"

        return output

    output = f"{search_path}/\n" + render_dir(".", 0)
    return output

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", type=str)
    parser.add_argument("--ignore", type=str, default="")
    args = parser.parse_args()
    return {
        "path": args.path,
        "ignore": args.ignore
    }

if __name__ == "__main__":
    params = parse_args()
    list_result = _execute_list(params)
    try:
        print(list_result)
    except UnicodeEncodeError:
        import sys
        encoding = sys.stdout.encoding or 'utf-8'
        print(list_result.encode(encoding, errors='replace').decode(encoding))

"""
python /d/Document/sft_rollout/sft_rollout/tools/opencode_tools/tools/list.py --path .
./
  .gitattributes
  .gitignore
  AGENTS.md
  CITATION.cff
  CODE_OF_CONDUCT.md
  CONTRIBUTING.md
  ISSUES.md
  LICENSE
  Makefile
  README.md
  SECURITY.md
  awesome-transformers.md
  conftest.py
  pyproject.toml
"""

"""
python /d/Document/sft_rollout/sft_rollout/tools/opencode_tools/tools/list.py --path src/transformers
src/transformers/
  __init__.py
  activations.py
  activations_tf.py
  audio_utils.py
  cache_utils.py
  configuration_utils.py
  convert_graph_to_onnx.py
  convert_pytorch_checkpoint_to_tf2.py

"""