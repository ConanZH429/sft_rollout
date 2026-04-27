import os
import argparse
from typing import Dict, Any, List

DEFAULT_READ_LIMIT = 2000
MAX_LINE_LENGTH = 1000
MAX_LINE_SUFFIX = f"... (line truncated to {MAX_LINE_LENGTH} chars)"
MAX_READ_BYTES = 30 * 1024  # 30 KB
MAX_BYTES_LABEL = f"{MAX_READ_BYTES // 1024} KB"

BINARY_EXTS = {
    ".zip", ".tar", ".gz", ".exe", ".dll", ".so", ".class", ".jar",
    ".war", ".7z", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".odt", ".ods", ".odp", ".bin", ".dat", ".obj", ".o", ".a",
    ".lib", ".wasm", ".pyc", ".pyo",
}

def _is_binary_content(file_path: str, file_size: int) -> bool:
    """Content-based binary detection matching opencode's isBinaryFile."""
    if file_size == 0:
        return False
    sample_size = min(4096, file_size)
    try:
        with open(file_path, "rb") as f:
            data = f.read(sample_size)
    except OSError:
        return False
    if not data:
        return False
    non_printable = 0
    for b in data:
        if b == 0:
            return True
        if b < 9 or (b > 13 and b < 32):
            non_printable += 1
    return non_printable / len(data) > 0.3

def _execute_read(params: Dict[str, Any]) -> str:
    file_path: str = params.get("filePath", "")

    if not file_path:
        return "Error: Missing required parameter 'filePath'"

    file_path = os.path.abspath(file_path)

    if not os.path.exists(file_path):
        # Try to suggest similar files (matches opencode behavior)
        directory = os.path.dirname(file_path)
        base = os.path.basename(file_path)
        suggestions = []
        try:
            for entry in os.listdir(directory):
                if base.lower() in entry.lower() or entry.lower() in base.lower():
                    suggestions.append(os.path.join(directory, entry))
                    if len(suggestions) >= 3:
                        break
        except OSError:
            pass

        if suggestions:
            sug_str = "\n".join(suggestions)
            return f"Error: File not found: {file_path}\n\nDid you mean one of these?\n{sug_str}"
        return f"Error: File not found: {file_path}"

    # Directory reading (matches opencode)
    if os.path.isdir(file_path):
        entries = []
        for entry in os.listdir(file_path):
            full = os.path.join(file_path, entry)
            if os.path.isdir(full):
                entries.append(entry + "/")
            elif os.path.islink(full):
                try:
                    target = os.stat(full)
                    if target and os.path.isdir(full):
                        entries.append(entry + "/")
                    else:
                        entries.append(entry)
                except OSError:
                    entries.append(entry)
            else:
                entries.append(entry)
        entries.sort()

        limit = int(params.get("limit", DEFAULT_READ_LIMIT))
        offset = int(params.get("offset", 1))
        start = offset - 1
        sliced = entries[start:start + limit]
        truncated = start + len(sliced) < len(entries)

        output = f"<path>{file_path}</path>\n"
        output += "<type>directory</type>\n"
        output += "<entries>\n"
        output += "\n".join(sliced)
        if truncated:
            output += f"\n\n(Showing {len(sliced)} of {len(entries)} entries. Use 'offset' parameter to read beyond entry {offset + len(sliced)})"
        else:
            output += f"\n\n({len(entries)} entries)"
        output += "\n</entries>"
        return output

    # Binary detection by extension
    ext = os.path.splitext(file_path)[1].lower()
    if ext in BINARY_EXTS:
        return f"Error: Cannot read binary file: {file_path}"
    try:
        offset = int(params.get("offset", 0))
        limit = int(params.get("limit", DEFAULT_READ_LIMIT))
    except (TypeError, ValueError):
        return "Error: 'offset' and 'limit' must be integers"

    # Binary detection by content
    file_size = os.path.getsize(file_path)
    if _is_binary_content(file_path, file_size):
        return f"Error: Cannot read binary file: {file_path}"

    # Read file line by line
    try:
        with open(file_path, "r", errors="replace", encoding="utf-8") as f:
            all_lines = f.read().split("\n")
    except Exception as e:
        return f"Error reading file: {e}"

    total_lines = len(all_lines)
    if total_lines == 0:
        return "File is empty"

    limit = int(params.get("limit", DEFAULT_READ_LIMIT))
    offset = int(params.get("offset", 1))  # 1-indexed
    start = offset - 1

    # Validate offset
    if offset < 1:
        return "Error: 'offset' must be greater than or equal to 1"
    if start >= total_lines and not (total_lines == 0 and offset == 1):
        return f"Error: Offset {offset} is out of range for this file ({total_lines} lines)"
    if limit <= 0:
        return "Error: 'limit' must be > 0 (number of lines to read)"

    # Apply offset/limit and byte truncation
    raw: List[str] = []
    byte_count = 0
    truncated_by_bytes = False
    has_more_lines = False
    end = min(total_lines, start + limit)
    for i in range(start, end):
        line = all_lines[i]
        if len(line) > MAX_LINE_LENGTH:
            line = line[:MAX_LINE_LENGTH] + MAX_LINE_SUFFIX
        size = len(line.encode("utf-8")) + (1 if raw else 0)
        if byte_count + size > MAX_READ_BYTES:
            truncated_by_bytes = True
            has_more_lines = True
            break
        raw.append(line)
        byte_count += size

    if len(raw) + start < total_lines and not truncated_by_bytes:
        has_more_lines = True

    # Format with "N: line" (matching opencode)
    content_lines = []
    for idx, line in enumerate(raw):
        line_num = idx + offset
        content_lines.append(f"{line_num}: {line}")

    last_read_line = offset + len(raw) - 1
    next_offset = last_read_line + 1
    truncated = has_more_lines or truncated_by_bytes

    output = f"<path>{file_path}</path>\n"
    output += "<type>file</type>\n"
    output += "<content>"
    output += "\n".join(content_lines)

    if truncated_by_bytes:
        output += f"\n\n(Output capped at {MAX_BYTES_LABEL}. Showing lines {offset}-{last_read_line}. Use offset={next_offset} to continue.)"
    elif has_more_lines:
        output += f"\n\n(Showing lines {offset}-{last_read_line} of {total_lines}. Use offset={next_offset} to continue.)"
    else:
        output += f"\n\n(End of file - total {total_lines} lines)"
    output += "\n</content>"

    return output

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--filePath", type=str)
    parser.add_argument("--offset", type=int, default=1)
    parser.add_argument("--limit", type=int, default=2000)
    args = parser.parse_args()
    return {
        "filePath": args.filePath,
        "offset": args.offset,
        "limit": args.limit,
    }

if __name__ == "__main__":
    params = parse_args()
    try:
        read_result = _execute_read(params)
    except Exception as e:
        read_result = str(e)
    try:
        print(read_result)
    except UnicodeEncodeError:
        import sys
        encoding = sys.stdout.encoding or 'utf-8'
        print(read_result.encode(encoding, errors='replace').decode(encoding))