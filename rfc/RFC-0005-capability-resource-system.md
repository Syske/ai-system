# RFC-0005: Capability & Resource System (CRS)

| Field | Value |
|---|---|
| Status | **Accepted** |
| Type | Architecture |
| Version | v0.2.3 |
| Author | AIC Architecture Working Group |
| Created | 2026-11-13 |
| Supersedes | None |

> This RFC is accepted as an architecture design. Acceptance does not establish a registry, schema file, adapter, CLI command, runtime integration, permission change, or P1 implementation authorization.

## Abstract

The Capability & Resource System (CRS) is a read-only discovery, resolution, reference-validation, and status-reporting layer for AIC Runtime and Operations. It presents a consistent query interface over existing authoritative registries, indexes, contracts, and filesystem resources. It does not replace those sources, execute capabilities, grant permissions, or imply that a discovered item is usable in a particular runtime.

CRS v0.2.3 is a focused clarification based on the AIC P0 investigation report `reports/maintenance/MAINTENANCE-2026-11-13.md` and its cited runtime records. The P0 report identified stale Skill references, mismatched invocation names, path-anchor and existence failures, output-field misreads, an unregistered Gate Set that passed through an older invocation path, and confusion between resource presence, discovery, and runtime loading. These observations are representative cases; they do not establish an overall failure rate.

## Architecture Review Record

**Decision:** Accepted. **Reviewed version:** v0.2.2. **Resolution:** Architecture review items R1–R4 are addressed in this version. Acceptance approves the architecture design only; P1 implementation and Runtime integration require separate authorization.

**Amendment decision:** Accepted. **Reviewed version:** v0.2.3. The targeted amendment to §§3.1, 7, and 12, based on the independently reviewed Proposed Amendment, is formally adopted. Acceptance approves these architecture semantics only; it does not authorize P1-A/P1-B implementation, registries, adapters, or Runtime integration.

## 1. Goals and Boundaries

### 1.1 Goals

CRS provides a common, machine-readable view of:

1. **Capabilities**: what AIC can accomplish, which existing components contribute, and how the capability is invoked through its existing execution mechanism.
2. **Resources**: what referenced material or workspace object exists, how its path is anchored, which scope it applies to, and whether the current caller can read or load it.
3. **References**: whether a Skill, Tool, Gate, Template, Workflow, or Resource reference resolves against an authoritative source.
4. **Evidence**: which source and source version yielded a result, which checks ran, and when dynamic status was observed.

### 1.2 Non-goals

CRS does not:

- Create a parallel Capability Registry or Resource Registry.
- Move existing SSOT data into a new CRS-owned registry.
- Execute tools, workflows, gates, or skills.
- Grant execution or read permission based on discovery.
- Install, download, register, or enable tools or extensions.
- Load or inject all governance and knowledge resources automatically.
- Provide a resident server or depend on a DSH UI.
- Claim that a resource is trusted merely because it is registered or readable.

### 1.3 Approved decisions

The following decisions are accepted constraints for this design and are not reopened here:

- **D1 — Authority:** existing Registry, Index, and Contract sources remain SSOT. CRS is a discovery and resolution layer and must not duplicate authoritative definitions.
- **D2 — Discovery vs execution:** CRS discovers, resolves, validates, and reports status. Existing CLI, script, Agent, and Runtime Adapter paths execute. Successful resolution does not mean the capability was executed or that a check passed. CRS itself does not execute; the protocol reserves independent execution and verdict fields for results supplied by an authorized executor.
- **D3 — Reference integrity:** explicit Skill, Tool, Gate, and similar references in Runtime, Workflow, and Prompt assets must resolve. Unknown names must be reported or rejected; aliases must be explicitly declared.
- **D4 — Resource states:** `discovered`, `resolvable`, `readable`, `loadable`, and `loaded` are independent dimensions. Each dimension can be confirmed true, confirmed false, unknown, not checked, or unsupported. One state does not imply another. Existence or searchability does not imply readability, loadability, or injection.

### 1.4 Protocol outcome dimensions

Every response keeps three independent dimensions:

- `resolution_status` reports lookup and reference integrity only: `resolved`, `not_found`, `ambiguous`, `invalid_reference`, `not_checked`, or `error`.
- `execution_status` reports whether an executor was asked to run and what execution state it reported. CRS responses use `not_requested`; future executor responses may use `not_started`, `running`, `succeeded`, `failed`, `cancelled`, or `unknown`.
- `verdict` reports a check conclusion: `pass`, `fail`, `inconclusive`, or `not_run`. Availability checks and executed quality checks may return a verdict; descriptive `inspect` and `resolve` operations use `not_run`.
- Availability and access are additional independent observations: `availability_status` may be `available`, `unavailable`, `incompatible`, `unknown`, `not_checked`, or `unsupported`; resource access state distinguishes `readable` and `permission_denied` from unknown/not-checked states.


CRS resolution success is not execution success. A quality check may resolve successfully and then execute with `execution_status: "succeeded"` and `verdict: "fail"`. A check verdict never changes `resolution_status`. CRS does not execute; it only reserves the separate execution-result fields for a future authorized executor or Runtime Adapter to supply.


## 2. Architecture Overview

```mermaid
flowchart LR
    subgraph Sources[Existing authoritative sources]
      WR[workflow-registry.yaml]
      WB[workflow bindings]
      SI[skill_index.py + Skill files]
      MG[main-chain-capabilities.yaml]
      CT[Contracts and Gate definitions]
      RP[repositories/*.yaml]
      FS[Templates, governance, workspaces, artifacts]
      CI[CLI command definitions and tools]
    end

    subgraph CRS[CRS read-only layer]
      AD[Source adapters]
      IDX[Ephemeral normalized views]
      RES[Resolver]
      VAL[Reference and schema validation]
      STA[Status and evidence evaluation]
      API[JSON CLI protocol]
      AD --> IDX --> RES
      RES --> VAL
      RES --> STA
      VAL --> API
      STA --> API
    end

    WR --> AD
    WB --> AD
    SI --> AD
    MG --> AD
    CT --> AD
    RP --> AD
    FS --> AD
    CI --> AD

    Runtime[DSH / Pi / other Runtime consumers] --> API
    Ops[Operations consumers] --> API
    Runtime -. existing authorized execution .-> Exec[CLI / scripts / Agent / Runtime Adapter]
    Ops -. existing approved operations .-> Exec
    API -. no execution or permission grant .-> Exec
```

Adapters read the authoritative sources and produce short-lived normalized views. A normalized view is a projection, not a second registry: it is rebuilt or invalidated from source revisions and does not become an edit target. Runtime status observations are kept separate from source metadata and are returned with an observation time and evidence.

### 2.1 Capability relationships

A **Capability** describes an outcome or reusable function, such as “run repository quality checks”, “validate a workflow phase contract”, or “prepare a release report”. A **Tool** is one concrete executable or callable mechanism, such as `tools/check.py`, an AIC CLI command, or an external program. A Tool is not necessarily a complete Capability, and a Capability can be implemented collaboratively by several components:

```text
Capability
  ├── implemented_by → Tool(s) / Agent action(s)
  ├── constrained_by → Contract(s) / Gate(s)
  ├── composed_from → Skill(s) / Workflow phase(s)
  ├── described_by → Template(s) / Resource(s)
  └── applicable_to → Project / Repository / Workspace scope(s)
```

For example, “verify a workflow phase” may involve a workflow phase definition, a contract criterion, a gate set, and a CLI evaluator. CRS reports those relationships without collapsing them into one executable item.

