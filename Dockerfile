# JWall Engineering's image of Jaws: the pinned Jaws release, with the platform's
# configuration and datasets where the CLI and the stacks look. The pin moves only with
# every workflow pin, in one commit, by the upgrade PR or by hand (plan 05 ruling 11).
FROM public.ecr.aws/s7s7n3x9/jaws:v0.89.0@sha256:b05ed74eeb472f03a02c522b477cbd9c7621f2bfa3456fd2b66246e061490b33
LABEL org.opencontainers.image.title="jaws-platform" \
      org.opencontainers.image.vendor="JWall Engineering LLC" \
      org.opencontainers.image.description="JWall Engineering's platform: a Jaws release with its configuration and datasets"
COPY config/ /etc/jaws/config/
COPY datasets/ /etc/jaws/datasets/
