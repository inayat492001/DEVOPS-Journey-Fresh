import importlib.util
import json
import pathlib
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer

spec = importlib.util.spec_from_file_location("app", pathlib.Path(__file__).parents[1] / "backend" / "app.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
    def request(self, path, data=None):
        request = Request(self.url + path, data=None if data is None else json.dumps(data).encode(), headers={"Content-Type":"application/json"})
        with urlopen(request, timeout=3) as response:
            return response.status, json.load(response)
    def ride(self):
        return {"pickup":"Ameerpet","dropoff":"HiTech City","distance":5,"ride_type":"bike"}
    def test_health(self):
        self.assertEqual(self.request("/api/health")[1]["status"], "healthy")
    def test_quote(self):
        status, result = self.request("/api/quote", self.ride())
        self.assertEqual((status, result["fare"]), (200, 65))
    def test_booking(self):
        status, result = self.request("/api/bookings", self.ride())
        self.assertEqual((status, result["status"]), (201, "simulated"))
        self.assertTrue(result["booking_id"].startswith("DEMO-"))
    def test_validation(self):
        for change in ({"distance":0}, {"distance":True}, {"ride_type":[]}, {"pickup":" "}):
            with self.subTest(change=change), self.assertRaises(HTTPError) as err:
                self.request("/api/quote", {**self.ride(), **change})
            self.assertEqual(err.exception.code,400)
    def test_unknown_path(self):
        with self.assertRaises(HTTPError) as err: self.request("/missing")
        self.assertEqual(err.exception.code, 404)

if __name__ == "__main__": unittest.main()
