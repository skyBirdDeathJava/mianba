#!/bin/bash
# ============================================
# 面吧 (Mianba) 自动备份脚本
# 每天凌晨执行，保留最近7天的备份
# ============================================

BACKUP_DIR="/var/backups/mianbar"
CODE_DIR="/var/www/mianbar"
RETENTION_DAYS=7

mkdir -p $BACKUP_DIR

BACKUP_FILE="$BACKUP_DIR/mianbar_$(date +%Y%m%d_%H%M%S).tar.gz"

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 开始备份代码..."

sudo tar -czf $BACKUP_FILE \
  --exclude='venv' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='*.log' \
  -C /var/www mianbar

if [ $? -eq 0 ]; then
    FILE_SIZE=$(ls -lh $BACKUP_FILE | awk '{print $5}')
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 备份成功: $BACKUP_FILE (大小: $FILE_SIZE)"
    find $BACKUP_DIR -name "mianbar_*.tar.gz" -mtime +$RETENTION_DAYS -delete
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 已清理超过 ${RETENTION_DAYS} 天的旧备份"
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 备份失败！"
    exit 1
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 备份任务完成"
