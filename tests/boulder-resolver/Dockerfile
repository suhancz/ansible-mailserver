# The resolver that the validators of Boulder ask in the container tests: an
# Unbound that answers DNS over HTTPS, like the resolver of Let's Encrypt. It
# is a public source for DNSDist, so it reaches only the authoritative server of
# the role. The image is built once and kept in the container registry of
# GitHub (.github/actions/boulder); the tag is the hash of the files in this
# directory, so a change of them makes a new image.
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends unbound ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY entrypoint.sh /usr/local/bin/boulder-resolver
RUN chmod 0755 /usr/local/bin/boulder-resolver
ENTRYPOINT ["/usr/local/bin/boulder-resolver"]