| Category | Meaning | Typical relation |
|---|---|---|
| Tool | Concrete invocation mechanism: external tool, local script, AIC CLI command | Implements or supports Capability |
| Quality | Quality outcome or check family: static analysis, test, format, documentation | Capability; may be realized by multiple Tools and Contracts |
| Contract | Normative interface, schema, phase condition, API/event shape, or Gate definition | Constrains or verifies a Capability/Tool/Workflow |
| Template | Reusable Prompt, Issue, RFC, Review, report, or runtime structure | Describes inputs/outputs or guides an Agent/Workflow |
| Workflow | Orchestration with phases, inputs, dependencies, and transitions | Composes Capabilities and Skills |
| Skill | Reusable execution method or process knowledge loaded by an Agent | Implements or composes Capability; invoked by Workflow/Runtime |

## 3. Capability Description Schema

The JSON below is an **illustrative CRS response**, not a captured `tools/check.py` response and not a new SSOT. The example's `scope` values reflect the documented invocation shown in the P0 inventory; they are not a formal JSON Schema. No authoritative machine-readable output schema for `tools/check.py` was established by P0, so this example marks the output contract `undocumented` and makes no claim about emitted fields.

```json
{
  "schema_version": "crs.capability.v1",
  "id": "aic.quality.repository-check",
  "name": "Repository quality checks",
  "category": "quality",
  "description": "Run the repository's configured quality checks.",
  "identity": {
    "source_ids": [],
    "source_names": ["check.py"],
    "source_paths": ["tools/check.py"],
    "aliases": []
  },
  "implementation": [
    {"type": "tool", "ref": "aic.tool.check-cli"},
    {"type": "tool", "ref": "aic.tool.repo-lint"}
  ],
  "invocation": {
    "kind": "cli",
    "command": "python3 tools/check.py --scope <repo|environment|all>",
    "execution_owner": "existing-cli"
  },
  "input_contract": {
    "schema_status": "derived",
    "source": "tools/check.py CLI option definition",
    "known_options": {"scope": ["repo", "environment", "all"]},
    "formal_schema_ref": null
  },
  "output_contract": {
    "schema_status": "undocumented",
    "schema_ref": null,
    "version": null,
    "note": "P0 did not establish a formal machine-readable output schema."
  },
  "dependencies": [{"ref": "python3", "version": "unknown", "evidence": "runtime environment"}],
  "version": {"source_revision": "<revision>", "capability_revision": "derived"},
  "applicability": {"scope": ["ai-system repository"], "conditions": []},
  "permissions": {"discovery": "not_checked", "execution": "not-granted-by-crs", "identity_claim": "none"},
  "lifecycle_status": "active",
  "discovery_status": "discovered",
  "evidence": [
    {"source": "tools/README.md", "kind": "documentation", "observed_at": "<timestamp>"},
    {"source": "tools/check.py", "kind": "implementation", "observed_at": "<timestamp>"}
  ]
}
```

The example's CRS ID is schematic and does not assign a production identifier. Stable entity identity follows the authority and carrier rules in §3.1; the example's illustrative values do not define an identity registry or schema.


### 3.1 Field authority

| Field group | Authority and treatment |
|---|---|
| `id`, `identity`, `name`, `category`, `description` | `id` is the externally returned Canonical CRS ID, formed as `<Source Authority ID>/<canonical entity ID>`; it is not allocated by CRS or Adapter. Prefer a qualifying stable source-native entity ID. Only when the Source SSOT has no such ID may an explicitly approved, Source Owner maintained source-scoped Identity Map provide the canonical entity ID and Carrier ID crosswalk. Preserve source IDs, paths, names, and explicitly declared aliases as provenance in `identity`; a path is a locator, not a stable ID. Canonical entity IDs are unique within a Source Authority across all admitted native-ID and fallback-mapping carriers. |
| `implementation`, `invocation` | Derived references to existing implementation and invocation contracts. CRS does not copy implementation or create a new execution route. |
| `input_contract`, `output_contract` | If an authoritative machine-readable schema exists, reference that original contract and version. If none exists, mark `schema_status: "undocumented"`; do not infer output fields from logs, experience, or examples. A derived invocation description is not an authoritative schema. |
| `dependencies`, `version`, `applicability` | Read from authoritative metadata where present; otherwise return known facts with evidence or mark unknown. |
| `permissions` | A local CLI may report an access observation only for the current OS process. The example uses `discovery: "not_checked"` unless an actual read check was performed. It must not represent the process account as a DSH user or AIC permission identity. Effective execution authorization remains with the existing executor and operating environment. |
| `lifecycle_status` | Derived from the owning source and lifecycle policy. No CRS status may silently override SSOT. |
| `discovery_status`, `evidence` | CRS-derived or runtime-observed metadata with source and observation time. These are not authoring SSOT fields. |
| `execution_status`, `verdict` | Independent response dimensions. CRS inspection does not assert execution; a future authorized executor may supply execution status and a check verdict with its own provenance. |

Identity ownership and lifecycle rules:

- **Source Authority ID:** Architecture/RFC Governance defines its allocation rules, uniqueness across CRS-admitted authorities, and collision handling. An approved Source Admission Identity Record records the authority ID, Source Owner, admission status, and approvals; it does not store per-entity identity. Authority ID format, assignment workflow, owner assignments, and admission-record implementation remain open under §12.2.
- **Native identity:** The Source SSOT owns the entity's native Carrier ID and its stability contract. A qualifying native ID remains native; CRS/Adapter MUST NOT convert it to a mapping merely to normalize processing.
- **Fallback identity:** Only when no qualifying durable native ID exists may an explicitly approved, Source Owner maintained source-scoped Identity Map maintain the canonical entity ID and its crosswalk to current/previous Carrier IDs and locators. It MUST NOT copy Capability/Resource attributes or act as a CRS-wide business registry. The Source Admission Identity Record MUST NOT replace this per-entity identity source.
- **Carrier and canonical IDs:** Carrier ID identifies an entity in its source carrier. Canonical CRS ID is `<Source Authority ID>/<canonical entity ID>`, externally returned and not independently allocated by CRS. Canonical entity IDs MUST NOT be derived from display names, paths, filenames, Adapter names, or Adapter versions. An adapter reads the approved identity relationship and MUST NOT infer, allocate, rewrite, repair, or silently substitute identity values.
- **Cross-carrier uniqueness:** Within one Source Authority, canonical entity IDs MUST be unique across all admitted native-ID and fallback-mapping carriers. Native/native, mapping/mapping, or native/mapping bindings to distinct entities MUST block admission or resolution; relationships that cannot be established remain blocked until the Owner establishes identity. Adapter-side renaming, suffix generation, overwrite, and precedence selection MUST NOT repair a collision. Deleted identities MUST be tombstoned, and retired/tombstoned canonical entity IDs MUST NOT be assigned to different new entities; identity owners retain lifecycle evidence sufficient to reject reuse.
- **Lifecycle and migration:** Rename, move, reparent, or Carrier ID change preserves the Canonical CRS ID when the Owner verifies continuity. Restoration of a retired entity requires Owner confirmation; a distinct new entity receives a new identity. Switching native-ID and mapping carriers requires review and approval by both the Source Owner and Architecture Owner. The auditable migration record includes old Carrier ID, old Canonical CRS ID, new Carrier ID, continuity evidence, reason, source revision/version, and approvers. Confirmed same-entity migration preserves the Canonical CRS ID and records the new crosswalk in its governing identity source. Multiple Carrier IDs may reference one canonical identity only under that approved R6 migration; this is a valid alias, not a distinct-entity collision. Unproven continuity blocks resolution with an identity-migration ambiguity/error. Adapter refactoring alone MUST NOT mint a new Canonical CRS ID.

