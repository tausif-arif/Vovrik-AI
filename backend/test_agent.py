import httpx
import uuid
import json

def test_agent():
    base_url = "http://localhost:8000/v1"
    
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePassword123!"
    
    # 0. Signup
    httpx.post(f"{base_url}/auth/signup", json={
        "email": email,
        "password": password,
        "tenant_name": f"Test Tenant {uuid.uuid4().hex[:8]}",
        "accepted_terms": True
    })
    
    # 1. Login
    r = httpx.post(f"{base_url}/auth/login", json={
        "email": email,
        "password": password
    })
    
    if r.status_code != 200:
        print("Login Failed:", r.status_code, r.text)
        return
        
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # 2. Test Playground Stream endpoint
    print("Testing Playground Stream (Task Trigger)...")
    req = {
        "message": "Plan my visit",
        "conversation_id": None
    }
    
    # We use httpx.stream to read SSE
    # Extract conversation_id from the last event
    conv_id = None
    with httpx.stream("POST", f"{base_url}/admin/playground/stream", json=req, headers=headers) as r:
        for line in r.iter_lines():
            if line:
                print(line)
                if line.startswith("data: ") and "conversation_id" in line:
                    data = json.loads(line[6:])
                    if "conversation_id" in data:
                        conv_id = data["conversation_id"]
                
    print("\n\nTesting Contextual Short Answer...")
    if conv_id:
        req2 = {
            "message": "Nature and culture",
            "conversation_id": conv_id
        }
        with httpx.stream("POST", f"{base_url}/admin/playground/stream", json=req2, headers=headers) as r2:
            for line in r2.iter_lines():
                if line:
                    print(line)

if __name__ == "__main__":
    test_agent()
