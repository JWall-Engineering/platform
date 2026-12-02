# Rules for coding agents

This repository is the hub of JWall Engineering's platform: `config/` (accounts,
projects, guardrails, brand), `datasets/`, the image built from Jaws's public
image, the owner's folders in `owner/`, and the callers of Jaws's reusable
workflows. Its releases apply the platform (README.md, "Releases and
rollbacks"). Its required checks are `commitlint`, `pr-title`,
`commitlint-rules`, `tests`, `billing-export`,
`platform / Platform check`, `platform / Terraform plan` and
`platform / Data access plan`; run `npm ci && npm test` before opening a pull
request. `pr-title` is `pr-title.yml`'s, the only workflow that runs when a pull
request is edited; `ci.yml` never does, since an edit's run would leave the
platform checks unreported.

This file restates the repository conventions for coding agents. The
human-facing version, with setup details, is [CONTRIBUTING.md](CONTRIBUTING.md);
the full standard is the
[repository conventions](https://github.com/JWall-Engineering/repository-template/blob/main/repository-conventions.md).

## Non-negotiable

- **Never push to `main`.** Every change reaches `main` through a pull request.
  Direct pushes are blocked by a branch ruleset; do not try to work around it.
- **Commits are a single line**: `type(scope): subject`, at most 100 characters, with a lowercase imperative subject and no trailing period. After that line, only a blank line and `Co-authored-by: Name <email>` trailers are allowed (your attribution trailer is fine). No body text; details go in the pull request description.
  - Types: `feat`, `fix`, `perf`, `revert`, `docs`, `refactor`, `test`, `build`, `ci`, `style`, `chore`. Never invent another.
  - Scope: exactly one of this repository's scopes, listed in `SCOPES` in `commitlint.config.mjs` and in the Scopes table in CONTRIBUTING.md (`config`, `datasets`, `image`, `workflows`, `owner`, `repo`, `deps`, `release`). Never invent one; if none fits, ask.
  - Breaking changes use `!`: `feat(config)!: rename the accounts file`.
- **Pull request titles are valid commit headers**, scope included. The title becomes the squash-merge commit message.
- **Pull request bodies use the template's sections, in order, every one filled in** (Summary, Why, Changes, Verification, Checklist). Write "n/a" rather than deleting one.

  ```sh
  gh pr create --title "type(scope): subject" --body-file <file>
  ```

- **Merges are squash or rebase only.** History stays linear.
- **Releases are made by merging the Release Please pull request**, which is
  authored by `jwall-engineering-releases[bot]`, the organization's own app.
  Do not create tags or releases by hand, and do not edit `CHANGELOG.md`,
  `version.txt` or `.release-please-manifest.json`.
- **Merging the release pull request applies the platform**, at any hour:
  `release.yml` builds the image, applies the foundation, moves `current` and
  `live`, and applies monitoring. The monitoring node is stopped from 00:00 to
  08:00, and from Jaws v0.87.1 a release then no longer replaces it. The owner
  merges it.
- **Never dispatch `rollback.yml`, `bot-apply.yml`, `databricks-apply.yml` or
  `sweep.yml`.** Each changes production at once, since `prod` gates only on
  `main`. They are the owner's.
- **Keep a branch up to date by rebasing it**, never by merging `main` in: a
  merge commit fails commitlint.
- **Never run `scripts/apply-repo-settings.sh`.** It is the owner's. Never
  create Apps, secrets, environments or rulesets.

## The configuration

`config/` is how the platform is driven: it holds the values the hub feeds
into Jaws, which creates and manages the infrastructure. Most platform changes
are a change to it, so editing it is ordinary agent work.

- Edit any `config/` file through a pull request with the `config` scope,
  like any other change. The owner merges it. The release, the sweep or a
  by-hand apply then puts it into effect (README.md, "The freeze is over").
- Check it with `npm test` and the hub's tests. CI's `platform / Platform check`
  and plans show what it changes; read them through the email mask (Privacy).
- A change that adds, changes or moves an email address is the owner's. Name
  the field in the pull request and leave the value to them.

## Privacy

- Email addresses in `config/` are private; account IDs aren't (the CI bullet below). Read a `config/` file, or a diff of one, only through the email mask, the `sed` in the CI bullet below: `sed -E '<mask>' config/<file>`, `git diff -- config/ | sed -E '<mask>'`. Never write, copy or move an email address.
- Before you open a `config/` file with a file-reading or file-editing tool, count its addresses: `grep -cE '[[:alnum:]._%+-]+@[[:alnum:].-]+\.[[:alpha:]]{2,}' config/<file>`. Those tools show the file unmasked, so use them only on a file whose count is 0. Change any other file from the shell (`perl -pi`, `yq -i`), and read the result through the mask.
- A check that compares `config/` values names a file, a field or a count, never a value. Copy whole directories, and verify a copy with tree hashes.
- Never display `owner/`, the runbooks, or the callers' `account-id` lines. They hold account IDs. Use `git diff --stat`, never a full diff, `git show` or `cat` of them, and read a caller through the mask: `sed -E 's/^( *account-id: )"[0-9]{12}"/\1"<account>"/' <caller>`.
- A check that compares owner values fails with `pytest.fail(<a file, field or count>, pytrace=False)`, never a bare `assert`, whose report prints both sides.
- Run pytest with `-q`, never `-v`: test IDs can carry values. Never pass `-l`, `--showlocals` or `--tb=long`: the default is `--tb=short` (`pyproject.toml`), and the others print a raising helper's arguments.
- Read CI as you need to, through the email mask: its conclusions (`gh pr checks`, `gh run view <id> --json jobs`), and a job's `--log` or `--log-failed`, its step summary and its plan comment. That holds for every job: `platform / …`, `release / …`, `rollback / …`, `apply / …`, `sweep / …` and the owner folders' jobs. Account IDs, ARNs and GitHub numeric IDs aren't secrets, so they need no mask (the owner's decision, 2026-11-29). Email addresses are private, and a log, summary or plan can quote one from `config/`. So pipe each one through `sed -E 's/[[:alnum:]][[:alnum:]._%+-]*@[[:alnum:].-]+\.[[:alpha:]]{2,}/<email>/g'` before you read it or pass it on. A failing `platform / Platform check` quotes both values on a disagreement (`platform check --root`): print no `config/` value but the account without a reason.
- Read an upgrade or bump pull request with `gh pr diff --name-only`, or through the mask. Never run `gh pr diff` or `git diff` in full over it: a bump changes the `uses:` line of thirteen callers whose `account-id` sits three lines below, inside the default context.
- Silence `terraform validate` and tflint, and keep only `terraform test`'s last line: their errors and findings quote the source.
- Send the stderr of a `docker run` that reads the configuration nowhere: a configuration error can quote values.
- Never open or list a folder that holds an App's key. The keys are the owner's.
- Never write the owner's email anywhere.
- If the privacy hook refuses a command, stop and hand that step to the owner. Never work around it.

## The owner's folders

`owner/billing-export/` is a Terraform root that only the owner applies, from
their own shell ([owner/README.md](owner/README.md)).

- The owner's Identity Center access is `aws.access` in `config/aws.yaml`, which
  `jaws identity apply` applies from the owner's shell only
  ([Jaws's docs/identity.md](https://github.com/Jaws-Platform/jaws/blob/v0.87.1/docs/identity.md)). Never run `jaws identity plan` or `apply`;
  `owner/owner-access/` retired when that stack took its resources over.
- Never display `owner/`, as Privacy says: the folder and the runbook beside it
  hold account IDs.
- Never add `id-token`, a secret or credentials to a job that names it, and
  never plan, apply or destroy it, in CI or from your shell. CI only
  validates, lints and tests it; `tests/platform/test_owner_folders.py` fails
  a job that does more.
- A failing `billing-export` job's log prints terraform's and tflint's output
  whole, and their errors quote the root's source. Read it only through the
  email mask (Privacy), and print nothing from it unmasked. A fix inside the
  root is the owner's.
- Check the root only this way, from the hub's root. It prints exit codes and
  `terraform test`'s last line, nothing else:

  ```sh
  (cd owner/billing-export && terraform init -backend=false -input=false >/dev/null 2>&1 \
    && terraform validate -no-color >/dev/null 2>&1; echo "validate: exit $?"; terraform test -no-color 2>&1 | tail -1)
  tflint --init --config "$PWD/.tflint.hcl" >/dev/null 2>&1 \
    && tflint --chdir owner/billing-export --config "$PWD/.tflint.hcl" >/dev/null 2>&1; echo "tflint: exit $?"
  ```

## The callers

The callers in `.github/workflows/` call Jaws's workflows as the platform: the
hub's own, `ci.yml`, `upgrade.yml` and the five applying callers, `release.yml`,
`rollback.yml`, `bot-apply.yml`, `databricks-apply.yml` and `sweep.yml`
(README.md, "Releases and rollbacks" and "By-hand applies and the sweep"), and
the nine project-facing callers (README.md, "For project teams"). Thirteen spell the
platform's account ID, as the literal `account-id`: the five applying callers,
and the eight project-facing callers that run the image.

- Never display a caller. Read one only through the mask, which hides the
  account:

  ```sh
  sed -E 's/^( *account-id: )"[0-9]{12}"/\1"<account>"/' <caller>
  ```

- Write or change a caller only through the shell (a heredoc, or perl with the
  placeholder), never with a file-editing tool: the editing tools echo what
  they write, and editing a rendered caller shows its account line. Write its
  `account-id` as `"__ACCOUNT_ID__"`, then render the account in from the
  image, without printing it, and only when it is twelve digits: if `config env`
  fails, every caller would get `account-id: ""`. The counts must show no
  placeholder, one rendered account in each caller that spells the account, and
  as many lines with twelve digits in a row (the third count), so the mask hides
  every account:

  ```sh
  docker build --platform linux/amd64 -t platform:local .
  ACCOUNT_ID="$(docker run --platform linux/amd64 --rm --network none platform:local config env 2>/dev/null | sed -n 's/^account_id=//p')"
  [[ $ACCOUNT_ID =~ ^[0-9]{12}$ ]] && ACCOUNT_ID="$ACCOUNT_ID" \
    perl -pi -e 's/__ACCOUNT_ID__/$ENV{ACCOUNT_ID}/g' .github/workflows/*.yml
  grep -c '__ACCOUNT_ID__' .github/workflows/*.yml
  grep -cE '^ *account-id: "[0-9]{12}"$' .github/workflows/*.yml
  grep -cE '[0-9]{12}' .github/workflows/*.yml
  ```

- Then check the hub as its CI does. Its errors quote both values, so its
  output goes nowhere; `tests/platform/test_callers.py` names the job and the
  key that disagree:

  ```sh
  docker run --platform linux/amd64 --rm --network none -v "$PWD:/hub:ro" -e GITHUB_REPOSITORY=JWall-Engineering/platform \
    platform:local platform check --root /hub >/dev/null 2>&1; echo "platform check: exit $?"
  ```

## Before a pull request

```sh
npm ci && npm test
```

When `owner/` changes, also check each root as "The owner's folders" says.
When a caller changes, also render and check it as "The callers" says.
