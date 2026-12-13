[![JWall Engineering](https://raw.githubusercontent.com/JWall-Engineering/jwall-engineering-branding/main/assets/banner/jwall-engineering-readme-banner.png)](https://github.com/JWall-Engineering)

# platform

[![GitHub release](https://img.shields.io/github/v/release/JWall-Engineering/platform?label=release)](https://github.com/JWall-Engineering/platform/releases/latest)
[![CI](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/JWall-Engineering/platform/blob/main/LICENSE)

JWall Engineering's platform configuration, its image of Jaws, and the workflows its projects call. It is built with [Jaws](https://github.com/Jaws-Platform/jaws) and is part of [JWall Engineering](https://jwall.engineering).

## The configuration

`config/` is the platform's configuration: its accounts, projects, guardrails and brand. `datasets/` is the registry of onboarded datasets. Both began as `jaws`'s, copied whole. `config/` adds the hub's own lines: the `brand` section, and the hub's identity in `platform`. That identity is this repository, the only one the platform's roles trust, and its image, `jaws-platform`.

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

**The freeze is over.** Until the takeover, `config/` and `datasets/` stayed `jaws`'s at the pinned release. The hub's first release ended it, and the hub now applies the platform. So every change to either is a hub pull request. What applies it depends on what it changes: the release after its merge applies the foundation and monitoring ("Releases and rollbacks"), the first sweep after that release moves `current` applies data access, a bot, research or Databricks project's stacks wait for its next by-hand apply ("By-hand applies and the sweep"), and a site's for its next release. `jaws`'s copy is gone: its cleanup deleted it.

**Who edits it.** People and agents both edit it, through a pull request that the owner merges. `config/` is how the platform is driven, so most platform changes are a change to it. The files hold email addresses, which are private. An agent reads them only through an email mask, never writes an address, and leaves any change to one to the owner ([AGENTS.md](AGENTS.md), "The configuration"). Its checks' failures name a file, a field or a count, never a value.

## The image

The `Dockerfile` builds JWall Engineering's image of Jaws: the pinned Jaws release, with this repository's `config/` and `datasets/` copied to `/etc/jaws/config/` and `/etc/jaws/datasets/`, where the CLI and the stacks look. Nothing else enters the build: `owner/` and the tests never reach the image.

It is published as `jaws-platform` in the platform account, which plan 07's enabling release created. Its tags are `sha-<commit>` and `current`.

Its pin, the `FROM` line's tag and digest, moves only with every workflow pin, in one commit: by the upgrade PR, or by the owner's by-hand bump. Never bump one pin alone.

## Releases and rollbacks

`release.yml` calls Jaws's `platform-release.yml` on every push to `main`. It replaced `release-please.yml` at the takeover, with the same config and manifest.

- **The release PR.** Each push runs Release Please as the release App, JWall Engineering Releases, which opens or updates the release pull request. A `feat` or a `fix` cuts a release, and so does a Jaws upgrade, which commits as `fix(deps)`.
- **Merging the release PR applies the platform,** at any hour. The monitoring node is stopped from 00:00 to 08:00, and a release then stores its new configuration, which the node picks up when it starts: from Jaws v0.87.1, being stopped no longer replaces it. One job at a time, the release:
  1. builds the release commit's image and pushes it to `jaws-platform` as `sha-<commit>`;
  2. plans the foundation, monitoring and email with that build (`Plan the release`), as the read-only plan roles, before the approval (from Jaws v0.98.0, Jaws-Platform/jaws#421);
  3. applies the foundation with that build (`Terraform apply`), only if its plan is still the one shown;
  4. moves the image's `current` tag to the build;
  5. moves the `live` branch, which projects call the hub at, to the release commit, as the deployments App, JWall Engineering Deployments, `live`'s only bypass actor;
  6. applies monitoring with the build (`Monitoring apply`), once the foundation's apply has succeeded, whatever the moves did, and then email (`Email apply`), each only if its plan is still the one shown.
- **One approval per release.** Only `Terraform apply` runs in `prod`, which waits for the owner. The build, the moves of `current` and `live`, and the monitoring and email applies run in `prod-rollout`, which deploys from `main` only and has no reviewer, so the rest of the release runs without stopping (from Jaws v0.94.0, ai-automation #87). Only the release reaches `prod-rollout`; the rollback, the by-hand applies and the sweep stay in `prod`.
- **Review the plan, then approve.** When `Terraform apply` waits, open the run's **Summary**: "Release <tag>: review before approving" names the release commit, the release PR and the changes since `live`, then shows the foundation's, monitoring's and email's plans as a pull request's plan comments do, worded for the approval. Read destroys and replaces first (a caution block), then approve. Each apply plans again and applies only when its plan's fingerprint is the approved one's. If it stops with "the plan of … changed since it was approved" (drift, a by-hand apply or a rollback since the plan), re-run `Plan the release`: GitHub re-runs every job after it and asks for the approval again, with the new plan on the page. A monitoring or email plan that fails holds back that stack's apply only.
- **A failed job** is re-run from the run's page, with "Re-run failed jobs". Re-running all the jobs would run Release Please again, which then releases nothing, and the rest would skip. A re-run reuses the build its first attempt pushed. Once a newer release is live, a re-run of an older one stops before it changes anything, so re-run failed releases newest first, or roll back.
- **A rollback** goes back to one of the last ten releases, whose builds the image keeps. Run `rollback.yml` on `main`, in the Actions tab or with `gh workflow run rollback.yml --ref main -f commit=<the release commit's full SHA>`. It moves `live` back to the commit, by force, then `current` to that commit's build. It applies nothing: to undo what a release applied, release a fix. From their next start, the sweep and the by-hand applies run the older build, so the next sweep re-applies the older configuration's data access. Before its approval, `Preview the rollback` (from Jaws v0.98.0) checks the commit and its build and puts on the run's **Summary** what the rollback steps back over and the older build's plans of the foundation, data access and monitoring: what the next sweep or by-hand apply would change. Read data access's first, since the sweep applies it on its own. A plan the older build can't make only warns, and never blocks the rollback.
- **The deployments App's key,** `LIVE_APP_PRIVATE_KEY`, is a secret of `prod-rollout` (the release's `live` job) and of `prod` (the rollback), which both deploy only from `main`. The release and the rollback pass it under that name, and the App's client ID as a literal.

## By-hand applies and the sweep

Three more callers run the image outside a release, in `prod`, with the build its `current` tag names. Each runs in its Jaws workflow's concurrency group, `bot-apply-<project>`, `databricks-apply-<project>` or `data-access-sweep`: two runs for one project, or two sweeps, never overlap, and none is cancelled once it runs.

- **`bot-apply.yml`** applies a bot or research project's stack, named by `project`, or destroys it with `destroy` (its records, dataset and task results buckets and its secret are kept). `consumer-ref` reads the project's file from another branch, tag or commit of its repository, for a project being renamed. Run it after reading the bot plan comment, while the bot is idle: a change to the instance's AMI, type or user data replaces the instance and ends the game in progress.
- **`databricks-apply.yml`** applies a Databricks project's two stacks, named by `project`. Its `action` is `apply`, the default, `destroy`, or `doctor`, which runs the read-only checks and changes nothing. Run it after reading the Databricks plan comment. Re-running after a partial apply is safe.
- **`sweep.yml`** is the data-access reconcile, every fifteen minutes and when dispatched: it binds and grants each agreed handshake on every onboarded dataset. It plans, then applies exactly what its plan found, so the next sweep retries a failed apply and undoes drift. It runs from `main` only, and it replaced `jaws`'s sweep at the takeover, so exactly one sweep runs.
- **Run the two applies on `main`,** in the Actions tab or with `gh workflow run bot-apply.yml --ref main -f project=<project>`: `prod` deploys only from `main`. Both refuse the platform's own stacks.

## The owner's folders

`owner/` holds the Terraform root that only the owner applies, in the management account: `billing-export/`, the organization's AWS billing export. It is `jaws`'s at the pinned release, moved unchanged, with its runbook beside it.

- Only the owner applies it, from their own shell. CI's `billing-export` job only validates, lints and tests it, with no credentials, and never plans or applies it.
- Its state stays in the management account's owner-only bucket, never in the shared state bucket.
- `owner/config` is a link to `config/`, so the root reads the hub's one configuration.
- `jaws bootstrap` replaces it in a later step.
- The owner's own access through IAM Identity Center, once `owner/owner-access/`, is `aws.access` in `config/aws.yaml`, which `jaws identity apply` applies from the owner's shell only ([docs/identity.md](https://github.com/Jaws-Platform/jaws/blob/v0.87.1/docs/identity.md)).

[owner/README.md](owner/README.md) says more.

## For project teams

A project runs on the platform through the hub's copies of Jaws's workflows, in `.github/workflows/`. Each calls Jaws's workflow of the same name, at the release the `Dockerfile` pins, with what the platform supplies.

- **Onboarding** is a hub pull request that adds the project to `config/projects.yaml`.
- **A mirror project** is a private, versioned bucket that follows folders of a repository ([Jaws's guide](https://github.com/Jaws-Platform/jaws/blob/main/docs/mirrors.md)). Its entry is `type: mirror`, and the hub's release builds its bucket and its plan and sync roles. It calls `mirror-plan.yml` from its pull request workflow and `mirror-sync.yml` on pushes to its `main`, after that release. Its repository may be private: the hub never reads it.
- **A private site project** is a private site served from its own bucket ([Jaws's guide](https://github.com/Jaws-Platform/jaws/blob/v0.96.0/docs/private-sites.md)). It calls `private-site-deploy.yml` on pushes to its default branch, with the `artifact` its build job uploaded. Its repository may be private: the hub never reads it.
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
  | `mirror-plan.yml` | `debug` | `app-private-key` | none | `contents: read`, `id-token: write`, `pull-requests: write` |
  | `mirror-sync.yml` | `debug` | none | none | `contents: read`, `id-token: write` |
  | `private-site-deploy.yml` | `artifact` (required), `debug` | none | none | `contents: read`, `id-token: write` |

  A site's release workflow reads `release_created` and `tag` to decide whether to deploy, and what. `site-deploy.yml` runs in the site's own `prod` environment.
- **The platform's identity is the hub's.** The eight workflows that run the image take the platform's identity, `platform-image`, `account-id` and `name-root`, and the three site workflows, the two mirror workflows and the private-site workflow `check-prefix` too. The hub passes each as a literal, and its CI holds each to the configuration. `site-release-please.yml` reaches no AWS, and takes none. A project passes no identity, and no role: the platform's roles follow from the identity.
- **The comments App.** `site-plan.yml`, `site-preview.yml` and `mirror-plan.yml` post their comments as the platform's comments App. The hub spells its client ID, and a project passes its key: `app-private-key: ${{ secrets.COMMENTS_APP_PRIVATE_KEY }}`. Without it, the comment posts as `github-actions`.
- **Secrets go by name.** `secrets: inherit` stops at an organization's edge, and the hub passes every secret on to Jaws by name, so a project names each one too.
- **The check names gain a level:** `<project job> / <hub job> / <Jaws's job>`, and a site's read `<project job> / <hub job> / jwall …`, such as `plan / plan / jwall plan`, `preview / preview / jwall preview deploy` and `deploy / deploy / jwall release`. A mirror's read `plan / plan / jwall mirror plan` and `sync / sync / jwall mirror sync`, and a private site's `deploy / deploy / jwall private-site deploy`. The hub's job is its caller's one job: `plan`, `preview`, `deploy`, `release-please`, `task`, `release` or `sync`. A project that switches updates its required checks to the longer names.

### Core publisher inputs

Site callers select their reviewed declaration from `.jaws/project.hcl` or the historical root path and upload its exact bytes as a single flat `project.hcl` in the separate `project` artifact. Keep the `site` artifact limited to built content. Never include the configuration directory. The reviewed mirror reads exactly one regular `.jaws/jaws.hcl` or root `jaws.hcl` from the caller commit. It checks the approved bytes independently of the approved source commit, whose content paths remain repository-relative.

Only a protected bundle supplies the owner files. The reader accepts a complete historical or current registry map under one prefix, either the root or `.jaws/`. Inline publishers still require only the owner entry. The reader restores the private working layout before calling Core with explicit paths. Changing a file-map key changes the bundle digest. Retain the exact prior bundles and approvals for recovery.

Qualify the new hub commit and its exact workflow trust before moving a mirror caller or issuing a differently packaged approval. Review each new parameter version, digest and saved plan separately. Restore the matched caller, workflow SHA, Core pin and approved inputs together for recovery. V1 YAML and the workflows on `live` retain their existing paths.

### Survival Guide releases with Core

The Guide calls `survival-guide-publish.yml` at a reviewed hub commit. Its release workflow on `main` passes the tag and uploads two artifacts in the same run: `site` contains the tagged build, and `project` contains the caller revision’s `project.hcl`. In the Guide’s `prod` environment, the hub derives its dedicated role ARN from the production account in the pinned hub configuration. The role trusts this workflow at the pinned hub commit and the Guide’s immutable repository identity.

The hub selects an encrypted, numbered Parameter Store value in `us-east-1` and verifies its SHA-256. The value contains the approved platform HCL, operator binding and baseline build fingerprint. An ownership or destination change requires a new reviewed bundle version, digest and corresponding IAM review.

For the first handoff of `v0.15.4`, the read-only session requires the complete build and live origin to match the reviewed baseline. For each later release, the platform owner downloads the run’s artifacts, generates a fresh plan with the same Core commit and platform inputs, reviews every change and keeps the plan and build locally. The owner records only its `plan_id` and the SHA-256 of the original plan file (`plan_sha256`) in the platform’s encrypted, per-tag approval. Standard `vMAJOR.MINOR.PATCH` tags use their tag as the approval key. Other Git tags use `v-hash-` followed by the SHA-256 of the UTF-8 tag with no trailing newline. If the workflow reached the approval check before the permit was issued, rerun only failed jobs in that same Actions run while its artifacts remain available. The successful build and project declaration are reused. The runner rereads the live origin and restores the approved plan ID before comparing the full file digest. Approval of a different build, binding or object version fails before publication.

Core verifies the owned object versions and retained keys. The workflow waits for any invalidation, checks the public home and Reference pages against the tagged build and records counts and the plan digest in the run summary. If publication is interrupted, keep exclusive access to the origin. A platform operator uses an existing administrative recovery identity allowed by the bucket policy, under the account’s normal access controls, and reconciles privately using Core’s `publish --resume` with the original plan, declarations, binding and build. After recovery, wait for the original invalidation, verify the public pages and review a new zero-change plan against the same build. Replace the private approval with that plan’s ID and SHA-256 and rerun the failed publisher job to produce the Actions receipt. Confirm administrative recovery access before enabling changed releases.

## Upgrading Jaws

The hub runs one Jaws release. The `Dockerfile`'s `FROM` tag and digest, and every `Jaws-Platform/jaws/.github/workflows/<file>@<tag>` pin, name it, and `platform / Platform check` fails a pull request where they disagree.

- **The upgrade PR.** Every hour, `upgrade.yml` reads the newest Jaws release from ECR Public. When it's newer than the pin, it opens one pull request from the branch `jaws-upgrade`, titled `fix(deps): upgrade jaws to <tag>`, or updates the open one. That pull request bumps the `Dockerfile` and every pin at once. Its plans run on the candidate, the image the pull request builds, so they show what the upgrade changes everywhere before it merges. `upgrade.yml` can also be dispatched by hand.
- **Merge it within about two days, and within a day on a busy one.** ECR Public keeps only ten Jaws releases, and `jaws` shipped 12 to 13 on each of 11-16, 11-17 and 11-21.
- **Then merge its release PR, in the same sitting.** The upgrade commits as `fix(deps)`, so its merge opens or updates the release PR. Merge the upgrade and then its release PR in one sitting. Until that release runs, `main`'s workflow pins name the new Jaws while `current` is still the old build, so the sweep and the by-hand applies would run the new workflow files with the old build.
- **When the base is gone,** `platform / Platform check` fails with `present`'s error, from Jaws's `platform-base` action, which names the fixes: merge the open upgrade PR, or bump by hand. A bump by hand moves the `FROM` tag and digest and every `Jaws-Platform/jaws/.github/workflows/<file>@` pin together, in one commit.
- **Never bump one pin alone.** Dependabot ignores every Jaws pin for that reason.
- **To hold the hub back,** or to keep a pin through a busy day, raise `JAWS_PUBLIC_IMAGE_KEEP` in `Jaws-Platform/jaws`, so ECR Public keeps more releases.
- **A configuration or workflow fix for an upgrade** goes on a branch cut from `jaws-upgrade`, in its own pull request: a newer release force-pushes `jaws-upgrade`, so a fix pushed there is lost then. Close the upgrade PR once the fix merges.
- **An upgrade's ruff.** Ruff is Jaws's: the `tests` job runs it from the pinned release's lock (`ci.yml`'s "Format, lint and test"), so an upgrade can bring a ruff that formats the tests otherwise. Fix it with a format commit, `style(repo): format the tests as jaws <tag>'s ruff does`, on a branch cut from `jaws-upgrade`, in its own pull request, as for a workflow fix.
- **A candidate's `429`.** The candidate pulls Jaws's base from ECR Public anonymously, and GitHub's runners share their addresses, so `platform / Platform check` can fail with `429 Too Many Requests: Data limit exceeded`. Re-run the failed job.
- **A stale state lock.** A plan that fails with `Error acquiring the state lock`, while nothing else plans or applies its stack, holds a stale lock. The owner, who holds the production account, clears it as plan 07's owner step OL says, then re-runs the job (ruling 20). `ci.yml` never cancels a run in progress, so a push doesn't leave one.
- **Only two plans are required.** `platform / Terraform plan` and `platform / Data access plan` are required checks (Dependabot's pull requests skip the Data access plan): the platform's roles trust the hub, so they run for real, and they fail rather than skip when the trust breaks, since a skipped job satisfies a required check. `platform / Monitoring plan` isn't required. A green `platform / Monitoring plan` or project plan may be a skip: Jaws runs "Assume the role" with `continue-on-error` and then skips with a notice or warning, so the job is green when the role can't be assumed. Count the plans that actually ran (their comments), or confirm that no "could not assume" annotation appears, read value-free through `--json`.

## The platform's setup, from jaws

These sections came from jaws's README at the split, and are the platform's to reword.

### Accounts

Everything jaws builds lives in one AWS account, the JWall Engineering
production account (570327089884). `config/aws.yaml` is the account registry,
and its `primary` account is that one, with its owner's admin role
(`admin_role_arn`). The rest of the tool configuration describes what jaws
builds there: the `jaws` name root (`context.name_root`), the state
bucket, the image repository and the `jwall.engineering` zone. A run never
chooses an account, and every workflow builds its role ARNs from
`jaws config env`.

The registry is grouped by the GitHub organization that owns each account
(`aws.organizations`), with the same names as the owners in
`config/projects.yaml`. Under each organization, the key is the account's type
(`management`, `development`, `staging` or `production`; at most one
`management` in all), and an account is named `<organization>/<type>` in
`primary` and in the owner's grants. The primary is
`JWall-Engineering/production`. The registry also records accounts where jaws
builds nothing and no run goes:

- **JWall-Engineering/management**: AWS Organizations and IAM Identity
  Center, and with them [the owner's access](https://github.com/Jaws-Platform/jaws/blob/v0.92.0/docs/identity.md);
- **JWall-Engineering/development**: console and CLI access for the owner;
- **Jaws-Platform/development**, **Jaws-Platform/production**,
  **Braveheart-Chess/development** and **Braveheart-Chess/production**: each
  organization's own pair, created on 2026-11-30 and recorded for the owner's
  access only ([#63](https://github.com/JWall-Engineering/platform/issues/63));
- **Pi-Mathematical-Reasoning/development** and
  **Pi-Mathematical-Reasoning/production**: Pi's pair, created on 2026-12-01
  and recorded for the owner's access only
  ([#93](https://github.com/JWall-Engineering/platform/issues/93)).
  Prog-Strength has none yet.

The owner's profiles are the ones `jaws identity profiles` prints, named
`<organization>-<type>` in lowercase with `-admin` or `-readonly`
(`jwall-engineering-production-readonly`).

Projects choosing their own environments and accounts from the registry is
planned ([#294](https://github.com/Jaws-Platform/jaws/issues/294)); today every
project is built in the primary account.

Two tags are the tool's, never the project file's: every stack the tool
renders and every task instance it launches gets `Organization` (the GitHub
organization or user the project is registered under in `config/projects.yaml`;
`Jaws-Platform` for jaws's own stacks) and `ManagedBy` (`context.managed_by`,
`JAWS` by default). A project file may not state either, nor any of the
platform's own tags ([docs/tagging.md](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/tagging.md)).

Credentials must belong to the primary account, even where the role check
is skipped (`JAWS_SKIP_ROLE_CHECK`), so a secret or a stack is never written
into another account by an admin profile left active. The foundation's plan
stops the same way (`foundation/config.tf`).

### History

- **2026-10-14:** the first foundation, in what is now the organization's
  management account, adopting the `jwall.engineering` zone from
  `jwallace145/site`.
- **2026-11-17:** the production account was bootstrapped.
- **2026-11-18 to 11-21:** every project moved to production, one at a time,
  each with a stack in both accounts while it moved: the sites, the Lichess
  bot, Databricks (rebuilt as a whole), then the research projects with their
  datasets, each copy audited key, size and ETag. The registrar switched to the
  production zone on 2026-11-18.
- **2026-11-21:** the management account was retired: every jaws resource there
  destroyed and its old data deleted, after a final byte-for-byte check against
  production (Jaws-Platform/jaws#265). The repository moved from `jwallace145`
  to the `Jaws-Platform` organization the same day (#253, #259), and the
  two-account code was removed. Its runbooks are in the git history, under
  `docs/production-bootstrap.md`, `docs/migration.md` and
  `docs/management-retirement.md`.
- **2026-11-22:** `config.yaml` became the `config/` directory, and the project
  registries moved from `foundation/*.tf` into `config/projects.yaml`, with the
  accounts in a typed registry, `config/aws.yaml` (#292). Onboarding a project
  became one change to `config/projects.yaml`; nothing in AWS changed.

### Bootstrap (one time, run locally by the owner with admin credentials)

Only for rebuilding the foundation in an account that has none. The state
bucket does not exist before the first apply, so the first apply keeps its
state in a local file and then migrates it into the bucket.

1. **Give the owner admin access to the account** with `aws.access` and
   `jaws identity apply` ([docs/identity.md](https://github.com/Jaws-Platform/jaws/blob/v0.87.1/docs/identity.md)), and put the admin role's ARN
   (`aws iam list-roles --path-prefix /aws-reserved/sso.amazonaws.com/`) in
   `config/aws.yaml` as the primary account's `admin_role_arn`. The hardened
   bucket policies exempt
   exactly that role: a wrong suffix locks the owner out of the state bucket.
2. **Ask for the quotas** the task runners need (Running On-Demand Standard
   and Standard Spot vCPUs, VPCs per Region, and G and VT for GPU profiles).
3. **Create the GitHub OIDC provider:** `aws iam create-open-id-connect-provider
   --url https://token.actions.githubusercontent.com --client-id-list
   sts.amazonaws.com`. The foundation reads it rather than owning it.
4. **Apply with local state.**

   ```sh
   cd foundation
   printf 'terraform {\n  backend "local" {}\n}\n' > backend_override.tf
   terraform init -reconfigure
   terraform plan -out=bootstrap.tfplan
   terraform apply bootstrap.tfplan
   ```

5. **Migrate the state into the bucket**, then check that a plan says No changes.

   ```sh
   rm backend_override.tf
   terraform init -backend-config=backend/prod.hcl -migrate-state
   rm -f terraform.tfstate terraform.tfstate.backup bootstrap.tfplan
   terraform plan
   ```

6. **Record the zone:** `terraform output -raw hosted_zone_id` is `dns.zone_id`
   in `config/sites.yaml`; the registrar's name servers follow once the zone
   holds every record.
7. **Finish the hand-off** listed at the end of this file.

### Owner hand-off

Not automated; these need the owner's credentials or the GitHub UI.

**From the conventions:**

- Add repository secrets `RELEASE_BOT_CLIENT_ID` and `RELEASE_BOT_PRIVATE_KEY` (the full `.pem` contents).
- Install the `jwallace145-release-bot` GitHub App on this repo with Contents read/write and Pull requests read/write.
- After the first pull request is merged, run `scripts/apply-repo-settings.sh` to set merge methods, auto-delete of head branches, and the `main` ruleset.

**For this stack:**

- The owner's admin access is IAM Identity Center (`aws sso login --sso-session jwall-engineering`), granted from `aws.access` by `jaws identity apply`: [docs/identity.md](https://github.com/Jaws-Platform/jaws/blob/v0.87.1/docs/identity.md). On a rebuild, follow it, then put the new role's ARN in the break-glass list.

- Run the bootstrap steps above.
- Create the GitHub `prod` environment with a deployment branch restriction to `main`.
- For [Jaws's public image](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/README.md#jawss-public-image), in this order (the commands are in [release-infra/README.md](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/release-infra/README.md#run-it)):
  1. Create the GitHub `publish` environment, restricted to `main` the same way, before anything names it: a job that names a missing environment creates it unprotected, and the publishing role trusts it. Add a tag ruleset on `refs/tags/v*` that restricts creating, updating and deleting tags, with only the release bot's GitHub App (above) allowed to bypass it, so that only Release Please's tags can be published.
  2. Apply `release-infra/` with the production account's admin profile.
  3. Set the repository variables `JAWS_PUBLIC_IMAGE` (`repository_uri`, the address under the registry's default alias) and `JAWS_PUBLISH_ROLE_ARN` (`role_arn`) from its outputs. No custom registry alias is requested for now (the owner's decision of 2026-11-27). If one is added later, both aliases keep working, so a published address never breaks.
  4. Run `scripts/apply-repo-settings.sh` again, so that `Release infrastructure validate, tflint, test` is a required check.
  5. Watch the next release: it publishes the image, its summary prints the address with the digest, and its prune keeps the newest ten. Check the image anonymously with `docker pull`. To publish sooner, run the Release workflow with the current tag.
  6. At v1, once Jaws has consumers with maintenance contracts, set `JAWS_PUBLIC_IMAGE_KEEP` to `all`.
- In each site's repository, set its role ARNs and bucket name as repository variables (from `terraform output projects`). This repository needs none: its workflows derive the foundation's roles from the tool configuration (`config/`). (`AWS_PLAN_ROLE_ARN` and `AWS_APPLY_ROLE_ARN`, set here before v0.47, are no longer read and can be deleted.)
- Optional, for comments authored by the product rather than `github-actions[bot]`: create a GitHub App for the tool (the owner's is still named **JWall Engineering Infra**; the name shown beside a comment is the app's, and renaming it is the owner's; no webhook; permissions *Pull requests: read and write*; upload an avatar), generate a private key, and install it on this repo and every site repo. In each of those repos set the variable `JAWS_APP_CLIENT_ID` to the app's client ID and the secret `JAWS_APP_PRIVATE_KEY` to the full `.pem` contents, and pass them to the reusable workflows as shown above.
- Activate cost allocation tags in Billing: `Organization`, `Project`, `Environment`, `Repository`, `ManagedBy`, `Owner`, `Component`, `Purpose`, `Profile` and `Lifecycle` (task instances carry `Purpose=ci-task`, `Profile=cpu|gpu` and `Lifecycle=spot|on-demand`, for the later tag-based cost tooling).
- For GPU task profiles, raise the EC2 quotas in Service Quotas (us-east-1) as needed: *Running On-Demand G and VT instances* (5 vCPUs today, one `g6.xlarge` at a time) and *All G and VT Spot Instance Requests* (0 today). See [docs/remote-tasks.md](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/remote-tasks.md#quotas).
- For bot projects, after the release that creates their roles:
  - commit the project file and the caller workflow in the bot repository;
  - run the **Bot apply** workflow;
  - set the token with `jaws bot secrets set LICHESS_TOKEN`.

  The [guide](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/lichess-bot.md#owner-setup-once) has the full list.
- For bot projects with a `task-runner`, after the release that creates the `ci-task` role:
  - run the **Bot apply** workflow (it creates the launch template and the task results bucket);
  - add the caller workflow to the bot repository ([docs/remote-tasks.md](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/remote-tasks.md#the-caller)).
- For projects with `dataset` components (listed under `datasets` in the project's entry in `config/projects.yaml`), after the release that grants `dataset/*` to their roles: run the **Bot apply** workflow; it creates the buckets ([docs/datasets.md](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/datasets.md)). A versioned bucket needs the foundation apply that grants `s3:PutBucketVersioning` first.
- For a new research project, follow the onboarding order in [docs/research-projects.md](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/research-projects.md#onboarding-a-research-project).
- For Databricks workspace projects, follow [One-time setup](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/databricks.md#one-time-setup): the service principal, the IDs and emails in `config/databricks.yaml`, `databricks credentials set`, deleting a pre-existing us-east-1 metastore (only with the owner's go-ahead), then `databricks.enabled: true` there.
- For the monitoring stack, follow [First-time setup](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/monitoring.md#first-time-setup): before its first release, the Slack webhooks, `jaws monitoring secrets set` for the Grafana admin and each channel, and the `Campaign` and `Workspace` cost allocation tags; after it, apply `billing-export/` ([docs/billing-export.md](https://github.com/Jaws-Platform/jaws/blob/667686baffc2b027be243cee62da2e479ad8322c/docs/billing-export.md)) and set `monitoring.cost.protect_raw: true` once the first deliveries are checked.