Each identity assignment or change is reviewable in the governing entity identity source with actor, reason, revision, or equivalent audit evidence. Source admission and contract-test acceptance MUST cover native/native, mapping/mapping, and native/mapping collision cases, retired-ID non-reuse, and valid R6 same-entity migration continuity. No specific Source Authority ID or Canonical CRS ID is assigned by this RFC.

Where a formal machine-readable contract exists, an adapter response references it without copying its schema, for example: `{"schema_status":"authoritative","schema_ref":{"source":"<owning-contract-path>","fragment":"<schema-pointer>"},"version":"<source-contract-version>"}`. This is schematic notation only; P0 did not identify such a contract for `tools/check.py` output. Where no formal contract exists, `schema_status` is `undocumented`, as in the example above. A derived CLI option description is not an authoritative schema.

## 4. Resource Description Schema

A Resource is addressable information or an environment object used by a task. It is not necessarily executable. The following is an **illustrative CRS response**, not an observation from a live Runtime and not a claim about the local process identity. Every state uses an explicit tri-state/coverage value plus evidence:

```json
{
  "schema_version": "crs.resource.v1",
  "id": "aic.resource.workspace.state",
  "name": "Workspace state",
  "type": "workspace",
  "source": {"kind": "filesystem", "authority": "workspace configuration"},
  "source_identity": {"ids": [], "names": [".aic-state.yaml"], "paths": ["workspaces/.aic-state.yaml"], "aliases": []},
  "canonical_reference": "workspaces/.aic-state.yaml",
  "path": "/workspace/workspaces/.aic-state.yaml",
  "resolution_base": {"kind": "workspace-root", "id": "<workspace-id>"},
  "applicability": {"project": "<project-id>", "workspace": "<workspace-id>"},
  "lifecycle_status": "active",
  "states": {
    "existence": {"value": "confirmed_present", "evidence": [{"kind": "filesystem-stat", "observed_at": "<timestamp>"}]},
    "discovered": {"value": "confirmed_true", "evidence": [{"kind": "source-enumeration", "observed_at": "<timestamp>"}]},
    "resolvable": {"value": "confirmed_true", "evidence": [{"kind": "path-resolution", "observed_at": "<timestamp>"}]},
    "readable": {"value": "unknown", "evidence": [{"kind": "not-checked", "reason": "no content-read attempt"}]},
    "loadable": {"value": "unsupported", "evidence": [{"kind": "runtime-capability", "reason": "no Runtime Adapter supplied"}]},
    "loaded": {"value": "not_checked", "evidence": []}
  },
  "access_context": {"kind": "local-process", "identity_claim": "none"},
  "evidence": [
    {"source": "workspace configuration", "kind": "declared-location", "result": "resolved"}
  ]
}
```

Allowed state values are `confirmed_true`, `confirmed_false`, `confirmed_present`, `confirmed_absent`, `confirmed_loaded`, `confirmed_not_loaded`, `unknown`, `not_checked`, and `unsupported`, subject to the state dimension's meaning. `unknown`, `not_checked`, and `unsupported` are epistemic/coverage states: none means success or failure. Confirmed absence and confirmed not-loaded are negative observations, not unknowns. Each of `discovered`, `resolvable`, `readable`, `loadable`, and `loaded` is evaluated independently and carries its own evidence; no one state implies another. A first-version local CLI can report only the current process's actual read check. A Runtime Adapter must supply trusted runtime evidence for `loadable`/`loaded`; a local OS account must never be represented as DSH user identity or AIC authorization.


### 4.1 Resource types and path rules

| Resource type | Examples | Resolution base and constraints |
|---|---|---|
| Project | Project metadata, project specifications, project-local sources | Resolve by project ID through workspace/project metadata; code lives under the configured project repository/worktree. Do not assume a conventional path exists. |
| Repository | A service repository or remote origin | Resolve by `repositories/<id>.yaml` or explicit repository context. A URL declaration does not prove a checkout exists or is reachable. |
| Workspace | Workspace configuration, `.aic-state.yaml`, workspace artifacts | Resolve from the selected workspace root. Workspace-root paths must not be reinterpreted relative to `ai-system/`. |
| Governance / Knowledge | Operating rules, standards, memory, decisions | Resolve from the owning governance or memory root. Applicability and language/visibility rules are separate from path existence. |
| Template Resource | Prompt/runtime/report/issue/RFC template | Resolve from the `templates/` root or a specific declared template source. Presence does not mean a runtime loaded it. |
| Contract Resource | JSON Schema, phase contract, API/event contract, Gate contract | Resolve by the relevant owning contract or registry. Markdown policy is readable text, not automatically a machine-validated schema. |
| Artifact / Historical Record | Reports, run logs, metrics, generated files | Resolve with artifact/workspace/log-root context and lifecycle/retention status. Historical evidence must not be presented as current availability. |

`path` is the resolved absolute or workspace-qualified path returned for this request; it is not a portable canonical identifier. `canonical_reference` is stable relative to an identified authority and `resolution_base` states how it is interpreted. Adapters must not silently fall back across roots. Existence checks can be time-sensitive and must include observation time.

## 5. SSOT Adapters

Adapters are read-only, source-specific readers. They map source facts to normalized references, preserve provenance, report malformed or missing source data, and never write back to the source. The normalized view should be request-scoped or cached only with explicit source revision/invalidation metadata.

| Existing source | Authority retained | CRS read/resolve approach | Reference and drift checks |
|---|---|---|---|
| `config/workflow-registry.yaml` | Workflow name-to-binding mapping | Read `version` and `workflows`; resolve the binding path and then inspect the declared workflow | Compare registry entries, binding files, workflow files, and runtime references; report missing target, duplicate name, malformed binding, and unregistered workflow separately. `workflows/README.md` is human documentation and is not presumed to be a machine consumer. |
| `config/workflows/<name>.yaml` | Workflow-to-runtime binding fields (`name`, `workflow`, `runtime`) | Resolve the named workflow and runtime resource; use existing phase-contract checks for phase semantics | Check binding target existence and consistency with workflow declarations. Do not duplicate phase criteria in CRS. |
| `tools/skill_index.py` and Skill files | Skill discovery rule: directories containing `SKILL.md`/`skill.md`, including recursive containers | Reuse the existing indexer as adapter; retain discovered path, entrypoint, and parsed metadata. Do not treat `skills/README.md` or `skill-groups.yaml` as the authoritative full inventory. | Compare explicit Skill references to indexed IDs/names; flag README/group presentation drift as a distinct index drift finding, not as missing implementation. |
| `config/skill-groups.yaml` | Skill grouping, tasks, and menu presentation | Read groups and task mappings as presentation/routing metadata; join to `skill_index.py` results | Report group entries with no Skill and Skills absent from groups where the group source claims completeness. It does not define the Skill inventory. |
| `config/main-chain-capabilities.yaml` | Main-chain external capability declarations and Gate Set definitions, including command templates and execution constraints | Read `capabilities` and `gates` separately; use existing `main_chain_caps.py` / gate registry semantics. Return the declared invocation reference only. | Validate referenced paths/commands and Gate Set names through existing checks. Unknown Gate Set must be invalid; CRS reports the conflict but cannot prevent legacy `gate-runner.py` callers from bypassing `gate-invoke.py`. |
| `governance/contracts/`, `governance/policies/phase-contract.md`, workflow frontmatter | Human governance contract and phase contract authority as each source defines it | Treat Markdown contracts as readable normative resources; adapt machine-consumed phase criterion through `tools/checks/phase_contract.py` and `tools/contract-eval.py` | Distinguish machine-enforced contract from prose-only contract. Do not infer JSON Schema where none exists; report schema availability and consumer. |
| `repositories/*.yaml` | Repository ID, URL/type, default branch, technology/build metadata | Resolve repository identity and metadata through existing `repo-ensure.py` semantics | Check metadata shape and optionally checkout existence only when requested and permitted. URL presence does not imply network access or a local clone. |
| `templates/` | Template content and paths; runtime binding may be declared in workflow binding YAML | Enumerate known template roots and resolve a specific reference relative to its declared root | Validate explicit links and references. Record `readable/loadable/loaded` separately; template existence alone does not prove a Runtime consumed it. |
| CLI commands and `tools/` scripts | Existing command definitions, script implementations, and their documented interface | Enumerate `cli/commands/aic-*.md` and known tool implementations; extract invocation only from help/metadata that is actually available | Compare documented command to implementation and detect unreferenced implementation only when the source set is known to be complete. Avoid guessing parameters from filenames. |
| Workspace/project configuration and filesystem | Workspace/project identity and actual checked-out paths | Resolve only with explicit workspace/project context and declared path base; filesystem checks are scoped and read-only | Report declared-but-missing, present-but-unreadable, and present-but-out-of-scope separately. Do not assume an arbitrary project path. |

