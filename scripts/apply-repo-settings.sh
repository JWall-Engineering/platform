#!/usr/bin/env bash
# Applies the repository conventions to a repository with the GitHub CLI:
# merge methods, the squash commit format, the issue labels, and the ruleset
# on main. Run it once, after the conventions pull request has merged and CI
# has run at least once (a ruleset can only require checks that exist), and
# again whenever the list of required checks below changes.
#
#   scripts/apply-repo-settings.sh [owner/repo]
#
# Besides the conventions' settings it applies the `live` ruleset, the `prod`,
# `prod-rollout` and `release` environments and the Actions permissions the hub
# needs. It is the owner's to
# run (hand-off H5); nothing else runs it.
#
# IS_TEMPLATE=true also marks the repository as a template repository; the
# hub is not one.
set -euo pipefail

REPO="${1:-JWall-Engineering/platform}"
IS_TEMPLATE="${IS_TEMPLATE:-false}"

# The jobs every pull request must pass: ci.yml's own and pr-title.yml's `pr-title`,
# then the checks of ci.yml's
# `platform` job, which calls Jaws's platform-ci.yml: its check and the two plans
# that fail rather than skip when a role can't be assumed. `platform / Monitoring
# plan` isn't required: it skips green, with a notice, when it can't assume its role.
REQUIRED_CHECKS=(commitlint pr-title commitlint-rules tests billing-export "platform / Platform check" "platform / Terraform plan" "platform / Data access plan")

echo "==> Merge methods, squash commit format, auto-delete head branches ($REPO)"
gh api -X PATCH "repos/$REPO" \
  -F allow_squash_merge=true \
  -F allow_rebase_merge=true \
  -F allow_merge_commit=false \
  -f squash_merge_commit_title=PR_TITLE \
  -f squash_merge_commit_message=BLANK \
  -F delete_branch_on_merge=true \
  -F allow_update_branch=true \
  -F is_template="$IS_TEMPLATE" \
  > /dev/null

echo "==> Issue labels (applied by the issue forms)"
gh label create bug --repo "$REPO" --force --color d73a4a \
  --description "Something is broken" > /dev/null
gh label create enhancement --repo "$REPO" --force --color a2eeef \
  --description "A new capability or a change in behavior" > /dev/null
gh label create task --repo "$REPO" --force --color c5def5 \
  --description "Work that changes no behavior: refactor, docs, CI, tests, upkeep" > /dev/null

echo "==> Ruleset on main"
existing_id="$(gh api "repos/$REPO/rulesets" --jq '.[] | select(.name == "main") | .id' || true)"

checks="$(printf '{ "context": "%s" },' "${REQUIRED_CHECKS[@]}")"
ruleset='{
  "name": "main",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "required_linear_history" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": false,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false,
        "allowed_merge_methods": ["squash", "rebase"]
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "do_not_enforce_on_create": false,
        "required_status_checks": ['"${checks%,}"']
      }
    }
  ]
}'

if [[ -n "$existing_id" ]]; then
  echo "$ruleset" | gh api -X PUT "repos/$REPO/rulesets/$existing_id" --input - > /dev/null
  echo "    updated ruleset $existing_id"
else
  echo "$ruleset" | gh api -X POST "repos/$REPO/rulesets" --input - > /dev/null
  echo "    created"
fi

echo "==> Ruleset on live (only the deployments App may move it)"
deployments_id="$(gh api apps/jwall-engineering-deployments --jq .id)"
live_id="$(gh api "repos/$REPO/rulesets" --jq '.[] | select(.name == "live") | .id' || true)"
live_ruleset='{
  "name": "live",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [
    { "actor_type": "Integration", "actor_id": '"$deployments_id"', "bypass_mode": "always" }
  ],
  "conditions": { "ref_name": { "include": ["refs/heads/live"], "exclude": [] } },
  "rules": [
    { "type": "creation" },
    { "type": "update" },
    { "type": "deletion" },
    { "type": "non_fast_forward" }
  ]
}'
if [[ -n "$live_id" ]]; then
  echo "$live_ruleset" | gh api -X PUT "repos/$REPO/rulesets/$live_id" --input - > /dev/null
  echo "    updated ruleset $live_id"
else
  echo "$live_ruleset" | gh api -X POST "repos/$REPO/rulesets" --input - > /dev/null
  echo "    created"
fi

