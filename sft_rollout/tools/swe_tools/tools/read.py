#!/root/.venv/bin/python
"""
Description: Tool for reading files.

Parameters:
  (1) path (string, required): Absolute path to the file.
  (2) view_range (array, optional): Line range to view [start_line, end_line]. Use -1 for end. Indexing starts at 1.
  (3) concise (boolean, optional): Enable condensed view for Python files, eliding large function bodies. Default is false.
"""

import argparse
import ast
import sys
import io
from pathlib import Path
from typing import List, Tuple, Optional

if hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TRUNCATED_MESSAGE = (
    "<response clipped><NOTE>To save on context only part of this file has been "
    "shown to you. You should retry this tool after you have searched inside the file "
    "with `grep -n` in order to find the line numbers of what you are looking for.</NOTE>"
)
MAX_RESPONSE_LEN = 10000
MAX_LINE_LEN = 2000
LINE_TRUNCATED_MARKER = " <line truncated>"


def safe_print(x):
    try:
        print(x)
    except UnicodeEncodeError:
        print(x.encode("utf-8", errors="replace").decode("utf-8", errors="replace"))


def maybe_truncate(content: str, truncate_after: Optional[int] = MAX_RESPONSE_LEN):
    if not truncate_after or len(content) <= truncate_after:
        return content
    return content[:truncate_after] + TRUNCATED_MESSAGE


def truncate_line(line: str, max_len: int = MAX_LINE_LEN) -> str:
    """Truncate a line if it exceeds max_len characters."""
    if len(line) <= max_len:
        return line
    return line[:max_len] + LINE_TRUNCATED_MARKER


def read_path(path: Path) -> str:
    try:
        import chardet
        encoding = chardet.detect(path.read_bytes())["encoding"] or "utf-8"
        return path.read_text(encoding=encoding, errors="replace")
    except ImportError:
        pass
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")
    try:
        return path.read_text()
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def get_elided_lines(path: Path) -> List[Tuple[int, str]]:
    """
    Parse the Python file with the built-in 'ast' module to skip
    large function bodies (>= 3 lines).
    Return a list of (zero_based_line_idx, text).
    """
    try:
        AST_CONSTANT = ast.Constant
    except AttributeError:
        AST_CONSTANT = ast.Str

    file_text = read_path(path)
    try:
        tree = ast.parse(file_text, filename=str(path))
    except SyntaxError as e:
        safe_print("Error: Syntax error for file {}: {}".format(path, e))
        sys.exit(1)

    def max_lineno_in_subtree(n: ast.AST) -> int:
        m = getattr(n, "lineno", 0)
        for child in ast.iter_child_nodes(n):
            m = max(m, max_lineno_in_subtree(child))
        return m

    elide_line_ranges = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            last_stmt = node.body[-1]
            if hasattr(last_stmt, "end_lineno") and last_stmt.end_lineno:
                body_start = node.body[0].lineno - 1
                body_end = last_stmt.end_lineno - 1
            else:
                body_start = node.body[0].lineno - 1
                docstring = ast.get_docstring(node)
                if docstring:
                    num_docstring_lines = docstring.count("\n") + 1
                    body_start -= num_docstring_lines
                body_end = max_lineno_in_subtree(last_stmt) - 1

            if (body_end - body_start) >= 3:
                elide_line_ranges.append((body_start, body_end))

        if isinstance(node, ast.ClassDef) and node.body:
            has_docstring = (
                isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, AST_CONSTANT)
                and (
                    isinstance(getattr(node.body[0].value, 'value', None), str)
                    or isinstance(node.body[0].value, ast.Str)
                )
            )
            if has_docstring:
                if hasattr(node.body[0], "end_lineno") and node.body[0].end_lineno:
                    docstring_start = node.body[0].lineno - 1
                    docstring_end = node.body[0].end_lineno - 1
                else:
                    docstring_start = node.lineno
                    docstring_end = max_lineno_in_subtree(node.body[0]) - 1

                if (docstring_end - docstring_start) >= 4:
                    elide_line_ranges.append((docstring_start + 1, docstring_end - 1))

    elide_lines = {
        line for (start, end) in elide_line_ranges for line in range(start, end + 1)
    }

    elide_messages = [
        (start, "... eliding lines {}-{} ...".format(start + 1, end + 1))
        for (start, end) in elide_line_ranges
    ]

    all_lines = file_text.splitlines()
    keep_lines = [
        (i, line) for i, line in enumerate(all_lines) if i not in elide_lines
    ]

    combined = elide_messages + keep_lines
    combined.sort(key=lambda x: x[0])

    return combined


def view_file(
    path: Path,
    view_range: Optional[List[int]] = None,
    concise: bool = False,
) -> str:
    # Auto-enable concise for large Python files
    if path.suffix == ".py" and not view_range and not concise:
        file_text = read_path(path)
        if len(file_text.splitlines()) > 110:
            concise = True

    # Get lines
    if path.suffix == ".py" and concise:
        lines_with_numbers = get_elided_lines(path)
    else:
        file_text = read_path(path)
        lines_with_numbers = [(i, line) for i, line in enumerate(file_text.splitlines())]

    total_lines = len(lines_with_numbers)

    # Apply view_range slicing
    if view_range and len(view_range) == 2:
        start, end = view_range
        if not (1 <= start <= total_lines):
            return "Error: Invalid view_range {}: start line must be in [1, {}]".format(view_range, total_lines)
        if end != -1 and (end > total_lines):
            end = -1
        elif end != -1 and (end < start):
            return "Error: Invalid view_range {}: end must be >= start or -1 for end.".format(
                view_range
            )

        sliced_lines = []
        for i, text in lines_with_numbers:
            one_based = i + 1
            if one_based < start:
                continue
            if end != -1 and one_based > end:
                continue
            sliced_lines.append((i, text))
    else:
        sliced_lines = lines_with_numbers

    # Build output
    if concise:
        output = "Here is a condensed view for file: {};\n[Note: Use specific view_range without concise to explore further.]\n".format(path)
    else:
        output = "Here's the result of running `cat -n` on {}:\n".format(path)
    
    output = ""

    output_lines = ["{}\t{}".format(i + 1, truncate_line(text)) for i, text in sliced_lines]
    output += "\n".join(output_lines)

    return maybe_truncate(output)


def main():
    def parse_view_range(range_str: str):
        range_str = range_str.strip().strip("[]()")
        parts = range_str.replace(",", " ").split()
        if len(parts) != 2:
            raise argparse.ArgumentTypeError("Expected two numbers, got: {}".format(range_str))
        try:
            return [int(parts[0]), int(parts[1])]
        except ValueError:
            raise argparse.ArgumentTypeError("Could not convert {} to integers.".format(parts))

    parser = argparse.ArgumentParser(description="Read/view files and directories.")
    parser.add_argument("--path", type=str, required=True, help="Path to file or directory")
    parser.add_argument(
        "--view_range", type=parse_view_range, default=None,
        help="Line range [start, end], use -1 for end. Indexing starts at 1."
    )
    parser.add_argument(
        "--concise", type=str, default="False",
        help="Condensed view for Python files, eliding large function bodies."
    )

    args = parser.parse_args()

    concise = args.concise.lower() == "true"

    path = Path(args.path)

    if not path.exists():
        safe_print("Error: The path '{}' does not exist.".format(path))
        sys.exit(1)

    if path.is_dir():
        safe_print("Error: '{}' is a directory. This tool only reads files.".format(path))
        sys.exit(1)

    result = view_file(path, args.view_range, concise)
    safe_print(result)


if __name__ == "__main__":
    main()