### 5.1 Avoiding duplicate authority

1. Preserve source-native IDs and names where available; the externally returned Canonical CRS ID uses the governing Source Authority and canonical entity identity, not a CRS-owned mapping key. A source-scoped Identity Map is permitted only as the approved fallback described in §3.1.
2. Store no editable copy of registry entries in a CRS catalog.
3. Include `source_ref`, source revision/hash where feasible, and adapter version in derived records.
4. Recompute projections when source fingerprints change; stale cached projections must be invalidated or marked stale.
5. If two sources disagree, return a conflict with both source references and their authority roles. Do not silently select the more convenient value.
6. Use existing checks as source-specific validators where their scope matches; CRS adds cross-source resolution and evidence, not a duplicate implementation of every validator.

## 6. Resolver Design

### 6.1 Request processing

1. **Receive request**: command, non-authoritative caller context, desired category, input reference, and optional project/workspace scope. Reject malformed request shape before touching sources. A local process identity is not a DSH user or AIC permission identity.
2. **Classify object**: determine whether the request is for a Capability, Tool, Contract, Template, Workflow, Skill, or Resource. If the caller omits category and names collide, continue to candidate resolution rather than guessing. Caller identity is not inferred from the local CLI process.
3. **Read authoritative sources**: invoke only relevant read-only adapters. Record adapter/source revision and read errors.
4. **Resolve reference**: match canonical ID, exact source-native name, path, or explicitly declared alias. Fuzzy search may suggest candidates but never turns into an implicit alias.
5. **Check applicability and dependencies**: compare requested scope and known prerequisites. Distinguish a missing dependency from an incompatible project/runtime or unavailable environment.
6. **Evaluate state**: compute discovery and resource access/loading states separately. Permission checks are read checks only; execution authorization remains with the executor.
7. **Return result**: set `resolution_status` independently from `availability_status`, `execution_status`, and `verdict`; include resolved object or candidates, reason, source provenance, and actionable next step. A known but unavailable Capability can have `resolution_status: "resolved"`, `availability_status: "unavailable"`, and an availability verdict of `fail`. A quality check can resolve and execute while its verdict is `fail`.
8. **Emit audit evidence**: produce a structured record containing request ID, caller class (not secret credential), source references/revisions, checks performed, result, and timestamp. Do not log secret arguments or full sensitive paths unnecessarily.

### 6.2 Resolution, availability, and access results

`resolution_status` describes only lookup/reference processing. `availability_status` describes whether a resolved target currently satisfies known use prerequisites. A Resource's `readable` state describes the actual read check and may include `permission_denied` when that check is denied. These fields must not be collapsed:

| `resolution_status` | Meaning |
|---|---|
| `resolved` | Exactly one target reference was found and parsed. It does not assert availability, authorization, execution, or a passing check. |
| `not_found` | No candidate exists in the queried authoritative sources. |
| `ambiguous` | More than one candidate matches and no explicit category/scope resolves the conflict. |
| `invalid_reference` | Reference syntax, explicit alias target, source entry, or declared relation is malformed or violates a reference contract. |
| `not_checked` | Lookup was deliberately not performed. |
| `error` | Lookup could not produce a trustworthy result because a source/adapter failed. |

`availability_status` values are `available`, `unavailable`, `incompatible`, `unknown`, `not_checked`, and `unsupported`. Access states separately report `confirmed_true`, `confirmed_false`, `unknown`, `not_checked`, or `unsupported`; an access denial is a confirmed negative read observation, not a resolution failure unless the reference itself could not be read or parsed.

`execution_status` and `verdict` remain separate response fields. A resolution query does not execute and returns `execution_status: "not_requested"` and `verdict: "not_run"`. For example, a resolved quality capability can later produce an authorized executor result with `execution_status: "succeeded"` and `verdict: "fail"`; the resolution remains `resolved`. If an adapter cannot check a condition, that condition is `unknown`, `not_checked`, or `unsupported` with evidence, not a successful or failed result inferred from missing information.

### 6.3 Alias and candidate rules

Aliases are explicit, directional mappings owned by the same authority as the alias declaration, with source, target, lifecycle, and deprecation window. CRS may display fuzzy candidates (rank and reason) after `not_found`, but must not execute or report them as resolved. A reference validator should reject ambiguous references when exact identity is required.

## 7. JSON CLI Protocol (Design)

### 7.1 Command surface

The desired logical interface is:

```text
aic crs capability list [--category <category>] [--json]
aic crs capability resolve <reference> [--category <category>] [--scope <context>] [--json]
aic crs capability inspect <id> [--json]
aic crs capability availability check <id> [--scope <context>] [--json]
aic crs resource search <query> [--type <type>] [--scope <context>] [--json]
aic crs resource resolve <reference> [--scope <context>] [--json]
aic crs resource inspect <id> [--json]
aic crs reference validate <file-or-reference> [--format <auto|runtime|workflow|prompt>] [--json]
```

These are future design names only. P0 described a desired `aic check` but confirmed that the actual capability is currently invoked as `python3 tools/check.py --scope ...`. The logical operation names explicitly requested for review are `aic capability list|resolve|inspect`, `aic capability availability check`, `aic resource search|resolve|inspect`, and `aic reference validate`; the proposed grouped CLI spelling above prefixes them with `crs`. `capability inspect` returns descriptive metadata. `capability availability check` evaluates known current prerequisites and returns a check `verdict`: `pass` only when every required condition is confirmed available, `fail` when a required condition is confirmed unavailable/incompatible or denied, and `inconclusive` when any required condition is `unknown`, `not_checked`, or `unsupported`. If any required condition is `not_checked`, the availability verdict must be `inconclusive`, regardless of other condition results; it must never be `pass` while required conditions remain unchecked. This `not_checked` rule takes precedence; when no required condition is `not_checked`, the existing `pass`, `fail`, and `inconclusive` rules apply unchanged. These states remain distinct: `unknown` means the state cannot be determined, `not_checked` means the check was not performed, and `unsupported` means the checking mechanism cannot evaluate it. `not_checked` is not `confirmed_false`. `not_run` applies when an inspect/resolve request did not perform an availability check. A future `execute` operation would run only through a separately authorized executor and is not specified or added in this revision. A quality check run by an existing executor may return `execution_status: "succeeded"` and `verdict: "fail"` while its prior CRS resolution remains `resolved`.

