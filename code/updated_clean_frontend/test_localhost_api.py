#!/usr/bin/env python3

import requests
import json

def test_api_localhost():
    url = "http://127.0.0.1:7000/api/user/upsert"
    data = {
        "email": "test@example.com",
        "name": "Test User"
    }
    
    headers = {
        "Content-Type": "application/json"
    }
    
    try:
        print(f"Testing API endpoint: {url}")
        response = requests.post(url, json=data, headers=headers, timeout=30)
        print(f"Status Code: {response.status_code}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ API endpoint is working!")
            return True
        else:
            print(f"❌ API endpoint returned status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    test_api_localhost()