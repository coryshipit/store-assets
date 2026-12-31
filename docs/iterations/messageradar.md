# MessageRadar feedback iteration

Source: Obsidian vault Documents, `产品开发/MessageRadar/MessageRadar Store Assets 与 CurseForge 工作流试点复盘.md`, read 2026-12-31. The note reports three real file updates; the underlying project files and ZIP were not available in this workspace. Its observations are pilot evidence, not independent verification of CurseForge rules.

## Decisions and progress

- Build an independent existing-project WoW file-update adapter with manual upload, durable evidence, explicit publication and promotion, and a short update path. Workflow, profile, templates, read-only checks and journaled promotion are implemented; full conformance and independent verification remain open.
- Verify game-specific platform claims against CurseForge documentation. Its processor permits at least one matching root folder; its troubleshooting guidance recommends a single root folder. A single-folder profile is a deliberately narrower first implementation. A matching TOC version is a project workflow check, not a documented platform requirement.
- A separate read-only checker and ZIP facts generator implement initial structural checks; a checker cannot physically prevent someone from writing a Draft or authenticate evidence. Snapshot verification and broader scenarios remain open.
- Journaled promotion copies a verified candidate into a separate archive, resumes after interruption and detects record/baseline conflicts. It retains the candidate for reviewed manual cleanup; one-click destructive cleanup is not implemented.
- The written initialization and status summary are initial implementations; pilot migration, real pilot acceptance and independent agent dry-run remain open. Existing MessageRadar history is not available here; do not claim migration or real ZIP verification.
- Project-page updates, other games and API uploads are deferred as requested in the pilot. The pilot's backslash result is one observed success, not a universal platform guarantee.

Next: complete standalone conformance and run independent scenarios. The real pilot requires access to its project and a later publication.

## Verification 2026-12-31

Nine Python implementation tests passed against a copied adapter; they cover ZIP facts and invalid structures, backslash warnings, archived baseline and active-record conflicts, legacy Markdown, explicit repo/dist paths and read-only behavior. One Node tree comparison test passed. The Microsoft checker suite was attempted but Git 2.39.5 lacks `--no-lazy-fetch`, causing Git-dependent failures; the manual-upgrade exercise also stopped on that unsupported option after setting a canonical temporary directory. These are not passing regressions. Fresh-agent scenarios, actual MessageRadar ZIP/migration, automatic promotion and actual release/download checks were not run.

## Continuation verification

Sixteen Python tests pass in copied adapter fixtures, including full Git commit snapshot comparisons, candidate mutations, publication prerequisites, destination conflicts, repeated promotion and an interruption between baseline and record writes followed by recovery. A locally built archive has the expected root and runs the copied CurseForge status command. All six shipped template versions match provenance; the actual release-stamping block passed in disposable staging. Local links resolve and the tree comparison test passes. Candidate cleanup remains manual. The earlier Git 2.39.5 regression limitation, unrun independent fresh-agent scenarios, unavailable MessageRadar project/ZIP and unrun actual release download remain unchanged.

## Agent-assisted cleanup continuation

Promotion now directs the agent to preview cleanup and request explicit approval; a later status check reports `cleanup_pending` and the workflow instructs the agent to offer confirmation again. The preview compares the candidate, frozen snapshot, archive, record and baseline. Approved cleanup rechecks the preview and moves the candidate to `retired-candidates/<id>/`; it does not delete it. The CLI token is a change detector, not proof of user consent. Twenty-one Python implementation tests passed, including preview no-write, confirmed move, stale files/record, conflicting destination and active submission. No live user-facing confirmation card or independent agent scenario has been tested.

## Git upgrade and regression rerun

Homebrew Git 2.56.1 was installed and `/usr/local/bin/git --no-lazy-fetch --version` succeeded. With `TMPDIR=/private/tmp`, the Microsoft checker plus tree-comparison suite passed 72 tests. The manual-upgrade artifact exercise initially exposed its explicit incoming-file allowlist, which was updated for the five CurseForge script/template files; its rerun passed 65 assertions and removed its scoped temporary copies. These are implementation/artifact results, not independent-agent or real pilot/release evidence.

## Microsoft Store regression after Git upgrade

On macOS 15 x86_64 with Git 2.56.1 and Node 24.18.0, the full Node test glob passed 74 tests (including the Microsoft checker, tree comparison, and feedback helper); manual-upgrade passed 65 constructed-artifact assertions, session-handoff passed 36, and 21 CurseForge Python tests passed. PowerShell 7.6.6 was temporarily downloaded from the official release and matched its published SHA-256; the submission-history fixture initially exposed macOS path-separator, multiple-Git lookup and file-URI assumptions. After correcting those test-harness assumptions, the final macOS run passed 49 artifact assertions. The temporary PowerShell download, its runtime and known fixture residue were removed. Windows execution of the changed PowerShell harness was not run.

Scoped conformance passed required kit paths and reserved directories, one placeholder-free static README, six template/provenance markers, 38 local links, a copied Microsoft checker and a locally built ZIP root/layout. This is not a complete semantic conformance review, independent fresh-agent execution, a real Store submission or an actual release-download check.

## Windows Microsoft Store regression 2026-12-31

An independent Windows task restored base commit `4a4ba608b574cc206bdc4fb5966628c2e5b7617b` and the uncommitted work snapshot in a disposable clone. The transferred ZIP matched SHA-256 `c628e59764743ae1a183fba828e735a78b89b5e38a12795126c5075d8dfbd5af`; the existing Windows project working tree was not changed. Git 2.54.0.windows.1 and Node 24.18.0 passed all 74 Node tests, 65 manual-upgrade assertions and 36 session-handoff assertions. Windows PowerShell 5.1 passed all 49 submission-history artifact assertions, including the changed fixture. Scoped copied-kit structure, 38 local links, copied checker and local ZIP layout checks passed. The temporary clone was removed; detailed logs were retained in the Windows temporary directory and may expire.

The ten independent fresh-agent scenarios were not run: the Windows task could not establish that a fresh actor's write access was restricted to the disposable run directory. A fixture prepare/review/cleanup smoke test is not an actor result. Python was unavailable on Windows, so the CurseForge Python tests were not rerun there. Full semantic conformance, actual release download and real Store submission remain unverified.

## Acceptance decision 2026-12-31

The user chose to close this iteration without completing the remaining dedicated conformance or fresh-agent scenarios. Future acceptance will happen through normal use in real projects, with issues reviewed and addressed in later feedback iterations. Unrun checks and real publication remain unverified; this decision does not turn them into passing results.
