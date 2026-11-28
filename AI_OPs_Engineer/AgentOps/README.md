`uv` is a standalone command-line tool (CLI application) written entirely in Rust. It is an infrastructure tool that replaces and radically accelerates traditional Python packaging tools.

`uv init realthor --python 3.12`: This will create a folder with the name 'realthor' and add following files

```text
realthor/
├── .gitignore
├── .python-version
├── pyproject.toml
├── README.md
└── src/
    └── realthor/
        └── __init__.py

`uv add openai python-dotenv pandas ipykernel`: Creates a .venv and installs given packages, also adds them as dependencies in pyproject.toml