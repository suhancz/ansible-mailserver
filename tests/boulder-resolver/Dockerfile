# The resolver that the validators of Boulder ask in the container tests: an
# Unbound that answers DNS over HTTPS, like the resolver of Let's Encrypt. It
# is a public source for DNSDist, so it reaches only the authoritative server of
# the role. The image is built once and kept in the container registry of
# GitHub (.github/actions/boulder); the tag is the hash of the files in this
# directory, so a change of them makes a new image.
# checkov:skip=CKV_DOCKER_2: a short-lived resolver of the CI jobs; the deployment script waits until it answers
# checkov:skip=CKV_DOCKER_3: Unbound binds port 443 as root and then drops its privileges itself
FROM debian:bookworm-slim
# The packages are not pinned on purpose, like the tooling of the role.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends unbound ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY entrypoint.sh /usr/local/bin/boulder-resolver
RUN chmod 0755 /usr/local/bin/boulder-resolver
ENTRYPOINT ["/usr/local/bin/boulder-resolver"]
