[![JWall Engineering](https://raw.githubusercontent.com/JWall-Engineering/jwall-engineering-branding/main/assets/banner/jwall-engineering-readme-banner.png)](https://github.com/JWall-Engineering)

# platform

[![GitHub release](https://img.shields.io/github/v/release/JWall-Engineering/platform?label=release)](https://github.com/JWall-Engineering/platform/releases/latest)
[![CI](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/JWall-Engineering/platform/blob/main/LICENSE)

JWall Engineering's platform configuration, its image of Jaws, and the workflows its projects call. It is built with [Jaws](https://github.com/Jaws-Platform/jaws) and is part of [JWall Engineering](https://jwall.engineering).

## The configuration

`config/` is the platform's configuration: its accounts, projects, guardrails and brand. `datasets/` is the registry of onboarded datasets. Both began as `jaws`'s, copied whole. `config/` adds the hub's own lines: the `brand` section, and the hub's identity in `platform`. That identity is this repository, trusted second after `jaws`, and its image, `jaws-platform`.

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

**The freeze is over.** Until the takeover, `config/` and `datasets/` stayed `jaws`'s at the pinned release. The hub's first release ended it, and the hub now applies the platform. So every change to either is a hub pull request, which the release after its merge applies ("Releases and rollbacks"). `jaws`'s copy is never edited again, and its cleanup deletes it.

**Who edits it.** A person edits a configuration file, by hand. An agent never prints one, since the files hold the owner's account IDs and other identifying values. It copies whole directories and checks them by tree hash. Its checks' failures name a file, a field or a count, never a value.

## The image

The `Dockerfile` builds JWall Engineering's image of Jaws: the pinned Jaws release, with this repository's `config/` and `datasets/` copied to `/etc/jaws/config/` and `/etc/jaws/datasets/`, where the CLI and the stacks look. Nothing else enters the build: `owner/` and the tests never reach the image.

It is published as `jaws-platform` in the platform account, which plan 07's enabling release created. Its tags are `sha-<commit>` and `current`.

Its pin, the `FROM` line's tag and digest, moves only with every workflow pin, in one commit: by the upgrade PR, or by the owner's by-hand bump. Never bump one pin alone.

## Releases and rollbacks

`release.yml` calls Jaws's `platform-release.yml` on every push to `main`. It replaced `release-please.yml` at the takeover, with the same config and manifest.

- **The release PR.** Each push runs Release Please as the release App, JWall Engineering Releases, which opens or updates the release pull request. A `feat` or a `fix` cuts a release, and so does a Jaws upgrade, which commits as `fix(deps)`.
- **Merging the release PR applies the platform,** so merge it between 08:00 and 24:00 MT: the monitoring node is stopped from 00:00 to 08:00, and a release then replaces it. In the `prod` environment, one job at a time, the release:
  1. builds the release commit's image and pushes it to `jaws-platform` as `sha-<commit>`;
  2. applies the foundation with that build (`Terraform apply`);
  3. moves the image's `current` tag to the build;
  4. moves the `live` branch, which projects call the hub at, to the release commit, as the deployments App, JWall Engineering Deployments, `live`'s only bypass actor;
  5. applies monitoring with the build (`Monitoring apply`), once the foundation's apply has succeeded, whatever the moves did.
- **A failed job** is re-run from the run's page, with "Re-run failed jobs". Re-running all the jobs would run Release Please again, which then releases nothing, and the rest would skip. A re-run reuses the build its first attempt pushed. Once a newer release is live, a re-run of an older one stops before it changes anything, so re-run failed releases newest first, or roll back.
- **A rollback** goes back to one of the last ten releases, whose builds the image keeps. Run `rollback.yml` on `main`, in the Actions tab or with `gh workflow run rollback.yml --ref main -f commit=<the release commit's full SHA>`. It moves `live` back to the commit, by force, then `current` to that commit's build. It applies nothing: to undo what a release applied, release a fix. From their next start, the sweep and the by-hand applies run the older build, so the next sweep re-applies the older configuration's data access.
- **The deployments App's key,** `LIVE_APP_PRIVATE_KEY`, is a secret of `prod` alone, which deploys only from `main`. The release and the rollback pass it under that name, and the App's client ID as a literal.

## By-hand applies and the sweep

Three more callers run the image outside a release, in `prod`, with the build its `current` tag names. Each runs in its Jaws workflow's concurrency group, `bot-apply-<project>`, `databricks-apply-<project>` or `data-access-sweep`: two runs for one project, or two sweeps, never overlap, and none is cancelled once it runs.

- **`bot-apply.yml`** applies a bot or research project's stack, named by `project`, or destroys it with `destroy` (its records, dataset and task results buckets and its secret are kept). `consumer-ref` reads the project's file from another branch, tag or commit of its repository, for a project being renamed. Run it after reading the bot plan comment, while the bot is idle: a change to the instance's AMI, type or user data replaces the instance and ends the game in progress.
- **`databricks-apply.yml`** applies a Databricks project's two stacks, named by `project`. Its `action` is `apply`, the default, `destroy`, or `doctor`, which runs the read-only checks and changes nothing. Run it after reading the Databricks plan comment. Re-running after a partial apply is safe.
- **`sweep.yml`** is the data-access reconcile, every fifteen minutes and when dispatched: it binds and grants each agreed handshake on every onboarded dataset. It plans, then applies exactly what its plan found, so the next sweep retries a failed apply and undoes drift. It runs from `main` only, and it replaced `jaws`'s sweep at the takeover, so exactly one sweep runs.
- **Run the two applies on `main`,** in the Actions tab or with `gh workflow run bot-apply.yml --ref main -f project=<project>`: `prod` deploys only from `main`. Both refuse the platform's own stacks.

## The owner's folders

`owner/` holds the two Terraform roots that only the owner applies, in the management account: `owner-access/`, the owner's own access through IAM Identity Center, and `billing-export/`, the organization's AWS billing export. They are `jaws`'s at the pinned release, moved unchanged, with their runbooks beside them.

- Only the owner applies them, from their own shell. CI's `owner-access` and `billing-export` jobs only validate, lint and test them, with no credentials, and never plan or apply them.
- Their state stays in the management account's owner-only bucket, never in the shared state bucket.
- `owner/config` is a link to `config/`, so the roots read the hub's one configuration.
- `jaws bootstrap` replaces them in a later step.

[owner/README.md](owner/README.md) says more.

## For project teams

A project runs on the platform through the hub's copies of Jaws's workflows, in `.github/workflows/`. Each calls Jaws's workflow of the same name, at the release the `Dockerfile` pins, with what the platform supplies.

- **Onboarding** is a hub pull request that adds the project to `config/projects.yaml`.
- **Calling the hub.** Once a project has switched to the hub, it calls `JWall-Engineering/platform/.github/workflows/<name>.yml@live`, where `live` is the branch the hub's release moves. It names no Jaws version: the hub moves every call of Jaws's workflows with its image, as "Upgrading Jaws" says.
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

- **The upgrade PR.** Every hour, `upgrade.yml` reads the newest Jaws release from ECR Public. When it's newer than the pin, it opens one pull request from the branch `jaws-upgrade`, titled `fix(deps): upgrade jaws to <tag>`, or updates the open one. That pull request bumps the `Dockerfile` and every pin at once. Its plans run on the candidate, the image the pull request builds, so they show what the upgrade changes everywhere before it merges. `upgrade.yml` can also be dispatched by hand.
- **Merge it within about two days, and within a day on a busy one.** ECR Public keeps only ten Jaws releases, and `jaws` shipped 12 to 13 on each of 11-16, 11-17 and 11-21.
- **Then merge its release PR, in the same sitting.** The upgrade commits as `fix(deps)`, so its merge opens or updates the release PR. Merge the upgrade and then its release PR in one sitting, between 08:00 and 24:00 MT. Until that release runs, `main`'s workflow pins name the new Jaws while `current` is still the old build, so the sweep and the by-hand applies would run the new workflow files with the old build.
- **When the base is gone,** `platform / Platform check` fails with `present`'s error, from Jaws's `platform-base` action, which names the fixes: merge the open upgrade PR, or bump by hand. A bump by hand moves the `FROM` tag and digest and every `Jaws-Platform/jaws/.github/workflows/<file>@` pin together, in one commit.
- **Never bump one pin alone.** Dependabot ignores every Jaws pin for that reason.
- **To hold the hub back,** or to keep a pin through a busy day, raise `JAWS_PUBLIC_IMAGE_KEEP` in `Jaws-Platform/jaws`, so ECR Public keeps more releases.
- **A workflow fix for an upgrade** goes on a branch cut from `jaws-upgrade`, in its own pull request: a newer release force-pushes `jaws-upgrade`, so a fix pushed there is lost then. Close the upgrade PR once the fix merges.
- **An upgrade's ruff.** Ruff is Jaws's: the `tests` job runs it from the pinned release's lock (`ci.yml`'s "Format, lint and test"), so an upgrade can bring a ruff that formats the tests otherwise. Fix it with a format commit, `style(repo): format the tests as jaws <tag>'s ruff does`, on a branch cut from `jaws-upgrade`, in its own pull request, as for a workflow fix.
- **A candidate's `429`.** The candidate pulls Jaws's base from ECR Public anonymously, and GitHub's runners share their addresses, so `platform / Platform check` can fail with `429 Too Many Requests: Data limit exceeded`. Re-run the failed job.
- **A stale state lock.** A plan that fails with `Error acquiring the state lock`, while nothing else plans or applies its stack, holds a stale lock. The owner, who holds the production account, clears it as plan 07's owner step OL says, then re-runs the job (ruling 20). `ci.yml` never cancels a run in progress, so a push doesn't leave one.
- **Only two plans are required.** `platform / Terraform plan` and `platform / Data access plan` are required checks (Dependabot's pull requests skip the Data access plan): the platform's roles trust the hub, so they run for real, and they fail rather than skip when the trust breaks, since a skipped job satisfies a required check. `platform / Monitoring plan` isn't required. A green `platform / Monitoring plan` or project plan may be a skip: Jaws runs "Assume the role" with `continue-on-error` and then skips with a notice or warning, so the job is green when the role can't be assumed. Count the plans that actually ran (their comments), or confirm that no "could not assume" annotation appears, read value-free through `--json`.