P0 also confirmed that the actual check capability is currently invoked as `python3 tools/check.py --scope ...`, not as `aic check`. Current `cli/main.py` accepts a single positional workflow/command name and does not use argparse subparsers; command definitions and menu registration are separate. A nested `aic crs ...` CLI therefore requires a reviewed dispatcher/command architecture change and must not be claimed as an existing interface. The command prefix is an open decision, not a settled compatibility alias; the review may choose a different mapping.

#### Status aggregation and source coverage

Each CRS query returns six independent fields: `resolution_status`, `availability_status`, `execution_status`, `verdict`, `evidence`, and `diagnostics`. Their meanings are:

- `resolution_status` reports lookup/reference processing only; source failure is `error` only when it prevents trustworthy resolution.
- `availability_status` is the aggregate status computed from required conditions below; it does not replace condition-level results.
- `execution_status` is `not_requested` for every CRS query. CRS does not execute capabilities.
- `verdict` reports the result of an availability check (`pass`, `fail`, `inconclusive`, or `not_run`) and is computed independently of resolution and execution.
- `evidence` identifies the relevant source/authority, operation or condition, observed result, and observation time; source revision/fingerprint is included when available. Skipped checks have no fabricated success/failure evidence.
- `diagnostics` explain errors, incomplete work, or ambiguity with machine-readable code/severity and relevant phase, source, or reference. Diagnostics do not silently change the outcome fields.

Availability is an aggregate over required conditions. Each required condition has its own status: `available`, `unavailable`, `incompatible`, `unknown`, `unsupported`, or `not_checked`, with condition-specific evidence/diagnostics. A performed check returning `unknown`, `unavailable`, or explicit `unsupported` is a completed check; `not_checked` is an unperformed check. An empty, undefined, or unestablished required-condition set yields aggregate `availability_status: "unknown"` and `verdict: "inconclusive"`; it MUST NOT pass.

Aggregate `availability_status` is computed in this order: no check requested → `not_checked`; empty/undefined required set → `unknown`; any required `unavailable` → `unavailable`; otherwise any `incompatible` → `incompatible`; otherwise any `unknown` or `not_checked` → `unknown`; otherwise any `unsupported` → `unsupported`; otherwise, when the non-empty set is entirely `available` → `available`. The aggregate MUST NOT replace condition-level states.

Verdict is computed independently: no check requested → `not_run`; empty/undefined required set → `inconclusive`; any required `not_checked` → `inconclusive` regardless of other conditions; otherwise any confirmed `unavailable` or `incompatible` → `fail`; otherwise any `unknown` or `unsupported` → `inconclusive`; otherwise a non-empty set whose required conditions are all `available` → `pass`.

A source read/parse failure during resolution returns `resolution_status: "error"`, never `not_found`. If Availability was not requested, retain `availability_status: "not_checked"` and `verdict: "not_run"`. If requested and a resolution-stage failure prevents condition evaluation, conditions whose identity is known are `unknown` with source-error evidence; if the required set cannot be established, do not fabricate conditions and return aggregate `unknown` / `inconclusive` with a required-condition-set diagnostic. If only an Availability probe fails after successful resolution, resolution remains `resolved`; the affected condition is `unknown` with a source-error diagnostic. The completed resolution observation together with the incomplete probe source/check unit makes coverage `partial` and exit code `3`. Resolution, availability, execution, and verdict MUST NOT be inferred from one another.

Coverage uses separate requested work units: a `source` unit is one requested source read/parse operation; a `check` unit is one specific required condition or capability-check operation. `requested` identifies all units, `succeeded` identifies units whose operation completed, and `incomplete` identifies every unfinished unit by type and ID with its reason. A read/parse failure is an incomplete source unit; an unexecuted check is an incomplete check unit. If a source failure prevents a dependent requested check from running, both the source unit and dependent check unit are listed as incomplete. Source-operation success does not itself constitute a trustworthy, usable domain observation.

`source_coverage.status` MUST be `complete`, `partial`, or `failed`:

- `complete` means all requested source/check units completed. A performed check returning `unknown`, `unavailable`, or explicit `unsupported`, and a completed source query returning no match, are completed observations.
- `partial` means at least one relevant, trustworthy, usable observation from a completed requested unit can support the request, and at least one requested unit remains incomplete. For example, Source A completes with no match while requested Source B fails: coverage is `partial`, and the local no-match MUST NOT be returned as global `not_found`.
- `failed` means no trustworthy, usable observation is available to support the requested scope. This includes all necessary source reads/parses failing and source reads/parses succeeding while required checks remain incomplete with no usable observation.

| Coverage case | Required result | Exit |
|---|---|---:|
| All requested units complete, including a complete-coverage no-match or completed unknown result | `complete`; return the complete domain response | 0 |
| A usable trustworthy partial observation exists and at least one requested unit is incomplete | `partial`; do not claim global absence from unread sources | 3 |
| All necessary source reads/parses fail and no usable observation exists | `failed` | 3 |
| Source reads/parses succeed, required checks remain incomplete, and no request-usable observation exists | `failed`; successful source operations do not make this `partial` | 3 |

`not_found` is trustworthy only when all relevant source units completed and coverage is `complete`. A diagnostic envelope for `partial` or `failed` MUST identify coverage status and each requested, succeeded, and incomplete unit. The final `source_coverage` JSON Schema and field encoding, cache/fingerprint policy, and freshness rules remain open under §12.2.

### 7.2 Success response example

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-<opaque-id>",
  "resolution_status": "resolved",
  "availability_status": "not_checked",
  "execution_status": "not_requested",
  "verdict": "not_run",
  "result": {
    "id": "aic.quality.repository-check",
    "category": "quality",
    "invocation": {
      "kind": "cli",
      "command": "python3 tools/check.py --scope <repo|environment|all>",
      "execution_owner": "existing-cli"
    },
    "output_contract": {"schema_status": "undocumented", "schema_ref": null, "version": null},
    "access_context": {"kind": "local-process", "identity_claim": "none"},
    "evidence": [{"source": "tools/check.py", "source_revision": "<revision>", "kind": "implementation"}]
  },
  "diagnostics": [],
  "observed_at": "<RFC3339 timestamp>"
}
```

This example describes successful resolution only and leaves availability unexamined (`not_checked`). It does not describe a `tools/check.py` execution result or its output shape. The following separate protocol-semantics example illustrates all three dimensions; it is not captured output from `tools/check.py`:

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-<opaque-id>",
  "resolution_status": "resolved",
  "availability_status": "available",
  "execution_status": "succeeded",
  "verdict": "fail",
  "result": null,
  "diagnostics": [{"code": "QUALITY_FINDING", "severity": "warning", "message": "A check executed and its independent verdict was fail."}],
  "evidence": [{"source": "authorized executor", "kind": "execution-result", "observed_at": "<timestamp>"}],
  "observed_at": "<RFC3339 timestamp>"
}
```

