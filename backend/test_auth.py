import httpx
import uuid

def test_auth():
    base_url = "http://localhost:8000/v1"
    
    # 1. Signup
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePassword123!"
    
    print(f"Creating user {email}...")
    r = httpx.post(f"{base_url}/auth/signup", json={
        "email": email,
        "password": password,
        "tenant_name": f"Test Tenant {uuid.uuid4().hex[:8]}",
        "accepted_terms": True
    })
    
    if r.status_code not in (200, 201):
        print("Signup Failed:", r.status_code, r.text)
        return
        
    print("Signup Success:", r.json())
    
    # 2. Login
    print("Logging in...")
    r = httpx.post(f"{base_url}/auth/login", json={
        "email": email,
        "password": password
    })
    
    if r.status_code != 200:
        print("Login Failed:", r.status_code, r.text)
        return
        
    session = r.json()
    token = session["access_token"]
    print("Login Success. Access Token obtained.")
    
    # 3. Test Admin Endpoint (Tenant Isolation verification)
    headers = {"Authorization": f"Bearer {token}"}
    r = httpx.get(f"{base_url}/admin/overview", headers=headers)
    
    print("Admin Overview:", r.status_code, r.text)

if __name__ == "__main__":
    test_auth()
