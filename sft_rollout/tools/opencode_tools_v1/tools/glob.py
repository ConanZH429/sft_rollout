import os
import argparse
import subprocess
from typing import Dict, Any

GLOB_LIMIT = 100

def _execute_glob(params: Dict[str, Any]) -> str:
    pattern = params.get("pattern", "")
    if not pattern:
        return "Error: Missing required parameter 'pattern'"

    search_path: str = params.get("path") or os.getcwd()
    if not os.path.exists(search_path):
        return f"Error: Path '{search_path}' does not exist."
    if not os.path.isdir(search_path):
        return f"Error: Path '{search_path}' is not a directory."
    
    # Run rg --files with glob pattern (same args as opencode Ripgrep.files)
    args = [
        "rg", "--files",
        "--glob='!.git/*'",
        "--hidden",
        f"--glob={pattern}",
    ]
    
    try:
        result = subprocess.run(
            args,
            cwd=search_path,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return "Error: glob search timed out"

    if not result.stdout.strip():
        return "No files found"
    
    # Collect files with mtime for sorting
    raw_files = result.stdout.strip().split("\n")
    file_entries = []
    for f in raw_files:
        f = os.path.join(search_path, f)
        try:
            mtime = os.path.getmtime(f)
        except OSError:
            mtime = 0
        file_entries.append((f, mtime))
        if len(file_entries) >= GLOB_LIMIT:
            break

    # Sort by mtime descending (most recently modified first)
    file_entries.sort(key=lambda x: x[1], reverse=True)

    truncated = len(raw_files) > GLOB_LIMIT
    output_lines = [e[0] for e in file_entries]
    if truncated:
        output_lines.append("")
        output_lines.append("(Results are truncated. Consider using a more specific path or pattern.)")

    return "\n".join(output_lines)

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", type=str)
    parser.add_argument("--pattern", type=str)
    args = parser.parse_args()
    return {
        "path": args.path,
        "pattern": args.pattern,
    }

if __name__ == "__main__":
    params = parse_args()
    glob_result = _execute_glob(params)
    try:
        print(glob_result)
    except UnicodeEncodeError:
        import sys
        encoding = sys.stdout.encoding or 'utf-8'
        print(glob_result.encode(encoding, errors='replace').decode(encoding))

"""
$ python /d/Document/sft_rollout/sft_rollout/tools/opencode_tools/tools/glob.py --pattern **/*enization_utils_*.py
./src/transformers/tokenization_utils_fast.py
./src/transformers/tokenization_utils_base.py
"""

"""
$ python /d/Document/sft_rollout/sft_rollout/tools/opencode_tools/tools/glob.py --pattern **/*enization_utils_*.py --path src
src/transformers/tokenization_utils_fast.py
src/transformers/tokenization_utils_base.py
"""