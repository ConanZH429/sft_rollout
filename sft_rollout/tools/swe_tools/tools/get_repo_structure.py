import argparse
import ast
import os
import json
import subprocess
import sys
import fnmatch
from typing import Tuple, List, Optional

LEVEL_FILE = "file"
LEVEL_FUNCTION = "function"
LEVEL_TEXT = "text"
DESCRIMINATOR = "===================="

"""
## structure
file_name: {
    classes: [
        {
            name: str,
            start_line: int,
            end_line: int,
            text: List[str] if level == LEVEL_TEXT else None
            methods: [
                {
                    name: str,
                    start_line: int,
                    end_line: int,
                    text: List[str] if level == LEVEL_TEXT else None
                }
            ]
        }
    ],
    functions: [
        {
            name: str,
            start_line: int,
            end_line: int,
            text: List[str] if level == LEVEL_TEXT else None
        }
    ],
    text: List[str] if level == LEVEL_TEXT else None
} if level == LEVEL_FUNCTION else {}

"""

def get_node_end_line(node, file_lines):
    """Calculate the end line number for an AST node (Python 3.5 compatible).
    :param node: AST node
    :param file_lines: List of file lines
    :return: Estimated end line number
    """
    # For Python 3.5 compatibility, we need to estimate the end line
    # since ast.end_lineno is not available
    if hasattr(node, 'end_lineno') and node.end_lineno is not None:
        return node.end_lineno
    
    # Fallback: estimate end line by looking at the node's body
    start_line = node.lineno
    if hasattr(node, 'body') and node.body:
        # Find the last line of the last statement in the body
        last_stmt = node.body[-1]
        if hasattr(last_stmt, 'lineno'):
            # Recursively get the end line of the last statement
            return get_node_end_line(last_stmt, file_lines)
    
    # If we can't determine from body, estimate by looking for the next def/class
    # or end of file
    for i in range(start_line, len(file_lines)):
        line = file_lines[i].strip()
        # Look for next function/class definition or end of indentation
        if line and not line.startswith(' ') and not line.startswith('\t'):
            if line.startswith(('def ', 'class ', '@')):
                return i  # Return line before next definition
        # If we reach end of file
        if i == len(file_lines) - 1:
            return i + 1
    
    # Fallback: assume it's just the start line
    return start_line

