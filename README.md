# crud-ci-demo

API REST de tareas con FastAPI + SQLite, pensada como proyecto de control para probar un pipeline de CI/CD con deploy a S3 y EC2.

## Estructura

```
src/crud_app/      código (api.py = FastAPI, repository.py = CRUD SQLite, cli.py = CLI)
tests/             pruebas con pytest
deploy/            user data y política IAM para EC2
.github/workflows/ci.yml   pipeline: lint -> tests (matriz) -> build -> deploy a S3
```

## Uso local (Windows / PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

uvicorn crud_app.api:app --reload
```

Documentación interactiva: http://127.0.0.1:8000/docs

| Método | Ruta              | Descripción                       |
|--------|-------------------|-----------------------------------|
| GET    | `/health`         | Estado y versión                  |
| GET    | `/tasks`          | Listar tareas                     |
| POST   | `/tasks`          | Crear `{"title": "..."}` → 201    |
| GET    | `/tasks/{id}`     | Ver una tarea                     |
| PATCH  | `/tasks/{id}`     | Editar `{"title"?, "done"?}`      |
| DELETE | `/tasks/{id}`     | Borrar → 204                      |

Variables de entorno: `HOST` (0.0.0.0), `PORT` (8000), `CRUD_DB_PATH` (tasks.db). El comando `crud-api` arranca uvicorn con ellas.

También sigue disponible la CLI: `crud-app add "Comprar pan"`, `crud-app list`, etc.

## EC2 (la instancia jala de S3)

El pipeline solo publica en `s3://narvalla-demos/crud-ci-demo/latest/`. La instancia revisa ese prefijo cada minuto; si el `.whl` cambió, lo instala y reinicia la API.

```
push a main -> CI pasa -> deploy sube a S3 -> EC2 (timer cada 60 s) sincroniza -> reinicia crud-api
```

1. **Rol IAM** para EC2 con la política `deploy/ec2-s3-read-policy.json` (solo lectura de `crud-ci-demo/latest/`).
2. **Lanzar la instancia**: Amazon Linux 2023, con ese rol, y en *Advanced details → User data* pega `deploy/user-data.sh`.
3. **Security Group**: entrada TCP 8000 (o pon Nginx delante en el 80).
4. Probar: `curl http://<ip-publica>:8000/health`.

En la instancia:

```bash
systemctl status crud-api                 # la API
systemctl list-timers crud-api-pull.timer # cuándo vuelve a revisar S3
journalctl -u crud-api-pull -n 20         # qué desplegó
sudo /opt/crud-api/pull.sh                # forzar una revisión ya
```

La base SQLite vive en `/opt/crud-api/data/tasks.db` y no se toca en los deploys. La API corre con un solo worker porque SQLite admite un solo escritor.

## Checks (los mismos que corre CI)

```powershell
ruff check .
ruff format --check .
pytest
```

`pytest` exige al menos 80 % de cobertura; si baja, falla el pipeline.

## Pipeline

Corre en cada push (cualquier rama), en pull requests y a mano (`workflow_dispatch`).

1. **lint** – `ruff check` y `ruff format --check`.
2. **test** – pytest en Ubuntu y Windows con Python 3.10, 3.12 y 3.13; sube `coverage.xml`.
3. **build** – genera wheel y sdist en `dist/` como artefacto.
4. **deploy** – solo si los tres anteriores pasaron **y** es un push a `main`. Sube `dist/` a:
   - `s3://<S3_BUCKET>/crud-ci-demo/<sha-del-commit>/` (versión fija por commit)
   - `s3://<S3_BUCKET>/crud-ci-demo/latest/` (siempre el último deploy)

### Configuración en GitHub (Settings → Secrets and variables → Actions)

| Tipo     | Nombre                  | Valor                          |
|----------|-------------------------|--------------------------------|
| Secret   | `AWS_ACCESS_KEY_ID`     | access key del usuario IAM     |
| Secret   | `AWS_SECRET_ACCESS_KEY` | secret key del usuario IAM     |
| Variable | `S3_BUCKET`             | nombre del bucket (sin `s3://`) |
| Variable | `AWS_REGION`            | región del bucket, ej. `us-east-1` |

Permisos mínimos del usuario IAM sobre el bucket: `s3:ListBucket` en `arn:aws:s3:::<bucket>` y `s3:PutObject`, `s3:DeleteObject` en `arn:aws:s3:::<bucket>/crud-ci-demo/*`.

Para comprobar que el CI detecta fallos, rompe algo a propósito (por ejemplo cambia un `assert` o deja una importación sin usar) y haz push: el deploy no debe ejecutarse.
