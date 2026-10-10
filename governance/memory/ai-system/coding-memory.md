# AI System Coding Memory

Lessons learned for the AI System itself (workflows, runtimes, governance, prompt templates).


## Category Files

Category files, split by topic:

- `governance/memory/ai-system/workflow-chain.md` — single source of truth for main chain / workflow relationships
- `governance/memory/ai-system/language-boundary.md` — English for control flow / system language for user interaction
- `governance/memory/ai-system/file-contract.md` — file name matches content (rename discipline)
- `governance/memory/ai-system/archive-discipline.md` — archive / cleanup reference discipline
- `governance/memory/ai-system/cross-machine-test-fragility.md` — env-dependent tests: distinguish resolved absolute paths from dangling relative refs; re-run suite after cross-machine pull
- `governance/memory/ai-system/gate-self-verification.md` — a gate never observed to fail may be silently broken; verify the short-circuit mutation itself; gate bugs are detail assumptions about the file format
- `governance/memory/ai-system/task-card-claims.md` — task-card checkboxes are declarations; grep the artifact before relying on a completion definition
- `governance/memory/ai-system/verification-claims.md` — failure-branch "verified" does not vouch for the success branch; claim coverage per branch
