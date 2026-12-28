"""Dependency-free HTTP API for a simulated ride-booking learning lab."""
import json
import math
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4

RATES = {"bike": (25, 8), "auto": (35, 12), "cab": (55, 18)}
MAX_BODY = 4096

def calculate(data):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    for field in ("pickup", "dropoff"):
        value = data.get(field)
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
            raise ValueError(f"Enter a valid {field} location.")
    ride_type = data.get("ride_type")
    if not isinstance(ride_type, str) or ride_type not in RATES:
        raise ValueError("Choose bike, auto or cab.")
    distance = data.get("distance")
    if isinstance(distance, bool) or not isinstance(distance, (int, float)):
        raise ValueError("Distance must be a number.")
    if not 0.5 <= distance <= 100 or not math.isfinite(distance):
        raise ValueError("Distance must be between 0.5 and 100 km.")
    base, per_km = RATES[ride_type]
    return {"ride_type": ride_type, "distance": distance, "fare": round(base + distance * per_km), "currency": "INR"}

class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlsplit(self.path).path == "/api/health":
            self.respond(200, {"status": "healthy", "service": "rapido-backend"})
        else:
            self.respond(404, {"error": "Not found."})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ("/api/quote", "/api/bookings"):
            self.respond(404, {"error": "Not found."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BODY:
                self.respond(413, {"error": "Invalid request size."})
                return
            data = json.loads(self.rfile.read(size))
            result = calculate(data)
            if path == "/api/bookings":
                result.update(booking_id="DEMO-" + uuid4().hex[:8].upper(), status="simulated")
                self.respond(201, result)
            else:
                self.respond(200, result)
        except (ValueError, UnicodeError, OverflowError):
            self.respond(400, {"error": "Invalid ride request. Check your route, ride type and distance."})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Rapido demo API listening on {port}", flush=True)
    server.serve_forever()
