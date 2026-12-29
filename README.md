# RepositorioGestor

Piloto público de un CRUD de tareas y de un flujo de trabajo asistido por agentes de IA. La aplicación usa Python y SQLite en el backend y JavaScript sin dependencias en el frontend; no requiere instalar paquetes para ejecutarse localmente.

> Este repositorio es un laboratorio público. No uses secretos, datos reales ni código sensible. La ejecución con OpenAI envía el contexto de la issue y el código pertinente al proveedor externo.

## Ejecutar localmente

Requisitos: Python 3.11 o superior.

```bash
python backend/app.py
```

Abre <http://127.0.0.1:8000>. La base SQLite se crea en `data/tasks.sqlite3`; se puede cambiar con la variable de entorno `TASKS_DB`. El servidor escucha solo en `127.0.0.1` por defecto y es para desarrollo, no para despliegue productivo.

## API

| Método | Ruta | Resultado |
| --- | --- | --- |
| `GET` | `/api/tasks` | Lista tareas |
| `GET` | `/api/tasks/{id}` | Consulta una tarea |
| `POST` | `/api/tasks` | Crea una tarea |
| `PUT` | `/api/tasks/{id}` | Actualiza una tarea |
| `DELETE` | `/api/tasks/{id}` | Elimina una tarea |

Una tarea tiene `title` (obligatorio, hasta 200 caracteres), `description` (opcional, hasta 2.000) y `status` (`pending`, `in_progress` o `completed`).

## Pruebas

```bash
python -m unittest discover -s backend -p 'test_*.py'
```

El comando anterior ejecuta las pruebas y no requiere dependencias externas. El workflow CI ejecuta las pruebas y verifica la sintaxis de Python en pushes a `main` y pull requests.

## Flujo de agente

El flujo es issue `ai-ready` → `/ai-run` → OpenCode/OpenAI → PR → CI → revisión humana. El orquestador valida la issue y usa el modelo `openai/gpt-5.4`. Descarga la última versión estable de OpenCode y comprueba su SHA-256 y opciones de línea de comandos antes de ejecutar el agente. Por seguridad, falla si la última versión pertenece a una versión principal distinta de la 2 hasta que se revise la compatibilidad. El preflight también puede ejecutarse manualmente con un evento JSON de GitHub (`python scripts/validate-ai-ready.py <archivo-evento>`).

### Activar el orquestador

Antes de ejecutar `.github/workflows/ai-orchestrator.yml`:

- Crear el secret `OPENAI_API_KEY` con una clave válida de la API de OpenAI (la facturación de API es independiente de una suscripción de ChatGPT).
- Habilitar GitHub Actions y confirmar que las políticas del repositorio permiten este workflow.
- Probarlo primero con una issue pequeña y no sensible.

El workflow usa `GITHUB_TOKEN` para descargar la release y crear el PR, limita a una ejecución simultánea por repositorio y no configura auto-merge. El agente no recibe ese token, pero sí tiene acceso a la clave de OpenAI y puede ejecutar comandos en el runner; usa solo issues y código de confianza. Tras ejecutarse se rechazan cambios en algunas rutas sensibles y PRs de más de 20 archivos, pero esto no es una barrera completa: revisa todos los cambios. La suma de verificación procede de la misma release y detecta cambios en el archivo descargado, no una publicación maliciosa. Una protección de rama debe exigir CI y aprobación humana; CODEOWNERS por sí solo no activa esas reglas. Los PR creados con `GITHUB_TOKEN` pueden requerir aprobación adicional para ejecutar workflows; verifica que CI efectivamente se ejecute en cada PR.

## Estructura

```text
.github/
  ISSUE_TEMPLATE/ai-ready.yml
  workflows/ci.yml
  workflows/ai-orchestrator.yml
  pull_request_template.md
backend/
  app.py
  test_app.py
frontend/
  index.html
  app.js
  styles.css
scripts/
  ai-workflow.py
  validate-ai-ready.py
```

## Pendiente para completar el diseño

Todavía no se crearon `docs/guia-operacion-ia.md`, `docs/matriz-resultados.md`, `metrics/ai-delivery-log.csv` ni `CODEOWNERS`. El orquestador necesita estar en la rama predeterminada y tener `OPENAI_API_KEY` configurada en Actions Secrets. La protección de rama y la revisión humana requieren configuración en GitHub.
