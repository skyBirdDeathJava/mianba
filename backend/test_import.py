import sys
import os

print(f"Python path: {sys.path}")
print(f"Current dir: {os.getcwd()}")

try:
    import database
    print(f"Successfully imported database")
    print(f"Database contents: {dir(database)}")
    
    # 尝试直接读取文件
    with open('database.py', 'r', encoding='utf-8') as f:
        content = f.read()
        print(f"\nFile content preview (first 500 chars):")
        print(content[:500])
        
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