echo "==> Ruleset on the live tag (a tag named live would outrank the branch; nobody may make it)"
live_tag_id="$(gh api "repos/$REPO/rulesets" --jq '.[] | select(.name == "live-tag") | .id' || true)"
live_tag_ruleset='{
  "name": "live-tag",
  "target": "tag",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": { "ref_name": { "include": ["refs/tags/live"], "exclude": [] } },
  "rules": [
    { "type": "creation" },
    { "type": "update" },
    { "type": "deletion" }
  ]
}'
if [[ -n "$live_tag_id" ]]; then
  echo "$live_tag_ruleset" | gh api -X PUT "repos/$REPO/rulesets/$live_tag_id" --input - > /dev/null
  echo "    updated ruleset $live_tag_id"
else
  echo "$live_tag_ruleset" | gh api -X POST "repos/$REPO/rulesets" --input - > /dev/null
  echo "    created"
fi

echo "==> Environment prod: deployable from main only, and only once the owner approves"
# The deploy gate: every job that names prod waits for the owner's click. Whoever runs this script
# (the owner) becomes the required reviewer and may approve their own deployments.
owner_id="$(gh api user --jq .id)"
gh api -X PUT "repos/$REPO/environments/prod" --input - > /dev/null <<JSON
{ "reviewers": [{ "type": "User", "id": ${owner_id} }], "prevent_self_review": false,
  "deployment_branch_policy": { "protected_branches": false, "custom_branch_policies": true } }
JSON
has_main="$(gh api "repos/$REPO/environments/prod/deployment-branch-policies" \
  --jq '[.branch_policies[] | select(.name == "main")] | length')"
if [[ "$has_main" == "0" ]]; then
  gh api -X POST "repos/$REPO/environments/prod/deployment-branch-policies" \
    -f name=main -f type=branch > /dev/null
  echo "    added the main branch policy"
fi

echo "==> Environment prod-rollout: deployable from main only, no reviewer"
# A release's jobs after its one approval: Jaws's platform-release.yml runs its apply in prod, which
# waits for the owner, and its image, current, live, monitoring-apply and email-apply jobs here.
# Only the release names it, and the release runs only on a push to main, which only the owner's
# merge makes; main only, so no branch workflow reaches it. Its secret is the deployments App's
# key, LIVE_APP_PRIVATE_KEY, for the release's live job (prod keeps its own for the rollback).
gh api -X PUT "repos/$REPO/environments/prod-rollout" --input - > /dev/null <<'JSON'
{ "deployment_branch_policy": { "protected_branches": false, "custom_branch_policies": true } }
JSON
has_main="$(gh api "repos/$REPO/environments/prod-rollout/deployment-branch-policies" \
  --jq '[.branch_policies[] | select(.name == "main")] | length')"
if [[ "$has_main" == "0" ]]; then
  gh api -X POST "repos/$REPO/environments/prod-rollout/deployment-branch-policies" \
    -f name=main -f type=branch > /dev/null
  echo "    added the main branch policy"
fi

echo "==> Environment release: deployable from main only, no reviewer"
# Release Please and the upgrade run in it (Jaws's platform-release.yml and platform-upgrade.yml),
# and its secrets are the release and upgrade Apps' keys. Main only, so no branch or pull request
# workflow reads them; no reviewer, so a merge to main still releases with no click.
gh api -X PUT "repos/$REPO/environments/release" --input - > /dev/null <<'JSON'
{ "deployment_branch_policy": { "protected_branches": false, "custom_branch_policies": true } }
JSON
has_main="$(gh api "repos/$REPO/environments/release/deployment-branch-policies" \
  --jq '[.branch_policies[] | select(.name == "main")] | length')"
if [[ "$has_main" == "0" ]]; then
  gh api -X POST "repos/$REPO/environments/release/deployment-branch-policies" \
    -f name=main -f type=branch > /dev/null
  echo "    added the main branch policy"
fi

echo "==> Actions permissions: read-only token, no approving pull requests"
gh api -X PUT "repos/$REPO/actions/permissions/workflow" \
  -f default_workflow_permissions=read \
  -F can_approve_pull_request_reviews=false > /dev/null
gh api -X PUT "repos/$REPO/actions/permissions/fork-pr-contributor-approval" \
  -f approval_policy=all_external_contributors > /dev/null

echo "==> Done. Verify at https://github.com/$REPO/settings/rules"
