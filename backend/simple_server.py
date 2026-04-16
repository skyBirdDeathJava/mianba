from http.server import HTTPServer, BaseHTTPRequestHandler
import json

class SimpleHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        
        print(f"\nReceived POST request:")
        print(f"  Path: {self.path}")
        print(f"  Headers: {dict(self.headers)}")
        print(f"  Body: {body}")
        
        # Send response
        response = {"success": True, "message": "验证码已发送"}
        response_body = json.dumps(response).encode('utf-8')
        
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(response_body))
        self.end_headers()
        self.wfile.write(response_body)
        
        print(f"Sent response: {response}")
    
    def log_message(self, format, *args):
        pass  # Suppress default logging

print("Starting simple HTTP server on port 8024...")
server = HTTPServer(('localhost', 8024), SimpleHandler)
print("Server started on http://localhost:8024")
server.serve_forever()
