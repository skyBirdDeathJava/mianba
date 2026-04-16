import subprocess
import sys
import time
import requests
import threading

def run_server():
    """启动服务器"""
    print("启动服务器...")
    server_process = subprocess.Popen(
        [sys.executable, "main.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        cwd="e:\\trae_project\\mianba\\backend",
        encoding='utf-8',
        errors='replace'
    )
    
    # 实时输出服务器日志
    for line in server_process.stdout:
        print(f"[服务器] {line}", end='')
        
    return server_process

# 启动服务器
server = run_server()
