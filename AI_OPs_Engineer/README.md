
New Packages used :

`click`: (Command Line Interface Creation kit)-> designed to build cli interfaces with little code
- This is an alternate to `argparse` module
- `@click.command`: converts any reagular python function into a command-line executable
- `@click.option`: for optional parameters
- `@click.argument`: for positional arguments

------------------------------------------

usage of `pyproject.toml`
It is essentially a standardized place to configure your Python project's packaging, dependencies, and build process.

tells Python development tools:
1. How to build your project into an installable package.
2. Which build tool to use.
3. What your project is called and which version it has.
4. Which Python version is required.
5. Which external libraries your project depends on.
6. Which commands users can execute after installing your project.

import pypandoc

md = r"""# Understanding `pyproject.toml`

## 1. What is `pyproject.toml`?

`pyproject.toml` is the central configuration file for a modern Python project.

It tells Python development and packaging tools:

1. How to build the project into an installable package.
2. Which build tool to use.
3. What the project is called and which version it has.
4. Which Python version is required.
5. Which external libraries the project depends on.
6. Which commands users can execute after installing the project.

It is a standardized place to configure a Python project's packaging, dependencies, and build process.

The file has four main sections:

| Section | Purpose |
|---|---|
| `[build-system]` | Defines how to build the Python package |
| `[tool.hatchling.build.targets.wheel]` | Configures which package files go into the wheel |
| `[project]` | Defines project metadata and runtime dependencies |
| `[project.scripts]` | Defines executable command-line entry points |

---

`A Wheel is a built distribution format for Python packages. Think of it as a ready-to-install bundle containing your packaged Python code and metadata.`

## 3. `[build-system]`

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

This section tells Python packaging tools how to build the project.

### 3.1 `requires = ["hatchling"]`

[Hatchling](https://hatch.pypa.io/latest/) is a Python build backend. It converts a Python project into distributable package formats, such as:

- **Wheel (`.whl`):** A built distribution that can be installed by tools such as `pip`.
- **Source distribution (`.tar.gz`):** An archive containing source files and packaging metadata, from which a distribution can be built.

For example, suppose the project looks like this:

```text
realthor/
├── pyproject.toml
└── src/
    └── realthor/
        ├── __init__.py
        └── main.py
```

When someone runs:

```bash
pip install .
```

the packaging frontend reads the build configuration and uses the declared backend to build and install the project.

`requires = ["hatchling"]` tells the frontend that Hatchling must be available in the isolated build environment.

### 3.2 `build-backend = "hatchling.build"`

This identifies the backend that performs the build.

- `hatchling` is the Python module.
- `build` is the backend interface exposed by that module.

In short:

| Setting | Meaning |
|---|---|
| `requires` | Which build tool must be available? |
| `build-backend` | Which backend should perform the build? |

Other Python build backends include:

- `setuptools.build_meta`
- `flit_core.buildapi`
- `hatchling.build`
- `poetry.core.masonry.api`

**Important:** Hatchling is a packaging/build tool. It is not a library that your application normally imports at runtime.

---

## 4. `[tool.hatchling.build.targets.wheel]`

```toml
[tool.hatchling.build.targets.wheel]
packages = ["src/realthor"]
```

This is a tool-specific configuration section. The `tool.hatchling` prefix means these settings are for Hatchling.

A **wheel** is a built Python distribution. It normally has a `.whl` extension and can be installed without rebuilding the source project.

For example:

```bash
pip install dist/realthor-0.5.0-py3-none-any.whl
```

### 4.1 What does `packages` mean?

```toml
packages = ["src/realthor"]
```

This tells Hatchling to include the `realthor` package located at `src/realthor` in the wheel.

Example project layout:

```text
realthor/
├── pyproject.toml
├── README.md
├── tests/
└── src/
    └── realthor/
        ├── __init__.py
        ├── main.py
        ├── utils.py
        └── agents/
            ├── __init__.py
            └── executor.py
```

Here:

- `src/realthor` is the directory path on disk.
- `realthor` is the Python package name used in imports, for example `import realthor`.

### 4.2 Why use a `src` layout?

The `src` layout separates importable application code from the project root.

Benefits include:

- Reduces accidental imports from the repository root during development.
- Makes it easier to test the installed package rather than relying on the current working directory.
- Keeps source code separate from tests, documentation, and configuration.

The `packages` setting controls what Hatchling includes in the wheel. It does not mean that every file in the repository is automatically packaged.

---

## 5. `[project]`

```toml
[project]
name = "realthor"
version = "0.5.0"
description = "RealThor demos — sandboxed code execution concept walkthrough"
requires-python = ">=3.12"
dependencies = [
    "click>=8.0.0",
    "langchain>=1.3.0",
    "langchain-openai>=1.2.1",
    "langgraph>=1.2.0",
    "pandas>=2.0.0",
    "python-dotenv>=1.0.0",
    "pyyaml>=6.0",
]
```

This section defines standard project metadata and runtime dependencies.

### 5.1 `name`

```toml
name = "realthor"
```

This is the project's **distribution name**. It identifies the project to package installers and package repositories.

For example, after publishing a package to a package index, a user could install it with:

```bash
pip install realthor
```

The distribution name and the Python import package name do not have to be identical, although they commonly are.

### 5.2 `version`

```toml
version = "0.5.0"
```

This identifies the project release version.

A common convention is Semantic Versioning:

```text
MAJOR.MINOR.PATCH
```

| Version change | Common use |
|---|---|
| `0.5.0` → `0.6.0` | New functionality or other minor release changes |
| `0.5.0` → `0.5.1` | Bug fixes |
| `0.x.y` → `1.0.0` | First stable major release |

The exact rules for incrementing versions are a project/release policy. The version field itself does not automatically determine whether a change is breaking.

### 5.3 `description`

```toml
description = "RealThor demos — sandboxed code execution concept walkthrough"
```

A short description of the project. Package indexes and other tools can display this metadata to help people understand what the project does.

### 5.4 `requires-python`

```toml
requires-python = ">=3.12"
```

This declares the supported minimum Python version.

For this example:

- Python 3.11: Does not satisfy the requirement.
- Python 3.12: Satisfies the requirement.
- Python 3.13: Satisfies the requirement.
- Python 3.14: Satisfies the declared version constraint, but actual compatibility still depends on the project and its dependencies.

Check the Python version in your current environment with:

```bash
python --version
```

This field declares compatibility; it does not install Python for you.

### 5.5 `dependencies`

```toml
dependencies = [
    "click>=8.0.0",
    "langchain>=1.3.0",
    "langchain-openai>=1.2.1",
    "langgraph>=1.2.0",
    "pandas>=2.0.0",
    "python-dotenv>=1.0.0",
    "pyyaml>=6.0",
]
```

This lists the external Python distributions that the application needs at runtime.

For example:

```toml
"langchain>=1.3.0"
```

means:

- Distribution name: `langchain`
- Version constraint: `1.3.0` or higher

Likewise:

```toml
"pandas>=2.0.0"
```

means that a pandas version satisfying `>=2.0.0` is required.

#### What each dependency is used for

| Dependency | Purpose |
|---|---|
| `click` | Building command-line interfaces |
| `langchain` | Framework for building LLM applications |
| `langchain-openai` | OpenAI integrations for LangChain |
| `langgraph` | Building stateful, graph-based workflows and agents |
| `pandas` | Data manipulation and analysis |
| `python-dotenv` | Loading environment variables from `.env` files |
| `pyyaml` | Reading and writing YAML files |

#### Why declare dependencies here?

Imagine another developer clones your repository. Without dependency metadata, they would need to discover and install the libraries required by the project.

With dependencies declared in `pyproject.toml`, they can install the project and its declared runtime dependencies using:

```bash
pip install .
```

The installer reads the package metadata and resolves the dependencies.

#### Important: minimum versions are not exact pins

A requirement such as:

```toml
"pandas>=2.0.0"
```

does not lock pandas to one exact version. It permits any version satisfying that constraint, subject to dependency resolution and compatibility.

For more reproducible installations, projects commonly use a lockfile or a separate pinned requirements file. A `pyproject.toml` dependency list alone is not necessarily a complete environment lock.

---

## 6. `[project.scripts]`

```toml
[project.scripts]
demo-a = "demo_01_A:main"
demo-b = "demo_01_B:main"
demo-c = "demo_02:main"
eval-b = "eval_demo_b:main"
```

This section defines command-line entry points.

It allows a Python function to be exposed as a shell command after the project is installed.

### 6.1 Understand the syntax

```toml
command-name = "python_module:function_name"
```

For example:

```toml
demo-a = "demo_01_A:main"
```

This tells the installer to create a command named `demo-a`. When the command is run, its generated launcher imports the `demo_01_A` module and calls its `main` function.

### 6.2 Example Python module

Suppose `demo_01_A.py` contains:

```python
def main():
    print("Running Demo A")


if __name__ == "__main__":
    main()
```

If the project is installed and the entry point is configured correctly, you can run:

```bash
demo-a
```

Expected output:

```text
Running Demo A
```

You do not have to type:

```bash
python demo_01_A.py
```

The installed command invokes the configured function.

### 6.3 Understanding the four commands in the example

| Shell command | Module | Function called |
|---|---|---|
| `demo-a` | `demo_01_A` | `main()` |
| `demo-b` | `demo_01_B` | `main()` |
| `demo-c` | `demo_02` | `main()` |
| `eval-b` | `eval_demo_b` | `main()` |

### 6.4 Important: module paths must be importable

The module named before the colon must be importable in the installed environment.

There is a detail worth checking in the example configuration:

```toml
[tool.hatchling.build.targets.wheel]
packages = ["src/realthor"]

[project.scripts]
demo-a = "demo_01_A:main"
```

The wheel configuration explicitly includes the `realthor` package, but the script points to a top-level module named `demo_01_A`.

If the file is actually located at:

```text
src/realthor/demo_01_A.py
```

then the package-qualified entry point is generally:

```toml
[project.scripts]
demo-a = "realthor.demo_01_A:main"
```

The same principle applies to the other commands:

```toml
[project.scripts]
demo-a = "realthor.demo_01_A:main"
demo-b = "realthor.demo_01_B:main"
demo-c = "realthor.demo_02:main"
eval-b = "realthor.eval_demo_b:main"
```

If the modules are standalone files outside the `realthor` package, configure their inclusion and import paths accordingly. Do not change the entry points blindly; first check where the files actually live.

---

## 7. How everything works together

Consider this project structure:

```text
realthor/
├── pyproject.toml
└── src/
    └── realthor/
        ├── __init__.py
        ├── demo_01_A.py
        ├── demo_01_B.py
        ├── demo_02.py
        ├── eval_demo_b.py
        └── utils.py
```

When you run:

```bash
pip install -e .
```

the general process is:

1. **Read project configuration:** `pip` reads `pyproject.toml`.
2. **Initialize the build backend:** The build frontend makes Hatchling available in an isolated build environment as needed.
3. **Read project metadata:** The installer identifies the project name, version, Python requirement, and dependencies.
4. **Resolve dependencies:** The installer finds and installs compatible dependency versions.
5. **Install the project:** The project is installed in editable mode.
6. **Register entry points:** The configured command-line scripts are made available in the environment.

Conceptually:

```text
                 pyproject.toml
                        |
          +-------------+-------------+
          |             |             |
      Build system    Project       Scripts
          |           metadata         |
       Hatchling       |          demo-a, demo-b,
          |        Dependencies      demo-c, eval-b
          |        Python version
          |        Name and version
          |
       Build/install project
```

### Regular versus editable installation

| Command | Meaning |
|---|---|
| `pip install .` | Installs the project normally |
| `pip install -e .` | Installs the project in editable mode |

Editable installation is particularly useful during development. Changes to source files are generally reflected without reinstalling the project, although changes to packaging metadata or entry-point configuration may require reinstalling.

---

## 8. Why not just use `requirements.txt`?

A common question is: if `requirements.txt` can list dependencies, why do we need `pyproject.toml`?

They solve related but different problems.

| Capability | `requirements.txt` | `pyproject.toml` |
|---|---|---|
| List dependencies | Yes | Yes |
| Standard project name and version metadata | No standard project metadata | Yes |
| Standard Python version requirement | No | Yes |
| Build backend configuration | No | Yes |
| Package build configuration | No | Yes, through the build tool's settings |
| Standard CLI entry points | No | Yes |
| Project installation metadata | Not by itself | Yes |

A `requirements.txt` file might look like:

```text
langchain
langgraph
pandas
python-dotenv
```

This tells a package installer which requirements to install when that file is supplied. It does not, by itself, define how to build your project as a distributable package or which CLI commands the installed package should expose.

`pyproject.toml` provides standardized project and packaging metadata.

The two files can coexist. For example, a team may use `pyproject.toml` for project metadata and dependencies, and a lockfile or requirements file for a particular deployment workflow.

---

## 9. Practical commands to know

Run these commands from the project root—the directory containing `pyproject.toml`.

| Command | What it does |
|---|---|
| `python --version` | Shows the active Python version |
| `pip install .` | Installs the current project |
| `pip install -e .` | Installs the current project in editable mode |
| `pip install build` | Installs the `build` frontend |
| `python -m build` | Builds source and wheel distributions |
| `pip uninstall realthor` | Uninstalls the distribution |

After running:

```bash
python -m build
```

a typical build produces files under `dist/`, such as:

```text
dist/
├── realthor-0.5.0.tar.gz
└── realthor-0.5.0-py3-none-any.whl
```

The exact wheel filename can vary depending on the package's compatibility tags.

### Optional dependencies

You may also encounter:

```toml
[project.optional-dependencies]
dev = [
    "pytest",
    "ruff",
]
```

These are optional dependency groups. They are not installed as normal runtime dependencies unless requested.

You can install the project with this group using:

```bash
pip install -e ".[dev]"
```

This is useful for development tools such as test runners, linters, and formatters.

---

## 10. Five concepts to understand deeply

If you are moving from running individual Python scripts to building professional Python applications, understand these concepts:

1. **Module:** Usually a Python file that can be imported.
2. **Package:** An importable namespace that organizes modules and subpackages.
3. **Build backend:** The tool responsible for creating distributable packages from project source.
4. **Dependencies:** External packages required by your application.
5. **Editable installation:** A development installation mode that points to your working source tree.
6. **Entry points:** Metadata that exposes Python functions as executable commands.

## 11. Final takeaway

Think of `pyproject.toml` as the instruction manual for your Python project:

- `[build-system]` tells packaging tools how to build it.
- `[tool.hatchling.build.targets.wheel]` tells Hatchling what package to include in the wheel.
- `[project]` describes the project and declares its runtime dependencies.
- `[project.scripts]` defines commands that users can execute after installation.

The key distinction is that `pyproject.toml` is not your application code. It is project configuration that allows tools such as `pip` and Hatchling to install, build, and expose your application in a standardized way.
"""

output_path = "/mnt/data/understanding_pyproject_toml.md"
pypandoc.convert_text(md, "md", format="md", outputfile=output_path, extra_args=["--standalone"])
print(output_path)
