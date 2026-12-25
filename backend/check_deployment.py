"""Read-only smoke test for the Docker deployment. Uses only Python's standard library."""
import json
from urllib.request import urlopen

BASE = "http://127.0.0.1:18080"


def get(path):
    with urlopen(BASE + path, timeout=120) as response:
        data = response.read()
    print("OK", path)
    return data


if __name__ == "__main__":
    home = get("/")
    assert b'id="app"' in home
    for route in ("/services", "/incidents", "/evaluation"):
        assert get(route) == home
    assert get("/sample.csv").startswith(b"timestamp,status,latency_ms")
    assert json.loads(get("/api/v1/health"))["status"] == "ready"
    assert json.loads(get("/api/v1/knowledge?q=slow%20queries"))
    assert "total" in json.loads(get("/api/v1/analytics"))
    print("Signal deployment ready.")
