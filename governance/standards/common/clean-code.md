# Clean Code Standard

> **Resident set: reference only (S1–S5, P1-6).** Not always-loaded; load on demand when writing or reviewing code. Pointer: this document remains the single source for clean-code requirements; the always-loaded binding file is `governance/standards/common/ai-coding-rules.md`.

## Goal

Generated code must prioritize:

1. Readability
2. Maintainability
3. Testability
4. Extensibility

Functional correctness is only the minimum requirement.

---

# General Principles

Must follow:

- KISS
- DRY
- YAGNI
- SOLID (emphasis on SRP, DIP)
- Tell Don't Ask
- Fail Fast

Forbidden:

- Over-engineering
- Pre-emptive abstraction for future requirements
- Reuse for the sake of reuse
- Copy-paste code

---

# Existence Before Structure

Before adding a module, dependency, option, config knob or abstraction, answer one
question in writing: **does this need to exist?**

Take the first option that fully works, in this order:

1. It does not need to exist (nobody asked for it) — say so in one line and skip it.
2. It already exists in this codebase — use it the way the surrounding code does.
3. The standard library or a platform feature does it.
4. An installed dependency does it — never add a dependency for a few lines.
5. It fits in one line a reader understands at a glance.
6. Only then: the minimum code that works.

This is a check on **the solution**, never on the reading: trace the real flow and
every place the change must reach first. The shortest working diff wins only once
you know everything it touches.

Never traded away for brevity: validation at trust boundaries, error handling that
prevents data loss, security, accessibility.

---

# Deliberate Shortcuts

A shortcut with a known limit is allowed — hiding it is not. Record it where the
code lives, on one line:

```
// shortcut: <the limit>, <when to upgrade>
```

Example: `// shortcut: single-node lock, upgrade to distributed lock when instances > 1`.

The `shortcut:` marker is a load-bearing signal for `tools/comment-lint.py`
(`CQ-MEANINGFUL`), so the note is never deleted as dead commentary. A shortcut
without its line is indistinguishable from an oversight.

---

# Class Design

Every class must:

- Have a single responsibility
- Express business meaning through its name
- Avoid combining Controller + Service + Mapper responsibilities

Forbidden:

God Object

---

# Method Design

Methods should:

- Stay short: **target ≤40 lines**; **hard ceiling 80 lines** — a method over 80 lines
  must be split into single-responsibility private methods. Orchestration / listener /
  scheduled / controller entry methods are **not exempt**: their length is precisely the
  reason to extract privates.
- Do one thing only
- Express business intent through the name

Prefer:

Early Return

Avoid:

Deeply nested if/else

Recommendation:

Maximum 3 levels of nesting.

---

# Variable

Variable names must:

Express business meaning.

Forbidden names:

data

obj

tmp

flag

test

str

list1

---

# Constants

Forbidden:

Magic Number

Magic String

Must:

Extract as named constants.

---

# Boolean

Avoid:

boolean parameters.

Prefer:

Enum

Strategy pattern

Parameter object

---

# Null

Must:

Prevent NullPointerException.

Prefer:

Objects.requireNonNull()

Return empty collections.

Forbidden:

Return null Collection.

---

# Exception

Exceptions must:

Include business context.

Forbidden:

catch(Exception){}

After catch you must:

Log the error

Rethrow

Or convert to a business exception

Never swallow exceptions.

---

# Logging

Logs must include:

Business ID

Request ID (if available)

Key parameters

Forbidden:

System.out.println

Logs must never contain:

Passwords

Tokens

Secrets

Private data

---

# Comments

Comments explain:

Why

Not:

What

Wrong:

// Check if null

Right:

// WeCom API returns 42001 when the token expires; refresh and retry once

---

# Reuse

Prefer:

Extending existing capabilities.

Forbidden:

Copy an existing implementation then modify it.

---

# Dependency

Dependency direction:

Controller

↓

Service

↓

Repository

Reverse dependencies are forbidden.

---

# Completion Checklist

After coding, confirm:

□ No duplicated code

□ No magic numbers

□ No TODO

□ No FIXME

□ No dead code

□ Methods have a single responsibility

□ Classes have a single responsibility

□ Passes review
