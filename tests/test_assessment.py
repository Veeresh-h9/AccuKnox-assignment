import argparse
import http.client
import ssl
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import app
from scripts.application_health import check
from scripts.system_health import alerts, memory_percent, cpu_counters


class ServerTests(unittest.TestCase):
    def test_http_status_and_cow(self):
        with app.server(0) as srv:
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://localhost:{srv.server_port}"
                self.assertEqual(check(url + "/healthz")["state"], "up")
                self.assertEqual(check(url + "/missing")["status"], 404)
                self.assertEqual(check(url + "/missing")["state"], "down")
                with patch("app.subprocess.run") as run:
                    run.side_effect = [subprocess.CompletedProcess([], 0, "hello", ""),
                                       subprocess.CompletedProcess([], 0, "<cow>", "")]
                    conn = http.client.HTTPConnection("localhost", srv.server_port)
                    conn.request("GET", "/")
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertIn(b"&lt;cow&gt;", response.read())
                    conn.close()
            finally:
                srv.shutdown()
                thread.join()

    def test_tls_verified(self):
        with tempfile.TemporaryDirectory() as temp:
            cert = str(Path(temp) / "cert.pem")
            key = str(Path(temp) / "key.pem")
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-days", "1", "-subj", "/CN=localhost",
                            "-addext", "subjectAltName=DNS:localhost",
                            "-keyout", key, "-out", cert], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            with app.server(0, cert, key) as srv:
                t = threading.Thread(target=srv.serve_forever, daemon=True)
                t.start()
                try:
                    url = f"https://localhost:{srv.server_port}/healthz"
                    self.assertEqual(check(url, cafile=cert)["state"], "up")
                    self.assertEqual(check(url)["state"], "down")
                finally:
                    srv.shutdown()
                    t.join()


class MonitorTests(unittest.TestCase):
    def test_proc_parsing(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp)
            (proc / "stat").write_text("cpu 20 0 10 60 10 0 0 0 0 0\n")
            (proc / "meminfo").write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\n")
            self.assertEqual(cpu_counters(proc), (100, 70))
            self.assertEqual(memory_percent(proc), 75)

    def test_thresholds(self):
        args = argparse.Namespace(cpu=80, memory=80, disk=85, processes=300)
        self.assertEqual(alerts({"cpu_percent": 80, "memory_percent": 50,
                                 "disk_percent": 86, "processes": 400}, args),
                         ["disk_percent: 86 exceeds 85", "processes: 400 exceeds 300"])


if __name__ == "__main__":
    unittest.main()
