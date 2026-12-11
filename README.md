# crud-ci-demo

CRUD mínimo de tareas en Python (SQLite + CLI), pensado como proyecto de control para probar un pipeline de CI/CD.

## Estructura

```
src/crud_app/      código (repository.py = CRUD, cli.py = comandos)
tests/             pruebas con pytest
.github/workflows/ci.yml   pipeline: lint -> tests (matriz) -> build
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

1. **lint** – `ruff check` y `ruff format --check`.
2. **test** – pytest en Ubuntu y Windows con Python 3.10, 3.12 y 3.13; sube `coverage.xml`.
3. **build** – genera wheel y sdist en `dist/` como artefacto.

Para comprobar que el CI detecta fallos, rompe algo a propósito (por ejemplo cambia un `assert` o deja una importación sin usar) y haz push.
