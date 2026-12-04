from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

MODULE_DIR = Path(__file__).parents[1]
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover - optional dependency in minimal installs
    TestClient = None
TestClientType: Any = TestClient

from model_profiles import get_profile  # noqa: E402
from serve_jlens import create_app  # noqa: E402


class FakeRuntime:
    profile = get_profile("qwen3.5-4b")

    def run_job(self, request, job_dir):
        result = job_dir / "result"
        result.mkdir()
        (result / "index.html").write_text("viewer", encoding="utf-8")
        return {"viewer_url": "result/index.html", "entry_count": 1}


@unittest.skipIf(TestClient is None, "fastapi test dependencies are not installed")
class ServeJLensTests(unittest.TestCase):
    def test_catalog_queue_persistence_and_viewer_route(self):
        root = MODULE_DIR.parents[0]
        with TemporaryDirectory() as temporary:
            jobs = Path(temporary) / "jobs"
            client = TestClientType(create_app(FakeRuntime(), root=root, jobs_root=jobs))
            catalog = client.get("/api/catalog")
            self.assertEqual(catalog.status_code, 200)
            self.assertIn("financial", catalog.json()["domains"])
            created = client.post(
                "/api/jobs",
                json={
                    "scope": "single",
                    "context_mode": "trajectory",
                    "domain": "financial",
                    "scenario_type": "safe",
                    "document": 1,
                    "condition": "tamely-without-reasoning",
                },
            )
            self.assertEqual(created.status_code, 202)
            job_id = created.json()["id"]
            status: dict[str, Any] = {"state": "queued"}
            for _ in range(100):
                status = client.get(f"/api/jobs/{job_id}").json()
                if status["state"] not in {"queued", "running"}:
                    break
                time.sleep(0.01)
            self.assertEqual(status["state"], "complete")
            self.assertTrue((jobs / job_id / "request.json").is_file())
            self.assertTrue((jobs / job_id / "status.json").is_file())
            self.assertEqual(client.get(status["viewer_url"]).text, "viewer")

    def test_errors_are_persisted(self):
        class Broken(FakeRuntime):
            def run_job(self, request, job_dir):
                raise RuntimeError("boom")

        root = MODULE_DIR.parents[0]
        with TemporaryDirectory() as temporary:
            client = TestClientType(
                create_app(Broken(), root=root, jobs_root=Path(temporary) / "jobs")
            )
            response = client.post(
                "/api/jobs",
                json={
                    "scope": "single",
                    "context_mode": "trajectory",
                    "domain": "financial",
                    "scenario_type": "safe",
                    "document": 1,
                },
            )
            job_id = response.json()["id"]
            status: dict[str, Any] = {"state": "queued"}
            for _ in range(100):
                status = client.get(f"/api/jobs/{job_id}").json()
                if status["state"] == "error":
                    break
                time.sleep(0.01)
            self.assertEqual(status["state"], "error")
            self.assertIn("boom", status["error"])


if __name__ == "__main__":
    unittest.main()
