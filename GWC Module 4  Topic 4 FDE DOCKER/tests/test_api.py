"""End-to-end HTTP integration tests for the REST API and SQLite persistence."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from backend.config import Settings
from backend.server import create_server


class TestCalculatorAPI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmpdir.name) / "test_calc.db"
        settings = Settings(
            host="127.0.0.1",
            port=0,
            db_path=db_path,
            max_body_bytes=65536,
            max_expression_len=512,
            history_limit=50,
            decimal_precision=50,
            log_level="CRITICAL",
            cors_origin="*",
        )
        self.server = create_server(settings, host="127.0.0.1", port=0)
        port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.server.store.close()
        self._thread.join(timeout=2)
        self._tmpdir.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data else {},
        )
        try:
            with self._opener.open(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8")), dict(resp.headers)
        except urllib.error.HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode("utf-8")), dict(err.headers)
            finally:
                err.close()

    def test_health_and_security_headers(self) -> None:
        status, payload, headers = self._req("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["database"], "connected")
        self.assertIn("X-Request-Id", headers)
        self.assertIn("X-Response-Time-Ms", headers)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")

    def test_evaluate_and_history_crud(self) -> None:
        status, payload, _ = self._req("POST", "/api/evaluate", {"expression": "0.1 + 0.2"})
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["result"], "0.3")
        entry_id = payload["history_entry"]["id"]

        # History lists the entry
        status, hist, _ = self._req("GET", "/api/history")
        self.assertEqual(status, 200)
        self.assertEqual(hist["total"], 1)

        # Pin the entry
        status, pin_res, _ = self._req("PATCH", f"/api/history/{entry_id}/pin", {"pinned": True})
        self.assertEqual(status, 200)
        self.assertTrue(pin_res["item"]["pinned"])

        # Add unpinned entry and clear unpinned only
        self._req("POST", "/api/evaluate", {"expression": "6 * 7"})
        status, cleared, _ = self._req("DELETE", "/api/history?keep_pinned=true")
        self.assertEqual(status, 200)
        self.assertEqual(cleared["deleted"], 1)

        # Delete pinned entry explicitly
        status, del_res, _ = self._req("DELETE", f"/api/history/{entry_id}")
        self.assertEqual(status, 200)
        self.assertEqual(del_res["deleted_id"], entry_id)

    def test_error_envelope_for_invalid_math(self) -> None:
        status, payload, _ = self._req("POST", "/api/evaluate", {"expression": "1/0"})
        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "DIVISION_BY_ZERO")

    def test_memory_and_preferences(self) -> None:
        self._req("POST", "/api/memory", {"action": "MS", "value": "10"})
        self._req("POST", "/api/memory", {"action": "M+", "value": "5.5"})
        _, mem, _ = self._req("GET", "/api/memory")
        self.assertEqual(mem["value"], "15.5")
        self._req("DELETE", "/api/memory")
        _, mem2, _ = self._req("GET", "/api/memory")
        self.assertEqual(mem2["value"], "0")

        status, pref, _ = self._req("PUT", "/api/preferences", {"theme": "light", "angle_mode": "RAD", "precision": 20})
        self.assertEqual(status, 200)
        self.assertEqual(pref["preferences"]["theme"], "light")
        self.assertEqual(pref["preferences"]["angle_mode"], "RAD")
        self.assertEqual(pref["preferences"]["precision"], 20)

    def test_programmer_convert_finance_and_static_index(self) -> None:
        _, prog, _ = self._req("POST", "/api/programmer", {"value_a": "FF", "base": "HEX", "word_size": 16})
        self.assertEqual(prog["data"]["dec"], "255")

        _, conv, _ = self._req("POST", "/api/convert", {"category": "temperature", "value": "0", "from_unit": "C", "to_unit": "F"})
        self.assertEqual(conv["data"]["result"], "32")

        _, fin, _ = self._req("POST", "/api/finance", {"mode": "tip", "params": {"bill": "50", "tip_percent": "20", "people": "2"}})
        self.assertEqual(fin["data"]["total_per_person"], "30.00")

        # Serve static index.html
        with self._opener.open(f"{self.base_url}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("CALK", html)


if __name__ == "__main__":
    unittest.main()
