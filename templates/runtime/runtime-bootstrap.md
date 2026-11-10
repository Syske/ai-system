# Runtime: Bootstrap

Extends:

- runtime-base.md

---

# Purpose

Document the environment context that all downstream runtimes consume: what it
contains and where each field is computed.

Bootstrap Runtime describes the environment context composition (see
`cli/services/environment.py` `paths()` — computed per session and rendered by
the PromptBuilder). It does not produce or persist it.

Bootstrap Runtime does not manage workspace state, resolve project configuration, or implement business logic.

---

## Governance

This Runtime is bound by:

- AI Operating Rules: governance/AI_OPERATING_RULES.md
- Source of Truth: governance/SOURCE_OF_TRUTH.md
- Context Loading: governance/CONTEXT_LOADING.md
- Repository First: governance/REPOSITORY_FIRST.md
- Reflection Rules: governance/REFLECTION_RULES.md

Context is loaded according to governance/CONTEXT_LOADING.md.
Standards are loaded according to loaders/standards-loader.md.

---

# Responsibilities

The Bootstrap Runtime **documents** the environment context that downstream
runtimes declare as consumed. It does not produce it.

- Describe the Environment Context composition and the computing party of each
  field (`cli/services/environment.py` `paths()`; resolved at session entry by
  `cli/main.py`, rendered by the PromptBuilder)
- Describe the environment configuration layout (machine layer authoritative,
  workspace layer optional/legacy override)
- Point first-use users to the real provisioning entry (`aic env-init`,
  backed by `tools/setup.py`)

Bootstrap Runtime does not manage workspace state, resolve project
configuration, or implement business logic.

---

# Runtime Context

## Provided by Runtime Base

- Runtime Configuration
- Operating Rules

## Environment Context Composition

All fields are computed by `cli/services/environment.py` (`paths()`), resolved
at session entry, and rendered into runtime prompts by the PromptBuilder.
This runtime documents the composition; it does not produce it.

| Field | Source |
|---|---|
| environment | environment name (resolver parameter, default `local`) |
| workspace_root | `workspace.root` (machine layer first), else derived from the default directory layout |
| repository_root | `workspace.repository_root`, else `{workspace_root}/projects` |
| workspaces_root | `{workspace_root}/workspaces` |
| ai_system_root | `layers.ai_system.path`, else the ai-system directory |
| skills_root | `layers.skills.path`, else `{workspace_root}/extensions` |
| company_standards_root | `layers.company_standards.path`, else `{workspace_root}/extensions/company-standards` |
| outputs_root | `workspace.outputs_root`, else `{workspace_root}/workspaces/_artifacts` |

Full derivation logic: `cli/services/environment.py` (`paths()`) — the single
source of truth.

Notes:

- `bootstrap.status` in `workspaces/.aic-state.yaml` is retired: no code reads
  or writes it, and existing workspaces keep the field untouched for
  compatibility (P87 §5.5).
- Workspace Metadata (workspace ID / path) is carried by
  `workspaces/.aic-state.yaml`, not produced here.

---

# Phase 1 — Load Environment Configuration

Locate (machine layer first; the workspace layer is optional/legacy):

- `~/.config/ai-system/env.yaml` (machine layer — authoritative)
- `ai-system/config/environments/{environment}.yaml` (optional workspace-layer override)

Resolve:

- workspace.repository_root

If environment configuration is missing:

1. Guide the user to run `aic env-init [--environment {environment}]` (backed by
   `tools/setup.py`):
   - Generates the machine layer `~/.config/ai-system/env.yaml` (authoritative)
     + the optional workspace layer `config/environments/{environment}.yaml`
   - Scaffolds workspace base directories (workspaces/ projects/ repositories/ extensions/)
   - Ensures workspace-level runtime dirs (`logs/`, `metrics/` — both outside every repo)
   - Links detected code repositories into projects/
   - Records the metrics baseline snapshot (metrics/baseline-{date}.json, if missing)
   - Runs `tools/path-audit.py` to verify paths
2. Re-load the environment configuration.

If the configuration still cannot be loaded:

STOP.

Report missing environment configuration.

---

# Phase 2 — Derive Base Paths

Base paths are derived by `cli/services/environment.py` (`paths()`); this
runtime documents the configuration sources. Field-level derivation: see
Environment Context Composition (above).

Config source order (merged by `cli/services/environment.py`):

```
machine layer   ~/.config/ai-system/env.yaml   # auto-generated on first run, preferred; user-editable (e.g. WSL paths)
workspace layer config/environments/{env}.yaml  # workspace-shared items (bugfix.mode etc.) + legacy compat
fallback        auto-derived layout defaults            # layout paths need no config
```

---

# Phase 3 — Build Environment Context

The environment context is computed at session entry by
`cli/services/environment.py` (`paths()`) and rendered into runtime prompts by
the PromptBuilder — this runtime describes it, it does not build or persist it.
Field composition: see Environment Context Composition (above).

---

# Outputs

None. This runtime produces no artifacts.

The Environment Context is computed per session by
`cli/services/environment.py` (`paths()`) — see Environment Context
Composition above. Workspace state (workspace ID / status / metadata) is
carried by `workspaces/.aic-state.yaml`.

# Reflection

Before declaring completion, execute Reflection according to governance/REFLECTION_RULES.md.

Evaluate:
1. Simpler implementation possible?
2. Code duplication introduced?
3. Standards violated?
4. Over-engineering present?
5. Anything incomplete?

Record the Reflection Report in the Completion output.

---

# Completion

Return:

## Environment Context

The composition documented above (see Environment Context Composition).
No workspace state is returned by this runtime: Workspace ID / Path / Metadata
live in `workspaces/.aic-state.yaml`.

The composition is consumed by:

- Dev Setup Runtime
- All downstream runtimes
