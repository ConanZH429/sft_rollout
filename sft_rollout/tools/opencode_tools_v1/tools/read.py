import os
import argparse
from typing import Dict, Any, List

DEFAULT_READ_LIMIT = 2000
MAX_LINE_LENGTH = 1000
MAX_READ_BYTES = 30 * 1024  # 30 KB

def _execute_read(params: Dict[str, Any]) -> str:
    file_path:str = params.get("filePath", "")
    
    if not file_path:
        return "Error: Missing required parameter 'filePath'"

    real_path = file_path

    if not os.path.exists(real_path):
        # Try to suggest similar files (matches opencode behavior)
        directory = os.path.dirname(real_path)
        base = os.path.basename(real_path)
        suggestions = []
        try:
            for entry in os.listdir(directory):
                if base.lower() in entry.lower() or entry.lower() in base.lower():
                    suggestions.append(os.path.join(directory, entry))
                    if len(suggestions) >= 3:
                        break
        except OSError:
            pass

        vpath = real_path
        if suggestions:
            sug_str = "\n".join(s for s in suggestions)
            return f"File not found: {vpath}\n\nDid you mean one of these?\n{sug_str}"
        return f"File not found: {vpath}"

    # Binary detection (matches opencode's extension list)
    binary_exts = {
        ".zip", ".tar", ".gz", ".exe", ".dll", ".so", ".class", ".jar",
        ".war", ".7z", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".odt", ".ods", ".odp", ".bin", ".dat", ".obj", ".o", ".a",
        ".lib", ".wasm", ".pyc", ".pyo",
    }
    ext = os.path.splitext(real_path)[1].lower()
    if ext in binary_exts:
        vpath = real_path
        return f"Cannot read binary file: {vpath}"
    try:
        offset = int(params.get("offset", 0))
        limit = int(params.get("limit", DEFAULT_READ_LIMIT))
    except (TypeError, ValueError):
        return "Error: 'offset' and 'limit' must be integers"
    
    if offset < 0:
        return "Error: 'offset' must be >= 0 (0-based line number)"
    if limit <= 0:
        return "Error: 'limit' must be > 0 (number of lines to read)"
    
    try:
        with open(real_path, "r", errors="replace", encoding="utf-8") as f:
            all_lines = f.read().split("\n")
    except Exception as e:
        return f"Error reading file: {e}"

    total_lines = len(all_lines)
    if total_lines == 0:
        return "File is empty"
    
    if offset >= total_lines:
        return (
            f"<file>\n(Offset {offset} is beyond end of file. "
            f"File has {total_lines} lines. Use offset 0 to {max(0, total_lines - 1)}.)\n</file>"
        )
    
    # Apply offset/limit and byte truncation (matches opencode)
    raw: List[str] = []
    byte_count = 0
    truncated_by_bytes = False
    end = min(total_lines, offset + limit)
    for i in range(offset, end):
        line = all_lines[i]
        if len(line) > MAX_LINE_LENGTH:
            line = line[:MAX_LINE_LENGTH] + "..."
        size = len(line.encode("utf-8")) + (1 if raw else 0)
        if byte_count + size > MAX_READ_BYTES:
            truncated_by_bytes = True
            break
        raw.append(line)
        byte_count += size

    # Format with 5-digit zero-padded line numbers and "| " separator
    content_lines = []
    for idx, line in enumerate(raw):
        line_num = idx + offset + 1
        content_lines.append(f"{line_num:05d}| {line}")

    last_read_line = offset + len(raw)
    has_more = total_lines > last_read_line

    output = "<file>\n"
    output += "\n".join(content_lines)

    if truncated_by_bytes:
        output += f"\n\n(Output truncated at {MAX_READ_BYTES} bytes. Use 'offset' parameter to read beyond line {last_read_line})"
    elif has_more:
        output += f"\n\n(File has more lines. Use 'offset' parameter to read beyond line {last_read_line})"
    else:
        output += f"\n\n(End of file - total {total_lines} lines)"
    output += "\n</file>"

    return output

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--filePath", type=str)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=2000)
    args = parser.parse_args()
    print(args.filePath)
    return {
        "filePath": args.filePath,
        "offset": args.offset,
        "limit": args.limit
    }

if __name__ == "__main__":
    params = parse_args()
    read_result = _execute_read(params)
    try:
        print(read_result)
    except UnicodeEncodeError:
        import sys
        encoding = sys.stdout.encoding or 'utf-8'
        print(read_result.encode(encoding, errors='replace').decode(encoding))