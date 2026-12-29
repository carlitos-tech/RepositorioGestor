import json
import os
import sqlite3
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
DB_PATH = Path(os.environ.get("TASKS_DB", ROOT / "data" / "tasks.sqlite3"))
STATUSES = {"pending", "in_progress", "completed"}
MAX_BODY_BYTES = 1_000_000


class RequestError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


@contextmanager
def connect_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL CHECK(status IN ('pending', 'in_progress', 'completed')),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            )
            """
        )
        connection.commit()
        yield connection
    except BaseException:
        connection.rollback()
        raise
    else:
        connection.commit()
    finally:
        connection.close()


def task_dict(row):
    return dict(row)


def validate_task(payload):
    if not isinstance(payload, dict):
        raise RequestError(400, "El cuerpo debe ser un objeto JSON.")

    title = payload.get("title")
    description = payload.get("description", "")
    status = payload.get("status", "pending")

    if not isinstance(title, str) or not title.strip():
        raise RequestError(400, "El título es obligatorio.")
    if len(title.strip()) > 200:
        raise RequestError(400, "El título no puede superar 200 caracteres.")
    if not isinstance(description, str):
        raise RequestError(400, "La descripción debe ser texto.")
    if len(description) > 2000:
        raise RequestError(400, "La descripción no puede superar 2.000 caracteres.")
    if not isinstance(status, str) or status not in STATUSES:
        raise RequestError(400, "El estado debe ser pending, in_progress o completed.")

    return title.strip(), description.strip(), status


class TaskHandler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise RequestError(400, "Content-Length inválido.") from error
        if length <= 0 or length > MAX_BODY_BYTES:
            raise RequestError(400, "El cuerpo de la solicitud está vacío o supera el límite.")
        try:
            return json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise RequestError(400, "El cuerpo debe contener JSON válido.") from error

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/api/tasks":
                with connect_db() as connection:
                    rows = connection.execute(
                        "SELECT * FROM tasks ORDER BY id DESC"
                    ).fetchall()
                return self.send_json(200, [task_dict(row) for row in rows])

            task_id = self.task_id_from_path(path)
            if task_id is not None:
                with connect_db() as connection:
                    row = connection.execute(
                        "SELECT * FROM tasks WHERE id = ?", (task_id,)
                    ).fetchone()
                if row is None:
                    raise RequestError(404, "No se encontró la tarea.")
                return self.send_json(200, task_dict(row))

            static_files = {
                "/": ("index.html", "text/html; charset=utf-8"),
                "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            }
            if path in static_files:
                filename, content_type = static_files[path]
                content = (FRONTEND / filename).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(content)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                return self.wfile.write(content)
            raise RequestError(404, "Ruta no encontrada.")
        except RequestError as error:
            self.send_json(error.status, {"error": error.message})

    def do_POST(self):
        if urlsplit(self.path).path != "/api/tasks":
            return self.send_json(404, {"error": "Ruta no encontrada."})
        try:
            title, description, status = validate_task(self.read_json())
            with connect_db() as connection:
                cursor = connection.execute(
                    "INSERT INTO tasks (title, description, status) VALUES (?, ?, ?)",
                    (title, description, status),
                )
                row = connection.execute(
                    "SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)
                ).fetchone()
            self.send_json(201, task_dict(row))
        except RequestError as error:
            self.send_json(error.status, {"error": error.message})

    def do_PUT(self):
        task_id = self.task_id_from_path(urlsplit(self.path).path)
        if task_id is None:
            return self.send_json(404, {"error": "Ruta no encontrada."})
        try:
            payload = self.read_json()
            if not isinstance(payload, dict):
                raise RequestError(400, "El cuerpo debe ser un objeto JSON.")
            with connect_db() as connection:
                current = connection.execute(
                    "SELECT * FROM tasks WHERE id = ?", (task_id,)
                ).fetchone()
                if current is None:
                    raise RequestError(404, "No se encontró la tarea.")
                merged = {
                    "title": payload.get("title", current["title"]),
                    "description": payload.get("description", current["description"]),
                    "status": payload.get("status", current["status"]),
                }
                title, description, status = validate_task(merged)
                connection.execute(
                    """
                    UPDATE tasks
                    SET title = ?, description = ?, status = ?,
                        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                    WHERE id = ?
                    """,
                    (title, description, status, task_id),
                )
                row = connection.execute(
                    "SELECT * FROM tasks WHERE id = ?", (task_id,)
                ).fetchone()
            self.send_json(200, task_dict(row))
        except RequestError as error:
            self.send_json(error.status, {"error": error.message})

    def do_DELETE(self):
        task_id = self.task_id_from_path(urlsplit(self.path).path)
        if task_id is None:
            return self.send_json(404, {"error": "Ruta no encontrada."})
        with connect_db() as connection:
            cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        if cursor.rowcount == 0:
            return self.send_json(404, {"error": "No se encontró la tarea."})
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    @staticmethod
    def task_id_from_path(path):
        prefix = "/api/tasks/"
        if not path.startswith(prefix):
            return None
        value = path[len(prefix):]
        if not value.isdecimal() or int(value) < 1:
            return None
        return int(value)

    def log_message(self, format_string, *args):
        super().log_message(format_string, *args)


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), TaskHandler)
    print(f"Task CRUD listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
