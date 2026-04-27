import argparse
import os
import subprocess
from typing import Dict, Any

GREP_LIMIT = 100
MAX_LINE_LENGTH = 2000

def _execute_grep(params: Dict[str, Any]) -> str:
    pattern = params.get("pattern", "")
    if not pattern:
        return "Error: Missing required parameter 'pattern'"

    search_path: str = params.get("path") or os.getcwd()
    if not os.path.exists(search_path):
        return f"Error: Path '{search_path}' does not exist."
    if not os.path.isdir(search_path):
        return f"Error: Path '{search_path}' is not a directory."
    
    args = [
        "rg",
        "-nH", "--hidden", "--no-messages",
        "--field-match-separator=|",
        "--regexp", pattern,
    ]
    include: str = params.get("include", None)
    if include:
        args.extend(["--glob", include])
    args.append(search_path)

    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8"
        )
    except subprocess.TimeoutExpired:
        return "Error: grep search timed out"
    
    # Exit codes: 0 = matches, 1 = no matches, 2 = errors (may still have matches)
    if result.returncode == 1 or (result.returncode == 2 and not result.stdout.strip()):
        return "No files found"

    if result.returncode not in (0, 2):
        return f"ripgrep failed: {result.stderr}"

    has_errors = result.returncode == 2

    raw_content = result.stdout.strip()
    lines = raw_content.split("\n")
    matches = []
    for line in lines:
        if not line:
            continue
        parts = line.split("|", 2)
        if len(parts) < 3:
            continue
        file_path, line_num_str, line_text = parts
        try:
            line_num = int(line_num_str)
        except ValueError:
            continue
        try:
            mtime = os.path.getmtime(file_path)
        except OSError:
            continue
        matches.append({
            "path": file_path,
            "mtime": mtime,
            "line_num": line_num,
            "line_text": line_text,
        })

    # Sort by mtime descending
    matches.sort(key=lambda x: x["mtime"], reverse=True)

    truncated = len(matches) > GREP_LIMIT
    final_matches = matches[:GREP_LIMIT]

    if not final_matches:
        return "No files found"

    output_lines = [f"Found {len(final_matches)} matches"]

    current_file = ""
    for m in final_matches:
        if current_file != m["path"]:
            if current_file:
                output_lines.append("")
            current_file = m["path"]
            output_lines.append(f"{m['path']}:".replace("\\", "/"))
        text = m["line_text"]
        if len(text) > MAX_LINE_LENGTH:
            text = text[:MAX_LINE_LENGTH] + "..."
        output_lines.append(f"  Line {m['line_num']}: {text}")

    if truncated:
        output_lines.append("")
        output_lines.append("(Results are truncated. Consider using a more specific path or pattern.)")

    if has_errors:
        output_lines.append("")
        output_lines.append("(Some paths were inaccessible and skipped)")

    return "\n".join(output_lines)

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pattern", type=str)
    parser.add_argument("--path", type=str)
    parser.add_argument("--include", type=str, default="*")
    args = parser.parse_args()
    return {
        "pattern": args.pattern,
        "path": args.path,
        "include": args.include
    }

if __name__ == "__main__":
    params = parse_args()
    grep_result = _execute_grep(params)
    try:
        print(grep_result)
    except UnicodeEncodeError:
        import sys
        encoding = sys.stdout.encoding or 'utf-8'
        print(grep_result.encode(encoding, errors='replace').decode(encoding))

"""
python /d/Document/sft_rollout/sft_rollout/tools/opencode_tools/tools/grep.py --pattern collate
./src/transformers/feature_extraction_sequence_utils.py:
  Line 88:                 collate function.
  Line 124:         # We do this to allow using this method as a collate_fn function in PyTorch Dataloader
"""

"""
python /d/Document/sft_rollout/sft_rollout/tools/opencode_tools/tools/grep.py --pattern collate  --path src
src/transformers/data/data_collator.py:
  Line 33: A DataCollator is a function that takes a list of samples from a Dataset and collate them into a batch, as a dictionary
  Line 77:     Very simple data collator that simply collates batches of dict-like objects and performs special handling for
"""