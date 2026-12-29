import json
import sys


REQUIRED_SECTIONS = (
    "### Objetivo",
    "### Contexto",
    "### Archivos sugeridos",
    "### Criterios de aceptación",
    "### Restricciones",
    "### Comando de validación",
)
BLOCKING_LABELS = {"human-only", "security-review", "db-critical"}


def validate(event):
    issue = event.get("issue", {})
    labels = {label.get("name") for label in issue.get("labels", [])}

    if "ai-ready" not in labels:
        raise ValueError("La issue necesita la etiqueta ai-ready.")
    blocked = sorted(labels & BLOCKING_LABELS)
    if blocked:
        raise ValueError(f"Etiquetas bloqueantes presentes: {', '.join(blocked)}.")

    body = issue.get("body") or ""
    missing = [section for section in REQUIRED_SECTIONS if section not in body]
    if missing:
        raise ValueError("Faltan secciones obligatorias: " + ", ".join(missing))

    for section in REQUIRED_SECTIONS:
        start = body.find(section) + len(section)
        next_heading = body.find("\n### ", start)
        content = body[start:] if next_heading == -1 else body[start:next_heading]
        if not content.strip():
            raise ValueError(f"La sección {section} no puede estar vacía.")


def main():
    if len(sys.argv) != 2:
        print("Uso: validate-ai-ready.py <ruta-evento-github>", file=sys.stderr)
        return 2
    try:
        with open(sys.argv[1], encoding="utf-8") as event_file:
            validate(json.load(event_file))
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Preflight rechazado: {error}", file=sys.stderr)
        return 1
    print("Preflight aprobado: issue ai-ready elegible.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
