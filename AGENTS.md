# Rules for coding agents

This repository is the hub of JWall Engineering's platform: `config/` (accounts,
projects, guardrails, brand), `datasets/`, the image built from Jaws's public
image, the owner's folders in `owner/`, and the callers of Jaws's reusable
workflows. Its releases tag versions and ship nothing until plan 07. Its
required checks are `commitlint`, `pr-title`, `commitlint-rules`, `tests`,
`owner-access` and `billing-export`; run `npm ci && npm test` before opening a
pull request.

This file restates the repository conventions for coding agents. The
human-facing version, with setup details, is [CONTRIBUTING.md](CONTRIBUTING.md);
the full standard is the
[repository conventions](https://github.com/jwallace145/repository-template/blob/main/repository-conventions.md).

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
- **Keep a branch up to date by rebasing it**, never by merging `main` in: a
  merge commit fails commitlint.
- **Never run `scripts/apply-repo-settings.sh`.** It is the owner's. Never
  create Apps, secrets, environments or rulesets.

## Privacy

- Never print a value from `config/`, and never name an individual `config/` file in a command. Copy whole directories, and verify with tree hashes and with checks that name a file, a field or a count.
- An edit to one configuration file is the owner's.
- Never display `owner/`, the runbooks, or the callers' `account-id` lines. They hold account IDs, and `owner/owner-access/` holds the owner's email. Use `git diff --stat`, never a full diff, `git show` or `cat` of them, and read a caller through the mask.
- A check that compares owner values fails with `pytest.fail(<a file, field or count>, pytrace=False)`, never a bare `assert`, whose report prints both sides.
- Run pytest with `-q`, never `-v`: test IDs can carry values.
- Silence `terraform validate` and tflint, and keep only `terraform test`'s last line: their errors and findings quote the source.
- Send the stderr of a `docker run` that reads the configuration nowhere: a configuration error can quote values.
- Never open or list a folder that holds an App's key. The keys are the owner's.
- Never write the owner's email anywhere.
- If the privacy hook refuses a command, stop and hand that step to the owner. Never work around it.

## The owner's folders

`owner/owner-access/` and `owner/billing-export/` are Terraform roots that only
the owner applies, from their own shell ([owner/README.md](owner/README.md)).

- Never display `owner/`, as Privacy says: the folders and the runbooks beside
  them hold account IDs, and `owner/owner-access/` holds the owner's email.
- Never add `id-token`, a secret or credentials to a job that names them, and
  never plan, apply or destroy them, in CI or from your shell. CI only
  validates, lints and tests them; `tests/platform/test_owner_folders.py` fails
  a job that does more.
- Never read the log of a failing `owner-access` or `billing-export` job: CI
  prints terraform's and tflint's output whole, and their errors quote the
  root's source. Hand that root to the owner.
- Check a root only this way, from the hub's root, with `<root>` one of the
  two. It prints exit codes and `terraform test`'s last line, nothing else:

  ```sh
  (cd owner/<root> && terraform init -backend=false -input=false >/dev/null 2>&1 \
    && terraform validate -no-color >/dev/null 2>&1; echo "validate: exit $?"; terraform test -no-color 2>&1 | tail -1)
  tflint --init --config "$PWD/.tflint.hcl" >/dev/null 2>&1 \
    && tflint --chdir owner/<root> --config "$PWD/.tflint.hcl" >/dev/null 2>&1; echo "tflint: exit $?"
  ```

## Before a pull request

```sh
npm ci && npm test
```

When `owner/` changes, also check each root as "The owner's folders" says.
