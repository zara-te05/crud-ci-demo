# crud-ci-demo

CRUD mínimo de tareas en Python (SQLite + CLI), pensado como proyecto de control para probar un pipeline de CI/CD.

## Estructura

```
src/crud_app/      código (repository.py = CRUD, cli.py = comandos)
tests/             pruebas con pytest
.github/workflows/ci.yml   pipeline: lint -> tests (matriz) -> build -> deploy a S3
```

## Uso local (Windows / PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

crud-app add "Comprar pan"
crud-app list
crud-app update 1 --done
crud-app delete 1
```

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
