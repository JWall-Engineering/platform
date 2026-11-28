[![JWall Engineering](https://raw.githubusercontent.com/JWall-Engineering/jwall-engineering-branding/main/assets/banner/jwall-engineering-readme-banner.png)](https://github.com/JWall-Engineering)

# platform

[![GitHub release](https://img.shields.io/github/v/release/JWall-Engineering/platform?label=release)](https://github.com/JWall-Engineering/platform/releases/latest)
[![CI](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/JWall-Engineering/platform/blob/main/LICENSE)

JWall Engineering's platform configuration, its image of Jaws, and the workflows its projects call. It is built with [Jaws](https://github.com/Jaws-Platform/jaws) and is part of [JWall Engineering](https://jwall.engineering).

## The configuration

`config/` is the platform's configuration: its accounts, projects, guardrails and brand. `datasets/` is the registry of onboarded datasets. Both are `jaws`'s at the pinned release, copied whole. `config/` adds the hub's own lines: the `brand` section, and the hub's identity in `platform`. That identity is this repository, trusted second after `jaws`, and its image, `jaws-platform`.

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

`owner/` holds the two Terraform roots that only the owner applies, in the management account: `owner-access/`, the owner's own access through IAM Identity Center, and `billing-export/`, the organization's AWS billing export. They are `jaws`'s at the pinned release, moved unchanged, with their runbooks beside them.

- Only the owner applies them, from their own shell. CI's `owner-access` and `billing-export` jobs only validate, lint and test them, with no credentials, and never plan or apply them.
- Their state stays in the management account's owner-only bucket, never in the shared state bucket.
- `owner/config` is a link to `config/`, so the roots read the hub's one configuration.
- `jaws bootstrap` replaces them in a later step.

[owner/README.md](owner/README.md) says more.

## For project teams

A project runs on the platform through the hub's copies of Jaws's workflows, in `.github/workflows/`. Each calls Jaws's workflow of the same name, at the release the `Dockerfile` pins, with what the platform supplies.

- **Onboarding** is a hub pull request that adds the project to `config/projects.yaml`, after the freeze.
- **Calling the hub.** Once a project has switched to the hub (plan 07), it calls `JWall-Engineering/platform/.github/workflows/<name>.yml@live`, where `live` is the branch the hub's release moves. It names no Jaws version: the hub moves every call of Jaws's workflows with its image, as "Upgrading Jaws" says.
- **What each takes, passes on and grants.** A caller offers its Jaws workflow's inputs, but the platform's identity, its comments App's client ID and the role overrides, and passes its outputs on. A called job gets no more permissions than its caller grants, so the project's calling job grants what the hub's does:

  | Workflow | Inputs | Secrets | Outputs | Its job grants |
  |---|---|---|---|---|
  | `site-plan.yml` | `debug` | `app-private-key` | none | `contents: read`, `id-token: write`, `pull-requests: write` |
  | `site-preview.yml` | `artifact` (required), `debug` | `app-private-key` | none | `contents: read`, `id-token: write`, `pull-requests: write` |
  | `site-deploy.yml` | `artifact` and `tag` (required), `site-url`, `debug` | none | none | `contents: read`, `id-token: write` |
  | `site-release-please.yml` | `config-file`, `manifest-file` | `RELEASE_BOT_CLIENT_ID` and `RELEASE_BOT_PRIVATE_KEY` (required) | `release_created`, `tag` | `contents: write`, `pull-requests: write` |
  | `remote-task.yml` | `project` and `script` (required), `args`, `profile`, `instance-type`, `market`, `max-hours`, `task-id`, `artifact`, `artifact-path`, `debug`, `campaign` | none | `outcome`, `interrupted-at` | `contents: read`, `id-token: write` |
  | `container-release.yml` | `project` (required), `version`, `debug` | none | none | `contents: read`, `id-token: write` |

  A site's release workflow reads `release_created` and `tag` to decide whether to deploy, and what. `site-deploy.yml` runs in the site's own `prod` environment.
- **The platform's identity is the hub's.** The five workflows that run the image take the platform's identity, `platform-image`, `account-id` and `name-root`, and the three site workflows `check-prefix` too. The hub passes each as a literal, and its CI holds each to the configuration. `site-release-please.yml` reaches no AWS, and takes none. A project passes no identity, and no role: the platform's roles follow from the identity.
- **The comments App.** `site-plan.yml` and `site-preview.yml` post their comments as the platform's comments App. The hub spells its client ID, and a site passes its key: `app-private-key: ${{ secrets.COMMENTS_APP_PRIVATE_KEY }}`. Without it, the comment posts as `github-actions`.
- **Secrets go by name.** `secrets: inherit` stops at an organization's edge, and the hub passes every secret on to Jaws by name, so a project names each one too.
- **The check names gain a level:** `<project job> / <hub job> / <Jaws's job>`, and a site's read `<project job> / <hub job> / jwall …`, such as `plan / plan / jwall plan`, `preview / preview / jwall preview deploy` and `deploy / deploy / jwall release`. The hub's job is its caller's one job: `plan`, `preview`, `deploy`, `release-please`, `task` or `release`. A project that switches updates its required checks to the longer names.

## Upgrading Jaws

The hub runs one Jaws release. The `Dockerfile`'s `FROM` tag and digest, and every `Jaws-Platform/jaws/.github/workflows/<file>@<tag>` pin, name it, and `platform / Platform check` fails a pull request where they disagree.

- **The upgrade PR.** Every hour, `upgrade.yml` reads the newest Jaws release from ECR Public. When it's newer than the pin, it opens one pull request from the branch `jaws-upgrade`, titled `chore(deps): upgrade jaws to <tag>`, or updates the open one. That pull request bumps the `Dockerfile` and every pin at once. Its plans run on the candidate, the image the pull request builds, so they show what the upgrade changes everywhere before it merges. `upgrade.yml` can also be dispatched by hand.
- **Merge it within about two days, and within a day on a busy one.** ECR Public keeps only ten Jaws releases, and `jaws` shipped 12 to 13 on each of 11-16, 11-17 and 11-21.
- **When the base is gone,** `platform / Platform check` fails with `present`'s error, from Jaws's `platform-base` action, which names the fixes: merge the open upgrade PR, or bump by hand. A bump by hand moves the `FROM` tag and digest and every `Jaws-Platform/jaws/.github/workflows/<file>@` pin together, in one commit.
- **Never bump one pin alone.** Dependabot ignores every Jaws pin for that reason.
- **To hold the hub back,** or to keep a pin through a busy day, raise `JAWS_PUBLIC_IMAGE_KEEP` in `Jaws-Platform/jaws`, so ECR Public keeps more releases.
- **During the freeze,** a release that needs a configuration change waits: the upgrade PR body's advice, to fix the configuration in that pull request, doesn't apply until the takeover. A workflow fix for an upgrade goes on a branch cut from `jaws-upgrade`, in its own pull request: a newer release force-pushes `jaws-upgrade`, so a fix pushed there is lost then. Close the upgrade PR once the fix merges.
- **An upgrade's ruff.** Ruff is Jaws's: the `tests` job runs it from the pinned release's lock (`ci.yml`'s "Format, lint and test"), so an upgrade can bring a ruff that formats the tests otherwise. Fix it with a format commit, `style(repo): format the tests as jaws <tag>'s ruff does`, on a branch cut from `jaws-upgrade`, in its own pull request, as for a workflow fix.
- **A candidate's `429`.** The candidate pulls Jaws's base from ECR Public anonymously, and GitHub's runners share their addresses, so `platform / Platform check` can fail with `429 Too Many Requests: Data limit exceeded`. Re-run the failed job.
- **A stale state lock.** A plan that fails with `Error acquiring the state lock`, while nothing else plans or applies its stack, holds a stale lock. The owner, who holds the production account, clears it as plan 07's owner step OL says, then re-runs the job (ruling 20). `ci.yml` never cancels a run in progress, so a push doesn't leave one.
- **Red until plan 07.** `platform / Terraform plan` and `platform / Data access plan` are red on every pull request but Dependabot's (its pull requests skip the Data access plan), the upgrade's and Release Please's included, until plan 07's enabling release. They fail at their credentials, since no role trusts the hub yet, and they aren't required. They stay red rather than skip: a skipped job satisfies a required check, so once plan 07 requires them, a broken trust would pass. For the same reason a green `platform / Monitoring plan` or project plan may be a skip: Jaws runs "Assume the role" with `continue-on-error` and then skips with a notice or warning, so the job is green when the role can't be assumed. Plan 07's acceptance counts the plans that actually ran (their comments), or confirms that no "could not assume" annotation appears, read value-free through `--json`.
