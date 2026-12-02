"""HTTP integration tests for a running AmbuLink API and PostgreSQL instance."""

import json
import os
import unittest
import urllib.error
import urllib.request
import uuid


BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
SEED_CODES = {"AMB-101", "AMB-102", "AMB-103", "AMB-104", "AMB-105"}


def request_json(path: str, method: str = "GET", payload: dict | None = None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"} if body is not None else {}
    request = urllib.request.Request(
        f"{BASE_URL}{path}", data=body, headers=headers, method=method
    )
    try:
        response = urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        content = response.read()
        parsed = json.loads(content) if content else None
        return response.status, parsed


def unique_code() -> str:
    return f"AMB-TST-{uuid.uuid4().hex[:12].upper()}"


class AmbulanceApiIntegrationTests(unittest.TestCase):
    def test_live_returns_200(self):
        status, body = request_json("/health/live")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "live"})

    def test_ready_returns_200(self):
        status, body = request_json("/health/ready")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ready"})

    def test_metrics_endpoint_is_token_protected(self):
        request = urllib.request.Request(f"{BASE_URL}/metrics")
        try:
            response = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.status, 404)

        request = urllib.request.Request(
            f"{BASE_URL}/metrics", headers={"Authorization": "Bearer invalid-ci-token"}
        )
        try:
            response = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.status, 404)

        token = os.environ.get("METRICS_TOKEN")
        if token:
            request = urllib.request.Request(
                f"{BASE_URL}/metrics", headers={"Authorization": f"Bearer {token}"}
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                metrics = response.read().decode("utf-8")
                self.assertEqual(response.status, 200)
                self.assertIn("ambulink_http_requests_total", metrics)

    def test_ambulances_returns_seed_records(self):
        status, records = request_json("/ambulances")
        self.assertEqual(status, 200)
        self.assertIsInstance(records, list)
        self.assertTrue(SEED_CODES.issubset({record["code"] for record in records}))
        for record in records:
            self.assertTrue({"id", "code", "status", "zone", "created_at"}.issubset(record))

    def test_create_record_and_retrieve_it(self):
        code = unique_code()
        payload = {"code": code, "status": "available", "zone": "Test District"}
        status, created = request_json("/ambulances", "POST", payload)
        self.assertEqual(status, 201)
        self.assertEqual(created["code"], code)

        status, records = request_json("/ambulances")
        self.assertEqual(status, 200)
        self.assertIn(code, {record["code"] for record in records})

    def test_duplicate_code_returns_409(self):
        payload = {
            "code": unique_code(),
            "status": "available",
            "zone": "Test District",
        }
        self.assertEqual(request_json("/ambulances", "POST", payload)[0], 201)
        status, _ = request_json("/ambulances", "POST", payload)
        self.assertEqual(status, 409)

    def test_invalid_input_returns_422(self):
        status, _ = request_json(
            "/ambulances",
            "POST",
            {"code": unique_code(), "status": "teleporting", "zone": "Test District"},
        )
        self.assertEqual(status, 422)


if __name__ == "__main__":
    unittest.main(verbosity=2)
