#!/bin/bash
# ============================================
# Test script for SWE tools
# docker run -it -v /scratch/frid/tools:/tools 2c2c4a8a84bd bash
# export PATH=/tools:$PATH
# ============================================

TOOLS_PATH="${TOOLS_PATH:-/Users/fridfu/Downloads/Happy_Work_Place/swe_tools/tools}"
TMP_DIR="${TOOLS_PATH}/tmp"

# Create tmp directory for write/edit tests
mkdir -p "${TMP_DIR}"

echo "============================================"
echo "EXECUTE_BASH TOOL TESTS"
echo "============================================"
${TOOLS_PATH}/execute_bash --command "ls ${TOOLS_PATH}" --description "List tools directory"
${TOOLS_PATH}/execute_bash --command "echo hello" --timeout 10 --description "Echo hello"

echo ""
echo "============================================"
echo "SUBMIT TOOL TESTS"
echo "============================================"
python ${TOOLS_PATH}/submit.py --message "Test submission message"

echo ""
echo "============================================"
echo "ERROR_FEEDBACK TOOL TESTS"
echo "============================================"
python ${TOOLS_PATH}/error_feedback.py --message "This is a test error message"

echo ""
echo "============================================"
echo "GLOB TOOL TESTS"
echo "============================================"
${TOOLS_PATH}/glob --pattern "*.py"
${TOOLS_PATH}/glob --pattern "*.py" --path ${TOOLS_PATH}
${TOOLS_PATH}/glob --pattern "*.sh"

echo ""
echo "============================================"
echo "LIST_FILES TOOL TESTS"
echo "============================================"
${TOOLS_PATH}/list_files --path ${TOOLS_PATH}
${TOOLS_PATH}/list_files --path ${TOOLS_PATH} --ignore "*.py"

echo ""
echo "============================================"
echo "RIPGREP_SEARCH TOOL TESTS"
echo "============================================"
${TOOLS_PATH}/ripgrep_search --pattern "def main"
${TOOLS_PATH}/ripgrep_search --pattern "def main" --path ${TOOLS_PATH}
${TOOLS_PATH}/ripgrep_search --pattern "def main" --path ${TOOLS_PATH} --head_limit 5
${TOOLS_PATH}/ripgrep_search --pattern "def main" --path ${TOOLS_PATH} --output_mode content -n
${TOOLS_PATH}/ripgrep_search --pattern "def main" --path ${TOOLS_PATH} --output_mode content -n -A 2
${TOOLS_PATH}/ripgrep_search --pattern "def main" --path ${TOOLS_PATH} --output_mode content -n -B 2
${TOOLS_PATH}/ripgrep_search --pattern "def main" --path ${TOOLS_PATH} --output_mode content -n -C 2
${TOOLS_PATH}/ripgrep_search --pattern "argparse" --path ${TOOLS_PATH} --type py --output_mode count
${TOOLS_PATH}/ripgrep_search --pattern "ARGPARSE" --path ${TOOLS_PATH} -i

echo ""
echo "============================================"
echo "GREP_SEARCH TOOL TESTS"
echo "============================================"
${TOOLS_PATH}/grep_search --pattern "def main"
${TOOLS_PATH}/grep_search --pattern "def main" --path ${TOOLS_PATH}
${TOOLS_PATH}/grep_search --pattern "def main" --path ${TOOLS_PATH} --include "*.py"

echo ""
echo "============================================"
echo "GET_REPO_STRUCTURE TOOL TESTS"
echo "============================================"
python ${TOOLS_PATH}/get_repo_structure.py --repo_path ${TOOLS_PATH}
python ${TOOLS_PATH}/get_repo_structure.py --repo_path ${TOOLS_PATH} --python_only True
python ${TOOLS_PATH}/get_repo_structure.py --repo_path ${TOOLS_PATH} --python_only False
python ${TOOLS_PATH}/get_repo_structure.py --repo_path ${TOOLS_PATH} --depth 1
python ${TOOLS_PATH}/get_repo_structure.py --repo_path ${TOOLS_PATH} --json True

echo ""
echo "============================================"
echo "READ TOOL TESTS"
echo "============================================"
python ${TOOLS_PATH}/read.py --path ${TOOLS_PATH}/submit.py
python ${TOOLS_PATH}/read.py --path ${TOOLS_PATH}/submit.py --view_range "[1,10]"
python ${TOOLS_PATH}/read.py --path ${TOOLS_PATH}/read.py --concise True

echo ""
echo "============================================"
echo "WRITE TOOL TESTS"
echo "============================================"
python ${TOOLS_PATH}/write.py --path ${TMP_DIR}/test_file.txt --content "Hello, this is a test file."
python ${TOOLS_PATH}/read.py --path ${TMP_DIR}/test_file.txt

echo ""
echo "============================================"
echo "EDIT TOOL TESTS"
echo "============================================"
# First create a file to edit
python ${TOOLS_PATH}/write.py --path ${TMP_DIR}/edit_test.py --content "def hello():
    print('hello')

def world():
    print('world')
"
# Then edit it
python ${TOOLS_PATH}/edit.py --path ${TMP_DIR}/edit_test.py --old_str "print('hello')" --new_str "print('Hello, World!')"
python ${TOOLS_PATH}/read.py --path ${TMP_DIR}/edit_test.py
# Test with linting enabled
python ${TOOLS_PATH}/edit.py --path ${TMP_DIR}/edit_test.py --old_str "print('world')" --new_str "print('WORLD')" --enable_linting True
python ${TOOLS_PATH}/read.py --path ${TMP_DIR}/edit_test.py

echo ""
echo "============================================"
echo "LSP TOOL TESTS"
echo "============================================"
# Create a Python file for LSP testing
python ${TOOLS_PATH}/write.py --path ${TMP_DIR}/lsp_test.py --content "class MyClass:
    def my_method(self):
        return 42

def my_function():
    obj = MyClass()
    return obj.my_method()

result = my_function()
"
python ${TOOLS_PATH}/lsp.py definition ${TMP_DIR}/lsp_test.py 6 MyClass
python ${TOOLS_PATH}/lsp.py references ${TMP_DIR}/lsp_test.py 1 MyClass
python ${TOOLS_PATH}/lsp.py hover ${TMP_DIR}/lsp_test.py 5 my_function

echo ""
echo "============================================"
echo "CLEANUP"
echo "============================================"
rm -rf "${TMP_DIR}"
echo "Cleaned up ${TMP_DIR}"

echo ""
echo "============================================"
echo "ALL TESTS COMPLETED"
echo "============================================"
