# JWall Engineering's image of Jaws: the pinned Jaws release, with the platform's
# configuration and datasets where the CLI and the stacks look. The pin moves only with
# every workflow pin, in one commit, by the upgrade PR or by hand (plan 05 ruling 11).
FROM public.ecr.aws/s7s7n3x9/jaws:v0.85.1@sha256:40ae2be80aa2ba8c88272fba4daacb4097003f41b549e52bc2d41338f70c790a
LABEL org.opencontainers.image.title="jaws-platform" \
      org.opencontainers.image.vendor="JWall Engineering" \
      org.opencontainers.image.description="JWall Engineering's platform: a Jaws release with its configuration and datasets"
COPY config/ /etc/jaws/config/
COPY datasets/ /etc/jaws/datasets/
