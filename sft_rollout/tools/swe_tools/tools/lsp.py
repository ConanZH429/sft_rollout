#!/usr/bin/env python3
"""
Jedi-based code intelligence tool for SWE agents.
Output is JSON for easy LLM parsing.
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import jedi
except ImportError:
    print(json.dumps({"error": "jedi not installed. Run: pip install jedi"}))
    sys.exit(1)


def create_script(file_path: str) -> jedi.Script:
    """Create a Jedi Script object from a file."""
    path = Path(file_path).resolve()
    source = path.read_text()
    return jedi.Script(source, path=path)


def find_column(file_path: str, line: int, symbol: str, occurrence: int = 1) -> tuple[int | None, int]:
    """
    Find the column of a symbol on a given line.
    Returns (column, total_occurrences) or (None, 0) if not found.
    """
    path = Path(file_path).resolve()
    lines = path.read_text().splitlines()
    
    if line < 1 or line > len(lines):
        return None, 0
    
    line_text = lines[line - 1]
    
    # Find all occurrences of the symbol as a whole word
    pattern = r'\b' + re.escape(symbol) + r'\b'
    matches = list(re.finditer(pattern, line_text))
    
    if not matches:
        return None, 0
    
    total = len(matches)
    
    if occurrence < 1 or occurrence > total:
        return None, total
    
    return matches[occurrence - 1].start(), total


def go_to_definition(args) -> dict:
    """Find where a symbol is defined."""
    column, total = find_column(args.file, args.line, args.symbol, args.occurrence)
    
    if column is None:
        if total == 0:
            return {"found": False, "error": f"symbol '{args.symbol}' not found on line {args.line}"}
        else:
            return {"found": False, "error": f"occurrence {args.occurrence} out of range (line has {total})"}
    
    script = create_script(args.file)
    definitions = script.goto(args.line, column)
    
    if not definitions:
        return {"found": False, "definitions": []}
    
    results = []
    for d in definitions:
        results.append({
            "name": d.name,
            "module_path": str(d.module_path) if d.module_path else None,
            "line": d.line,
            "column": d.column,
            "type": d.type,
            "full_name": d.full_name,
        })
    
    return {"found": True, "definitions": results}


def find_references(args) -> dict:
    """Find all references to a symbol."""
    column, total = find_column(args.file, args.line, args.symbol, args.occurrence)
    
    if column is None:
        if total == 0:
            return {"found": False, "error": f"symbol '{args.symbol}' not found on line {args.line}"}
        else:
            return {"found": False, "error": f"occurrence {args.occurrence} out of range (line has {total})"}
    
    script = create_script(args.file)
    refs = script.get_references(args.line, column, include_builtins=False)
    
    if not refs:
        return {"found": False, "references": []}
    
    results = []
    for r in refs:
        results.append({
            "name": r.name,
            "module_path": str(r.module_path) if r.module_path else None,
            "line": r.line,
            "column": r.column,
            "type": r.type,
            "is_definition": r.is_definition(),
        })
    
    return {"found": True, "count": len(results), "references": results}


def hover(args) -> dict:
    """Get hover information (type, docstring) for a symbol."""
    column, total = find_column(args.file, args.line, args.symbol, args.occurrence)
    
    if column is None:
        if total == 0:
            return {"found": False, "error": f"symbol '{args.symbol}' not found on line {args.line}"}
        else:
            return {"found": False, "error": f"occurrence {args.occurrence} out of range (line has {total})"}
    
    script = create_script(args.file)
    names = script.infer(args.line, column)
    
    if not names:
        return {"found": False}
    
    name = names[0]
    signatures = script.get_signatures(args.line, column)
    sig_strs = [str(s) for s in signatures] if signatures else []
    
    return {
        "found": True,
        "name": name.name,
        "type": name.type,
        "full_name": name.full_name,
        "module_name": name.module_name,
        "docstring": name.docstring(raw=False),
        "signatures": sig_strs,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Jedi-based code intelligence tool. Output is JSON.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common_args(subparser):
        subparser.add_argument("file", help="Path to Python file")
        subparser.add_argument("line", type=int, help="Line number (1-indexed)")
        subparser.add_argument("symbol", help="Symbol name to look up on that line")
        subparser.add_argument("-n", "--occurrence", type=int, default=1,
                               help="Which occurrence on the line (1-indexed, default: 1)")

    # definition subcommand
    p_def = subparsers.add_parser("definition", help="Go to symbol definition")
    add_common_args(p_def)
    p_def.set_defaults(func=go_to_definition)

    # references subcommand
    p_ref = subparsers.add_parser("references", help="Find all references to symbol")
    add_common_args(p_ref)
    p_ref.set_defaults(func=find_references)

    # hover subcommand
    p_hover = subparsers.add_parser("hover", help="Get type and docstring info")
    add_common_args(p_hover)
    p_hover.set_defaults(func=hover)

    args = parser.parse_args()

    if not Path(args.file).exists():
        print(json.dumps({"error": f"file not found: {args.file}"}))
        sys.exit(1)

    try:
        result = args.func(args)
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(json.dumps({"error": str(e), "type": type(e).__name__}))
        sys.exit(1)


if __name__ == "__main__":
    main()