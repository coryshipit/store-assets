# Store Assets Distribution

This document describes how the Store Assets `starter-kit` is packaged and distributed to users.

It is a technical document for the repository itself. It is not user-facing usage instructions for the starter kit; those live in [`../starter-kit/store-assets-workflow.md`](../starter-kit/store-assets-workflow.md).

## Distribution model

Users obtain the package by downloading it, then copying it into their own application project:

```text
Download release asset
        ↓
store-assets/          # top-level folder inside the zip
        ↓
copy into the user's app project
        ↓
read store-assets/store-assets-workflow.md
        ↓
use
```

The canonical user-facing package is `starter-kit/` in the repository. It is packaged for release with the top-level folder named `store-assets/` — the exact name the user will install and use — so a fresh download needs no renaming step. Distribution happens through GitHub Releases: the package is built into a versioned release asset.

## What gets packaged

The package must contain a fully self-contained working copy. Inside the zip, the top-level folder is `store-assets/` (the repository's `starter-kit/` renamed at package time):

```text
store-assets/
├── README.md                       # static package overview
├── checking.md                     # optional checker usage and result meanings
├── upgrading.md                    # manual comparison and preservation rules
├── provenance.json                 # source defaults; stamped in release staging copy
├── store-assets-workflow.md       # process spec
├── templates/                     # document template sources
│   └── store-rulebook.md.template
├── examples/
│   ├── update-tasks.md            # fictional task examples
│   ├── submission-history.md      # snapshot and time examples
│   ├── logo-assets.md             # listing Logo sources and upload consumers
│   ├── manual-upgrade.md          # unknown origin and local adaptation example
│   └── session-handoff.md         # saved-state startup and canonical field handoff
├── scripts/
│   ├── check-store-assets.mjs      # standalone Node.js standard-library checker
│   └── compare-asset-trees.mjs     # standalone read-only tree comparison
├── curseforge/                    # WoW file-update workflow, templates and Python tools
├── microsoft-store/
│   ├── asset-rules.md             # sourced roles and inventory ownership
│   ├── current/
│   ├── release-prep/
│   ├── submissions/
│   └── templates/                # includes asset-inventory.json.template
├── apple-app-store/               # reserved skeleton
├── google-play/                   # reserved skeleton
└── ...
```

Rules for what is included and what is not:

- Include everything under `starter-kit/`, with only the archive's copied `provenance.json` source identity stamped as described below. All other shipped files retain their source bytes.
- Rename the top-level folder from `starter-kit/` to `store-assets/` when building the zip.
- Do not include the root repo's development documents (e.g. `reference/`, `docs/`, root `README.md`, root `AGENTS.md`).
- The packaged kit must be readable and usable on its own, without any context from the repository.
- Include the optional checker and its guide. No dependency install or repository-only module is needed; Node.js is supplied by the application developer. The release archive check requires these files but does not run an application's validation or upload anything to a store.
- Include Microsoft asset rules, the JSON inventory template, and the fictional Logo example. They remain readable in an isolated download; source URLs and review dates ship with the rules. Actual product inventories and artwork are generated in the application project and are not included in this kit.
- Include the manual-upgrade guide, provenance defaults, and customized-kit example. Installed-project adaptations/history belong to the application repository and must never be bundled into a new upstream release.
- Include the session example with the workflow's startup, missing-fact and handoff rules. Application continuation uses existing records/Open items/Review notes; no generated handoff/status dashboard ships in the archive.

## Versioning and release artifacts

- Each release corresponds to a version tag in the repository (for example `vX.Y.Z`).
- The release asset name follows a stable convention, for example:

  ```text
  store-assets-starter-kit-v1.0.0.zip
  ```

- Published release assets are not mutated. A new version of the kit is a new release.
- `starter-kit/provenance.json` records known upstream template markers and unknown release/commit defaults for a source copy. The tag build validates those markers against the staged templates, then stamps only `dist/store-assets/provenance.json` with `GITHUB_REPOSITORY`, the validated release tag and the full resolved checkout commit. The checkout's own files remain unchanged. The commit identifies the build's source; it does not imply the stamped bytes already existed in that commit or that the draft was published. A source checkout may have no release identity.
- Kit release, rulebook template, inventory template, generated/local marker, product version and package version remain distinct. A manual upgrade merges installed provenance/history, rather than overwriting it with the incoming release's fresh record. Unknown original sources remain unknown. User instructions and ownership/migration boundaries ship in `starter-kit/upgrading.md`.
- Release-note source files are versioned at `docs/releases/<tag>.md`. Before publishing a draft release, use the matching source file to replace the workflow's placeholder notes. Published release-note metadata may be corrected for factual clarity when its source file is updated in the repository.

## Required workflow behavior

Current status: implemented (2026-08-09) via `.github/workflows/release.yml` — a tag-triggered (`vX.Y.Z`) GitHub Actions workflow.

For each release tag, the mechanism should:

1. Package the `starter-kit/` directory into a zip archive, renaming the top-level folder to `store-assets/`.
2. Keep the internal directory structure and file paths identical to the installed layout (top-level folder `store-assets/`, then the kit structure as-is).
3. Exclude anything outside `starter-kit/`.
4. Attach the zip to the release as an asset.
5. Be repeatable while its GitHub Release remains a draft; published release assets are never modified.

The workflow only runs when a `vX.Y.Z` tag is pushed. It packages `starter-kit/` as `store-assets/` in a zip named `store-assets-starter-kit-<tag>.zip`, verifies that every archive path is under `store-assets/`, checks all required entry points, templates, checker files, examples and Microsoft Store adapter files listed in `.github/workflows/release.yml`, rejects development files, and attaches the zip to a draft release. It creates the draft if needed. Re-runs may replace an asset only while that release is still a draft; a published release causes the workflow to fail rather than mutate it.

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| A release produces a downloadable, versioned plain zip whose top-level folder is `store-assets/` | done |
| The zip is self-contained and documents the project on its own | done |
| Packaging is repeatable and does not require manual steps | done |
| Users can copy the zip content into their project and follow `store-assets/store-assets-workflow.md` | done |

The CurseForge adapter under `starter-kit/curseforge/` is included as part of the self-contained kit. Its workflow, WoW profile, templates, fictional example and standalone Python script must remain together; it requires Python 3.9+ and Git for snapshot verification, with no repository-only runtime imports. Its promotion command writes the documented local archive and records; cleanup previews are read-only and confirmed cleanup moves the candidate into a retained location. Facts and status checks are read-only. Installed project data is not part of the release.
