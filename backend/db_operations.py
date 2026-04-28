"""MySQL 数据库操作辅助模块，提供与 TinyDB 类似的接口"""
import json
from typing import Dict, List, Any, Optional
from pymysql.cursors import DictCursor

def _convert_value(val):
    """转换值为 MySQL 可以接受的格式"""
    if isinstance(val, (list, dict)):
        return json.dumps(val, ensure_ascii=False)
    return val

def insert(conn, table: str, data: Dict[str, Any]) -> int:
    """插入单条记录，返回插入的 ID"""
    cursor = conn.cursor()
    keys = list(data.keys())
    values = [_convert_value(v) for v in data.values()]
    placeholders = ", ".join(["%s"] * len(keys))

    sql = f"INSERT INTO {table} ({', '.join(keys)}) VALUES ({placeholders})"
    cursor.execute(sql, values)
    conn.commit()
    return cursor.lastrowid

def update(conn, table: str, data: Dict[str, Any], condition: Dict[str, Any] = None, condition_expr: str = None, condition_values: List[Any] = None) -> int:
    """更新记录，返回影响的行数"""
    cursor = conn.cursor()

    set_clause = ", ".join([f"{k} = %s" for k in data.keys()])
    sql = f"UPDATE {table} SET {set_clause}"
    values = [_convert_value(v) for v in data.values()]

    if condition_expr:
        sql += f" WHERE {condition_expr}"
        if condition_values:
            values.extend(condition_values)
    elif condition:
        where_clause = " AND ".join([f"{k} = %s" for k in condition.keys()])
        sql += f" WHERE {where_clause}"
        values.extend(list(condition.values()))

    cursor.execute(sql, values)
    conn.commit()
    return cursor.rowcount

def delete(conn, table: str, condition: Dict[str, Any] = None, condition_expr: str = None, condition_values: List[Any] = None) -> int:
    """删除记录，返回影响的行数"""
    cursor = conn.cursor()

    sql = f"DELETE FROM {table}"
    values = []

    if condition_expr:
        sql += f" WHERE {condition_expr}"
        if condition_values:
            values = condition_values
    elif condition:
        where_clause = " AND ".join([f"{k} = %s" for k in condition.keys()])
        sql += f" WHERE {where_clause}"
        values = list(condition.values())

    cursor.execute(sql, values)
    conn.commit()
    return cursor.rowcount

def get_one(conn, table: str, condition: Dict[str, Any] = None, condition_expr: str = None, condition_values: List[Any] = None) -> Optional[Dict]:
    """获取单条记录"""
    cursor = conn.cursor(DictCursor)

    sql = f"SELECT * FROM {table}"
    values = []

    if condition_expr:
        sql += f" WHERE {condition_expr}"
        if condition_values:
            values = condition_values
    elif condition:
        where_clause = " AND ".join([f"{k} = %s" for k in condition.keys()])
        sql += f" WHERE {where_clause}"
        values = list(condition.values())

    cursor.execute(sql, values)
    result = cursor.fetchone()
    return result

def get_all(conn, table: str, condition: Dict[str, Any] = None, condition_expr: str = None, condition_values: List[Any] = None, order_by: str = None, limit: int = None) -> List[Dict]:
    """获取多条记录"""
    cursor = conn.cursor(DictCursor)

    sql = f"SELECT * FROM {table}"
    values = []

    if condition_expr:
        sql += f" WHERE {condition_expr}"
        if condition_values:
            values = condition_values
    elif condition:
        where_clause = " AND ".join([f"{k} = %s" for k in condition.keys()])
        sql += f" WHERE {where_clause}"
        values = list(condition.values())

    if order_by:
        sql += f" ORDER BY {order_by}"

    if limit:
        sql += f" LIMIT {limit}"

    cursor.execute(sql, values)
    result = cursor.fetchall()
    return list(result)

def count(conn, table: str, condition: Dict[str, Any] = None) -> int:
    """获取记录数"""
    cursor = conn.cursor()

    sql = f"SELECT COUNT(*) FROM {table}"
    values = []

    if condition:
        where_clause = " AND ".join([f"{k} = %s" for k in condition.keys()])
        sql += f" WHERE {where_clause}"
        values = list(condition.values())

    cursor.execute(sql, values)
    result = cursor.fetchone()
    return result[0] if result else 0

def upsert(conn, table: str, data: Dict[str, Any], unique_fields: List[str]) -> int:
    """插入或更新记录（基于唯一字段）"""
    cursor = conn.cursor()

    keys = list(data.keys())
    values = [_convert_value(v) for v in data.values()]
    placeholders = ", ".join(["%s"] * len(keys))

    update_clause = ", ".join([f"{k} = VALUES({k})" for k in keys if k not in unique_fields])

    sql = f"""
        INSERT INTO {table} ({', '.join(keys)})
        VALUES ({placeholders})
        ON DUPLICATE KEY UPDATE {update_clause}
    """

    cursor.execute(sql, values)
    conn.commit()
    return cursor.lastrowid

def execute_query(conn, sql: str, values: List[Any] = None) -> List[Dict]:
    """执行自定义 SQL 查询并返回结果"""
    cursor = conn.cursor(DictCursor)
    cursor.execute(sql, values or [])
    return list(cursor.fetchall())

def execute_update(conn, sql: str, values: List[Any] = None) -> int:
    """执行自定义更新 SQL 并返回影响行数"""
    cursor = conn.cursor()
    affected = cursor.execute(sql, values or [])
    conn.commit()
    return affected
