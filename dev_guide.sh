#!/bin/bash

# =================================================================
# PDF Generator - 启动与测试全能脚本
# =================================================================

# 颜色定义
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

PORT=8000
PYTHON_EXEC=".venv/bin/python"

function show_help() {
    echo -e "${BLUE}PDF Generator 控制脚本使用说明:${NC}"
    echo "-------------------------------------------------"
    echo -e "用法: ${GREEN}./dev_guide.sh [command]${NC}"
    echo ""
    echo "可用命令:"
    echo -e "  ${YELLOW}run${NC}      - 在前台运行开发服务器 (支持实时重载)"
    echo -e "  ${YELLOW}start${NC}    - 在后台启动生产服务器 (nohup)"
    echo -e "  ${YELLOW}stop${NC}     - 停止正在运行的 Uvicorn 服务"
    echo -e "  ${YELLOW}status${NC}   - 检查服务运行状态"
    echo -e "  ${YELLOW}test${NC}     - 运行基础生成接口测试"
    echo -e "  ${YELLOW}test_group${NC} - 运行团队调研报告接口测试"
    echo -e "  ${YELLOW}logs${NC}     - 查看日志内容"
    echo "-------------------------------------------------"
}

function check_status() {
    PID=$(pgrep -f "uvicorn app.main:app")
    if [ -n "$PID" ]; then
        echo -e "${GREEN}● 服务正在运行${NC} (PID: $PID, 端口: $PORT)"
        return 0
    else
        echo -e "${RED}○ 服务未运行${NC}"
        return 1
    fi
}

function run_dev() {
    echo -e "${BLUE}正在前台启动开发服务器...${NC}"
    $PYTHON_EXEC -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --reload
}

function start_bg() {
    if check_status > /dev/null; then
        echo -e "${YELLOW}服务已在运行中。${NC}"
        return
    fi
    echo -e "${BLUE}正在后台启动服务...${NC}"
    nohup $PYTHON_EXEC -m uvicorn app.main:app --host 0.0.0.0 --port $PORT > log.txt 2>&1 &
    sleep 2
    check_status
}

function stop_service() {
    PID=$(pgrep -f "uvicorn app.main:app")
    if [ -n "$PID" ]; then
        echo -e "${BLUE}正在停止服务 (PID: $PID)...${NC}"
        kill $PID
        echo -e "${GREEN}服务已停止。${NC}"
    else
        echo -e "${YELLOW}没有发现正在运行的服务。${NC}"
    fi
}

function run_test() {
    echo -e "${BLUE}执行基础生成接口测试...${NC}"
    curl -X POST "http://localhost:$PORT/generate" \
      -H "Content-Type: application/json" \
      -d '{
        "title": "测试报告",
        "name": "测试用户",
        "scores": [{"label": "综合得分", "score": 90}]
      }'
    echo -e "\n"
}

function run_test_group() {
    echo -e "${BLUE}执行团队调研报告接口测试...${NC}"
    curl -X POST "http://localhost:$PORT/generate_group_study_report" \
      -H "Content-Type: application/json" \
      -d '{
        "user_ids": "2c6f0841e492, 26618c8dc128, 88f76b9aa172"
      }'
    echo -e "\n"
}

case "$1" in
    run)
        run_dev
        ;;
    start)
        start_bg
        ;;
    stop)
        stop_service
        ;;
    status)
        check_status
        ;;
    test)
        run_test
        ;;
    test_group)
        run_test_group
        ;;
    logs)
        tail -f log.txt
        ;;
    *)
        show_help
        ;;
esac
