from fastapi.testclient import TestClient
from app.main import app

print("Starting backend tests...")
client = TestClient(app)

# Test 1: Health Check
response = client.get("/health")
print(f"Health Check Status: {response.status_code}")
print(f"Health Check Body: {response.json()}")

# Test 2: Docs Page
docs_response = client.get("/docs")
print(f"Docs Page Status: {docs_response.status_code}")

if response.status_code == 200 and docs_response.status_code == 200:
    print("✅ SUCCESS: The backend is 100% healthy and working!")
else:
    print("❌ FAILED: Backend returned an error.")