def parse_gitignore(repo_path: str) -> List[str]:
    """Parse .gitignore file and return list of patterns to ignore.
    :param repo_path: Path to the repository directory.
    :return: List of gitignore patterns.
    """
    gitignore_path = os.path.join(repo_path, '.gitignore')
    patterns = []
    
    if os.path.exists(gitignore_path):
        try:
            with open(gitignore_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    # Skip empty lines and comments
                    if line and not line.startswith('#'):
                        patterns.append(line)
        except Exception as e:
            print("Warning: Could not read .gitignore file: {}".format(e))
    
    return patterns

def should_ignore_path(path: str, gitignore_patterns: List[str], repo_path: str) -> bool:
    """Check if a path should be ignored based on gitignore patterns.
    :param path: The file/directory path to check.
    :param gitignore_patterns: List of gitignore patterns.
    :param repo_path: Path to the repository root.
    :return: True if the path should be ignored, False otherwise.
    """
    # Get relative path from repo root
    try:
        rel_path = os.path.relpath(path, repo_path)
    except ValueError:
        # If we can't get relative path, don't ignore
        return False
    
    # Normalize path separators for cross-platform compatibility
    rel_path = rel_path.replace(os.sep, '/')
    
    for pattern in gitignore_patterns:
        # Handle directory patterns (ending with /)
        if pattern.endswith('/'):
            pattern = pattern[:-1]
            # Check if any part of the path matches the directory pattern
            path_parts = rel_path.split('/')
            for i in range(len(path_parts)):
                partial_path = '/'.join(path_parts[:i+1])
                if fnmatch.fnmatch(partial_path, pattern):
                    return True
        else:
            # Handle file patterns
            if fnmatch.fnmatch(rel_path, pattern):
                return True
            # Also check if any parent directory matches
            path_parts = rel_path.split('/')
            for i in range(len(path_parts)):
                partial_path = '/'.join(path_parts[:i+1])
                if fnmatch.fnmatch(partial_path, pattern):
                    return True
    
    return False

def print_structure(structure: dict, level: str = LEVEL_FILE) -> str:
    """Make a `tree` like structure of the structure.
    :param structure: The structure to print.
    :param level: The level of the structure to print.
    :return: Tree-styled string representation
    """
    def _print_tree(node, prefix="", is_last=True, is_root=True):
        """Recursively print the tree structure."""
        result = ""
        
        if isinstance(node, dict):
            items = list(node.items())
            for i, (key, value) in enumerate(items):
                is_last_item = (i == len(items) - 1)
                
                # Determine the connector symbol
                if is_root and i == 0:
                    connector = ""
                elif is_last_item:
                    connector = "└── "
                else:
                    connector = "├── "
                
                # Print the current item (add "/" suffix for empty directories)
                is_empty_dir = isinstance(value, dict) and not value and not key.endswith('/')
                display_key = key + "/" if is_empty_dir else key
                result += "{}{}{}\n".format(prefix, connector, display_key)

                # Determine the new prefix for children
                if is_root and i == 0:
                    new_prefix = ""
                elif is_last_item:
                    new_prefix = prefix + "    "
                else:
                    new_prefix = prefix + "│   "
                
                # Handle different types of values
                if isinstance(value, dict):
                    if "classes" in value or "functions" in value:
                        # This is a Python file structure
                        if level != LEVEL_FILE:
                            # Print classes and their methods
                            if value.get("classes"):
                                for j, cls in enumerate(value["classes"]):
                                    is_last_cls = (j == len(value["classes"]) - 1) and not value.get("functions")
                                    cls_connector = "└── " if is_last_cls else "├── "
                                    result += "{}{}class {} (lines {}-{})\n".format(new_prefix, cls_connector, cls['name'], cls['start_line'], cls['end_line'])
                                    
                                    # Print methods
                                    if cls.get("methods"):
                                        method_prefix = new_prefix + ("    " if is_last_cls else "│   ")
                                        for k, method in enumerate(cls["methods"]):
                                            is_last_method = (k == len(cls["methods"]) - 1)
                                            method_connector = "└── " if is_last_method else "├── "
                                            result += "{}{}def {}() (lines {}-{})\n".format(method_prefix, method_connector, method['name'], method['start_line'], method['end_line'])
                            
                            # Print standalone functions
                            if value.get("functions"):
                                for j, func in enumerate(value["functions"]):
                                    is_last_func = (j == len(value["functions"]) - 1)
                                    func_connector = "└── " if is_last_func else "├── "
                                    result += "{}{}def {}() (lines {}-{})\n".format(new_prefix, func_connector, func['name'], func['start_line'], func['end_line'])
                    else:
                        # Regular directory structure
                        result += _print_tree(value, new_prefix, is_last_item, False)
        
        return result
    
    return _print_tree(structure)


def get_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo_path", type=str, required=True)
    # parser.add_argument("--commit_id", type=str, required=False, defult="-")
    parser.add_argument("--level", type=str, required=False, choices=[LEVEL_FILE, LEVEL_FUNCTION, LEVEL_TEXT], default=LEVEL_FILE)
    parser.add_argument("--python_only", type=str, required=False, default="True")
    parser.add_argument("--gitignore", type=str, required=False, default="True")
    parser.add_argument("--json", type=str, required=False, default="False")
    parser.add_argument("--depth", type=int, required=False, default=2)

    args = parser.parse_args()
    
    # Convert string arguments to booleans
    args.python_only = args.python_only.lower() in ('true', '1', 'yes', 'on')
    args.gitignore = args.gitignore.lower() in ('true', '1', 'yes', 'on')
    args.json = args.json.lower() in ('true', '1', 'yes', 'on')

    return args

def checkout_commit(repo_path, commit_id):
    """Checkout the specified commit in the given local git repository.
    :param repo_path: Path to the local git repository
    :param commit_id: Commit ID to checkout
    :return: None
    """
    if commit_id == "-":
        return
    try:
        # Change directory to the provided repository path and checkout the specified commit
        #print("Checking out commit {} in repository at {}...".format(commit_id, repo_path))
        subprocess.run(["git", "-C", repo_path, "checkout", commit_id], check=True)
        #print("Commit checked out successfully.")
    except subprocess.CalledProcessError as e:
        #print("An error occurred while running git command: {}".format(e))
        pass

def parse_python_file(file_path: str, file_content: Optional[str] = None, level: str = LEVEL_FILE) -> Tuple[List[dict], List[dict], Optional[List[str]]]:
    """Parse a Python file to extract class and function definitions with their line numbers.
    :param file_path: Path to the Python file.
    :param file_content: Content of the Python file.
    :param level: Level of the structure to create.
    :return: Class names, function names, and file contents
    """
    if file_content is None:
        try:
            with open(file_path, "r") as file:
                file_content = file.read()
                parsed_data = ast.parse(file_content)
        except Exception as e:  # Catch all types of exceptions
            print("Error in file {}: {}".format(file_path, e))
            return [], [], ""
    else:
        try:
            parsed_data = ast.parse(file_content)
        except Exception as e:  # Catch all types of exceptions
            print("Error in file {}: {}".format(file_path, e))
            return [], [], ""

    class_info = []
    function_names = []
    class_methods = set()

    file_lines = file_content.splitlines()
    for node in ast.walk(parsed_data):
        if isinstance(node, ast.ClassDef):
            methods = []
            for n in node.body:
                if isinstance(n, ast.FunctionDef):
                    if sys.version_info >= (3, 8):
                        end_line = n.end_lineno
                    else:
                        end_line = get_node_end_line(n, file_lines)
                    methods.append(
                        {
                            "name": n.name,
                            "start_line": n.lineno,
                            "end_line": end_line,
                            "text": file_lines[
                                n.lineno - 1 : end_line
                            ] if level == LEVEL_TEXT else None,
                        }
                    )
                    class_methods.add(n.name)
            if sys.version_info >= (3, 8):
                class_end_line = node.end_lineno
            else:
                class_end_line = get_node_end_line(node, file_lines)
            class_info.append(
                {
                    "name": node.name,
                    "start_line": node.lineno,
                    "end_line": class_end_line,
                    "text": file_lines[
                        node.lineno - 1 : class_end_line
                    ] if level == LEVEL_TEXT else None,
                    "methods": methods,
                }
            )
        elif isinstance(node, ast.FunctionDef) and not isinstance(
            node, ast.AsyncFunctionDef
        ):
            if node.name not in class_methods:
                if sys.version_info >= (3, 8):
                    func_end_line = node.end_lineno
                else:
                    func_end_line = get_node_end_line(node, file_lines)
                function_names.append(
                    {
                        "name": node.name,
                        "start_line": node.lineno,
                        "end_line": func_end_line,
                        "text": file_lines[
                            node.lineno - 1 : func_end_line
                        ] if level == LEVEL_TEXT else None,
                    }
                )

    return class_info, function_names, file_lines if level == LEVEL_TEXT else None

def create_structure(directory_path: str, level: str, python_only: bool = True, gitignore: bool = True, depth: int = 2) -> dict:
    """Create the structure of the repository directory by parsing Python files.
    :param directory_path: Path to the repository directory.
    :param level: Level of the structure to create.
    :param python_only: Whether to only include Python/Markdown/RST files.
    :param gitignore: Whether to respect .gitignore patterns.
    :param depth: Maximum directory depth to traverse (0 = only root level files).
    :return: A dictionary representing the structure.
    """
    structure = {}

    # Parse gitignore patterns if enabled
    gitignore_patterns = []
    if gitignore:
        gitignore_patterns = parse_gitignore(directory_path)
    gitignore_patterns = gitignore_patterns + [".git"]

    # Define allowed extensions for python_only mode
    allowed_extensions = {'.py', '.md', '.rst', '.txt'} if python_only else None

    for root, dirs, files in os.walk(directory_path):
        # Calculate current depth relative to directory_path
        relative_root = os.path.relpath(root, directory_path)
        if relative_root == '.':
            current_depth = 0
        else:
            current_depth = len(relative_root.split(os.sep))

        # Skip if we've exceeded the depth limit
        if current_depth >= depth:
            dirs.clear()  # Don't recurse further
            continue
        # Skip directories that should be ignored
        if gitignore and gitignore_patterns:
            if should_ignore_path(root, gitignore_patterns, directory_path):
                dirs.clear()  # Don't recurse into ignored directories
                continue
            # Filter out ignored subdirectories
            dirs[:] = [d for d in dirs if not should_ignore_path(os.path.join(root, d), gitignore_patterns, directory_path)]

        curr_struct = structure
        for part in relative_root.split(os.sep):
            if part not in curr_struct:
                curr_struct[part] = {}
            curr_struct = curr_struct[part]

        # At depth boundary, add subdirectories as leaf nodes with "/" suffix
        if current_depth == depth - 1:
            for d in dirs:
                curr_struct[d + "/"] = {}
            dirs.clear()

        for file_name in files:
            file_path = os.path.join(root, file_name)
            
            # Skip files that should be ignored by gitignore
            if gitignore and gitignore_patterns:
                if should_ignore_path(file_path, gitignore_patterns, directory_path):
                    continue
            
            # Filter by file extension if python_only is enabled
            if python_only and allowed_extensions:
                file_ext = os.path.splitext(file_name)[1].lower()
                if file_ext not in allowed_extensions:
                    continue
            
            # Parse Python files for detailed structure
            if file_name.endswith(".py") and level != LEVEL_FILE:
                class_info, function_names, file_lines = parse_python_file(file_path, level=level)
                curr_struct[file_name] = {
                    "classes": class_info,
                    "functions": function_names,
                    "text": file_lines,
                }
            else:
                curr_struct[file_name] = None

    return structure

if __name__ == "__main__":
    args = get_args()
    # checkout_commit(args.repo_path, args.commit_id)
    structure = create_structure(args.repo_path, args.level, args.python_only, args.gitignore, args.depth)
    tree_output = print_structure(structure, args.level)
    print(DESCRIMINATOR)
    if args.json:
        print(json.dumps(structure, indent=4))
    else:
        print(tree_output)