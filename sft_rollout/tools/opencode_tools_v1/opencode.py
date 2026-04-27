from shlex import quote
from typing import Dict, Any, List

OPENCODE_TOOLS: Dict[str, Dict[str, Any]] = {
    "bash": {
        "type": "function",
        "function": {
            "name": "bash",
            "description": (
                "Executes a given bash command in a persistent shell session with "
                "optional timeout, ensuring proper handling and security measures.\n\n"
                "All commands run in /workspace by default. Use the `workdir` parameter "
                "if you need to run a command in a different directory. AVOID using "
                "`cd <directory> && <command>` patterns - use `workdir` instead.\n\n"
                "IMPORTANT: This tool is for terminal operations like git, npm, docker, "
                "etc. DO NOT use it for file operations (reading, writing, editing, "
                "searching, finding files) - use the specialized tools for this instead.\n\n"
                "Usage notes:\n"
                "  - The command argument is required.\n"
                "  - You can specify an optional timeout in milliseconds. If not "
                "specified, commands will time out after 120000ms (2 minutes).\n"
                "  - It is very helpful if you write a clear, concise description of "
                "what this command does in 5-10 words.\n"
                "  - If the output exceeds 2000 lines or 50000 bytes, it will be "
                "truncated. You can use Read with offset/limit to read specific "
                "sections or Grep to search the full content.\n\n"
                "  - Avoid using Bash with the `find`, `grep`, `cat`, `head`, `tail`, "
                "`sed`, `awk`, or `echo` commands, unless explicitly instructed or "
                "when these commands are truly necessary for the task. Instead, always "
                "prefer using the dedicated tools for these commands:\n"
                "    - File search: Use glob (NOT find or ls)\n"
                "    - Content search: Use grep (NOT grep or rg)\n"
                "    - Read files: Use read (NOT cat/head/tail)\n"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The command to execute",
                    },
                    "timeout": {
                        "type": "number",
                        "description": "Optional timeout in milliseconds",
                    },
                    "workdir": {
                        "type": "string",
                        "description": (
                            "The working directory to run the command in. "
                            "Defaults to /workspace. Use this instead of 'cd' commands."
                        ),
                    },
                    "description": {
                        "type": "string",
                        "description": (
                            "Clear, concise description of what this command does "
                            "in 5-10 words. Examples:\n"
                            "Input: ls\nOutput: Lists files in current directory\n\n"
                            "Input: git status\nOutput: Shows working tree status\n\n"
                            "Input: npm install\nOutput: Installs package dependencies"
                        ),
                    },
                },
                "required": ["command", "description"],
            },
        },
    },
    "glob": {
        "type": "function",
        "function": {
            "name": "glob",
            "description": (
                "Fast file pattern matching tool that works with any codebase size.\n"
                "- Supports glob patterns like \"**/*.js\" or \"src/**/*.ts\"\n"
                "- Returns matching file paths sorted by modification time\n"
                "- Use this tool when you need to find files by name patterns\n"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "The glob pattern to match files against",
                    },
                    "path": {
                        "type": "string",
                        "default": ".",
                        "description": (
                            "The directory to search in. Defaults \".\" means  "
                            "current working directory will be used. IMPORTANT: "
                            "Omit this field to use the default directory. DO NOT "
                            'enter "undefined" or "null" - simply omit it for the '
                            "default behavior. Must be a valid directory path if provided."
                        ),
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    "grep": {
        "type": "function",
        "function": {
            "name": "grep",
            "description": (
                "Fast content search tool that works with any codebase size.\n"
                "- Searches file contents using regular expressions\n"
                "- Supports full regex syntax (eg. \"log.*Error\", \"function\\s+\\w+\", etc.)\n"
                "- Filter files by pattern with the include parameter "
                "(eg. \"*.js\", \"*.{ts,tsx}\")\n"
                "- Returns file paths and line numbers with at least one match "
                "sorted by modification time\n"
                "- Use this tool when you need to find files containing specific patterns\n"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "The regex pattern to search for in file contents",
                    },
                    "path": {
                        "type": "string",
                        "default": ".",
                        "description": "The directory to search in. Defaults \".\" means to the current working directory.",
                    },
                    "include": {
                        "type": "string",
                        "default": "*.*",
                        "description": "File pattern to include in the search (e.g. \"*.js\", \"*.{ts,tsx}\"). Default: search all files",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    "list": {
        "type": "function",
        "function": {
            "name": "list",
            "description": (
                "Lists files and directories in a given path. The path parameter "
                "must be absolute; omit it to use the current workspace directory. "
                "You can optionally provide an array of glob patterns to ignore with "
                "the ignore parameter. You should generally prefer the Glob and Grep "
                "tools, if you know which directories to search."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "default": ".",
                        "description": "The absolute path to the directory to list (must be absolute, not relative). Defaults \".\" means to the current working directory.",
                    },
                    "ignore": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of glob patterns to ignore.",
                    },
                }
            },
        },
    },
    "read": {
        "type": "function",
        "function": {
            "name": "read",
            "description": (
                "Reads a file from the local filesystem. You can access any file "
                "directly by using this tool.\n"
                "Assume this tool is able to read all files on the machine. If the "
                "User provides a path to a file assume that path is valid. It is okay "
                "to read a file that does not exist; an error will be returned.\n\n"
                "Usage:\n"
                "- The filePath parameter must be an absolute path, not a relative path\n"
                "- By default, it reads up to 2000 lines starting from the beginning "
                "of the file\n"
                "- You can optionally specify a line offset and limit (especially "
                "handy for long files), but it's recommended to read the whole file "
                "by not providing these parameters\n"
                "- Any lines longer than 2000 characters will be truncated\n"
                "- Results are returned using cat -n format, with line numbers starting at 1\n"
                "- If you read a file that exists but has empty contents you will "
                "receive a system reminder warning in place of file contents.\n"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filePath": {
                        "type": "string",
                        "description": "The path to the file to read",
                    },
                    "offset": {
                        "type": "integer",
                        "default": 0,
                        "description": "The line number to start reading from (0-based)",
                    },
                    "limit": {
                        "type": "integer",
                        "default": 2000,
                        "description": "The number of lines to read (defaults to 2000)",
                    },
                },
                "required": ["filePath"],
            },
        },
    },
}

class OpenCodeTools:
    
    @classmethod
    def get_tool_descriptions_from_names(cls, tool_names: List[str] | None) -> Dict[str, Any]:
        selected_tools = []
        for tool_name in tool_names:
            selected_tools.append(OPENCODE_TOOLS[tool_name])
        return selected_tools

def build_cmd(tool_name: str, tools_dir: str, parameters: Dict[str, Any]) -> str:
    tool_file = f"{tool_name}.py"
    tool_path = f"{tools_dir}/{tool_file}"
    
    args = ["python", tool_path]
    
    for key, value in parameters.items():
        args.extend([f"--{key}", quote(str(value))])
    
    cmd = " ".join(args)
    
    return cmd