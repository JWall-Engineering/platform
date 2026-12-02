# Contributing

`platform` is the hub of JWall Engineering's platform: the configuration of
its accounts, projects, guardrails and brand (`config/`), the onboarded-dataset
registry (`datasets/`), an image built from Jaws's public image, the owner's
folders, and the callers of Jaws's reusable workflows. It is built with
[Jaws](https://github.com/Jaws-Platform/jaws). Its releases apply the
platform. Coding agents should read
[AGENTS.md](AGENTS.md).

## Local development setup

Requirements: Node.js 24, [uv](https://docs.astral.sh/uv/),
[pre-commit](https://pre-commit.com) and the GitHub CLI (`gh`).

```sh
git clone https://github.com/JWall-Engineering/platform.git
cd platform
npm ci                                         # commitlint
pre-commit install --hook-type commit-msg      # local commit-msg hook
```

The `commit-msg` hook runs commitlint locally. It is a convenience only;
**CI is the authoritative check**.

Run the checks locally before opening a pull request:

```sh
npm ci && npm test
shellcheck scripts/apply-repo-settings.sh scripts/test-commitlint.sh
```

The hub's own tests run on the Jaws release the `Dockerfile` pins. Clone that release once, then run them under its environment:

```sh
git clone --depth 1 --branch <tag> https://github.com/Jaws-Platform/jaws.git .jaws-tool   # <tag> is the Dockerfile's FROM tag
uv run --project .jaws-tool --locked ruff format --check tests
uv run --project .jaws-tool --locked ruff check tests
uv run --project .jaws-tool --locked pytest
```

`.jaws-tool/` is git-ignored. Set `JAWS_SOURCE` to use a checkout elsewhere.

## Commits

Each commit message is a **single-line** Conventional Commit with a type and a scope:

```
type(scope): subject
```

- At most 100 characters, with an imperative, lowercase subject and no trailing period.
- Types: `feat`, `fix`, `perf`, `revert`, `docs`, `refactor`, `test`, `build`, `ci`, `style`, `chore`: the same set in every repository.
- The scope is required: exactly one of the scopes below. A change that spans two is two pull requests, or takes the scope it is mostly about.
- Breaking changes are marked with `!`, for example `feat(config)!: rename the accounts file`.
- The **only** content allowed after the header is a blank line followed by `Co-authored-by: Name <email>` trailers, in any letter case. No body text. Details belong in the pull request description.

commitlint enforces this: `@commitlint/config-conventional` plus three local rules in `tools/commitlint/`. `only-coauthor-trailers` fails on any line after the header that is not blank or a `Co-authored-by` trailer, `single-scope` fails on a list such as `feat(a,b)`, and `subject-lowercase` requires a lowercase subject except in Dependabot's fixed `chore(deps): Bump ...`. The fixtures in `tests/commitlint/` show accepted and rejected messages; CI checks them, and lints the pull request title through the same config. The standard behind it is the [repository conventions](https://github.com/JWall-Engineering/repository-template/blob/main/repository-conventions.md).

### Scopes

Every commit names exactly one of this repository's scopes. They are `SCOPES` in `commitlint.config.mjs`; this table mirrors it, in the same order, and `npm test` fails if they drift. Adding, renaming or removing a scope goes through a pull request like any other change.

| Scope | Covers |
| --- | --- |
| `config` | `config/`: the platform's accounts, projects, guardrails and brand |
| `datasets` | `datasets/`: the onboarded-dataset registry |
| `image` | The `Dockerfile` and `.dockerignore`: the hub's image |
| `workflows` | `.github/workflows/`: the hub's CI and the callers of Jaws's workflows |
| `owner` | `owner/`: the owner's folders and their runbooks, applied only by the owner |
| `repo` | README, CONTRIBUTING, AGENTS, commitlint, the tests' harness, the PR and issue templates, and repository tooling |
| `deps` | Dependency updates: Dependabot's, and the upgrade PR's Jaws upgrades |
| `release` | Release Please's release pull requests and its config |

## Pull requests

- After the initial scaffold commit, **every change reaches `main` through a
  pull request**. Direct pushes are blocked.
- Merges are **squash or rebase only**. No merge commits; history is linear.
- The **title must be a valid commit header**, scope included, because a squash merge
  uses it as the commit message. Release Please's pull requests are titled
  `chore(release): release X.Y.Z`, and Dependabot's `chore(deps): Bump ...`.
- Fill in every section of the one template, `.github/pull_request_template.md`
  (Summary, Why, Changes, Verification, Checklist). Write "n/a" rather than
  deleting one. For a fix, Why names the bug, its root cause and how to reproduce it.
- Keep a branch up to date with `main` by **rebasing** it, never by merging
  `main` in: a merge commit fails commitlint. `main` requires branches to be up
  to date before merging, so rebase and force-push the branch when GitHub says
  it is out of date.

CI runs these jobs on every pull request, and all of them are required on
`main`:

| Job | Checks |
|---|---|
| `commitlint` | Every commit in the range `base..head`, so rebase-merged commits are all checked |
| `pr-title` | The title passes the same commitlint config as a commit, scope included. It has its own workflow, `pr-title.yml`, which also runs when the title or body is edited; `ci.yml` never does, so an edit never leaves the platform checks unreported |
| `commitlint-rules` | Unit tests for the local rules, the scopes table, and the fixture messages |
| `tests` | The hub's tests (`tests/`), run on the Jaws release the `Dockerfile` pins |
| `billing-export` | `owner/billing-export/`: `terraform validate`, `terraform test` on a mocked provider, and tflint, with no credentials. Never a plan or an apply |
| `platform / Platform check` | Jaws's `platform-ci.yml`: builds the pull request's image, the candidate, and runs `jaws platform check` in it. The pins name one Jaws release, and each caller's identity is the configuration's |

The `platform` job's `platform / Terraform plan` and `platform / Data access plan` are required too, and the platform's roles trust the hub. Its `platform / Monitoring plan` isn't required: it skips green, with a notice, when it can't assume its role.

## Issues

Open issues from the forms: **Bug**, **Feature** or **Task**. Blank issues are off.

## Releases and versioning

Releases are managed by [Release Please](https://github.com/googleapis/release-please).

- One version for the whole repository (`release-type: simple`), tagged
  `vX.Y.Z`, starting at `v0.1.0`. Release Please owns `CHANGELOG.md` and
  `version.txt`; nobody edits them by hand.
- On every push to `main`, `release.yml`, which calls Jaws's
  `platform-release.yml`, opens or updates a release pull request authored by
  `jwall-engineering-releases[bot]`: the **JWall Engineering Releases** GitHub
  App, owned by the `JWall-Engineering` organization (Contents and Pull
  requests, read and write). Its credentials, `RELEASE_BOT_CLIENT_ID` and
  `RELEASE_BOT_PRIVATE_KEY`, are secrets of the `release` environment, where
  Release Please runs (Jaws v0.89.0 on). The organization's copies don't reach
  this repository, so no branch or pull request workflow can read them. CI runs
  on it like any other pull request.
- **Merging the Release Please pull request is the deliberate, human-reviewed
  act that releases a version.** Nobody creates tags by hand.
- **Merging it applies the platform,** at any hour. The release builds the
  image, applies the foundation, moves `current` and `live`, and applies
  monitoring (README.md, "Releases and rollbacks"). The monitoring node is
  stopped from 00:00 to 08:00, and from Jaws v0.87.1 a release then no longer
  replaces it.

| Change | Commit type | Bump |
|---|---|---|
| A breaking change to the configuration or the workflows | `feat!` / `fix!` | major (minor while `0.x`) |
| A new capability | `feat` | minor |
| A fix | `fix` | patch |
| `docs`, `chore`, `ci`, `refactor`, `test`, `style`, `build` | | no release on their own |

## Repository settings

`scripts/apply-repo-settings.sh` applies the settings through the GitHub API:

- Squash and rebase merges only; squash commits use the pull request title and
  a blank body. Head branches are deleted after merge.
- The `bug`, `enhancement` and `task` labels the issue forms apply.
- A ruleset on `main` requires a pull request, squash or rebase merges, every
  CI job as a status check (with the branch up to date) and linear history, and
  blocks force pushes and deletion, with no bypass actors.
- A ruleset on `live` that blocks creating, updating and deleting it and
  force pushes; only the deployments App may bypass it.
- A ruleset, `live-tag`, on the tag `refs/tags/live` that blocks creating,
  updating and deleting it, with no bypass actors: a release tag outranks a
  branch of the same name, so a tag named `live` would win over the branch.
- The `prod` environment, deployable from `main` only, with the owner as its required reviewer.
- The `prod-rollout` environment, deployable from `main` only, with no reviewer. A release's jobs after its one approval run there, and it holds the deployments App's key for the release's `live` job.
- The `release` environment, deployable from `main` only, with no reviewer. It holds the release App's credentials.
- A read-only default workflow token that cannot approve pull requests, and
  approval for every external contributor's workflow runs.

The script is the owner's to run; agents never run it.
