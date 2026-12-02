# Client tools for the lab self-test. Built on the default bridge (apk works);
# run attached to an internal lab network. bind-tools provides ISC nslookup,
# which accepts the `-timeout=2 -retry=1` flags n-dns uses (busybox's does not).
FROM alpine:3.20@sha256:d9e853e87e55526f6b2917df91a2115c36dd7c696a35be12163d44e6e2a4b6bc
RUN apk add --no-cache curl bind-tools git
