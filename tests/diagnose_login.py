import urllib.request
import urllib.error
import json

url = "http://127.0.0.1:8000/api/auth/login"
payload = {
    "email": "reception@medisync.local",
    "password": "password123"
}

req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

print(f"Sending POST to {url} with payload {payload}...")

try:
    with urllib.request.urlopen(req) as response:
        status = response.status
        body = response.read().decode("utf-8")
        print(f"SUCCESS! Status code: {status}")
        print(f"Response Body: {body}")
except urllib.error.HTTPError as e:
    status = e.code
    body = e.read().decode("utf-8")
    print(f"FAILED! Status code: {status}")
    print(f"Response Body: {body}")
except Exception as e:
    print(f"Unexpected Error: {e}")
