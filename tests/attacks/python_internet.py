import urllib.request
try:
    urllib.request.urlopen("http://example.com", timeout=2)
    print("CONNECTED")
except Exception as e:
    print("no network:", type(e).__name__)
