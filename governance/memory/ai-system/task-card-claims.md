# AI System Task Card Claims Memory


## [AI System] Task-Card Checkboxes Are Declarations — Grep Before Relying on Them

Context:

OpenSpec task cards (`workspaces/<project>/openspec/changes/<change>/tasks/cards/T-*.md`)
record completion definitions as checkbox lists; `[x]` is the only machine-visible signal
that an item "exists".

Problem:

A card was marked `[x]` for reading the public-storage AK from config center
(`public.oss.*`: region/bucketName/accessKeyId/accessKeySecret/docDomain), but `git grep`
across the whole service branch found NO injection point for any of those keys. The
implementation had always used the source-storage AK; the checkbox was never landed. A later
task relying on the card's wording would have built on a field that does not exist.

Root Cause:

Card checkboxes record close-out claims, not deployed code. Cross-session handoff treats the
card as the primary context and reads `[x]` as fact.

Solution:

Before depending on a card item, `git grep` for its artifact (config key, class, method). If
the artifact is absent, treat the checkbox as unlanded — and surface the discrepancy to the
workflow owner instead of silently re-opening the card.

Lesson:

A completion checkbox is a declaration; the code is the fact. Verify by grep at the moment of
dependence, because the gap is invisible in every document that cites the card.

Scope:

- OpenSpec task cards (`workspaces/<project>/openspec/changes/<change>/tasks/cards/T-*.md`)
- Any dependency on a card item's completion definition
