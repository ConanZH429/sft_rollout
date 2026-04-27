"""SWE (Software Engineering) tools definitions.

This module provides the SWETool enum and related utilities that are shared
between swe_agent.py and segym_swe_env.py.
"""

import json
import os
import shutil
from shlex import quote
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List

from jinja2 import Template


class SWETool(Enum):
    """Enumeration of available SWE tools in the sandbox environment."""
    EXECUTE_BASH = "execute_bash"
    GET_REPO_STRUCTURE = "get_repo_structure"
    GLOB = "glob"
    GREP = "grep"
    LIST_FILES = "list_files"
    LSP = "lsp"
    READ = "read"
    WRITE = "write"
    EDIT = "edit"
    SUBMIT = "submit"

    def get_script_name(self) -> str | None:
        """Get the corresponding script filename for this tool.

        Returns:
            Script filename string, or None if the tool doesn't require a script.

        Example:
            >>> SWETool.EXECUTE_BASH.get_script_name()
            'execute_bash.py'
            >>> SWETool.GLOB.get_script_name()
            'glob'
        """
        tool_script_map = {
            SWETool.EXECUTE_BASH: "execute_bash",
            SWETool.GET_REPO_STRUCTURE: "get_repo_structure.py",
            SWETool.GLOB: "glob",
            SWETool.GREP: "ripgrep_search" if SWETool.use_ripgrep else "grep_search",
            SWETool.LIST_FILES: "list_files",
            SWETool.LSP: "lsp.py",
            SWETool.READ: "read.py",
            SWETool.WRITE: "write.py",
            SWETool.EDIT: "edit.py",
            SWETool.SUBMIT: "submit.py",
        }
        return tool_script_map.get(self)

    @classmethod
    def get_default_tools(cls) -> List["SWETool"]:
        """Return the default minimal set of tools."""
        return [cls.EXECUTE_BASH, cls.READ, cls.WRITE, cls.EDIT, cls.SUBMIT]

    @classmethod
    def get_all_tools(cls) -> List["SWETool"]:
        """Return all available tools."""
        return list(cls)

    @classmethod
    def parse_tools(cls, tool_names: List[str] | None) -> List["SWETool"]:
        """Convert tool names to SWETool enums with validation.

        Args:
            tool_names: List of tool name strings. Special values:
                - None or ["default"]: Returns default tools
                - ["all"]: Returns all available tools
                - ["default", "extra_tool"]: Default tools plus extras

        Returns:
            List of SWETool enum values

        Raises:
            ValueError: If any tool name is invalid
        """
        if tool_names is None:
            return cls.get_default_tools()
        if "all" in tool_names:
            return cls.get_all_tools()

        tools = cls.get_default_tools() if "default" in tool_names else []
        for name in tool_names:
            if name == "default":
                continue
            try:
                tools.append(cls(name))
            except ValueError:
                valid_names = [t.value for t in cls]
                raise ValueError(
                    f"Invalid tool name: '{name}'. "
                    f"Valid tools: {', '.join(valid_names)}"
                )
        return tools

    @staticmethod
    def get_system_prompts(tools: List["SWETool"]) -> str:
        """Generate indexed system prompts for a list of tools.

        Reads the prompt templates from sandbox_misc/tools/system_prompts.py,
        replaces {index} placeholders with 1-based indices, and concatenates
        them with empty lines between each prompt.

        Args:
            tools: List of SWETool enum values to generate prompts for

        Returns:
            Concatenated system prompts with proper indexing

        Example:
            >>> tools = [SWETool.EXECUTE_BASH, SWETool.GLOB]
            >>> prompts = SWETool.get_system_prompts(tools)
            >>> print(prompts)
            ---- BEGIN FUNCTION #1: execute_bash ----
            ...
            ---- END FUNCTION #1 ----

            ---- BEGIN FUNCTION #2: glob ----
            ...
            ---- END FUNCTION #2 ----
        """
        # Map tool enum to prompt variable name in system_prompts.py
        tool_to_prompt_name = {
            SWETool.EXECUTE_BASH: "BASH_PROMPT",
            SWETool.GET_REPO_STRUCTURE: "GET_REPO_STRUCTURE_PROMPT",
            SWETool.GLOB: "GLOB_PROMPT",
            SWETool.GREP: "RIPGREP_PROMPT" if SWETool.use_ripgrep else "GREP_PROMPT",
            SWETool.LIST_FILES: "LIST_FILES_PROMPT",
            SWETool.READ: "READ_PROMPT",
            SWETool.WRITE: "WRITE_PROMPT",
            SWETool.EDIT: "EDIT_PROMPT",
            # SUBMIT and FINISH don't have prompts (they're terminal actions)
        }

        # Load prompts from system_prompts.py
        # Navigate from rllm/tools/ to sandbox_misc/tools/
        prompts_file = Path(__file__).resolve().parents[2] / "sandbox_misc" / "tools" / "system_prompts.py"

        if not prompts_file.exists():
            raise FileNotFoundError(f"System prompts file not found: {prompts_file}")

        # Read and parse the prompts file
        with open(prompts_file, 'r') as f:
            prompts_content = f.read()

        # Extract prompt variables using exec
        prompts_namespace = {}
        exec(prompts_content, prompts_namespace)

        # Generate indexed prompts
        indexed_prompts = []
        for index, tool in enumerate(tools, start=1):
            if tool not in tool_to_prompt_name:
                # Skip tools without prompts (submit, finish)
                continue

            prompt_var = tool_to_prompt_name[tool]
            if prompt_var not in prompts_namespace:
                raise ValueError(f"Prompt not found for tool: {tool.value} (looking for {prompt_var})")

            # Get the prompt template and replace {index}
            prompt_template = prompts_namespace[prompt_var]
            indexed_prompt = prompt_template.replace("{index}", str(index))

            indexed_prompts.append(indexed_prompt)

        # Join with empty line between prompts
        return "\n\n".join(indexed_prompts)

    @staticmethod
    def get_tools_with_descriptions() -> Dict[str, Any]:
        """Generate a JSON-compatible dict of all tools with their descriptions.

        This method:
        1. Fetches all Jinja2 templates from ./tools/prompts
        2. Injects correct tool names into the templates
        3. Reads ./tools/tools.json
        4. Injects the rendered tool descriptions by matching tool names

        Returns:
            Dict containing the tools list with injected descriptions

        Example:
            >>> tools_json = SWETool.get_tools_with_descriptions()
            >>> print(tools_json["tools"][0]["name"])
            'execute_bash'
        """
        # Tool name variables for Jinja2 template injection
        # Always use "search_content" as the tool name presented to the agent
        tool_name_vars = {
            "ls_tool_name": "list_files",
            "grep_tool_name": "search_content",
            "glob_tool_name": "glob",
            "read_tool_name": "read",
            "write_tool_name": "write",
            "editor_tool_name": "edit",
            "bash_tool_name": "execute_bash",
            "lsp_tool_name": "lsp",
            "submit_tool_name": "submit",
            "repo_structure_tool_name": "get_repo_structure",
        }

        # Choose which grep tool to use based on use_ripgrep flag
        chosen_grep_template = "ripgrep_search" if SWETool.use_ripgrep else "grep_search"
        chosen_grep_json_name = "ripgrep_search" if SWETool.use_ripgrep else "grep_search"
        excluded_grep_json_name = "grep_search" if SWETool.use_ripgrep else "ripgrep_search"

        # Mapping from template filename (without extension) to tool name in tools.json
        template_to_tool_name = {
            "execute_bash": "execute_bash",
            "get_repo_structure": "get_repo_structure",
            "glob": "glob",
            "ripgrep_search": "ripgrep_search",
            "grep_search": "grep_search",
            "list_files": "list_files",
            "lsp": "lsp",
            "read": "read",
            "write": "write",
            "edit": "edit",
            "submit": "submit",
        }

        # Get paths
        base_dir = Path(__file__).resolve().parent
        prompts_dir = base_dir / "prompts"
        tools_json_path = base_dir / "tools.json"

        # Read and render all Jinja2 templates, keyed by tool name
        descriptions = {}
        for template_file in prompts_dir.glob("*.jinja2"):
            template_name = template_file.stem
            tool_name = template_to_tool_name.get(template_name)
            if not tool_name:
                continue

            with open(template_file, "r") as f:
                template_content = f.read()

            # Render the template with tool name variables
            template = Template(template_content)
            rendered_description = template.render(**tool_name_vars)

            descriptions[tool_name] = rendered_description

        # Read tools.json and parse it
        with open(tools_json_path, "r") as f:
            tools_data = json.load(f)

        # Filter out the excluded grep tool and rename the chosen one to "search_content"
        filtered_tools = []
        for tool in tools_data.get("tools", []):
            tool_name = tool.get("function", {}).get("name")

            # Skip the excluded grep tool
            if tool_name == excluded_grep_json_name:
                continue

            # Inject description if available
            if tool_name in descriptions:
                tool["function"]["description"] = descriptions[tool_name]

            # Rename the chosen grep tool to "search_content"
            if tool_name == chosen_grep_json_name:
                tool["function"]["name"] = "search_content"

            filtered_tools.append(tool)

        return {"tools": filtered_tools}

    @classmethod
    def get_tool_descriptions(cls, tools: List["SWETool"]) -> Dict[str, Any]:
        """Get JSON descriptions for a specific list of SWETool objects.

        Args:
            tools: List of SWETool enum values to get descriptions for

        Returns:
            Dict containing only the requested tools with their descriptions

        Example:
            >>> tools = [SWETool.EXECUTE_BASH, SWETool.GLOB]
            >>> result = SWETool.get_tool_descriptions(tools)
            >>> print([t["name"] for t in result["tools"]])
            ['execute_bash', 'glob']
        """
        # Mapping from SWETool enum value to tool name in output
        # Note: GREP is always presented as "search_content" to the agent
        tool_name_mapping = {
            cls.EXECUTE_BASH.value: "execute_bash",
            cls.GET_REPO_STRUCTURE.value: "get_repo_structure",
            cls.GLOB.value: "glob",
            cls.GREP.value: "search_content",
            cls.LIST_FILES.value: "list_files",
            cls.LSP.value: "lsp",
            cls.READ.value: "read",
            cls.WRITE.value: "write",
            cls.EDIT.value: "edit",
            cls.SUBMIT.value: "submit",
        }

        # Get all tools with descriptions
        all_tools = cls.get_tools_with_descriptions()

        # Filter to only requested tools
        requested_tool_names = {tool_name_mapping.get(t.value, t.value) for t in tools}
        filtered_tools = [
            tool for tool in all_tools.get("tools", [])
            if tool.get("function", {}).get("name") in requested_tool_names
        ]

        # Preserve the order of the input tools list
        tool_order = {tool_name_mapping.get(t.value, t.value): i for i, t in enumerate(tools)}
        filtered_tools.sort(key=lambda t: tool_order.get(t.get("function", {}).get("name"), float("inf")))

        return {"tools": filtered_tools}

    @classmethod
    def get_tool_descriptions_from_names(cls, tool_names: List[str] | None) -> Dict[str, Any]:
        """Get JSON descriptions for tools specified by name strings.

        This method first parses the tool names using parse_tools(), then returns
        the JSON descriptions for those tools.

        Args:
            tool_names: List of tool name strings. Special values:
                - None or ["default"]: Returns default tools
                - ["all"]: Returns all available tools
                - ["default", "extra_tool"]: Default tools plus extras

        Returns:
            Dict containing the requested tools with their descriptions

        Raises:
            ValueError: If any tool name is invalid

        Example:
            >>> result = SWETool.get_tool_descriptions_from_names(["execute_bash", "glob"])
            >>> print([t["name"] for t in result["tools"]])
            ['execute_bash', 'glob']

            >>> result = SWETool.get_tool_descriptions_from_names(["default"])
            >>> print([t["name"] for t in result["tools"]])
            ['execute_bash', 'read', 'write', 'edit', 'submit']
        """
        # Parse tool names to SWETool objects
        tools = cls.parse_tools(tool_names)

        # Get descriptions for the parsed tools
        return cls.get_tool_descriptions(tools)["tools"]


