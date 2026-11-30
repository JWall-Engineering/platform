# owner/

The owner's folder: the Terraform root that only the owner applies, in the organization's management account. It moved here from `jaws` at v0.82.0 unchanged, and its runbook moved beside it.

`owner-access/`, the owner's own Identity Center access, retired on 2026-11-30: Jaws's identity stack took its resources over, and grants access from `aws.access` in `config/aws.yaml`. Only the owner runs it, with `jaws identity apply` from their own shell ([docs/identity.md](https://github.com/Jaws-Platform/jaws/blob/v0.87.1/docs/identity.md)).

| Root | What it is | Runbook |
| --- | --- | --- |
| [`billing-export/`](billing-export) | The organization's AWS bill, delivered as the daily FOCUS export that the monitoring platform's cost dashboards read | [billing-export.md](billing-export.md) |

## Who applies it

Only the owner, from their own shell with admin credentials, as the runbook says. The runbook's commands run from the hub's root: they `cd owner/billing-export`, or pass `-chdir=owner/billing-export`.

CI never plans or applies it. The `billing-export` job in `.github/workflows/ci.yml` only validates it, lints it with tflint and runs its `terraform test` suite against mocked providers, with `contents: read` and no AWS credentials. No CI role, workflow or state prefix names it, and no CI role holds Identity Center permissions. `tests/platform/test_owner_folders.py` fails if another job names it, or if the job gains a permission, a secret, credentials, or a plan, apply or destroy.

## Its state

It keeps its state in the management account's owner-only bucket, `jaws-owner-access-state-<the management account's ID>`, in `us-east-1`, beside the identity stack's, which manages the bucket. It never uses the platform's shared state bucket (`state.bucket`), which CI's roles reach. Its `backend/prod.hcl` names the bucket and its own key:

| Root | Key |
| --- | --- |
| `billing-export` | `project=billing-export/env=prod/billing-export-prod.tfstate` |

## Why `owner/config` is a link

The root reads the platform's configuration at `../config`, as it did in `jaws`, where it sat beside `config/`. Here it sits one level down, so `owner/config` is a link to `../config`, the hub's `config/`. There is one configuration, and no copy to drift from it.

## Later

`jaws bootstrap` replaces the folder in a later step (spec 6.9). Until then, the owner applies it only from here.

## Privacy

The folder and the runbook hold the owner's values: account IDs. Agents never display them ([AGENTS.md](../AGENTS.md)).
