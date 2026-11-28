[![JWall Engineering](https://raw.githubusercontent.com/JWall-Engineering/jwall-engineering-branding/main/assets/banner/jwall-engineering-readme-banner.png)](https://github.com/JWall-Engineering)

# platform

[![GitHub release](https://img.shields.io/github/v/release/JWall-Engineering/platform?label=release)](https://github.com/JWall-Engineering/platform/releases/latest)
[![CI](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/JWall-Engineering/platform/blob/main/LICENSE)

JWall Engineering's platform configuration, its image of Jaws, and the workflows its projects call. It is built with [Jaws](https://github.com/Jaws-Platform/jaws) and is part of [JWall Engineering](https://jwall.engineering).

## The configuration

`config/` is the platform's configuration: its accounts, projects, guardrails and brand. `datasets/` is the registry of onboarded datasets. Both are `jaws`'s at v0.82.0, copied whole. `config/` adds the hub's own lines: the `brand` section, and the hub's identity in `platform`. That identity is this repository, trusted second after `jaws`, and its image, `jaws-platform`.

Each section lives in one file. Workflows and scripts read some sections from their file, so a section moves only with its readers:

| File | Sections |
|---|---|
| `aws.yaml` | `aws` |
| `projects.yaml` | `projects` |
| `terraform.yaml` | `state` |
| `tool.yaml` | `context`, `brand`, `ecr` |
| `sites.yaml` | `dns` |
| `platform.yaml` | `platform` |
| `bots.yaml` | `bot`, `tasks` |
| `databricks.yaml` | `databricks` |
| `monitoring.yaml` | `monitoring` |

`SECTION_FILES` in `tests/platform/test_config_layout.py` holds this table. The tests check that every section is in its file, and that the pinned Jaws release loads the whole.

**The freeze.** Until plan 07's takeover, `config/` and `datasets/` don't change, here or in `jaws`.

- Every section is `jaws`'s at the pinned release, except `brand` and the hub's `platform` lines, and `datasets/` is `jaws`'s byte for byte.
- `tests/platform/test_freeze.py` checks both, and an upgrade PR re-runs it at its new tag. A failure names the section, or a count of files.
- The one exception is plan 07's enabling release, which adds the hub's `platform` lines to `jaws`'s copy.
- Pin bumps aren't configuration, so they carry on.

**Who edits it.** A person edits a configuration file, by hand. An agent never prints one, since the files hold the owner's account IDs and other identifying values. It copies whole directories and checks them by tree hash. Its checks' failures name a file, a field or a count, never a value.

## The image

The `Dockerfile` builds JWall Engineering's image of Jaws: the pinned Jaws release, with this repository's `config/` and `datasets/` copied to `/etc/jaws/config/` and `/etc/jaws/datasets/`, where the CLI and the stacks look. Nothing else enters the build: `owner/` and the tests never reach the image.

It is published as `jaws-platform` in the platform account, which plan 07's enabling release creates. Its tags are `sha-<commit>` and `current`.

Its pin, the `FROM` line's tag and digest, moves only with every workflow pin, in one commit: by the upgrade PR, or by the owner's by-hand bump. Never bump one pin alone.

## The owner's folders

`owner/` holds the two Terraform roots that only the owner applies, in the management account: `owner-access/`, the owner's own access through IAM Identity Center, and `billing-export/`, the organization's AWS billing export. They are `jaws`'s at v0.82.0, moved unchanged, with their runbooks beside them.

- Only the owner applies them, from their own shell. CI's `owner-access` and `billing-export` jobs only validate, lint and test them, with no credentials, and never plan or apply them.
- Their state stays in the management account's owner-only bucket, never in the shared state bucket.
- `owner/config` is a link to `config/`, so the roots read the hub's one configuration.
- `jaws bootstrap` replaces them in a later step.

[owner/README.md](owner/README.md) says more.