# Class variable to toggle between ripgrep (ripgrep_search) and basic grep (grep_search)
# Automatically detected based on whether 'rg' is installed
# The chosen tool is always renamed to "search_content" when presented to the agent
# SWETool.use_ripgrep = shutil.which("rg") is not None
SWETool.use_ripgrep = True


def build_cmd(tool_name: str, remote_tools_dir: str, parameters: Dict[str, Any]) -> str:
    """Build an executable command line string for a given tool.

    Args:
        tool_name: Name of the tool (e.g., "execute_bash", "read", "glob")
        remote_tools_dir: Path to the directory containing tool scripts
        parameters: JSON object containing the tool parameters

    Returns:
        Executable command line string ready to use

    Example:
        >>> build_cmd("read", "/tools", {"path": "/tmp/test.py"})
        'python /tools/read.py --path "/tmp/test.py"'
        >>> build_cmd("execute_bash", "/tools", {"command": "ls -la"})
        '/tools/execute_bash --command "ls -la"'
        >>> build_cmd("glob", "/tools", {"pattern": "*.py", "path": "/src"})
        '/tools/glob --pattern "*.py" --path "/src"'
    """
    # Map tool names to their script filenames
    tool_script_map = {
        "execute_bash": "execute_bash",
        "get_repo_structure": "get_repo_structure.py",
        "glob": "glob",
        "ripgrep_search": "ripgrep_search",
        "grep_search": "grep_search",
        "search_content": "ripgrep_search" if SWETool.use_ripgrep else "grep_search",
        "list_files": "list_files",
        "lsp": "lsp.py",
        "read": "read.py",
        "write": "write.py",
        "edit": "edit.py",
        "submit": "submit.py",
    }
    
    script_name = tool_script_map.get(tool_name)
    if script_name is None:
        raise ValueError(f"Unknown tool: {tool_name}")

    script_path = f"{remote_tools_dir}/{script_name}"
    is_python = script_name.endswith(".py")

    # Build the base command
    if is_python:
        cmd_parts = ["python", script_path]
    else:
        cmd_parts = [script_path]

    # Helper function to escape and quote argument values
    def quote_arg(value: Any) -> str:
        if isinstance(value, bool):
            return str(value)
        elif isinstance(value, (int, float)):
            return str(value)
        elif isinstance(value, (list, dict)):
            return quote(json.dumps(value))
        else:
            return quote(str(value))

    # Helper function to format flag name
    def format_flag(key: str) -> str:
        if key.startswith("-"):
            return key  # Already has dash prefix (e.g., "-i", "-A", "-B")
        return f"--{key}"

    # Build arguments
    for key, value in parameters.items():
        if value is None:
            continue

        # Single-dash flags (e.g., -n, -i) have special handling
        if key.startswith("-") and isinstance(value, bool):
            if value:
                cmd_parts.append(key)
        else:
            # Regular --flag value format or single-dash flags with numeric value (e.g. -A, -B, -C)
            cmd_parts.append(format_flag(key))
            cmd_parts.append(quote_arg(value))

    return " ".join(cmd_parts)