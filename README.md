[![JWall Engineering](https://raw.githubusercontent.com/JWall-Engineering/jwall-engineering-branding/main/assets/banner/jwall-engineering-readme-banner.png)](https://github.com/JWall-Engineering)

# platform

[![GitHub release](https://img.shields.io/github/v/release/JWall-Engineering/platform?label=release)](https://github.com/JWall-Engineering/platform/releases/latest)
[![CI](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/JWall-Engineering/platform/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/JWall-Engineering/platform/blob/main/LICENSE)

JWall Engineering's platform configuration, its image of Jaws, and the workflows its projects call. It is built with [Jaws](https://github.com/Jaws-Platform/jaws) and is part of [JWall Engineering](https://jwall.engineering).

## The image

The `Dockerfile` builds JWall Engineering's image of Jaws: the pinned Jaws release, with this repository's `config/` and `datasets/` copied to `/etc/jaws/config/` and `/etc/jaws/datasets/`, where the CLI and the stacks look. Nothing else enters the build: `owner/` and the tests never reach the image.

It is published as `jaws-platform` in the platform account, which plan 07's enabling release creates. Its tags are `sha-<commit>` and `current`.

Its pin, the `FROM` line's tag and digest, moves only with every workflow pin, in one commit: by the upgrade PR, or by the owner's by-hand bump. Never bump one pin alone.
