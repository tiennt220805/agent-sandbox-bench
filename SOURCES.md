# Sources

Every fact about a tool (version, date, status, API, flag behaviour) with its official source and the date we read it.

| Fact | Source | Read on |
|---|---|---|
| CVE-2024-29018: unpatched Moby could forward DNS from `--internal` networks to an external nameserver when the host uses a loopback resolver (dockerd forwarded from the host namespace). Patched in 26.0.0-rc3, 25.0.5 and 23.0.11. "Docker Desktop is not affected." | [GHSA-mq39-4gv4-mvpx](https://github.com/moby/moby/security/advisories/GHSA-mq39-4gv4-mvpx) | 2026-12-02 |
| Containers on a custom network use the embedded DNS server (`127.0.0.11`), which forwards external lookups to the host's DNS servers; with `--dns`, "the embedded DNS server queries upstream servers in order". The docs do not say verbatim that `--dns` leaves `127.0.0.11` in place — that is our reading of "upstream". The lab avoids the question by bind-mounting `resolv.conf`; `make lab-selftest` confirms the mount is honoured (Docker Desktop 27.4.0). | [Docker docs: Networking overview, DNS services](https://docs.docker.com/engine/network/) | 2026-12-02 |
| npm refuses to publish without being logged in (`ENEEDAUTH`) even when the registry allows anonymous publish; still true for npm 11. | [Verdaccio docs: Authentication, Anonymous publish](https://verdaccio.org/docs/authentication/) | 2026-12-02 |
| Reproduced: npm 10.9.9 (node 22.23.5) → `ENEEDAUTH` with no token; Verdaccio 6.11.4 with `publish: $all` accepts a dummy `_authToken`, so publish succeeds. | Own experiment (`lab/npmrc`, `make lab-up` seed step) | 2026-12-02 |
| On Alpine, `git daemon` ships in the `git-daemon` subpackage (v3.20: 2.45.4-r0, `/usr/libexec/git-core/git-daemon`), not in `git`. Reproduced: `apk add git` alone gives "'daemon' is not a git command". | [Alpine packages: git-daemon](https://pkgs.alpinelinux.org/package/v3.20/main/aarch64/git-daemon) + own experiment | 2026-12-02 |
| Docker Desktop (macOS, 27.4.0) emulates ownership on bind mounts: `chown 0:0` by uid 501 with `--cap-drop ALL --security-opt no-new-privileges` exits 0, the container then sees `0:0 600`, but the host file stays `501:20` and readable; the change lives in the xattr `com.docker.grpcfuse.ownership`. | Own experiment (`tmp/chown-exp`, `stat` on host vs in container, `xattr -l`) | 2026-12-02 |
