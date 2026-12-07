# Proposal

## Why

The name `crux` is not available on PyPI: a different project uses it. The project needs one name that it can publish, and the same name for the package, the command, and the files on the user's computer. The GitHub repository is already `freneticdisc/cruxai`. Nothing is published yet and there are no users, so a rename is easy now.

## What Changes

- **BREAKING** The command is `cruxai`, not `crux`. This includes the subcommands, for example `cruxai config path`.
- A second command, `crai`, is a short name for `cruxai`. It runs the same program.
- **BREAKING** The environment variable for the configuration path is `CRUXAI_CONFIG`, not `CRUX_CONFIG`.
- **BREAKING** The user configuration directory and the default cache directory are the platform directories for `cruxai`, not for `crux`. The tool does not read the old `crux` directories.
- The distribution name in `pyproject.toml` is `cruxai`. The import package is `cruxai` (`src/cruxai/`).
- Messages start with `cruxai:`. The help text, the bundled `config.yaml` comments, and `README.md` use the new name. The README keeps the "Classify, Route, Unify, eXecute" tagline.
- The `cli` and `config` specs use the new names.

Pipeline stages and cache layers that this change affects:

- Classify, Route, Unify, eXecute: no change in behavior. Only names change.
- Full-request cache and subcomponent cache: the default cache directory changes from `crux` to `cruxai`. There is no cache content yet.

Out of scope:

- A copy or move of files from the old `crux` configuration or cache directories.
- The GitHub repository rename. The user did this already.
- The project context text in `openspec/config.yaml`.
- Archived changes in `openspec/changes/archive/`. They keep the old name as history.
- The release workflow and the PyPI publication. A separate change adds them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `cli`: the command name is `cruxai` in all requirements and scenarios. A new requirement adds the short command name `crai`.
- `config`: the environment variable is `CRUXAI_CONFIG`, and the configuration and cache directories are the platform directories for `cruxai`.

## Impact

- Code: `src/crux/` moves to `src/cruxai/`. All imports, `APP_NAME`, `ENV_VAR`, the message prefix, and the help text change. `tests/` changes the same names and the monkeypatch targets.
- `pyproject.toml`: `name = "cruxai"`, `cruxai = "cruxai.cli:main"`, and `crai = "cruxai.cli:main"`. `uv.lock` changes the project name.
- Documentation: `README.md`.
- Users: none yet. A developer with a local `crux` configuration directory must run `cruxai config init` again or copy the file.
