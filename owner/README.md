# owner/

The owner's folders: the two Terraform roots that only the owner applies, both in the organization's management account. They moved here from `jaws` at v0.82.0 unchanged, and their runbooks moved beside them.

| Root | What it is | Runbook |
| --- | --- | --- |
| [`owner-access/`](owner-access) | The owner's own access to the organization's accounts, through IAM Identity Center: the admin credentials that the platform's by-hand steps use | [owner-access.md](owner-access.md) |
| [`billing-export/`](billing-export) | The organization's AWS bill, delivered as the daily FOCUS export that the monitoring platform's cost dashboards read | [billing-export.md](billing-export.md) |

## Who applies them

Only the owner, from their own shell with admin credentials, as each runbook says. The runbooks' commands run from the hub's root: they `cd owner/<root>`, or pass `-chdir=owner/<root>`.

CI never plans or applies them. The `owner-access` and `billing-export` jobs in `.github/workflows/ci.yml` only validate them, lint them with tflint and run their `terraform test` suites against mocked providers, with `contents: read` and no AWS credentials. No CI role, workflow or state prefix names them, and no CI role holds Identity Center permissions. `tests/platform/test_owner_folders.py` fails if another job names them, or if either job gains a permission, a secret, credentials, or a plan, apply or destroy.

## Their state

Both keep their state in the management account's owner-only bucket, `jaws-owner-access-state-<the management account's ID>`, in `us-east-1`. Neither uses the platform's shared state bucket (`state.bucket`), which CI's roles reach. Each root's `backend/prod.hcl` names the bucket and its own key:

| Root | Key |
| --- | --- |
| `owner-access` | `project=owner-access/env=prod/owner-access-prod.tfstate` |
| `billing-export` | `project=billing-export/env=prod/billing-export-prod.tfstate` |

## Why `owner/config` is a link

The roots read the platform's configuration at `../config`, as they did in `jaws`, where they sat beside `config/`. Here they sit one level down, so `owner/config` is a link to `../config`, the hub's `config/`. There is one configuration, and no copy to drift from it.

## Later

`jaws bootstrap` replaces both folders in a later step (spec 6.9). Until then, the owner applies them only from here. `jaws` keeps its copies until plan 07's cleanup, but nobody applies them.

## Privacy

The folders and the runbooks hold the owner's values: account IDs, and the owner's identity in `owner-access/`. Agents never display them ([AGENTS.md](../AGENTS.md)).
