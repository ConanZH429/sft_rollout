#!/root/.venv/bin/python
"""
Description: Tool for editing files using string replacement.

Parameters:
  (1) path (string, required): Absolute path to the file.
  (2) old_str (string, required): The string to replace.
  (3) new_str (string, required): The replacement string.
  (4) enable_linting (boolean, optional): Enable Python linting checks before saving. Default is false.
"""

import argparse
import ast
import sys
import io
from pathlib import Path
from typing import Optional

if hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SNIPPET_LINES = 4

TRUNCATED_MESSAGE = (
    "<response clipped><NOTE>To save on context only part of this file has been "
    "shown to you. You should retry this tool after you have searched inside the file "
    "with `grep -n` in order to find the line numbers of what you are looking for.</NOTE>"
)
MAX_RESPONSE_LEN = 10000

_LINT_ERROR_TEMPLATE = """Your proposed edit has introduced new syntax error(s).
Please read this error message carefully and then retry editing the file.
ERRORS:
"""


def safe_print(x):
    try:
        print(x)
    except UnicodeEncodeError:
        print(x.encode("utf-8", errors="replace").decode("utf-8", errors="replace"))


def maybe_truncate(content: str, truncate_after: Optional[int] = MAX_RESPONSE_LEN):
    if not truncate_after or len(content) <= truncate_after:
        return content
    return content[:truncate_after] + TRUNCATED_MESSAGE


def read_file(path: Path) -> str:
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


def write_file(path: Path, content: str):
    path.write_text(content, encoding="utf-8")


def lint_check(content: str, file_path: str) -> str:
    try:
        ast.parse(content, filename=file_path)
        return ""
    except SyntaxError as e:
        return str(e)
    except UnicodeEncodeError:
        return ""


def make_output(file_content: str, file_descriptor: str, init_line: int = 1) -> str:
    file_content = maybe_truncate(file_content)
    file_content = file_content.expandtabs()
    lines = file_content.split("\n")
    numbered = "\n".join("{:6}\t{}".format(i + init_line, line) for i, line in enumerate(lines))
    return "Here's the result of running `cat -n` on {}:\n{}\n".format(file_descriptor, numbered)


def str_replace(path: Path, old_str: str, new_str: str, enable_linting: bool) -> str:
    if not old_str:
        return "Error: Missing required parameter 'old_str'."

    if old_str == new_str:
        return "Error: new_str must be different from old_str."

    if not path.exists():
        return "Error: The path '{}' does not exist.".format(path)

    file_content = read_file(path)
    occurrences = file_content.count(old_str)

    if occurrences == 0:
        return "Error: No occurrences of the specified string found in {} for replacement.".format(path)
    if occurrences > 1:
        return "Error: Multiple ({}) occurrences found in {}. Please ensure the string is unique.".format(
            occurrences, path
        )

    updated_text = file_content.replace(old_str, new_str)

    if enable_linting and path.suffix == ".py":
        lint_error = lint_check(updated_text, str(path))
        if lint_error:
            return _LINT_ERROR_TEMPLATE + lint_error

    write_file(path, updated_text)

    # Show snippet around the replacement
    replacement_line = file_content.split(old_str)[0].count("\n")
    start_line = max(0, replacement_line - SNIPPET_LINES)
    end_line = replacement_line + SNIPPET_LINES + new_str.count("\n")
    snippet = "\n".join(updated_text.split("\n")[start_line:end_line + 1])

    msg = "The file {} has been edited. ".format(path)
    msg += make_output(snippet, "a snippet of {}".format(path), start_line + 1)
    msg += "Review the changes and make sure they are as expected. Edit the file again if necessary."

    return msg


def main():
    parser = argparse.ArgumentParser(description="Edit files using string replacement.")
    parser.add_argument("--path", type=str, required=True, help="Path to the target file")
    parser.add_argument("--old_str", type=str, required=True, help="String to replace")
    parser.add_argument("--new_str", type=str, required=True, help="Replacement string")
    parser.add_argument(
        "--enable_linting", type=str, default="False",
        help="Enable linting checks for Python files."
    )

    args = parser.parse_args()

    enable_linting = args.enable_linting.lower() == "true"
    path = Path(args.path)

    result = str_replace(path, args.old_str, args.new_str, enable_linting)
    safe_print(result)


if __name__ == "__main__":
    main()
