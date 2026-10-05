import asyncio
import httpx
import json

async def main():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000/v1") as client:
        # 1. Login or Signup
        # Let's try to signup to get a token
        print("Signing up...")
        r = await client.post("/auth/signup", json={
            "email": "test_upload@example.com",
            "password": "Password1234!",
            "tenant_name": "Upload Test Corp",
            "accepted_terms": True
        })
        if r.status_code == 409:
            # Try to login instead
            print("Already exists. Logging in...")
            r = await client.post("/auth/login", json={
                "email": "test_upload@example.com",
                "password": "Password1234!"
            })
            
        print("Auth status:", r.status_code)
        if r.status_code >= 400:
            print("Error:", r.text)
            return
            
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 2. Test Crawl
        print("Testing /admin/crawl...")
        r_crawl = await client.post("/admin/crawl", json={"url": "https://example.com"}, headers=headers)
        print("Crawl status:", r_crawl.status_code)
        print(r_crawl.json())
        
        # 3. Test Upload
        print("Testing /admin/extract-upload...")
        files = {"file": ("test.txt", b"We are a software company that sells AI agents. We also do consulting.", "text/plain")}
        r_upload = await client.post("/admin/extract-upload", files=files, headers=headers)
        print("Upload status:", r_upload.status_code)
        print(r_upload.json())

if __name__ == "__main__":
    asyncio.run(main())
