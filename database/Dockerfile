# syntax=docker/dockerfile:1

# Pin the official PostgreSQL 16 multi-architecture manifest digest.
FROM postgres:16-alpine@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d AS postgres-rootfs

# The official gosu binary is built with an affected Go stdlib. Alpine's
# small su-exec package provides the same privilege-drop/exec behavior used
# by the PostgreSQL entrypoint, without bundling a Go runtime.
RUN apk add --no-cache su-exec=0.3-r0 \
    && rm -f /usr/local/bin/gosu /usr/local/bin/su-exec \
    && ln -s /sbin/su-exec /usr/local/bin/gosu \
    && ln -s /sbin/su-exec /usr/local/bin/su-exec \
    && test "$(gosu postgres id -u)" = "70" \
    && test "$(gosu postgres id -g)" = "70"

# Flatten the verified root filesystem so the removed gosu binary is absent
# from every layer scanned in the final image.
FROM scratch
COPY --from=postgres-rootfs / /

ENV PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    LANG=en_US.utf8 \
    PG_MAJOR=16 \
    PG_VERSION=16.16 \
    PG_SHA256=9d5cd8633043b75740d5d59749c6b7365e6aeb53c47098b1a5e80bb18f87881a \
    DOCKER_PG_LLVM_DEPS="llvm21-dev clang21" \
    PGDATA=/var/lib/postgresql/data

WORKDIR /
EXPOSE 5432
VOLUME /var/lib/postgresql/data
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["postgres"]
STOPSIGNAL SIGINT
