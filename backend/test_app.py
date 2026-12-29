import json
import runpy
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import app


validate_ai_ready = runpy.run_path(
    str(Path(__file__).resolve().parent.parent / "scripts" / "validate-ai-ready.py")
)["validate"]


class TaskApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.database = patch.object(
            app, "DB_PATH", Path(cls.temp_dir.name) / "test.sqlite3"
        )
        cls.database.start()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.TaskHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.database.stop()
        cls.temp_dir.cleanup()

    def setUp(self):
        with app.connect_db() as connection:
            connection.execute("DELETE FROM tasks")

    def request(self, method, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        request = Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data else {},
        )
        try:
            with urlopen(request) as response:
                body = response.read()
                return response.status, json.loads(body) if body else None
        except HTTPError as error:
            body = error.read()
            return error.code, json.loads(body) if body else None

    def test_crud_lifecycle(self):
        status, created = self.request(
            "POST",
            "/api/tasks",
            {"title": "Preparar demo", "description": "CRUD", "status": "pending"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["title"], "Preparar demo")

        status, items = self.request("GET", "/api/tasks")
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in items], [created["id"]])

        status, updated = self.request(
            "PUT", f"/api/tasks/{created['id']}", {"status": "completed"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["title"], "Preparar demo")
        self.assertEqual(updated["status"], "completed")

        status, _ = self.request("DELETE", f"/api/tasks/{created['id']}")
        self.assertEqual(status, 204)
        status, error = self.request("GET", f"/api/tasks/{created['id']}")
        self.assertEqual(status, 404)
        self.assertIn("error", error)

    def test_rejects_invalid_tasks(self):
        status, error = self.request("POST", "/api/tasks", {"title": "  "})
        self.assertEqual(status, 400)
        self.assertIn("error", error)

        status, error = self.request(
            "POST", "/api/tasks", {"title": "Tarea", "status": "unknown"}
        )
        self.assertEqual(status, 400)
        self.assertIn("error", error)

        status, error = self.request(
            "POST", "/api/tasks", {"title": "Tarea", "status": ["completed"]}
        )
        self.assertEqual(status, 400)
        self.assertIn("error", error)

    def test_serves_frontend(self):
        with urlopen(self.base_url + "/") as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"Gestor de tareas", response.read())

    def test_preflight_requires_ready_label_and_complete_sections(self):
        body = "\n".join(
            f"{heading}\nContenido de prueba."
            for heading in (
                "### Objetivo",
                "### Contexto",
                "### Archivos sugeridos",
                "### Criterios de aceptación",
                "### Restricciones",
                "### Comando de validación",
            )
        )
        event = {
            "issue": {
                "labels": [{"name": "ai-ready"}],
                "body": body,
            }
        }
        validate_ai_ready(event)

        event["issue"]["labels"].append({"name": "db-critical"})
        with self.assertRaisesRegex(ValueError, "Etiquetas bloqueantes"):
            validate_ai_ready(event)

        event["issue"]["labels"] = [{"name": "ai-ready"}]
        event["issue"]["body"] = body.replace(
            "### Restricciones\nContenido de prueba.", "### Restricciones\n"
        )
        with self.assertRaisesRegex(ValueError, "no puede estar vacía"):
            validate_ai_ready(event)


if __name__ == "__main__":
    unittest.main()
