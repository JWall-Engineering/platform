# JWall Engineering's image of Jaws: the pinned Jaws release, with the platform's
# configuration and datasets where the CLI and the stacks look. The pin moves only with
# every workflow pin, in one commit, by the upgrade PR or by hand (plan 05 ruling 11).
FROM public.ecr.aws/s7s7n3x9/jaws:v0.85.0@sha256:d70556bd1d091e45192bbdd5bfe5a6607489dea3cc300e5a739075bf4c926b6f
LABEL org.opencontainers.image.title="jaws-platform" \
      org.opencontainers.image.vendor="JWall Engineering" \
      org.opencontainers.image.description="JWall Engineering's platform: a Jaws release with its configuration and datasets"
COPY config/ /etc/jaws/config/
COPY datasets/ /etc/jaws/datasets/
