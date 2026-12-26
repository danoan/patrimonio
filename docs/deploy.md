# Deploy — Docker + existing Traefik

`docker/docker-compose.yml` runs three containers from one image:

| service | what it is                          | networks            |
|---------|-------------------------------------|---------------------|
| `api`   | the web API, with the SQLite file   | internal            |
| `web`   | the web client                      | internal, Traefik's |
| `mcp`   | what agents such as Claude talk to  | internal, Traefik's |

Traefik terminates TLS (Let's Encrypt) and enforces HTTP Basic Auth in front of `web`.
**Neither the API nor the web client has authentication of its own**, so do not publish the
API's port or attach it to the proxy network. `mcp` has: it asks for the token of an agent, and is
served without Basic Auth.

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

4. **Generate the Basic Auth credential** and put it in `BASIC_AUTH_USERS`:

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

5. **Set `HOST_DATA_FOLDER`**, the host directory the database file (`patrimonio.db`) is kept in.
   Create it first, writable by user id 1000, which the containers run as.

## Bring it up

```bash
docker compose config        # sanity-check labels/env substitution before touching anything
docker compose up -d --build
docker compose logs -f api   # "The database schema is up to date.", then uvicorn starts
```

## Moving from the first version

The first version also kept its data in `$HOST_DATA_FOLDER/patrimonio.db`, but with other tables
than the current ones, so it has to be copied into a new file once. The old file is only read, and
nothing is written unless every row can be. The API refuses to start on the old file, so it has to
be renamed first.

```bash
# 1. Remove the old container (the data is not in it) and rename its file.
docker stop patrimonio && docker rm patrimonio
mv "$HOST_DATA_FOLDER/patrimonio.db" "$HOST_DATA_FOLDER/patrimonio-v1.db"
# If patrimonio.db-wal and patrimonio.db-shm are there too, rename them the same way.

# 2. Start only the API, on a new, empty file.
docker compose up -d --build api

# 3. Copy the data. It lists the rows copied per table, and warns about each reference to
#    something that had been deleted.
docker compose exec api patrimonio db import-sqlite /data/patrimonio-v1.db

# 4. Compare a few balances with what you had, then start the site.
docker compose exec api patrimonio accounts list
docker compose up -d
```

The import refuses a database that already has data. To start over, stop the API, delete the new
`patrimonio.db*` files, and repeat from step 2. Keep `patrimonio-v1.db` as a backup.

## Verify

```bash
curl -I https://patrimonio.$DOMAIN                       # -> 401, WWW-Authenticate: Basic
curl -I -u admin:yourpassword https://patrimonio.$DOMAIN  # -> 200, valid TLS cert
curl -I https://patrimonio.$DOMAIN/mcp                   # -> 401, WWW-Authenticate: Bearer
```

If the router never shows up in Traefik, check that the `patrimonio` container is on the same
network as Traefik (`docker inspect patrimonio | grep -A5 Networks`).

## Agents

The address for agents is `https://patrimonio.<DOMAIN>/mcp`. In Settings → Agents of the deployed
site, add an agent to get its token, with the command that connects Claude Code.

For Claude on the web, Claude Code included, add a custom connector in the settings of claude.ai:

- URL: `https://patrimonio.<DOMAIN>/mcp`
- a request header `authorization`, with the value `Bearer <token>`

Claude then connects from the servers of Anthropic, so the address has to be reachable from the
internet. Whoever has the token can use every tool: revoke the agent in the settings to stop it.
Agents cannot upload payslips there, as `mcp` does not have the files of your computer: upload them
in the settings.

## Command line

```bash
docker compose exec api patrimonio --help
```

## Updating

```bash
docker compose up -d --build   # the API applies any new migration when it starts
```

## Backups

Do not copy `patrimonio.db` while the API runs: recent changes may still be in the `-wal` file next
to it. This writes a complete copy, and the site can stay up:

```bash
docker compose exec api python -m sqlite3 /data/patrimonio.db \
  "VACUUM INTO '/data/backup-$(date +%F).db'"
```

To restore, stop the API, delete `patrimonio.db-wal` and `patrimonio.db-shm`, and put the backup in
place of `patrimonio.db`.

## Using Postgres instead

Set the `DATABASE_URL` of the `api` service in the compose file to
`postgresql://user:password@host/database`, a server that container can reach. Decide before
entering data: there is no command to move data from the current SQLite tables to Postgres.