### 7.3 Reference validation example

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-<opaque-id>",
  "resolution_status": "invalid_reference",
  "availability_status": "not_checked",
  "execution_status": "not_requested",
  "verdict": "not_run",
  "result": null,
  "diagnostics": [
    {
      "code": "SKILL_REFERENCE_NOT_RESOLVABLE",
      "severity": "error",
      "reference": "repository-analysis",
      "source": "templates/runtime/runtime-prepare.md",
      "message": "No Skill with this canonical name or declared alias was found."
    }
  ],
  "observed_at": "<RFC3339 timestamp>"
}
```

### 7.4 Error envelope, exit codes, and compatibility

All machine mode output is one JSON object on stdout; diagnostics emitted by the process go to stderr and must not corrupt stdout JSON. Errors use the same envelope:

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-<opaque-id>",
  "resolution_status": "resolved",
  "availability_status": "unknown",
  "execution_status": "not_requested",
  "verdict": "not_run",
  "result": null,
  "access_status": {"value": "confirmed_false", "evidence": [{"kind": "local-process-read-check", "observed_at": "<timestamp>"}]},
  "diagnostics": [{"code": "RESOURCE_READ_DENIED", "severity": "error", "message": "The current process could not read the requested resource."}],
  "access_context": {"kind": "local-process", "identity_claim": "none"},
  "observed_at": "<RFC3339 timestamp>"
}
```

The process exit code describes request processing, never the business verdict:

| Exit code | Normative meaning | Does not mean |
|---:|---|---|
| `0` | A valid CRS request produced a complete, trustworthy domain response. This includes complete-coverage `not_found`, `ambiguous`, `invalid_reference`, Availability `fail`, and complete-coverage `inconclusive`. | Does not mean resolution succeeded or verdict was `pass`. |
| `2` | CLI syntax, parameters, or request format were invalid; no valid domain query was formed. | Does not mean a tool or business check failed. |
| `3` | Requested source/check work was incomplete or a source, Adapter, or internal failure prevented a trustworthy complete response. `source_coverage: partial` and `failed` always use `3`, including successful source reads with incomplete required checks and no usable observation. | Does not encode verdict or execution outcome. |

Exit codes are independent of `verdict` and `execution_status`. Any emitted diagnostic envelope for exit `3` MUST identify coverage status and requested, succeeded, and incomplete source/check units, including each incomplete unit's type and reason. No additional exit codes are defined by this contract.

JSON field additions are backward-compatible within `crs.cli.v1`; field meaning/type changes require a new protocol major version. Consumers must tolerate unknown optional fields and must reject unsupported major versions. A missing or partial source is reported in diagnostics and cannot yield a false clean availability verdict.

### 7.5 Machine invocation

The CLI is a one-shot process suitable for DSH, Pi, shell, and CI consumers. Callers pass structured arguments using documented flags or stdin JSON where needed; they parse stdout as JSON, inspect `resolution_status`, `execution_status`, and `verdict` independently, and treat permission and execution decisions as separate operations. Secrets must not be placed in command-line arguments or audit records. No DSH UI or resident HTTP server is required.

## 8. Runtime and Operations Consumers

### 8.1 Runtime consumers

DSH, Pi, and other Agent runtimes consume CRS as a read-only command-line client:

1. Query by explicit category and reference.
2. Inspect `resolution_status`, `availability_status`, applicability, dependencies, input/output contract, and source evidence.
3. Request read/load only through the runtime’s existing mechanisms and permissions.
4. Execute only through the existing CLI, script, Agent, or Runtime Adapter.
5. Record execution result separately; CRS resolution is not an execution result.

A Runtime Adapter may translate a CRS response into its native tool/skill loading format, but it must preserve canonical reference and state distinctions. CRS does not decide what an Agent is authorized to execute.

### 8.2 Operations consumers

Operations uses the same resolver core and base schemas for read-only inventory, reference health, source drift, and availability inspection. It has a separate Operations capability view and policy boundary because maintenance and administrative actions may be higher risk than Runtime discovery. Default operations are read-only. Any mutating/high-risk operation remains behind its existing explicit authorization and command-specific guardrails; CRS never converts a query into an operation.

### 8.3 Shared and isolated responsibilities

| Shared | Isolated |
|---|---|
| Source adapters, canonical reference normalization, status vocabulary, evidence envelope, JSON protocol | Runtime caller identity and execution authorization |
| Read-only source access and validation primitives | Operations capability allowlist, approval policy, and higher-risk action controls |
| Base schemas and provenance model | Runtime-specific loading/injection facts and Operations-specific policy decisions |

## 9. Security, Governance, and Audit

1. **Discovery is not authorization.** A local CLI reports only current-process read observations. It does not assert a DSH user identity or AIC permission identity. Runtime identity and `loaded` evidence must be supplied by a trusted Runtime Adapter. Discovery/read status grants no tool execution, write, install, or network access.
2. **Registration is not trust.** A registry entry is evidence of declaration, not evidence of safety, correctness, availability, or review approval.
3. **Existence is not applicability.** A file or executable may be present but out of scope, incompatible, stale, or unauthorized.
4. **Unknown references fail closed.** No fallback to an unregistered name or “closest” alias. Suggestions are diagnostic only.
5. **No self-provisioning.** Agents may not install/download tools, create registrations, or grant permissions through CRS.
6. **Least-read access.** Adapters request only metadata needed for the query; content inspection requires the caller’s existing read authority.
7. **Evidence provenance.** Every result identifies source, revision/fingerprint where available, adapter/check version, observation time, and checks actually performed. No evidence is fabricated when a check was skipped.
8. **Audit minimization.** Record request category/reference, result, source evidence, and caller class. Redact credentials, sensitive input values, and unnecessary absolute paths. Audit retention is governed by existing runtime/Operations policies.
9. **Time-of-check limits.** Filesystem existence, dependency availability, and loaded state may change after resolution. Consumers must revalidate when executing sensitive or time-critical actions.
10. **Failure transparency.** Partial source reads, parse errors, stale cache, and unknown checks are explicit diagnostics; they cannot be downgraded to `resolved` without qualification.

## 10. P0 Case Mapping

| P0 case | CRS design response | Responsibility that remains outside CRS |
|---|---|---|
| C1 / C2 — Runtime references nonexistent Skills | Skill adapter resolves explicit `Invoke` references against `skill_index.py`; `reference validate` reports `invalid_reference`; aliases must be explicit. A validated target would still be a future result, not a fix to current templates. | Runtime/template owners must correct or explicitly alias the bad reference through normal change control. CRS does not invent missing Skills. |
| C4 — Caller seeks nonexistent `aic check`, actual script is `tools/check.py` | Capability resolution can return the existing Quality Capability and its documented invocation, and distinguish the proposed alias from an existing command. | CLI ownership decides whether to add a command or alias. CRS does not add `aic check` or change the current invocation. |
| C5 — Workspace state path anchor confusion | Resource resolution requires a workspace-root base and returns `canonical_reference`, resolved path, and base. It does not reinterpret workspace paths relative to `ai-system/`. | Workspace configuration/CLI consumers own the source path rules and must provide the correct context. |
| C6 — Project path declared but target absent | Resource resolution can still have `resolution_status: "resolved"` for the metadata reference while its path state is `confirmed_absent`; the availability result is `unavailable` or `inconclusive` depending on which checks were performed. | Workspace/project setup and `dev-setup-audit.py` owners decide whether to enforce checkout existence. CRS does not create the repository or worktree. |
| C7 — Output field misread | Capability response points to an authoritative output schema/version when one exists; `schema_status: undocumented` when it does not. Contract validation can detect incompatible consumer assumptions only where a machine schema is available. | Tool owners must publish/maintain the output contract and consumers must parse that contract. CRS cannot infer all semantics from one log. |
| C8 — Unregistered Gate Set silently passes via old entry | Gate adapter resolves only declared Gate Sets, reports unknown names as `invalid_reference`, and presents the approved invocation path. | Existing executor/gate policy must enforce fail-closed behavior across all invocation paths. CRS cannot stop a caller that bypasses it and invokes the legacy runner directly. |
| C9 / C10 — Resource presence, discovery, loading, and injection conflated | Resource model reports `discovered`, `resolvable`, `readable`, `loadable`, and `loaded` independently, with runtime-specific evidence and observation time. It can represent “found on disk, not injected”. | DSH/Pi/other Runtime must supply trustworthy loading/injection observations. The C9 evidence is one controlled experiment and must not be generalized to every runtime without further measurement. |

