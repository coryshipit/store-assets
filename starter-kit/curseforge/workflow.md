# CurseForge WoW file-update adapter

This adapter supports the scoped workflow described below; upload is manual and the checker is advisory. It covers an existing CurseForge project and a single-folder WoW addon ZIP. The maintainer uploads manually; no credentials, project creation, API upload, other games or project-page update are included. Do not infer that a processor result establishes publication.

## Evidence and ownership

Keep project-specific rules in `<product>-curseforge.md`, a candidate in `release-prep/`, one record per update in `submissions/`, and the last confirmed public file baseline in `current/`. `current/` is not the repository HEAD, the newest build or a Git tag. Before writing, inspect all records and candidate ownership. An orphan candidate, multiple active updates, or a Published record awaiting promotion blocks a new Draft until resolved. A read-only checker can detect violations, not enforce writes performed outside it.

The candidate contains the final changelog, the build facts, intended game versions and release type. A short update may use one concise record, but retains the same evidence and checks. Reuse one canonical changelog for other channels when appropriate; record any actual differences rather than assuming the uploaded text matched.

## State and evidence

Use `Draft` while preparing; `Ready for upload` only after the candidate is frozen, its exact Git revision and paths recorded and applicable checks pass. Record ZIP path, byte size, SHA-256 and source commit only when evidenced; source commit alone does not prove a clean build. The ZIP may remain outside Git. Freeze the final changelog after the last edit; if it changes, record a new snapshot and review it before upload.

The maintainer uploads in the website. Record `Uploaded` only from upload evidence, followed by the observed processor outcome when known. `Published` requires evidence the file is publicly available, not merely processor approval or an upload receipt. Record File ID, filename, selected game versions/flavors, release type, changelog correspondence and project-page changes from the maintainer's returned form or screenshot; preserve uncertainty and evidence references. Distinguish event time from observation time and record-writing time. A date-only source stays date-only; never use observation time as the platform event time.

After publication, promotion copies the verified published candidate into `current/`, records the publication and promotion evidence and retires only the owned candidate. Do not start another Draft while promotion is pending. Do not erase history, unrelated files, or a candidate whose ownership or snapshot is uncertain. The journaled promotion command below archives the candidate; the agent must immediately preview the retained candidate cleanup and request explicit confirmation.

Later corrections to historical File ID or project URL are append-only observations, with source and observation date; preserve what was known at submission and do not present a later observation as the original upload evidence. For prior external releases distinguish contemporaneous unknowns from later discoveries.

## Profile and handoff

Read [the WoW profile](profiles/wow-addon.md) for verified platform guidance and this profile's narrower requirements. Repo version, ZIP version, form game versions and current public baseline are separate facts. If any required fact or confirmation is absent, mark it pending and stop the dependent action. Preserve existing project history and local rules during manual upgrades; this adapter provides no automatic migration.

## Initialization and records

Confirm the existing project and its known public baseline. Copy the project rulebook template to `<product>-curseforge.md` and create `current/`, `release-prep/` and `submissions/` only as needed. Do not replace existing files. Choose a file-safe unique submission ID, copy `templates/submission.json.template` to `submissions/<id>.json`, and fill known facts. `state` uses exactly the state names in that template contract: `Draft`, `Ready for upload`, `Uploaded`, `Processing`, `Published`, `Archived`, `Rejected`, `Cancelled`. Keep event history, upload-result detail, dates, evidence sources and corrections in the record or linked project-owned files. `Rejected` and `Cancelled` end the active attempt but do not authorize deletion of its evidence.

The checker reads `submissions/*.json` and `current/baseline.json` and reports non-JSON submission files as requiring manual review. Set `candidate_owner` to the owning record ID after inspecting the candidate; the checker cannot prove ownership from that field alone. For readiness it requires `snapshot`, `artifact_sha256`, `changelog`, at least one `intended_game_versions` entry, and `release_type`; for Uploaded or later it requires `upload_evidence`; for Published or Archived it requires `publication_evidence`; for Archived it requires `promotion_evidence`. These are minimum structural checks. A nonempty string is not authenticated evidence: independently review commit/path existence, actual ZIP bytes, game selections, event times and publication. Record the actual selected versions, flavors, release type and changelog comparison in the upload-result; unresolved values block readiness or publication as applicable. Snapshot is `<full-lowercase-commit-id>:<repository-relative-release-prep-path>`. It identifies the complete candidate tree, not a branch name. Before upload and promotion, run `python3 store-assets/curseforge/scripts/curseforge.py verify-snapshot --repo . --root store-assets/curseforge --id SUBMISSION_ID`. It compares the complete working candidate inventory and bytes with Git blobs without checkout or writes, and rejects symlinks, extra files, missing files and unavailable Git objects. It does not prove which ZIP was uploaded or authenticate external evidence. Source commit and build provenance are separate from this snapshot.

From the application root, with Python 3.9+:

