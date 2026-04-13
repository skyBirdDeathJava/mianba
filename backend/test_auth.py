from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

# 测试登录
def test_login():
    print("测试登录...")
    response = client.post("/api/login", json={"username": "test", "password": "test123"})
    print(f"登录响应: {response.status_code}, {response.json()}")
    return response

# 测试获取用户信息
def test_user_info():
    print("测试获取用户信息...")
    # 先登录获取token
    login_response = test_login()
    if login_response.status_code == 200:
        token = login_response.json().get("token")
        if token:
            headers = {"Authorization": f"Bearer {token}"}
            response = client.get("/api/user/info", headers=headers)
            print(f"获取用户信息响应: {response.status_code}, {response.json()}")
            return response
    return None

if __name__ == "__main__":
    test_user_info()
