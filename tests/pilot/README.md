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
(
  set -eu
  PILOT_PASSWORD=$(openssl rand -hex 24)
  PILOT_SECRET=$(openssl rand -hex 32)
  COMPOSE_PROJECT_NAME="pilot-$(openssl rand -hex 6)"
  export PILOT_PASSWORD PILOT_SECRET COMPOSE_PROJECT_NAME
  trap 'docker compose down --volumes' EXIT
  docker compose up -d
  ready=false
  for attempt in {1..60}; do
    if docker compose exec -T db psql -U postgres -Atc "SELECT to_regclass('session_attribution_runs') IS NOT NULL" | grep -qx t; then
      ready=true
      break
    fi
    sleep 1
  done
  "$ready" || exit 1
  docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres < compare.sql
)
```

A local probe from the app
container returned 200 at / and 401 for a keyless v2 upload. The SQL fixture
rolled back two attribution runs, one failed, six seconds execution and nine
elapsed. The synthetic cost totaled USD 0.03. The equivalent retro fixture
recovered the same timings and explained the three seconds as CI waiting.
The cost was an input. SQL access bypasses the ingestion and UI paths, so
this cannot establish end-to-end analytics quality or operational savings.

Keep integration off. Reconsider after an authorized timed comparison of
investigation effort, additional findings, collection overhead and privacy.