```sh
python3 store-assets/curseforge/scripts/curseforge.py facts path/to/addon.zip --addon ExampleAddon --version 1.0.1
python3 store-assets/curseforge/scripts/curseforge.py status --root store-assets/curseforge
```

Both commands print JSON and never write or extract files. Exit 0 means no detected errors, 1 means detected errors, 2 means an invocation, I/O or archive error. Warnings require review; neither command verifies platform state, Git history or visual content. `facts` outputs the observed hash but does not set a source commit. Preserve output as evidence only after reviewing it; do not overwrite existing facts silently. `status` covers its documented JSON contract only: legacy Markdown records need manual migration/review and are not checked automatically. Repo version, dist ZIP and external baseline are separate facts. The optional `--repo-toc PATH` and `--dist PATH --addon NAME --version VERSION` arguments inspect only the paths explicitly provided; no latest build is guessed and no comparison proves that a build came from a Git commit.

## Manual archive

Before changes, verify the record is Published with explicit public evidence, its exact frozen snapshot and candidate contents are accessible, no other record owns the candidate, and the target current files and previous baseline have been reviewed. Preserve the previous baseline and submission history in Git. If ownership, file conflicts or snapshot content are unclear, stop.

Copy the complete verified published candidate to `current/` only after comparing destination and recording intended removals. Do not replace unrelated files. Write `current/baseline.json` with `submission_id` and `version` matching the record, plus evidence and candidate snapshot references. Record a dated promotion event and `promotion_evidence`, then change the record to `Archived`. Retire only the explicitly identified candidate after verifying the archive, preserving unrelated files and the immutable snapshot. If interrupted, inspect the record, archive and candidate before resuming. Run the status check afterward. The manual sequence is not atomic.

## Journaled promotion

After a verified `Published` record and clean status, run:

```sh
python3 store-assets/curseforge/scripts/curseforge.py promote --repo . --root store-assets/curseforge --id SUBMISSION_ID
```

The command verifies the candidate against its frozen Git snapshot, copies its files to `current/archives/<id>/`, checks their bytes, updates `current/baseline.json`, and records an Archived state and promotion event. It refuses an existing archive destination on a new operation, conflicting active records, missing evidence, symlinks, or changes to the baseline or record during recovery. Existing archived files and unrelated `current/` files are not replaced. The candidate remains until the explicit confirmation step below.

The command creates `current/.promotion.json` as a recovery journal before copying. If interrupted, keep the candidate, journal, baseline and record unchanged and rerun the identical command. The command checks the previous and intended record/baseline contents and resumes; do not edit or remove the journal to bypass a conflict. A lock file prevents overlapping promotions; if an unclean process termination leaves `current/.promotion.lock`, first verify no promotion process is running, then remove that lock and resume. Temporary `.promotion-archive-*` or `.promotion-*` files from abrupt process termination may remain; inspect their ownership before any manual removal. The command does not protect against arbitrary concurrent filesystem writers; do not edit these files during promotion. Git history is not written automatically, external publication is not verified, and a filesystem crash can still require manual review.

## Agent-assisted candidate cleanup

Immediately after promotion succeeds, the agent must run this read-only preview for the same submission:

```sh
python3 store-assets/curseforge/scripts/curseforge.py cleanup --repo . --root store-assets/curseforge --id SUBMISSION_ID
```

The preview checks the Archived record and current baseline, the full frozen snapshot, archive contents and candidate ownership. It lists the candidate path, archive path, files, retained destination and a confirmation token. If anything differs, stop and explain the finding; do not ask for blanket deletion or bypass the check. Otherwise show the user the version, candidate and archive paths, file list, and the fact that the candidate will be moved to `retired-candidates/<id>/` rather than deleted. Ask for explicit approval of **that preview**. Use the host's confirmation card or question tool when available; otherwise ask in the conversation. The CLI does not itself display a GUI confirmation or prove user consent. A token is only a change detector, not authorization.

Only after the user explicitly approves that preview, run:

```sh
python3 store-assets/curseforge/scripts/curseforge.py cleanup --repo . --root store-assets/curseforge --id SUBMISSION_ID --confirm PREVIEW_TOKEN
python3 store-assets/curseforge/scripts/curseforge.py status --root store-assets/curseforge
```

The tool repeats its checks and atomically moves the candidate to the retained destination. It will not overwrite an existing destination. If the files, record, baseline or archive changed, or another submission is active, it stops; generate a new preview and request new approval. Do not edit the candidate concurrently with cleanup. No response, approval of a different operation, a token alone, or an earlier session's generic approval does not authorize this move. Do not delete the retained candidate as part of this operation.

If the user declines or the conversation ends before approval, leave the candidate untouched. In every later session, and before preparing a new Draft, run `status` and inspect saved records and candidate ownership. When it reports `cleanup_pending`, identify the baseline's submission, rerun the preview and proactively offer the confirmation again. If the preview cannot establish ownership or exact equality, preserve the files and explain what needs review. This is an agent instruction, not a background notification: it runs when an agent resumes the workflow.
