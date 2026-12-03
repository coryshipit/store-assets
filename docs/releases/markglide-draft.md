# Draft release notes — version and source not yet selected

This is review material, not a published release or a version decision. Before release, create `docs/releases/<tag>.md` for the selected tag and record the final source commit and actual downloaded draft asset verification.

## Proposed highlights

- Preserve the published baseline at preparation and distinguish it from the submission's target application version.
- Keep approved preparation text and historical snapshots while identifying stale status wording and the associated promotion in the existing submission record.
- Compare two selected local directory trees by file path and SHA-256 without modifying them; review expected inventory path rebasing separately.
- Record screenshot destinations, sources, visual review and upload evidence, with Microsoft guidance distinguished from user design choices.
- Preserve unknown platform times and separate user confirmation from independently observed store content.

## Known limits

- The comparison command does not retrieve Git history, verify snapshot provenance, inspect the Store backend, or automatically promote files.
- Kit conformance and one independently executed fictional promotion scenario passed, as recorded in `docs/MARKGLIDE-ITERATION.md`; this does not establish cross-model reliability or actual Store behavior. Review applicable scenario coverage before publication.
- Existing installations require deliberate manual merge of rules and local adaptations, preserving application state and historical references.
- The repository-only feedback helper records progress and selects the next item; it is not part of the starter-kit release.
- Actual release tag, workflow execution, asset download, hash and stamped provenance remain unverified.
