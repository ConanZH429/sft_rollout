import os
from pathlib import Path
from tree_sitter import Language, Parser

from typing import Dict, List

# ==================== DIRECTORY STRUCTURE PARSER ====================

def parse_repo_dir_structure(repo_path: Path | str) -> Dict[str, Dict[str, List[str]]]:
    repo_structure = {}
    for root, dirs, files in os.walk(str(repo_path)):
        root_relative = Path(root).relative_to(repo_path)
        repo_structure[str(root_relative)] = {
            "dirs": [str(Path(f"{root}/{dir}").relative_to(repo_path)) for dir in dirs],
            "files": [str(Path(f"{root}/{file}").relative_to(repo_path).with_suffix('')) for file in files],
        }
    return repo_structure

# ==================== AST PARSER ====================
def get_ast_parser(language: str) -> Parser:
    if language == "python":
        import tree_sitter_python as tspython
        PY_LANGUAGE = Language(tspython.language())
        parser = Parser(PY_LANGUAGE)
    elif language == "java":
        import tree_sitter_java as tsjava
        JAVA_LANGUAGE = Language(tsjava.language())
        parser = Parser(JAVA_LANGUAGE)
    elif language == "cpp":
        import tree_sitter_cpp as tscpp
        CPP_LANGUAGE = Language(tscpp.language())
        parser = Parser(CPP_LANGUAGE)
    elif language == "c":
        import tree_sitter_c as tsc
        C_LANGUAGE = Language(tsc.language())
        parser = Parser(C_LANGUAGE)
    elif language == "csharp":
        import tree_sitter_c_sharp as tscsharp
        CSHARP_LANGUAGE = Language(tscsharp.language())
        parser = Parser(CSHARP_LANGUAGE)
    elif language == "go":
        import tree_sitter_go as tsgo
        GO_LANGUAGE = Language(tsgo.language())
        parser = Parser(GO_LANGUAGE)
    elif language == "rust":
        import tree_sitter_rust as tsrust
        RUST_LANGUAGE = Language(tsrust.language())
        parser = Parser(RUST_LANGUAGE)
    elif language == "typescript":
        import tree_sitter_typescript as tstypescript
        TYPESCRIPT_LANGUAGE = Language(tstypescript.language())
        parser = Parser(TYPESCRIPT_LANGUAGE)
    elif language == "javascript":
        import tree_sitter_javascript as tsjavascript
        JAVASCRIPT_LANGUAGE = Language(tsjavascript.language())
        parser = Parser(JAVASCRIPT_LANGUAGE)
    else:
        raise ValueError(f"Unsupported language: {language}")
    return parser

def parse_python_file_import(repo_root: Path, file_path: Path, parser: Parser) -> List[str]:
    """
    提取所有import语句，返回该文件所有import语句中，import文件相对repo目录的相对路径列表
    """
    with open(file_path, "r", encoding="utf-8") as f:
        code = f.read()
    tree = parser.parse(bytes(code, "utf-8"))
    root_node = tree.root_node

    imports = []

    def extract_imports(node):
        if node.type == "import_from_statement":
            # 处理 from module import name
            module_node = node.child_by_field_name("module_name")
            if module_node:
                module_path = code[module_node.start_byte:module_node.end_byte].replace(".", "/")
                # 转换为repo相对路径（简化处理，实际需结合sys.path）
                imports.append(f"{module_path}.py")
        elif node.type == "import_statement":
            # 处理 import module
            for name_node in node.child_by_field_name("name").children:
                if name_node.type == "dotted_name":
                    module_path = code[name_node.start_byte:name_node.end_byte].replace(".", "/")
                    imports.append(f"{module_path}.py")
        for child in node.children:
            extract_imports(child)
    
    extract_imports(root_node)
    return imports

if __name__ == "__main__":
    repo_structure = parse_repo_dir_structure(Path("/data/zhouhang/repos/numpy"))
    print