These mappings explain how CRS is intended to make failures diagnosable. They do not claim that any case has already been fixed.

## 11. Phased Implementation Roadmap (Proposed)

| Phase | Scope | Exit evidence / dependency |
|---|---|---|
| **P1 — Read-only discovery and query** | Implement adapters over existing SSOT; list/inspect/search; normalized Capability and Resource views; JSON output. No execution and no write APIs. | Adapter/source mapping reviewed; no duplicate authority; results carry source and observation evidence. |
| **P2 — Reference integrity and contracts** | Validate explicit references; add machine schemas only where contract owners approve them; fail closed for unknown/ambiguous references in CRS checks. | Representative C1/C2/C7/C8 fixtures demonstrate correct distinctions; existing command paths remain unchanged until separately authorized. |
| **P3 — Runtime consumers** | DSH/Pi and other Runtime clients query CRS; adapters report each runtime’s actual read/load/injection state. | Runtime-specific discovery and loading evidence plus authorization separation. Depends on stable JSON protocol and P1. |
| **P4 — Operations reuse and policy** | Reuse resolver/schema primitives for Operations inventory; add a separate Operations directory/policy and approval boundaries. | Operations read-only baseline and explicit high-risk authorization path. Depends on P1/P2 and policy review. |
| **P5 — Lifecycle, drift, diagnostics** | Broader lifecycle metadata, source-to-index drift detection, stale observation handling, diagnostic aggregation and audit retention policy. | Agreed ownership and evidence freshness rules; no duplicate lifecycle SSOT. |

P1 is intentionally read-only and precedes reference enforcement and Runtime integration. This keeps the first implementation observable and limits the risk of accidentally changing execution behavior. P2 can proceed before Runtime consumers because validation can be run as an explicit check. P4 is separated from Runtime integration because Operations needs stricter and distinct authorization. P5 is last because lifecycle and drift policy require experience from real adapters and consumers.

## 12. Risks, Costs, and Open Decisions

### 12.1 Risks and costs

- **Adapter drift:** each existing source can evolve independently. Adapters need source-version detection and clear stale/unsupported behavior.
- **False completeness:** partial source coverage could look like a complete catalog. Every list/search response must identify queried sources and omissions.
- **Metadata maintenance burden:** stable IDs and schemas require ownership. Deriving all fields automatically may be inaccurate; manually duplicating them would violate D1.
- **Resolver ambiguity:** identical names across core/extensions/projects require explicit category and scope rules; implicit fuzzy resolution is unsafe.
- **Runtime evidence quality:** `loaded` and `injected` are observations only if the Runtime can provide reliable evidence. CRS cannot infer them from a file path.
- **Permission boundary confusion:** a local process read result is time-bound to that process and path. It cannot establish DSH identity, AIC authorization, or Runtime loaded state. Consumers must recheck at the point of use.
- **CLI integration cost:** current AIC CLI dispatch is not a nested subcommand framework. A dedicated command protocol requires a reviewed architecture change and may affect menu/command registration.
- **Audit/privacy cost:** provenance helps diagnosis but can leak absolute paths, task names, or input data. Redaction and retention rules must precede broad Operations rollout.
- **Existing bypass paths:** CRS validation cannot fix a legacy executor that independently accepts an invalid Gate Set. Enforcement remains with the executor and its contract.

### 12.2 Decisions and remaining open items

1. **[Resolved — §12.2 Item 1, disposition/indexing]:** RFC-0005 v0.2.3 is Accepted and `rfc/README.md` records the same version and status.
2. **[Partial — §12.2 Item 2, CLI namespace]:** Exit-code semantics are defined in §7.4. The command namespace and dispatcher ownership remain open; `aic crs` is still a design spelling, not an existing interface.
3. **[Partial — §12.2 Item 3, normalized identity]:** Closed by this amendment: native-ID versus approved fallback-map responsibilities; Source Admission Identity Record boundary; Carrier ID versus Canonical CRS ID; canonical entity ID uniqueness across admitted native/mapping carriers within an Authority; cross-carrier conflict blocking and retired-ID non-reuse; and R6 migration/continuity semantics. Still open: concrete Source Authority ID format, allocation and uniqueness-check workflow, source Owner assignments, and operational source-admission records.
4. **[Partial — §12.2 Item 4, source coverage policy]:** Source/check units and `complete`/`partial`/`failed` semantics are defined in §7, including insufficient-observation failure and exit 3. The initial complete adapter/source list and presentation of unsupported or unreadable sources remain open.
5. **[Open — §12.2 Item 5, schema ownership]:** Ownership of individual tool schemas remains open. Where no authoritative machine-readable schema exists, the `undocumented` rule remains in force.
6. **[Open — §12.2 Item 6, reference syntax coverage]:** Which Markdown/runtime constructs count as explicit references and how dynamic/generated references are declared remain open.
7. **[Open — §12.2 Item 7, permission authority]:** Which existing component provides caller identity/read authorization to CLI adapters without treating the local process account as an AIC identity remains open.
8. **[Partial — §12.2 Item 8, freshness and caching]:** Source/check unit semantics, coverage states, source-error phase boundaries, and the relationship between partial/failed coverage and exit 3 are defined in §7. Still open: source fingerprint method, cache lifetime, filesystem revalidation/freshness rules, and the complete `source_coverage` JSON Schema and field encoding.
9. **[Open — §12.2 Item 9, Runtime load evidence]:** Which DSH/Pi APIs can authoritatively report `loadable` and `loaded`, and whether evidence is query-time or event-based, remain open.
10. **[Open — §12.2 Item 10, audit policy]:** Record format, retention, sensitive-path redaction, and Operations-specific audit requirements remain open.
11. **[Open — §12.2 Item 11, Gate enforcement]:** How all execution paths, including older `gate-runner.py` callers, will be prevented from treating an unregistered Gate Set as a successful empty set remains an executor-side review; the CRS design alone does not close it.
12. **[Open — §12.2 Item 12, relationship to `main-chain-capabilities.yaml`]:** Preserve current ownership/semantics while exposing a broader CRS view; do not rename or expand its meaning without a separate decision.
13. **[Open — §12.2 Item 13, Runtime identity and local access]:** Which trusted Runtime Adapter evidence is required before exposing caller identity or `loaded` remains open. Until then, local CLI results are limited to current-process access observations.

## 13. Evidence and Limitations

### 13.1 Basis

