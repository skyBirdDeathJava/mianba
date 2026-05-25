#!/bin/bash
# ============================================
# 面吧 (Mianba) 代码快速回滚脚本
# 适用于排除了 venv 的备份包
# ============================================

BACKUP_DIR="/var/backups/mianbar"
CODE_DIR="/var/www/mianbar"
SERVICE_NAME="mianbar"
VENV_DIR="$CODE_DIR/venv"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "=========================================="
echo "  面吧 (Mianba) 代码回滚脚本"
echo "=========================================="

echo -e "${YELLOW}可用的备份文件：${NC}"
ls -lht $BACKUP_DIR/*.tar.gz 2>/dev/null | head -10

if [ $? -ne 0 ]; then
    echo -e "${RED}错误: 没有找到备份文件${NC}"
    exit 1
fi

echo ""
read -p "请输入要恢复的备份文件名: " BACKUP_FILE

if [ ! -f "$BACKUP_DIR/$BACKUP_FILE" ]; then
    echo -e "${RED}错误: 备份文件不存在${NC}"
    exit 1
fi

read -p "确定回滚到 $BACKUP_FILE ？(yes/no): " confirm
if [ "$confirm" != "yes" ]; then
    echo -e "${YELLOW}已取消${NC}"
    exit 0
fi

echo -e "${YELLOW}停止服务...${NC}"
sudo systemctl stop $SERVICE_NAME

CURRENT_BACKUP="/var/backups/mianbar/before_rollback_$(date +%Y%m%d_%H%M%S)"
if [ -d "$CODE_DIR" ]; then
    echo -e "${YELLOW}备份当前代码到 $CURRENT_BACKUP ...${NC}"
    sudo mv $CODE_DIR $CURRENT_BACKUP
fi

echo -e "${YELLOW}恢复代码...${NC}"
sudo mkdir -p $CODE_DIR
sudo tar -xzf "$BACKUP_DIR/$BACKUP_FILE" -C /var/www

echo -e "${YELLOW}创建必要的临时目录...${NC}"
sudo mkdir -p $CODE_DIR/backend/temp $CODE_DIR/backend/temp_audio
sudo chmod 755 $CODE_DIR/backend/temp $CODE_DIR/backend/temp_audio

if [ ! -d "$VENV_DIR" ]; then
    echo -e "${YELLOW}重建 Python 虚拟环境...${NC}"
    cd $CODE_DIR
    sudo python3 -m venv venv
    sudo $CODE_DIR/venv/bin/pip install --upgrade pip
    sudo $CODE_DIR/venv/bin/pip install -r $CODE_DIR/backend/requirements.txt
    sudo $CODE_DIR/venv/bin/pip install uvicorn
    echo -e "${GREEN}虚拟环境重建完成${NC}"
else
    echo -e "${GREEN}虚拟环境已存在，跳过重建${NC}"
fi

echo -e "${YELLOW}重启服务...${NC}"
sudo systemctl start $SERVICE_NAME

sleep 3

if systemctl is-active --quiet $SERVICE_NAME; then
    echo -e "${GREEN}服务运行正常${NC}"
else
    echo -e "${RED}服务启动失败，日志如下：${NC}"
    sudo journalctl -u $SERVICE_NAME -n 30 --no-pager
fi

echo ""
echo -e "${GREEN}回滚完成${NC}"
echo -e "当前代码已恢复到: $BACKUP_FILE"
echo -e "回滚前的代码备份在: $CURRENT_BACKUP"
echo -e "${YELLOW}重要: 如果回滚后上传失败，请检查 temp/ 和 temp_audio/ 目录是否存在${NC}"
