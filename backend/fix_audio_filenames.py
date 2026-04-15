#!/usr/bin/env python3
"""
修复数据库中的录音文件名，将它们改回原始的录音文件名
"""
import os
import sys
import json

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import DB_PATH
from tinydb import TinyDB, Query

def fix_audio_filenames():
    """修复 interview_records 表中的 audio_filename"""
    print("=" * 80)
    print("开始修复录音文件名...")
    print("=" * 80)
    
    # 直接打开数据库文件，指定编码
    db = TinyDB(DB_PATH, indent=2, ensure_ascii=False, encoding='utf-8')
    
    try:
        records = db.table("interview_records")
        all_records = records.all()
        
        print(f"找到 {len(all_records)} 条面试记录")
        
        fixed_count = 0
        
        for record in all_records:
            audio_filename = record.get("audio_filename", "")
            
            # 检查文件名是否包含时间戳和user_id的格式
            # 格式类似: 031343_user_skybird_4月1日_下午4点58分Part001.mp3
            if "_user_" in audio_filename:
                print(f"\n处理记录: {record['record_id']}")
                print(f"  原始文件名: {audio_filename}")
                
                # 提取user后面的部分
                # 格式: {timestamp}_{user_id}_{original_filename}
                # 或者: {timestamp}_{user_id}_{original_name}.{ext}
                parts = audio_filename.split("_user_", 1)
                if len(parts) == 2:
                    # 第一部分是时间戳，第二部分是 user_id_original_filename
                    user_part = parts[1]
                    # 再分割 user_id_original_filename
                    # 找到第一个 '_' 之后就是原始文件名
                    if "_" in user_part:
                        user_id, original_part = user_part.split("_", 1)
                        print(f"  提取到的原始文件名: {original_part}")
                        
                        # 更新数据库
                        records.update(
                            {"audio_filename": original_part},
                            Query().record_id == record["record_id"]
                        )
                        fixed_count += 1
                        print(f"  OK 已更新")
                    else:
                        print(f"  WARNING 无法正确分割: {user_part}")
                else:
                    print(f"  WARNING 格式不正确: {audio_filename}")
        
        print("\n" + "=" * 80)
        print(f"修复完成！共修复了 {fixed_count} 条记录")
        print("=" * 80)
    finally:
        db.close()

if __name__ == "__main__":
    fix_audio_filenames()
