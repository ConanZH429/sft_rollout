#!/root/.venv/bin/python
"""
Description: A tool for providing error feedback to the agent.

**Parameters:**
  1. **message** (`string`, required): The error message to display.
"""

import argparse


def error_feedback(message: str):
    """
    Prints an error message to stdout for the agent to read.
    """
    print(f"Error: {message}")


def main():
    parser = argparse.ArgumentParser(
        description="error_feedback tool: display an error message for the agent to read."
    )
    parser.add_argument(
        "--message", required=True, help="The error message to display."
    )

    args = parser.parse_args()
    error_feedback(args.message)


if __name__ == "__main__":
    main()
