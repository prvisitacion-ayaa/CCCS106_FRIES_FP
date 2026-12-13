[project]
name = "learn2earn"
version = "1.0.0"
description = "Learn2Earn: an academic note-sharing and reward platform for CSPC students."
readme = "README.md"
requires-python = ">=3.12"
license = { text = "MIT" }
dependencies = [
    "flet==0.86.5",
    "flet-desktop==0.86.5",
    "flet-cli==0.86.5",
    "flet-web==0.86.5",
    "scikit-learn==1.9.1",
    "pytest==9.2.0",
    "pytest-cov==6.2.1",
    "ruff==0.16.9",
    "pypdf==6.17.0",
    "fastapi==0.144.0",
]

[tool.flet]
org = "ph.edu.cspc"
product = "Learn2Earn"
company = "CSPC College of Computer Studies"
copyright = "Copyright (c) 2026 Learn2Earn Team"

[tool.flet.app]
path = "src"

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
addopts = "-q"

[tool.coverage.run]
source = ["src/viewmodels", "src/data", "src/services"]

[tool.ruff]
line-length = 100
src = ["src", "tests"]
target-version = "py312"
extend-exclude = ["build", "dist", ".venv"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "D1"]
ignore = ["D107"]

[tool.ruff.lint.per-file-ignores]
"tests/*" = ["E501", "D"]
"src/data/seed.py" = ["E501"]
"src/views/*" = ["E501"]
"src/**/__init__.py" = ["D104"]

