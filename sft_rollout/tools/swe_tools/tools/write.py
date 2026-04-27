#!/root/.venv/bin/python
"""
Description: Tool for writing files to the filesystem.

This tool will overwrite the existing file if there is one at the provided path.

Parameters:
  (1) path (string, required): Absolute path to the file to write.
  (2) content (string, required): The content to write to the file.
"""

import argparse
import sys
import io
from pathlib import Path

if hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def safe_print(x):
    try:
        print(x)
    except UnicodeEncodeError:
        print(x.encode("utf-8", errors="replace").decode("utf-8", errors="replace"))


def write_file(path: Path, content: str) -> str:
    """Write content to a file, creating parent directories if needed."""
    try:
        # Create parent directories if they don't exist
        path.parent.mkdir(parents=True, exist_ok=True)

        # Write the file
        path.write_text(content, encoding="utf-8")

        return "File written successfully to: {}".format(path)
    except PermissionError:
        return "Error: Permission denied writing to '{}'.".format(path)
    except Exception as e:
        return "Error: Failed to write file '{}': {}".format(path, e)


def main():
    parser = argparse.ArgumentParser(description="Write content to a file.")
    parser.add_argument("--path", type=str, required=True, help="Absolute path to the file to write")
    parser.add_argument("--content", type=str, required=True, help="The content to write to the file")

    args = parser.parse_args()

    path = Path(args.path)
    result = write_file(path, args.content)
    safe_print(result)


if __name__ == "__main__":
    main()
