import json
import pymysql
import sys
import os
from datetime import datetime
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mysql_config import MYSQL_CONFIG


def parse_datetime(dt_str):
    """解析ISO格式的时间字符串"""
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except:
        return None


def migrate_products(cursor, tinydb_data):
    """迁移商品数据"""
    print("迁移 products 表...")
    count = 0
    products = tinydb_data.get("products", {})
    for key, product in products.items():
        try:
            cursor.execute("""
                INSERT INTO products 
                (product_id, name, type, price, times, max_duration, expire_days, 
                 review_times, mock_times, plan_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                name = VALUES(name),
                type = VALUES(type),
                price = VALUES(price),
                times = VALUES(times),
                max_duration = VALUES(max_duration),
                expire_days = VALUES(expire_days),
                review_times = VALUES(review_times),
                mock_times = VALUES(mock_times),
                plan_id = VALUES(plan_id)
            """, (
                product.get("product_id"),
                product.get("name"),
                product.get("type"),
                product.get("price"),
                product.get("times"),
                product.get("max_duration"),
                product.get("expire_days"),
                product.get("review_times"),
                product.get("mock_times"),
                product.get("plan_id")
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移商品 {product.get('product_id')} 失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_membership_plans(cursor, tinydb_data):
    """迁移会员套餐数据"""
    print("迁移 membership_plans 表...")
    count = 0
    plans = tinydb_data.get("membership_plans", {})
    for key, plan in plans.items():
        try:
            cursor.execute("""
                INSERT INTO membership_plans 
                (plan_id, name, duration_days, review_weekly, mock_weekly, max_duration)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                name = VALUES(name),
                duration_days = VALUES(duration_days),
                review_weekly = VALUES(review_weekly),
                mock_weekly = VALUES(mock_weekly),
                max_duration = VALUES(max_duration)
            """, (
                plan.get("plan_id"),
                plan.get("name"),
                plan.get("duration_days"),
                plan.get("review_weekly"),
                plan.get("mock_weekly"),
                plan.get("max_duration")
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移套餐 {plan.get('plan_id')} 失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_users(cursor, tinydb_data):
    """迁移用户数据"""
    print("迁移 users 表...")
    count = 0
    signed_days_data = []
    
    users = tinydb_data.get("users", {})
    for key, user in users.items():
        try:
            last_sign_date = user.get("last_sign_date")
            if not last_sign_date or last_sign_date.strip() == "":
                last_sign_date = None
            
            cursor.execute("""
                INSERT INTO users 
                (user_id, username, password_hash, nickname, avatar, phone, email,
                 membership_type, membership_expire_at, usage_audio_seconds, usage_count,
                 invite_code, invited_by, invite_count, invite_bonus, cocoa_beans, mianbeans,
                 last_sign_date, consecutive_days, pdf_quota, copy_quota, mock_quota,
                 last_login_at, login_count, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                username = VALUES(username),
                password_hash = VALUES(password_hash),
                nickname = VALUES(nickname),
                avatar = VALUES(avatar),
                phone = VALUES(phone),
                email = VALUES(email),
                membership_type = VALUES(membership_type),
                membership_expire_at = VALUES(membership_expire_at),
                usage_audio_seconds = VALUES(usage_audio_seconds),
                usage_count = VALUES(usage_count),
                invite_code = VALUES(invite_code),
                invited_by = VALUES(invited_by),
                invite_count = VALUES(invite_count),
                invite_bonus = VALUES(invite_bonus),
                cocoa_beans = VALUES(cocoa_beans),
                mianbeans = VALUES(mianbeans),
                last_sign_date = VALUES(last_sign_date),
                consecutive_days = VALUES(consecutive_days),
                pdf_quota = VALUES(pdf_quota),
                copy_quota = VALUES(copy_quota),
                mock_quota = VALUES(mock_quota),
                last_login_at = VALUES(last_login_at),
                login_count = VALUES(login_count),
                updated_at = VALUES(updated_at)
            """, (
                user.get("user_id"),
                user.get("username"),
                user.get("password_hash"),
                user.get("nickname"),
                user.get("avatar"),
                user.get("phone"),
                user.get("email"),
                user.get("membership_type"),
                parse_datetime(user.get("membership_expire_at")),
                user.get("usage_audio_seconds", 0),
                user.get("usage_count", 0),
                user.get("invite_code"),
                user.get("invited_by"),
                user.get("invite_count", 0),
                user.get("invite_bonus", 0),
                user.get("cocoa_beans", 0),
                user.get("mianbeans", 0),
                last_sign_date,
                user.get("consecutive_days", 0),
                user.get("pdf_quota", 0),
                user.get("copy_quota", 0),
                user.get("mock_quota", 0),
                parse_datetime(user.get("last_login_at")),
                user.get("login_count", 0),
                parse_datetime(user.get("created_at")),
                parse_datetime(user.get("updated_at"))
            ))
            
            # 保存签到日期用于后续处理
            signed_days = user.get("signed_days", [])
            if signed_days:
                for day in signed_days:
                    if day and day.strip():
                        signed_days_data.append({
                            "user_id": user.get("user_id"),
                            "sign_date": day
                        })
            
            count += 1
        except Exception as e:
            print(f"  警告: 迁移用户 {user.get('user_id')} 失败: {e}")
            import traceback
            traceback.print_exc()
    
    print(f"  完成: {count} 条记录")
    return count, signed_days_data


def migrate_user_signed_days(cursor, signed_days_data):
    """迁移用户签到日期"""
    print("迁移 user_signed_days 表...")
    count = 0
    for item in signed_days_data:
        try:
            cursor.execute("""
                INSERT IGNORE INTO user_signed_days (user_id, sign_date)
                VALUES (%s, %s)
            """, (item["user_id"], item["sign_date"]))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移签到日期失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_user_quota_items(cursor, tinydb_data):
    """迁移用户配额明细"""
    print("迁移 user_quota_items 表...")
    count = 0
    items = tinydb_data.get("user_quota_items", {})
    for key, item in items.items():
        try:
            cursor.execute("""
                INSERT INTO user_quota_items 
                (uuid, user_id, quota_type, source, remaining, expires_at, created_at,
                 order_id, max_duration, level, can_export, no_watermark, copy_allowed,
                 priority, history_keep_months, product_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                quota_type = VALUES(quota_type),
                source = VALUES(source),
                remaining = VALUES(remaining),
                expires_at = VALUES(expires_at),
                order_id = VALUES(order_id),
                max_duration = VALUES(max_duration),
                level = VALUES(level),
                can_export = VALUES(can_export),
                no_watermark = VALUES(no_watermark),
                copy_allowed = VALUES(copy_allowed),
                priority = VALUES(priority),
                history_keep_months = VALUES(history_keep_months),
                product_id = VALUES(product_id)
            """, (
                item.get("id"),
                item.get("user_id"),
                item.get("quota_type"),
                item.get("source"),
                item.get("remaining"),
                parse_datetime(item.get("expires_at")),
                parse_datetime(item.get("created_at")),
                item.get("order_id"),
                item.get("max_duration"),
                item.get("level"),
                item.get("can_export", False),
                item.get("no_watermark", False),
                item.get("copy_allowed", False),
                item.get("priority", False),
                item.get("history_keep_months"),
                item.get("product_id")
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移配额明细失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_orders(cursor, tinydb_data):
    """迁移订单数据"""
    print("迁移 orders 表...")
    count = 0
    orders = tinydb_data.get("orders", {})
    for key, order in orders.items():
        try:
            cursor.execute("""
                INSERT INTO orders 
                (order_id, user_id, product_id, amount, status, payment_method,
                 transaction_id, created_at, updated_at, paid_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                product_id = VALUES(product_id),
                amount = VALUES(amount),
                status = VALUES(status),
                payment_method = VALUES(payment_method),
                transaction_id = VALUES(transaction_id),
                updated_at = VALUES(updated_at),
                paid_at = VALUES(paid_at)
            """, (
                order.get("order_id"),
                order.get("user_id"),
                order.get("product_id"),
                order.get("amount"),
                order.get("status"),
                order.get("payment_method"),
                order.get("transaction_id"),
                parse_datetime(order.get("created_at")),
                parse_datetime(order.get("updated_at")),
                parse_datetime(order.get("paid_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移订单失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_interview_records(cursor, tinydb_data):
    """迁移面试复盘记录"""
    print("迁移 interview_records 表...")
    count = 0
    records = tinydb_data.get("interview_records", {})
    for key, record in records.items():
        try:
            speaker_roles = record.get("speaker_roles")
            qa_pairs = record.get("qa_pairs")
            analysis_result = record.get("analysis_result")
            
            cursor.execute("""
                INSERT INTO interview_records 
                (record_id, user_id, audio_filename, audio_duration, tos_url, asr_task_id,
                 raw_text, full_text, speaker_roles, qa_pairs, analysis_result, status, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                audio_filename = VALUES(audio_filename),
                audio_duration = VALUES(audio_duration),
                tos_url = VALUES(tos_url),
                asr_task_id = VALUES(asr_task_id),
                raw_text = VALUES(raw_text),
                full_text = VALUES(full_text),
                speaker_roles = VALUES(speaker_roles),
                qa_pairs = VALUES(qa_pairs),
                analysis_result = VALUES(analysis_result),
                status = VALUES(status),
                updated_at = VALUES(updated_at)
            """, (
                record.get("record_id"),
                record.get("user_id"),
                record.get("audio_filename"),
                record.get("audio_duration"),
                record.get("tos_url"),
                record.get("asr_task_id"),
                record.get("raw_text"),
                record.get("full_text"),
                json.dumps(speaker_roles, ensure_ascii=False) if speaker_roles else None,
                json.dumps(qa_pairs, ensure_ascii=False) if qa_pairs else None,
                json.dumps(analysis_result, ensure_ascii=False) if analysis_result else None,
                record.get("status"),
                parse_datetime(record.get("created_at")),
                parse_datetime(record.get("updated_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移面试记录失败: {e}")
            import traceback
            traceback.print_exc()
    print(f"  完成: {count} 条记录")
    return count


def migrate_user_backgrounds(cursor, tinydb_data):
    """迁移用户背景数据"""
    print("迁移 user_backgrounds 表...")
    count = 0
    backgrounds = tinydb_data.get("user_backgrounds", {})
    for key, bg in backgrounds.items():
        try:
            cursor.execute("""
                INSERT INTO user_backgrounds 
                (background_id, user_id, doc_type, original_filename, file_type, tos_url,
                 extracted_text, text_length, is_active, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                doc_type = VALUES(doc_type),
                original_filename = VALUES(original_filename),
                file_type = VALUES(file_type),
                tos_url = VALUES(tos_url),
                extracted_text = VALUES(extracted_text),
                text_length = VALUES(text_length),
                is_active = VALUES(is_active),
                updated_at = VALUES(updated_at)
            """, (
                bg.get("background_id"),
                bg.get("user_id"),
                bg.get("doc_type"),
                bg.get("original_filename"),
                bg.get("file_type"),
                bg.get("tos_url"),
                bg.get("extracted_text"),
                bg.get("text_length"),
                bg.get("is_active", False),
                parse_datetime(bg.get("created_at")),
                parse_datetime(bg.get("updated_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移用户背景失败: {e}")
            import traceback
            traceback.print_exc()
    print(f"  完成: {count} 条记录")
    return count


def migrate_usage_logs(cursor, tinydb_data):
    """迁移使用日志"""
    print("迁移 usage_logs 表...")
    count = 0
    logs = tinydb_data.get("usage_logs", {})
    for key, log in logs.items():
        try:
            details = log.get("details")
            cursor.execute("""
                INSERT INTO usage_logs (user_id, action, details, created_at)
                VALUES (%s, %s, %s, %s)
            """, (
                log.get("user_id"),
                log.get("action"),
                json.dumps(details, ensure_ascii=False) if details else None,
                parse_datetime(log.get("created_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移使用日志失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_analysis_tasks(cursor, tinydb_data):
    """迁移分析任务"""
    print("迁移 analysis_tasks 表...")
    count = 0
    tasks = tinydb_data.get("analysis_tasks", {})
    for key, task in tasks.items():
        try:
            input_data = task.get("input_data")
            result = task.get("result")
            
            cursor.execute("""
                INSERT INTO analysis_tasks 
                (task_id, user_id, type, status, input_data, result, error_message, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                type = VALUES(type),
                status = VALUES(status),
                input_data = VALUES(input_data),
                result = VALUES(result),
                error_message = VALUES(error_message),
                updated_at = VALUES(updated_at)
            """, (
                task.get("task_id"),
                task.get("user_id"),
                task.get("type"),
                task.get("status"),
                json.dumps(input_data, ensure_ascii=False) if input_data else None,
                json.dumps(result, ensure_ascii=False) if result else None,
                task.get("error_message"),
                parse_datetime(task.get("created_at")),
                parse_datetime(task.get("updated_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移分析任务失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_favorites(cursor, tinydb_data):
    """迁移收藏数据"""
    print("迁移 favorites 表...")
    count = 0
    favorites = tinydb_data.get("favorites", {})
    for key, fav in favorites.items():
        try:
            item_data = fav.get("item_data")
            cursor.execute("""
                INSERT INTO favorites (user_id, item_type, item_id, item_data, created_at)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                item_data = VALUES(item_data)
            """, (
                fav.get("user_id"),
                fav.get("item_type"),
                fav.get("item_id"),
                json.dumps(item_data, ensure_ascii=False) if item_data else None,
                parse_datetime(fav.get("created_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移收藏失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_browse_history(cursor, tinydb_data):
    """迁移浏览历史"""
    print("迁移 browse_history 表...")
    count = 0
    history = tinydb_data.get("browse_history", {})
    for key, item in history.items():
        try:
            cursor.execute("""
                INSERT INTO browse_history (history_id, user_id, record_id, viewed_at)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                record_id = VALUES(record_id),
                viewed_at = VALUES(viewed_at)
            """, (
                item.get("history_id"),
                item.get("user_id"),
                item.get("record_id"),
                parse_datetime(item.get("viewed_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移浏览历史失败: {e}")
            import traceback
            traceback.print_exc()
    print(f"  完成: {count} 条记录")
    return count


def migrate_mock_sessions(cursor, tinydb_data):
    """迁移模拟面试会话"""
    print("迁移 mock_sessions 表...")
    count = 0
    sessions = tinydb_data.get("mock_sessions", {})
    for key, session in sessions.items():
        try:
            config = session.get("config")
            cursor.execute("""
                INSERT INTO mock_sessions 
                (session_id, user_id, position, level, status, config, created_at, updated_at, ended_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                position = VALUES(position),
                level = VALUES(level),
                status = VALUES(status),
                config = VALUES(config),
                updated_at = VALUES(updated_at),
                ended_at = VALUES(ended_at)
            """, (
                session.get("session_id"),
                session.get("user_id"),
                session.get("position"),
                session.get("level"),
                session.get("status"),
                json.dumps(config, ensure_ascii=False) if config else None,
                parse_datetime(session.get("created_at")),
                parse_datetime(session.get("updated_at")),
                parse_datetime(session.get("ended_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移模拟会话失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_mock_responses(cursor, tinydb_data):
    """迁移模拟面试问答记录"""
    print("迁移 mock_responses 表...")
    count = 0
    responses = tinydb_data.get("mock_responses", {})
    for key, resp in responses.items():
        try:
            cursor.execute("""
                INSERT INTO mock_responses 
                (response_id, session_id, question_index, user_answer, ai_score,
                 ai_feedback, optimized_reference, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                session_id = VALUES(session_id),
                question_index = VALUES(question_index),
                user_answer = VALUES(user_answer),
                ai_score = VALUES(ai_score),
                ai_feedback = VALUES(ai_feedback),
                optimized_reference = VALUES(optimized_reference)
            """, (
                resp.get("response_id"),
                resp.get("session_id"),
                resp.get("question_index"),
                resp.get("user_answer"),
                resp.get("ai_score"),
                resp.get("ai_feedback"),
                resp.get("optimized_reference"),
                parse_datetime(resp.get("created_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移问答记录失败: {e}")
            import traceback
            traceback.print_exc()
    print(f"  完成: {count} 条记录")
    return count


def migrate_mock_interview_reports(cursor, tinydb_data):
    """迁移模拟面试报告"""
    print("迁移 mock_interview_reports 表...")
    count = 0
    reports = tinydb_data.get("mock_interview_reports", {})
    for key, report in reports.items():
        try:
            qa_pairs = report.get("qa_pairs")
            
            cursor.execute("""
                INSERT INTO mock_interview_reports 
                (report_id, user_id, record_id, title, audio_filename, qa_pairs,
                 total_score, max_score, status, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                record_id = VALUES(record_id),
                title = VALUES(title),
                audio_filename = VALUES(audio_filename),
                qa_pairs = VALUES(qa_pairs),
                total_score = VALUES(total_score),
                max_score = VALUES(max_score),
                status = VALUES(status),
                updated_at = VALUES(updated_at)
            """, (
                report.get("report_id"),
                report.get("user_id"),
                report.get("record_id"),
                report.get("title"),
                report.get("audio_filename"),
                json.dumps(qa_pairs, ensure_ascii=False) if qa_pairs else None,
                report.get("total_score"),
                report.get("max_score"),
                report.get("status"),
                parse_datetime(report.get("created_at")),
                parse_datetime(report.get("updated_at"))
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移面试报告失败: {e}")
            import traceback
            traceback.print_exc()
    print(f"  完成: {count} 条记录")
    return count


def migrate_user_quotas(cursor, tinydb_data):
    """迁移用户配额汇总"""
    print("迁移 user_quotas 表...")
    count = 0
    quotas = tinydb_data.get("user_quotas", {})
    for key, quota in quotas.items():
        try:
            cursor.execute("""
                INSERT INTO user_quotas (user_id, quota_type, total, used)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                total = VALUES(total),
                used = VALUES(used)
            """, (
                quota.get("user_id"),
                quota.get("quota_type"),
                quota.get("total", 0),
                quota.get("used", 0)
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移配额汇总失败: {e}")
    print(f"  完成: {count} 条记录")
    return count


def migrate_user_membership(cursor, tinydb_data):
    """迁移用户会员关系"""
    print("迁移 user_membership 表...")
    count = 0
    memberships = tinydb_data.get("user_membership", {})
    for key, membership in memberships.items():
        try:
            cursor.execute("""
                INSERT INTO user_membership 
                (user_id, plan_id, expire_at, week_start, review_used_week, mock_used_week)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                plan_id = VALUES(plan_id),
                expire_at = VALUES(expire_at),
                week_start = VALUES(week_start),
                review_used_week = VALUES(review_used_week),
                mock_used_week = VALUES(mock_used_week)
            """, (
                membership.get("user_id"),
                membership.get("plan_id"),
                parse_datetime(membership.get("expire_at")),
                parse_datetime(membership.get("week_start")),
                membership.get("review_used_week", 0),
                membership.get("mock_used_week", 0)
            ))
            count += 1
        except Exception as e:
            print(f"  警告: 迁移会员关系失败: {e}")
            import traceback
            traceback.print_exc()
    print(f"  完成: {count} 条记录")
    return count


def migrate_all_data():
    """迁移所有数据"""
    print("=" * 60)
    print("开始数据迁移")
    print("=" * 60)
    
    # 读取 TinyDB 数据
    tinydb_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mianba.json")
    print(f"读取 TinyDB 数据: {tinydb_path}")
    
    if not os.path.exists(tinydb_path):
        print(f"错误: 找不到文件 {tinydb_path}")
        return False
    
    with open(tinydb_path, "r", encoding="utf-8") as f:
        tinydb_data = json.load(f)
    
    # 连接 MySQL
    print("连接 MySQL 数据库...")
    try:
        conn = pymysql.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
    except Exception as e:
        print(f"连接 MySQL 失败: {e}")
        return False
    
    total_count = 0
    
    try:
        # 开始迁移
        total_count += migrate_products(cursor, tinydb_data)
        total_count += migrate_membership_plans(cursor, tinydb_data)
        
        user_count, signed_days_data = migrate_users(cursor, tinydb_data)
        total_count += user_count
        total_count += migrate_user_signed_days(cursor, signed_days_data)
        
        total_count += migrate_user_quota_items(cursor, tinydb_data)
        total_count += migrate_orders(cursor, tinydb_data)
        total_count += migrate_interview_records(cursor, tinydb_data)
        total_count += migrate_user_backgrounds(cursor, tinydb_data)
        total_count += migrate_usage_logs(cursor, tinydb_data)
        total_count += migrate_analysis_tasks(cursor, tinydb_data)
        total_count += migrate_favorites(cursor, tinydb_data)
        total_count += migrate_browse_history(cursor, tinydb_data)
        total_count += migrate_mock_sessions(cursor, tinydb_data)
        total_count += migrate_mock_responses(cursor, tinydb_data)
        total_count += migrate_mock_interview_reports(cursor, tinydb_data)
        total_count += migrate_user_quotas(cursor, tinydb_data)
        total_count += migrate_user_membership(cursor, tinydb_data)
        
        # 提交所有更改
        conn.commit()
        print("=" * 60)
        print(f"迁移成功! 总计迁移 {total_count} 条记录")
        print("=" * 60)
        return True
        
    except Exception as e:
        conn.rollback()
        print(f"迁移失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    success = migrate_all_data()
    sys.exit(0 if success else 1)
