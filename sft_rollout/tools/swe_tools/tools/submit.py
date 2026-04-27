#!/root/.venv/bin/python
"""
Description: A simple finish tool to signal task completion.

**Parameters:**
  1. **message** (`string`, optional): Short human-readable summary (commit-message-like). Defaults to an empty string.
"""

import argparse


def submit(message: str = ""):
    """
    Submits a final result, printing a message that includes the summary.
    """
    print("<<<Finished>>>")
    if message:
        print(f"Summary: {message}")


def main():
    parser = argparse.ArgumentParser(
        description="submit tool: signal task completion with an optional summary message."
    )
    parser.add_argument(
        "--message", help="Short human-readable summary (commit-message-like).", default=""
    )

    args = parser.parse_args()
    submit(args.message)


if __name__ == "__main__":
    main()