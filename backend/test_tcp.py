import socket

print("Testing TCP connection to localhost:8023...")

try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)
    result = sock.connect_ex(('127.0.0.1', 8023))
    
    if result == 0:
        print("[OK] Port 8023 is open!")
        
        # Send HTTP request
        sock.sendall(b'POST /api/send_code HTTP/1.1\r\nHost: localhost:8023\r\nContent-Type: application/json\r\nContent-Length: 26\r\n\r\n{"phone":"13800138004"}')
        
        # Receive response
        response = sock.recv(4096)
        print(f"\nResponse:\n{response.decode('utf-8', errors='replace')}")
    else:
        print(f"[FAIL] Port 8023 is not accessible, result={result}")
    
    sock.close()
    
except Exception as e:
    print(f"[ERROR] {e}")
