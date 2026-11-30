# Remote state beside the identity stack's, in the management account's
# owner-only bucket (Jaws's identity stack manages it): its policy denies every
# principal but the owners' Identity Center admin sessions and root, so no CI
# role can reach it. The
# bucket, key and region live in backend/prod.hcl:
#
#   terraform init -backend-config=backend/prod.hcl
terraform {
  backend "s3" {}
}
