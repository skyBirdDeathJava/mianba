import sys
import os
sys.path.insert(0, 'e:\\trae_project\\mianba\\backend')
os.chdir('e:\\trae_project\\mianba\\backend')

import requests
import json

print("=" * 70)
print("Testing Send SMS Code API")
print("=" * 70)

url = "http://localhost:8023/api/send_code"
data = {"phone": "13800138003"}

print(f"\nPOST {url}")
print(f"Data: {json.dumps(data)}")

try:
    print("\nSending request...")
    response = requests.post(url, json=data, timeout=10)
    
    print(f"\nResponse Status: {response.status_code}")
    print(f"Response Headers: {dict(response.headers)}")
    print(f"Response Text: {response.text}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"\nJSON Result:")
        for key, value in result.items():
            print(f"  {key}: {value}")
    else:
        print(f"\nError: HTTP {response.status_code}")
        try:
            error = response.json()
            print(f"Error JSON: {error}")
        except:
            print(f"Error Text: {response.text}")
            
except requests.exceptions.ConnectionError as e:
    print(f"\n[ERROR] Cannot connect to server!")
    print(f"Exception: {e}")
except Exception as e:
    print(f"\n[ERROR] Exception occurred!")
    print(f"Exception: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
