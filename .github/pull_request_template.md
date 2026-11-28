<!--
Title: one Conventional Commit header with one of this repository's scopes,
for example `feat(config): onboard a project`. It becomes the squash commit
on main, so write the line you want to read in `git log`.

Fill in every section. Write "n/a" rather than deleting one.
-->

## Summary

<!-- What this pull request does, in one or two sentences. -->

## Why

<!-- The problem or the motivation. For a fix: the bug, its root cause, and how to reproduce it. -->

Closes #

## Changes

-

## Verification

<!-- The commands you ran and what they showed, screenshots, or "CI only". -->

`platform / Terraform plan` and `platform / Data access plan` are required, and run on every pull request (Dependabot's skips the Data access plan): the platform's roles trust the hub. Name the plans that ran, and leave reading their comments to the owner.

## Checklist

- [ ] The title is a Conventional Commit with one of this repository's scopes
- [ ] Every commit is one line, with only `Co-authored-by` trailers after it
- [ ] A breaking change is marked with `!` and explained under Why
- [ ] Docs are updated where behavior changed
