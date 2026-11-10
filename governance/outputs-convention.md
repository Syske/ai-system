# Outputs Directory Convention

Version: 1.1

Defines how project-less (non-operational) commands and workflows organize
their generated artifacts. Operational maintenance artifacts belong in
`ai-system/reports/` (see OPERATIONS.md §1.7); this convention covers
business-facing analysis outputs under `workspaces/_artifacts/` (the default
artifact root). The legacy top-level `outputs/` tree is frozen — see §7.

Language: Governance-layer document (MUST be English per
LANGUAGE_CONVENTION).

---

## 1. Two-layer structure

```
<workspace-root>/workspaces/_artifacts/
└── <domain>/                       # fixed per command/workflow (kebab-case)
    └── {yyMMdd}-{descriptor}[-N]/   # per-session directory
        ├── <domain>-report.md      # main report (mandatory)
        └── <domain>-report.json    # optional: machine-readable result
```

- **domain**: the command/workflow name (e.g. `scan`, `trace`, `bugfix`,
  `change-impact`, `code-review`, `proposal`, `skill-source`).
- **descriptor**: kebab-case session theme, ≤ 30 chars, summarizing WHAT
  this session is about (e.g. `thread-leak`, `live-api-timeout`). The AI
  derives it from the task target; when the command has no explicit target,
  use the command's default scope word (e.g. `full-scan`).
- **-N suffix**: same-day rerun on the same descriptor appends `-2`, `-3`.

## 2. Why per-session directories

- Each run's artifacts (report + intermediates + logs) stay together and
  do not pollute other runs.
- The directory name itself is the session overview — no need to open it
  to know what it contains.
- Historical data is preserved; renaming/migration of old flat files is
  NOT required (existing files stay as-is).

## 3. Report file format (minimum)

Every main report starts with this header:

```
# <Domain> Report — {yyMMdd}

- 日期 / Date: ...
- 范围 / Scope: ...                 # session theme (= descriptor)
- 结论 / Conclusion: ...            # one-line conclusion
- 建议 / Recommendations: ...       # findings / next steps
```

Report language follows LANGUAGE_CONVENTION: user-facing reports in
Chinese.

## 4. Enforcement

- NOT a strict check.py gate (outputs are runtime artifacts, not
  repo assets). Conventions are enforced by command/workflow docs that
  reference this file, which the AI follows when executing (ADR-0009:
  doc-as-contract, AI-executable).
- `workspaces/_artifacts/` is outside both git repositories (ai-system and
  extensions) and is gitignored by default (`workspaces/` is ignored there).

## 5. Scope

| Domain | Convention reference |
|--------|---------------------|
| scan / trace / bugfix | this file (command/workflow docs) |
| change-impact / code-review / proposal | already aligned; this file standardizes wording |
| skill | `workspaces/_artifacts/skill/{yyMMdd}-{descriptor}/skill-launch-report.md` (2026-08-18) |

Operational maintenance (maintain / analysis / extensions-init /
extensions-lint) records to `ai-system/reports/`, NOT the artifact root.
`skill-source` (third-party skill source assessment) is also operational —
it records to `reports/skill-sources/skill-source-{date}-{descriptor}/` under the
ai-system root, aligned with `analysis` (NOT the artifact root).

## 6. Mandatory for new workflows / commands

Every **new or modified** business-facing workflow or command that
produces artifacts MUST follow this convention:

- Directory: `workspaces/_artifacts/{domain}/{yyMMdd}-{descriptor}/` (yyMMdd = 2-digit year
  + zero-padded month/day, e.g. `260818`; descriptor = kebab-case theme
  ≤ 30 chars).
- The command/workflow doc's `Outputs` section MUST state this path and
  reference this file (doc-as-contract, ADR-0009).
- The `yyMMdd` format is binding — `YYYY-MM-DD` / `%Y-%m-%d` / timestamp
  prefixed names (`scan-20260817-113519`) are NOT acceptable for new
  business-facing outputs.
- Scaffolds (`tools/workflow-scaffold.py`, `tools/command-scaffold.py`)
  pre-fill this convention so new assets comply by default.
- Operational artifacts (maintain / analysis / skill-source) remain in
  `ai-system/reports/`, not the artifact root.

## 7. Legacy tree (frozen, 2026-11-10)

`<workspace-root>/outputs/` is **frozen**: it is not the default any more. It is kept in
place, read-only, and is never written again:

- no migration, no deletion, no renaming (historical reports and task cards
  reference it verbatim);
- new artifacts MUST go to `workspaces/_artifacts/` (or a workspace-owned
  directory, see §5);
- code does not read it for discovery — there is no dual-root lookup and no
  automatic legacy detection;
- the `workspace.outputs_root` config override still takes precedence over the
  default, for deployment-specific roots.
