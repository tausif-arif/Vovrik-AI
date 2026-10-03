import httpx

def test():
    try:
        r = httpx.get("http://localhost:8000/v1/health")
        print("Health:", r.status_code, r.text)
        
        # Test login (we need a valid user, maybe just check if the endpoint is up)
        r = httpx.post("http://localhost:8000/v1/auth/login", json={"email": "demo@example.com", "password": "password"})
        print("Login:", r.status_code, r.text)
    except Exception as e:
        print("Error:", str(e))

if __name__ == "__main__":
    test()