- P0 report: `reports/maintenance/MAINTENANCE-2026-11-13.md`, especially capability inventory, cases C1–C10, and MVP recommendations.
- Runtime case records cited by the P0 report: `logs/prepare-20261029-181518.md`, `logs/spec-20260929-142308.md`, `logs/proposal-20261031-003347.md`, `logs/maintain-20261013-162105.md`, `logs/develop-20261008-000000.md`, `logs/change-impact-20261013-102853.md`, `logs/review-20261010-175543.md`, `logs/develop-live-verify-20261102-145344.md`, and `logs/investigate-20261111-135500.md`.
- Existing SSOT/adapter evidence: `config/workflow-registry.yaml`, `config/workflows/`, `tools/skill_index.py`, `config/skill-groups.yaml`, `config/main-chain-capabilities.yaml`, `governance/contracts/`, `governance/policies/phase-contract.md`, `tools/checks/phase_contract.py`, `repositories/*.yaml`, `templates/`, `cli/main.py`, and `cli/services/prompt_builder.py`.
- Architecture constraints: `RFC-0001-repository-architecture.md`, `governance/contracts/AI_DEVELOPMENT_CONTRACT.md`, `governance/SOURCE_OF_TRUTH.md`, and `governance/LANGUAGE_CONVENTION.md`.

### 13.2 Evidence limits

- The P0 cases are selected log examples, not a complete incident dataset or a denominator for failure rates.
- C1/C2 current status was verified by static reference inspection in P0, not by replaying a live Runtime failure.
- C9/C10 derive from one controlled Runtime observation. Other Runtime versions/configurations may behave differently.
- A P0 inventory or document declaration does not prove every adapter’s behavior, environment availability, or permission semantics.
- This accepted architecture has not been implemented or validated against a running CRS CLI. The JSON envelopes, status rules, identity rules, and exit-code semantics define the accepted design; runtime behavior remains unverified until separately authorized implementation and validation.
- `governance/contracts/` includes human-readable contracts; not every contract is a machine schema. The design must preserve that distinction.

## 14. Not Implemented in This Stage

This RFC defines the accepted CRS architecture only. It does not add schemas, source adapters, registries, commands, tests, runtime integrations, permission changes, or Operations actions. Acceptance of v0.2.3 does not authorize P1-A/P1-B or any implementation; that requires separate authorization. The RFC index records the accepted version.

## 15. Revision History

| Version | Changes | Reason |
|---|---|---|
| v0.2 | Initial proposed architecture. | Establish CRS boundaries, models, adapters, resolver, CLI direction, consumer model, security, P0 mapping, and phases. |
| v0.2.1 | **R1 — §1.4, §6.1–6.2, §7.2–7.5:** split `resolution_status`, `execution_status`, and `verdict`; separated availability/access results; made CLI exit codes describe request processing only. Added an example where a check executes successfully but its verdict is `fail`. | Prevent successful lookup, successful process execution, and a passing check from being treated as the same result. |
| v0.2.1 | **R2 — §1.3 D4, §4:** replaced boolean resource states with dimension-specific confirmed/unknown/not-checked/unsupported values and per-state evidence. | Represent confirmed absence separately from unavailable knowledge, and prevent inference between discovered/resolvable/readable/loadable/loaded. |
| v0.2.1 | **R3 — §3, §7.2–7.4, §10 C7, §13.2:** changed `tools/check.py` output contract to `undocumented`; removed invented output fields; explained authoritative schema references and marked examples as illustrative. | Ensure output contracts are supported by an authoritative machine-readable schema and version. |
| v0.2.1 | **R4 — §3.1, §4, §6.1–6.2, §7.2, §7.4, §9, §12.2:** defined CRS ID as a stable mapping ID that preserves source IDs/paths/names/aliases; limited local access claims to the current process; reserved Runtime identity and loaded evidence for a trusted Runtime Adapter. | Avoid changing SSOT identifiers and prevent local OS identity from being misrepresented as DSH/AIC identity. |
| v0.2.1 | **Semantic clarification — §7.1–7.5:** distinguished `capability inspect`, `capability availability check`, and a future authorized `execute`; no execute command is specified. | Make describe, availability evaluation, and execution separate operations without adding a CLI command. |
| v0.2.1 | **Semantic comparison:** Before: one generic status/exit result could conflate lookup, execution, and check outcome; resource booleans could conflate false with unknown; illustrative output fields looked authoritative; local-process access could be mistaken for caller identity. After: three outcome dimensions plus separate availability/access, evidence-bearing resource states, explicit schema provenance, and local-process-only access claims. | Make review changes auditable without changing the accepted architecture or implementing CRS. |
| v0.2.2 | **R2 — §7.1:** any required condition marked `not_checked` forces availability verdict `inconclusive`; explicitly separated `unknown`, `not_checked`, and `unsupported`, and stated that `not_checked` is not `confirmed_false`. **R4 — §3.1:** based CRS ID namespaces on stable source-authority identifiers, independent of Adapter names/versions; retained IDs across path/name/location changes; limited possible migration to substantive source-authority changes, with migration policy deferred. | Remove two implementation ambiguities identified in architecture review while preserving all other v0.2.1 design. |
| v0.2.3 | **Formal amendment — 2026-11-13, based on v0.2.2:** adopted the independently reviewed Proposed Amendment in §§3.1, 7, and 12. **B1 resolved:** defined source/check coverage units and complete/partial/failed semantics, including successful source reads with incomplete required checks and no usable observation → `failed`, exit 3. **B2 resolved:** established within-Authority canonical entity ID uniqueness across all admitted native/mapping carriers, collision blocking, retired-ID non-reuse, and the evidence/approval-based R6 same-entity migration exception. Updated open-decision status without closing unresolved sub-items. | Formally adopt the targeted amendment after independent final review while preserving Accepted status and requiring separate authorization for implementation. |

### 15.1 Before/after semantic examples

| Concern | Before v0.2 | After v0.2.1 |
|---|---|---|
| Lookup vs check | `status: resolved` could be read as a passing check. | `resolution_status: resolved`, `execution_status: not_requested`, `verdict: not_run`; an executed failing check can keep `resolution_status: resolved`. |
| CLI exit code | Exit 0 was tied to resolved status, while domain resolution failures used exit 1. | Exit code reflects only whether the CRS request was processed; inspect JSON for resolution, availability, execution, and verdict. |
| Resource states | Boolean `loaded: false` could mean not loaded or unknown. | `loaded.value: confirmed_not_loaded`, `unknown`, `not_checked`, or `unsupported`, each with evidence and distinct meaning. |
| Output contract | Example asserted guessed `summary`/`results` output fields for `tools/check.py`. | `output_contract.schema_status: undocumented`; an authoritative schema must reference its source and version. |
| Identity | Caller identity/read permission was underspecified. | Local CLI reports current-process access only; Runtime identity and `loaded` evidence require a trusted Runtime Adapter. |

### 15.2 v0.2.2 Before/after clarifications

| Concern | Before v0.2.2 | After v0.2.2 |
|---|---|---|
| Unchecked availability condition | `inconclusive` was specified for `unknown` and `unsupported`, but `not_checked` had no explicit verdict rule. | Any required `not_checked` condition forces `inconclusive`; it is distinct from unknown/unsupported and is not a confirmed negative. |
| CRS ID stability | Namespace mentioned category and source authority, but did not explicitly exclude Adapter identity or define path/name changes. | Namespace uses stable source authority identity; Adapter lifecycle cannot change CRS ID; source locator changes update mapping while retaining ID when possible. |

## References

- `RFC-0001-repository-architecture.md`
- `reports/maintenance/MAINTENANCE-2026-11-13.md`
- `reports/assessments/REGISTRY-GOVERNANCE-V1-REPORT.md`
- `governance/contracts/AI_DEVELOPMENT_CONTRACT.md`
- `governance/SOURCE_OF_TRUTH.md`
- `governance/LANGUAGE_CONVENTION.md`
