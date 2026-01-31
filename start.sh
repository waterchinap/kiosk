#!/bin/bash

# 内网信息展示机启动脚本

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 切换到项目目录
cd "$SCRIPT_DIR"

# 使用uv运行项目
echo "启动内网信息展示机..."
echo "项目目录: $SCRIPT_DIR"
echo "配置文件: $SCRIPT_DIR/config.yaml"

# 运行应用
exec uv run python main.py