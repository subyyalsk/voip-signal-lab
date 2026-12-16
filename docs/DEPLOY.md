# SignalLab deployment and recovery

## Target

A Linux VPS with Docker Engine, Docker Compose v2 supporting `up --wait`, OpenSSL and curl. The application runs as user 10001 inside the container, with writable storage in a Docker volume. One process owns one SQLite database. The host port is bound to loopback. The database is persisted across compatible container replacements.

## Install

1. Use a patched host and an authorized deployment account. Copy this repository to an empty release folder. Exclude local databases, snapshots, credentials and virtual environments.
2. In the repository root run `sh deploy/init.sh`. The script creates a private `.env` and refuses to overwrite an existing file. Review the variable names in `.env.example`. Store the generated secrets in your approved secret manager.
3. The generated APP_TOKEN is the only required secret. No model provider, media relay, packet capture or PBX access is required.
4. Choose a unique image tag. Build and run the release.

```bash
sh deploy/release.sh v1
docker compose ps
docker compose logs --tail=50 app
curl -fsS http://127.0.0.1:8114/healthz
```

On your workstation, substitute the real SSH account and hostname in this command.

```bash
ssh -N -L 8114:127.0.0.1:8114 deployer@your-vps
```

Open http://127.0.0.1:8114 and enter APP_TOKEN. Keep the token out of URLs, shell history, screenshots and Git. The dashboard keeps the token in page memory. Locking reloads the page. API calls use `Authorization: Bearer <APP_TOKEN>`.

## Acceptance checks

Import the examples and compare the reported values with the tests. Test malformed inputs. Confirm that the saved report can be deleted. Use controlled, de-identified inputs before considering an authorized PBX export.

Record the commit SHA, image tag, test results, UTC time and a redacted sample response. Confirm access without a token is denied for protected paths. Restart the container and verify the saved records. A green health endpoint checks process and database access. Separately test the end-to-end workflow and all configured integrations.

## Backup and restore

```bash
sh deploy/backup.sh
```

This runs an online SQLite backup and integrity check, copies it into `snapshots/` on the host and removes the temporary container copy. Plan for free space for a second database file. Protect snapshots, apply retention and keep an encrypted off-host copy.

Practice restore on an isolated host with a new volume. On a workstation with the same application runtime, validate and load a snapshot into an empty working copy.

```bash
python scripts/snapshot.py snapshots/backup-example.sqlite --check
mkdir -p data
test ! -e data/app.sqlite && cp snapshots/backup-example.sqlite data/app.sqlite
```

Replace the example name with the actual file. Start only that isolated working copy and verify expected records. For a Docker restore, start a fresh Compose project on an isolated recovery host with the matching release and new secrets. Before starting its service, create the empty container with `docker compose create app`. Load a verified database into its new volume with the following commands.

```bash
docker compose run --rm -T --no-deps --entrypoint sh app -c 'test ! -e /var/lib/service/app.sqlite && cat > /var/lib/service/app.sqlite' < snapshots/backup-example.sqlite
docker compose run --rm -T --no-deps app python scripts/snapshot.py /var/lib/service/app.sqlite --check
docker compose up -d --no-build --wait
```

Use the image tag from the release, e.g. `export RELEASE_TAG=v1`, before running those Compose commands. Preserve the original volume. Keep external delivery disabled during recovery drills. A successful file integrity check cannot detect a wrongly selected backup, so verify representative records too.

## Upgrade and rollback

Back up before each release. Use `sh deploy/release.sh v2` and run the acceptance checks. To switch back to a compatible local image run `sh deploy/rollback.sh v1`. Application image rollback leaves the database intact. Recover a matching snapshot in an isolated volume if a later schema is incompatible. There is no automatic cross-version schema migration. Avoid `docker compose down -v` on a host with records you intend to retain.

## Operations and access

- Schedule a daily backup through the host scheduler. Test restoration and track disk usage, error rate and response times.
- The supplied `deploy/Caddyfile` is an optional host-side HTTPS template using PUBLIC_HOST. If published, configure a real domain, a private access boundary or an identity-aware proxy, per-user access, rate limits and monitoring. Test the proxy in staging. Keep the app port private.
- Replacing the bearer token in `.env` and running `docker compose up -d --force-recreate` rotates operator access. Verify old access is rejected. Preserve RELEASE_TAG for the selected release.
- The built-in server mode outside Compose binds to all interfaces when APP_ENV is production. Prefer the private mapping in the provided Compose file and restrict host access.
- Keep secrets, customer identifiers and unredacted logs out of public Git repositories. Review the image and dependencies before each deployment. CI builds a disposable test container when configured.

## Capacity and boundaries

The service accepts normalized metadata. Live SIP endpoint registration, packet capture and PBX configuration are outside its scope. Set a deletion schedule and storage limit for derived reports.

Docker builds, hosted CI, remote TLS, disaster recovery on real volumes and the target VPS require verification in your environment. For initial sizing, test representative request rates against a staging copy before selecting capacity.

[Compose up reference](https://docs.docker.com/reference/cli/docker/compose/up/) · [Caddy request size directive](https://caddyserver.com/docs/caddyfile/directives/request_body)
