#!/bin/bash
# ============================================
# 面吧 (Mianba) 数据库快速回滚/恢复脚本
# 支持从本地备份或OSS备份恢复
# ============================================

DB_USER="mianbar_user"
DB_PASSWORD="Mianbar@186500"
DB_NAME="mianba"
LOCAL_BACKUP_DIR="/root/db_backups"
OSS_BUCKET="mianbar-audio-hk"
OSS_ENDPOINT="oss-cn-hongkong.aliyuncs.com"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo ""
echo "=========================================="
echo "  面吧 (Mianba) 数据库恢复脚本"
echo "=========================================="
echo ""

# 确认用户意图
read -p "⚠️  此操作将覆盖当前数据库 [${DB_NAME}] 的全部数据，确定继续？(yes/no): " confirm
if [ "$confirm" != "yes" ]; then
    echo -e "${YELLOW}已取消${NC}"
    exit 0
fi

echo ""
echo "请选择备份来源："
echo "  1) 本地备份 (/root/db_backups/)"
echo "  2) OSS远程备份"
read -p "请输入选项 (1 或 2): " source_choice

BACKUP_FILE=""

if [ "$source_choice" == "1" ]; then
    # ========== 本地备份 ==========
    echo ""
    echo -e "${CYAN}可用的本地备份文件：${NC}"
    echo "----------------------------------------"
    ls -lh $LOCAL_BACKUP_DIR/*.sql 2>/dev/null | awk '{print NR")", $NF, "("$5", "$6" "$7" "$8")"}'
    echo "----------------------------------------"
    
    count=$(ls $LOCAL_BACKUP_DIR/*.sql 2>/dev/null | wc -l)
    if [ $count -eq 0 ]; then
        echo -e "${RED}错误: 本地没有找到备份文件${NC}"
        exit 1
    fi
    
    echo ""
    read -p "请输入要恢复的文件序号 (1-$count): " file_num
    BACKUP_FILE=$(ls $LOCAL_BACKUP_DIR/*.sql 2>/dev/null | sed -n "${file_num}p")
    
    if [ -z "$BACKUP_FILE" ]; then
        echo -e "${RED}错误: 无效的序号${NC}"
        exit 1
    fi

elif [ "$source_choice" == "2" ]; then
    # ========== OSS远程备份 ==========
    if ! command -v ossutil &> /dev/null; then
        echo -e "${YELLOW}正在安装 ossutil ...${NC}"
        wget -q http://gosspublic.alicdn.com/ossutil/1.7.18/ossutil64 -O /usr/local/bin/ossutil
        chmod +x /usr/local/bin/ossutil
    fi
    
    # 确保ossutil已配置
    if [ ! -f /root/.ossutilconfig ]; then
        echo -e "${RED}错误: ossutil未配置，请先配置或使用本地备份${NC}"
        exit 1
    fi
    
    echo ""
    echo -e "${CYAN}正在从OSS拉取备份列表...${NC}"
    echo "----------------------------------------"
    ossutil ls oss://$OSS_BUCKET/backup/ 2>/dev/null | grep "\.sql" | awk '{print NR")", $NF, "("$1" "$2")"}'
    echo "----------------------------------------"
    
    count=$(ossutil ls oss://$OSS_BUCKET/backup/ 2>/dev/null | grep "\.sql" | wc -l)
    if [ $count -eq 0 ]; then
        echo -e "${RED}错误: OSS上没有找到备份文件${NC}"
        exit 1
    fi
    
    echo ""
    read -p "请输入要恢复的文件序号 (1-$count): " file_num
    
    OSS_PATH=$(ossutil ls oss://$OSS_BUCKET/backup/ 2>/dev/null | grep "\.sql" | sed -n "${file_num}p" | awk '{print $NF}')
    
    if [ -z "$OSS_PATH" ]; then
        echo -e "${RED}错误: 无效的序号${NC}"
        exit 1
    fi
    
    echo -e "${YELLOW}正在从OSS下载 $OSS_PATH ...${NC}"
    ossutil cp $OSS_PATH $LOCAL_BACKUP_DIR/ --force >> /var/log/db_backup.log 2>&1
    
    if [ $? -ne 0 ]; then
        echo -e "${RED}错误: OSS下载失败${NC}"
        exit 1
    fi
    
    BACKUP_FILE="$LOCAL_BACKUP_DIR/$(basename $OSS_PATH)"
    echo -e "${GREEN}下载成功: $BACKUP_FILE${NC}"

else
    echo -e "${RED}错误: 无效的选项${NC}"
    exit 1
fi

echo ""
echo -e "即将恢复的备份文件: ${CYAN}$BACKUP_FILE${NC}"
BACKUP_SIZE=$(ls -lh "$BACKUP_FILE" | awk '{print $5}')
echo -e "备份大小: ${CYAN}$BACKUP_SIZE${NC}"

echo ""
read -p "确认恢复? (yes/no): " final_confirm
if [ "$final_confirm" != "yes" ]; then
    echo -e "${YELLOW}已取消${NC}"
    exit 0
fi

# ========== 备份当前数据库（以防万一） ==========
PRE_BACKUP="$LOCAL_BACKUP_DIR/${DB_NAME}_pre_restore_$(date +%Y%m%d_%H%M%S).sql"
echo ""
echo -e "${YELLOW}正在备份当前数据库（以防万一）...${NC}"
if mysqldump -u$DB_USER -p$DB_PASSWORD $DB_NAME > $PRE_BACKUP 2>/dev/null; then
    echo -e "${GREEN}当前数据库已备份到: $PRE_BACKUP${NC}"
else
    echo -e "${RED}警告: 当前数据库备份失败，继续恢复操作...${NC}"
fi

# ========== 恢复数据库 ==========
echo ""
echo -e "${YELLOW}正在恢复数据库 $DB_NAME ...${NC}"

mysql -u$DB_USER -p$DB_PASSWORD $DB_NAME < $BACKUP_FILE 2>/dev/null

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ 数据库恢复成功!${NC}"
    
    # 验证
    echo ""
    echo -e "${YELLOW}验证恢复结果...${NC}"
    TABLE_COUNT=$(mysql -u$DB_USER -p$DB_PASSWORD -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$DB_NAME'" 2>/dev/null | tail -1)
    echo -e "数据表数量: ${CYAN}$TABLE_COUNT${NC}"
    
    echo ""
    echo -e "${GREEN}=========================================="
    echo "  恢复完成"
    echo "=========================================="
    echo -e "恢复的备份: ${CYAN}$BACKUP_FILE${NC}"
    echo -e "恢复前的备份: ${CYAN}$PRE_BACKUP${NC}"
    echo -e "${YELLOW}如果发现恢复有误，可用恢复前的备份重新恢复${NC}"
    echo ""
else
    echo -e "${RED}❌ 数据库恢复失败！${NC}"
    echo "请检查备份文件是否损坏"
    
    # 尝试用恢复前备份还原
    if [ -f "$PRE_BACKUP" ]; then
        echo ""
        echo -e "${YELLOW}正在尝试恢复至操作前的状态...${NC}"
        mysql -u$DB_USER -p$DB_PASSWORD $DB_NAME < $PRE_BACKUP 2>/dev/null
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}已恢复至操作前的状态${NC}"
        fi
    fi
    exit 1
fi