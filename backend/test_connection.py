
import os
import json
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

API_KEY = os.getenv("ADSB_API_KEY")
API_URL = os.getenv("ADSB_API_URL")

LATITUDE = os.getenv("CENTER_LATITUDE")
LONGITUDE = os.getenv("CENTER_LONGITUDE")
RADIUS_NM = os.getenv("RADIUS_NM")

# Validate configuration
if not all([API_KEY, API_URL, LATITUDE, LONGITUDE, RADIUS_NM]):
    raise ValueError("Missing required environment variables.")

# Construct the API endpoint
url = (
    f"{API_URL.rstrip('/')}/v2/point/"
    f"{LATITUDE}/{LONGITUDE}/{RADIUS_NM}"
)

headers = {
    "x-api-key": API_KEY
}

# Request aircraft data
print("Requesting aircraft data...")
print(f"Request URL: {url}")

response = requests.get(
    url,
    headers=headers,
    timeout=15
)

print(f"HTTP Status: {response.status_code}")

# Handle rate limiting
if response.status_code == 429:
    print("API rate limit reached.")
    print("Retry after:", response.headers.get("Retry-After"))
    exit(1)

# Display server error details
if not response.ok:
    print("Server response:", response.text)
    response.raise_for_status()

# Parse JSON response
data = response.json()

print("\nResponse keys:")
print(list(data.keys()))

print("\nAircraft detected:")
print(len(data.get("ac", [])))

print("\nFull API response:")
print(json.dumps(data, indent=4))
