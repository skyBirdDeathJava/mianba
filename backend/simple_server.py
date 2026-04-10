import http.server
import socketserver
import os
import json
import base64
import requests
import uuid
import shutil
from urllib.parse import urlparse, parse_qs

# 火山引擎API配置
APP_ID = "4911368257"
ACCESS_KEY = "qs2Pq9LUSKEXb9ZUabh_A6-TxII1i_Iq"

# 火山引擎API端点
RECOGNIZE_FLASH_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash"

# 临时文件存储目录
TEMP_DIR = "./temp"
os.makedirs(TEMP_DIR, exist_ok=True)

class SimpleHTTPRequestHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        # 处理健康检查
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode())
            return
        
        # 处理识别请求
        if self.path.startswith("/api/recognize"):
            # 解析查询参数
            parsed_url = urlparse(self.path)
            params = parse_qs(parsed_url.query)
            file_path = params.get("file_path", [None])[0]
            
            if not file_path:
                self.send_response(400)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"detail": "文件路径不能为空"}).encode())
                return
            
            # 验证文件是否存在
            if not os.path.exists(file_path):
                self.send_response(404)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"detail": "文件不存在"}).encode())
                return
            
            # 调用识别函数
            try:
                result = recognize_audio(file_path)
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"result": result}).encode())
                return
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"detail": str(e)}).encode())
                return
        
        # 处理文件访问
        if self.path.startswith("/files/"):
            filename = self.path[7:]
            file_path = os.path.join(TEMP_DIR, filename)
            
            if not os.path.exists(file_path):
                self.send_response(404)
                self.send_header("Content-type", "text/plain")
                self.end_headers()
                self.wfile.write("文件不存在".encode())
                return
            
            self.send_response(200)
            self.send_header("Content-type", "audio/mpeg")
            self.end_headers()
            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
            return
        
        # 处理根路径，返回前端页面
        if self.path == "/":
            frontend_path = os.path.join(os.path.dirname(__file__), "index.html")
            if not os.path.exists(frontend_path):
                self.send_response(404)
                self.send_header("Content-type", "text/plain")
                self.end_headers()
                self.wfile.write("前端页面不存在".encode())
                return
            
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            with open(frontend_path, "rb") as f:
                self.wfile.write(f.read())
            return
        
        # 其他路径返回404
        self.send_response(404)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write("404 Not Found".encode())
    
    def do_POST(self):
        # 处理文件上传
        if self.path == "/api/upload":
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            # 解析multipart/form-data
            boundary = self.headers['Content-Type'].split('=')[1].encode()
            parts = post_data.split(boundary)
            
            file_data = None
            file_name = None
            
            for part in parts:
                if b'Content-Disposition' in part:
                    # 解析文件名
                    content_disposition = part.split(b'\r\n')[1]
                    if b'filename="' in content_disposition:
                        file_name = content_disposition.split(b'filename="')[1].split(b'"')[0].decode()
                        # 解析文件内容
                        file_data = part.split(b'\r\n\r\n')[1].split(b'\r\n--')[0]
            
            if not file_data or not file_name:
                self.send_response(400)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"detail": "文件上传失败"}).encode())
                return
            
            # 验证文件类型
            allowed_extensions = [".mp3", ".mp4", ".m4a"]
            file_extension = os.path.splitext(file_name)[1].lower()
            
            if file_extension not in allowed_extensions:
                self.send_response(400)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"detail": "不支持的文件格式，仅支持mp3、mp4、m4a"}).encode())
                return
            
            # 生成唯一文件名
            unique_filename = f"{uuid.uuid4()}{file_extension}"
            file_path = os.path.join(TEMP_DIR, unique_filename)
            
            # 保存文件
            try:
                with open(file_path, "wb") as f:
                    f.write(file_data)
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"detail": f"文件保存失败: {str(e)}"}).encode())
                return
            
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"file_path": file_path, "filename": file_name}).encode())
            return
        
        # 其他POST请求返回404
        self.send_response(404)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write("404 Not Found".encode())

# 调用火山引擎API进行音频识别
def recognize_audio(file_path):
    if not APP_ID or not ACCESS_KEY:
        raise Exception("火山引擎API密钥未配置")
    
    # 生成任务ID
    task_id = str(uuid.uuid4())
    print(f"生成的任务ID: {task_id}")
    
    # 读取文件内容并进行Base64编码
    print("读取文件内容并进行Base64编码...")
    try:
        with open(file_path, 'rb') as f:
            file_content = f.read()
        base64_data = base64.b64encode(file_content).decode('utf-8')
        print(f"文件大小: {len(file_content)} bytes")
        print(f"Base64编码后大小: {len(base64_data)} characters")
    except Exception as e:
        print(f"读取文件失败: {str(e)}")
        raise Exception(f"读取文件失败: {str(e)}")
    
    # 构建请求头
    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": "volc.bigasr.auc_turbo",
        "X-Api-Request-Id": task_id,
        "X-Api-Sequence": "-1",
        "Content-Type": "application/json"
    }
    print(f"请求头: {headers}")
    
    # 构建请求体
    request_body = {
        "audio": {
            "data": base64_data
        },
        "request": {
            "model_name": "bigmodel"
        }
    }
    print(f"请求体大小: {len(str(request_body))} characters")
    
    # 发送请求
    try:
        print(f"开始调用极速版API: {RECOGNIZE_FLASH_ENDPOINT}")
        response = requests.post(
            RECOGNIZE_FLASH_ENDPOINT,
            json=request_body,
            headers=headers,
            timeout=60
        )
        
        print(f"API响应状态码: {response.status_code}")
        print(f"API响应内容: {response.text}")
        print(f"API响应头: {dict(response.headers)}")
        
        # 检查响应状态
        if response.status_code != 200:
            raise Exception(f"API调用失败: {response.status_code} - {response.text}")
        
        # 检查响应头
        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            print(f"API状态码: {status_code}")
            if status_code != '20000000':
                error_message = response.headers.get('X-Api-Message', 'Unknown error')
                raise Exception(f"API调用失败: {error_message}")
        
        # 解析响应
        result = response.json()
        print(f"API响应结果: {result}")
        
        # 处理识别结果
        if "result" in result:
            result_data = result["result"]
            
            # 处理说话人信息
            if "utterances" in result_data:
                utterances = result_data["utterances"]
                speaker_texts = []
                for utterance in utterances:
                    speaker_id = utterance.get("speaker_id", "未知")
                    text = utterance.get("text", "")
                    speaker_texts.append(f"说话人{speaker_id}: {text}")
                return "\n".join(speaker_texts)
            elif "text" in result_data:
                return result_data["text"]
        
        raise Exception("API返回结果格式错误")
            
    except requests.RequestException as e:
        print(f"API调用异常: {str(e)}")
        raise Exception(f"API调用失败: {str(e)}")

if __name__ == "__main__":
    PORT = 8001
    with socketserver.TCPServer(("", PORT), SimpleHTTPRequestHandler) as httpd:
        print(f"服务器运行在 http://localhost:{PORT}/")
        httpd.serve_forever()
