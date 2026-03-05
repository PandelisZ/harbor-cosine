# AGENTS.md

This repository is currently empty at the visible root; there are no detected source files or build manifests yet.

Guidance for agents:
- Keep changes minimal and intentional until a project structure exists.
- Before adding files, inspect the target directory and follow the naming/language conventions of sibling files.
- Do not assume a stack. Detect the ecosystem from manifest files first (for example: `package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`).
- Use the project’s native build/test commands once a manifest exists; do not invent extra tooling or config.
- If you introduce a new subsystem, document how to run and test it in the relevant project files.
- Prefer small, direct implementations over scaffolding-heavy setups.
