# syntax=docker/dockerfile:1

# Pin the official PostgreSQL 16 multi-architecture manifest digest.
FROM postgres:16-alpine@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d

# The official gosu binary is built with an affected Go stdlib. Alpine's
# small su-exec package provides the same privilege-drop/exec behavior used
# by the PostgreSQL entrypoint, without bundling a Go runtime.
RUN apk add --no-cache su-exec=0.3-r0 \
    && rm -f /usr/local/bin/gosu /usr/local/bin/su-exec \
    && ln -s /sbin/su-exec /usr/local/bin/gosu \
    && ln -s /sbin/su-exec /usr/local/bin/su-exec \
    && test "$(gosu postgres id -u)" = "70" \
    && test "$(gosu postgres id -g)" = "70"
