# crud-ci-demo

API REST de tareas con FastAPI + SQLite, pensada como proyecto de control para probar un pipeline de CI/CD con deploy a S3 y EC2.

## Estructura

```
src/crud_app/      código (api.py = FastAPI, repository.py = CRUD SQLite, cli.py = CLI)
tests/             pruebas con pytest
deploy/            servicio systemd para EC2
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

## EC2 (manual, primera vez)

En una instancia Amazon Linux 2023 con Python 3.10+ y un rol/credenciales con lectura al bucket:

```bash
sudo mkdir -p /opt/crud-api/data && sudo chown -R ec2-user /opt/crud-api
python3 -m venv /opt/crud-api/venv
aws s3 cp s3://<S3_BUCKET>/crud-ci-demo/latest/ /tmp/dist/ --recursive
/opt/crud-api/venv/bin/pip install /tmp/dist/*.whl
sudo cp deploy/crud-api.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now crud-api
curl localhost:8000/health
```

Abre el puerto 8000 en el Security Group (o pon Nginx delante en el 80). La API corre con un solo worker porque SQLite admite un solo escritor.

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
