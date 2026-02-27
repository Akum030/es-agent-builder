#!/usr/bin/env python3

import requests
import json

def test_api():
    url = "http://82.112.235.26:7000/api/user/upsert"
    data = {
        "email": "test@example.com",
        "name": "Test User"
    }
    
    headers = {
        "Content-Type": "application/json"
    }
    
    try:
        print(f"Testing API endpoint: {url}")
        response = requests.post(url, json=data, headers=headers, timeout=10)
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ API endpoint is working!")
        else:
            print(f"❌ API endpoint returned status {response.status_code}")
            
    except requests.exceptions.ConnectionError as e:
        print(f"❌ Connection Error: {e}")
    except requests.exceptions.Timeout as e:
        print(f"❌ Timeout Error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_api()