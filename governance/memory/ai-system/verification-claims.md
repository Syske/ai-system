# AI System Verification Claims Memory


## [AI System] Failure-Branch "Both Verified" Can Mean the Success Branch Never Ran

Context:

An execution log recorded the document-migration executor's two observed outcomes —
`AccessDenied` and `path blank` — as "both branches verified".

Problem:

Both recorded runs were FAILURE outcomes (recorded as `COPY_FAILED`). The copy SUCCESS branch
was never exercised, and in that test environment it could not be: the permissions / AK /
policy / object conditions for a successful cross-bucket copy were absent. The migration chain
therefore had zero success records, and the permission / layout defects surfaced only in the
production batch run.

Root Cause:

Treating "the failure branch behaved as expected" as evidence that the branch SET is covered.
An environment that cannot produce the success preconditions makes failure-green MORE likely
than real coverage.

Solution:

Claim coverage per branch, not per path. When a failure branch is verified only because the
environment cannot succeed, record the success branch as UNVERIFIED and prove it at least once
in an environment that can — or mark it explicitly as not verifiable and track it.

Lesson:

A green failure-branch result does not vouch for the success branch. "Verified" without
per-branch preconditions is a claim about the environment, not about the code.

Scope:

- Execution logs / verification summaries that mark multi-branch coverage with a single check
- Any integration test judged "covered" by failure-path observations alone
