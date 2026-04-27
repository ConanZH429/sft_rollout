#!/bin/bash

while true; do

# 定义目标目录（注意：你脚本里写的是/temp，但报错文件在/tmp，需确认实际目录）
TARGET_DIR="/tmp"

# 检查目标目录是否存在
if [ ! -d "$TARGET_DIR" ]; then
    echo "错误：目录 $TARGET_DIR 不存在！"
    exit 1
fi

# 遍历目标目录下所有.so文件（仅普通文件）
find "$TARGET_DIR" -maxdepth 1 -type f -name "*.so" | while read -r SO_FILE; do
    [ -z "$SO_FILE" ] && continue

    # 检查文件是否被占用
    if ! lsof -w -F n "$SO_FILE" > /dev/null 2>&1; then
        echo "文件 $SO_FILE 未被占用，准备删除..."
        
        # 步骤1：移除immutable特殊属性（root权限）
        sudo chattr -i "$SO_FILE" > /dev/null 2>&1
        
        # 步骤2：强制删除（用sudo确保最高权限）
        sudo rm -f "$SO_FILE"
        
        # 检查删除结果
        if [ -f "$SO_FILE" ]; then
            echo "失败：仍无法删除 $SO_FILE（可能被SELinux保护或文件系统只读）"
        else
            echo "成功删除：$SO_FILE"
        fi
    else
        echo "文件 $SO_FILE 正在被占用，跳过删除"
    fi
done

echo "遍历并清理未被占用的.so文件完成！"

sleep 60

done