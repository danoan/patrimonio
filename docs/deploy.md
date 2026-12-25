# Deploy — Docker + existing Traefik

`docker/docker-compose.yml` runs three containers from one image (plus Postgres):

| service | what it is                          | networks            |
|---------|-------------------------------------|---------------------|
| `db`    | Postgres                            | internal            |
| `api`   | the web API; applies migrations on start | internal       |
| `web`   | the web client                      | internal, Traefik's |

Traefik terminates TLS (Let's Encrypt) and enforces HTTP Basic Auth in front of `web`.
**Neither the API nor the web client has authentication of its own**, so do not publish the
API's port or attach it to the proxy network.

## One-time setup

1. **Copy the env file next to the compose file and fill it in:**

   ```bash
   cp .env.example docker/.env && cd docker
   ```

2. **Set `PROXY_NETWORK`** to the network your Traefik container is on (`docker network ls`).
   The labels use a certresolver named `letsencrypt` and an entrypoint named `websecure`;
   change them in the compose file if your Traefik names them differently.

3. **Set `DOMAIN`.** The site is served at `patrimonio.<DOMAIN>`, which needs a DNS record
   pointing to this server.

4. **Set `POSTGRES_PASSWORD`** to something generated, letters and digits only:
   `openssl rand -hex 24`. Postgres reads it only when it first creates its data folder.

5. **Generate the Basic Auth credential** and put it in `BASIC_AUTH_USERS`:

   ```bash
   htpasswd -nB admin
   # New password: ********
   # admin:$2y$05$...
   ```

   Paste the `user:hash` line into `.env`, **doubling every `$` to `$$`**
   (`admin:$$2y$$05$$...`). This is required: `docker compose` runs its own `${VAR}`-style
   interpolation over `.env` file *values* too, not just over `docker-compose.yml` — a lone
   `$` in `.env` gets treated as the start of a variable reference and silently truncates the
   hash at that point (verified: without doubling, `admin:$2y$05$abc...` becomes just
   `admin:$2y$05` end-to-end, both in the container's env and in the Traefik label — broken,
   with no error). One easy way to double them automatically:

   ```bash
   htpasswd -nB admin | sed 's/\$/$$/g'
   ```

   Multiple users can be comma-separated (`user1:hash1,user2:hash2`), each with its `$`
   doubled the same way.

6. **Set `HOST_DATA_FOLDER`**, the host directory where the data lives. Postgres uses its
   `postgres` subfolder.

## Bring it up

```bash
docker compose config        # sanity-check labels/env substitution before touching anything
docker compose up -d --build
docker compose logs -f api   # "The database schema is up to date.", then uvicorn starts
```

## Moving from the first version

The first version kept its data in a SQLite file, with other tables than the current ones, so the
data has to be copied into Postgres once. The old file is only read, never changed, and nothing is
written unless every row can be.

```bash
# 1. Stop the old container and keep a copy of its file.
docker stop patrimonio
sqlite3 "$HOST_DATA_FOLDER/patrimonio.db" ".backup 'patrimonio-before-postgres.db'"

# 2. Start only the database and the API, still empty.
docker compose up -d --build api

# 3. Copy the data. It lists the rows copied per table, and warns about each reference to
#    something that had been deleted.
docker compose cp patrimonio-before-postgres.db api:/tmp/old.db
docker compose exec api patrimonio db import-sqlite /tmp/old.db

# 4. Compare a few balances with what you had, then start the site.
docker compose exec api patrimonio accounts list
docker compose up -d
```

The import refuses a database that already has data. To start over, stop everything and empty
`$HOST_DATA_FOLDER/postgres`.

## Verify

```bash
curl -I https://patrimonio.$DOMAIN                       # -> 401, WWW-Authenticate: Basic
curl -I -u admin:yourpassword https://patrimonio.$DOMAIN  # -> 200, valid TLS cert
```

If the router never shows up in Traefik, check that the `patrimonio` container is on the same
network as Traefik (`docker inspect patrimonio | grep -A5 Networks`).

## Command line

```bash
docker compose exec api patrimonio --help
```

## Updating

```bash
docker compose up -d --build   # the API applies any new migration when it starts
```

## Backups

```bash
docker exec patrimonio-db pg_dump -U patrimonio -Fc patrimonio > "patrimonio-$(date +%F).dump"
```

To restore into an empty database: `pg_restore -U patrimonio -d patrimonio < file.dump`, run
through `docker exec -i patrimonio-db`.
