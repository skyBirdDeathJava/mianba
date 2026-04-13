import subprocess
import os
import time

# 检查端口 8023 是否被占用
def check_port_8023():
    try:
        result = subprocess.run(
            'netstat -ano | findstr :8023',
            shell=True,
            capture_output=True,
            text=True
        )
        if result.stdout:
            # 提取 PID 并杀死进程
            lines = result.stdout.strip().split('\n')
            for line in lines:
                parts = line.split()
                if len(parts) >= 5:
                    pid = parts[4]
                    if pid != '0':  # 跳过 PID 为 0 的系统进程
                        print(f"Killing process {pid} using port 8023")
                        os.system(f"taskkill /F /PID {pid}")
                        time.sleep(1)  # 等待进程被杀死
    except Exception as e:
        print(f"Error checking port: {e}")

if __name__ == "__main__":
    # 检查并杀死占用 8023 端口的进程
    check_port_8023()
    
    # 启动服务器
    print("Starting server on port 8023...")
    subprocess.run('uvicorn main:app --host localhost --port 8023', shell=True)
