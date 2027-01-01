<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Local comparison with Log Hub 1.7.7

Opt in only on an authorized disposable Docker host. Verify the release archive,
compose file and env.example against SHA256SUMS at the DataArt/artisyn-log-hub
v1.7.7 release. Use this isolated Compose file with digest-pinned images.
No agent hooks, uploads, customer data, published ports or host mounts.
Run from this directory. The private network and temporary data live only for
this experiment. Stop on failure and confirm removal.

```bash
export PILOT_PASSWORD="$(openssl rand -hex 24)"
export PILOT_SECRET="$(openssl rand -hex 32)"
export COMPOSE_PROJECT_NAME="pilot-$(openssl rand -hex 6)"
trap 'docker compose down --volumes' EXIT
docker compose up -d
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres < compare.sql
```

Wait for application migrations before the query. A local probe from the app
container returned 200 at / and 401 for a keyless v2 upload. The SQL fixture
rolled back two attribution runs, one failed, six seconds execution and nine
elapsed. The synthetic cost totaled USD 0.03. The equivalent retro fixture
recovered the same timings and explained the three seconds as CI waiting.
The cost was an input. SQL access bypasses the ingestion and UI paths, so
this cannot establish end-to-end analytics quality or operational savings.

Keep integration off. Reconsider after an authorized timed comparison of
investigation effort, additional findings, collection overhead and privacy.
