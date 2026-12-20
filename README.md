# catshop-labs

Repository for the CI/CD course project (`govUA/catshop-labs`): taking a Flask + PostgreSQL application (`catshop`) from local containers to a two-environment, digest-promoted, observable deployment.

## Repository layout

| Folder | Focus | Key components |
|---|---|---|
| `lab-01/` | Containers & Compose | Hardened non-root `Dockerfile`, `.dockerignore`, Postgres persistence + healthcheck, WireMock partner stub on an internal network |
| `lab-02/` | Test, build & publish | `pytest` suite with mocked dependencies, pip cache, GHCR image build/push by commit SHA |
| `lab-03/` | Pipeline reuse & caching | Caller workflow (`ci-lab-03.yml`), reusable workflow (`_build-and-test.yml`), composite action (`setup-python-deps`), pip + Docker GHA layer caching (`CACHE.md`) |
| `lab-04/` | Infrastructure as Code | Terraform Docker provider (`network`, `volume`, `postgres:16-alpine`, `count`ed `nginx` backends, `templatefile` proxy) + partial `http` backend (`backend.tf`) |
| `lab-05/` | Two environments, one artifact | Shared `edge` proxy (`catshop-edge`, `127.0.0.1` port bind), reusable `modules/stack`, separate `integration` & `prod` Terraform states, digest promotion in `.github/workflows/lab-05.yml` |
| `lab-06/` | Observability & milestone | Prometheus `/metrics` + JSON stdout logs with `X-Request-ID` in `lab-05/app/app.py`, per-copy `/metrics/{0,1}` routes closed to external `X-Forwarded-For` traffic, local VictoriaMetrics + Grafana (`lab-06/obs/`), PromQL queries (`QUERIES.md`) |

## How the pipeline works

1. **Build & resolve once:** `.github/workflows/lab-05.yml` builds `lab-05/app/` once, pushes to `ghcr.io/govua/catshop-lab-05`, and resolves the immutable `sha256` digest.
2. **Provision with OIDC + remote state:** `edge`, `integration`, and `prod` authenticate per-run via GitHub OIDC (`catshop-cert` for a 1-hour SSH certificate, `catshop-state` for `TF_HTTP_PASSWORD`) against three separate locked `http` Terraform states.
3. **Promote across environments:** `edge` runs first (exposing `127.0.0.1` port + `/integration/` and `/prod/` routes), then `integration` deploys and verifies `/ready`, and `prod` (skipped on PRs, gated by a GitHub Environment approval rule) deploys the exact same digest with its own secrets and config.
4. **Observe:** Each app copy exposes `/metrics` (`app_requests_total`, `app_errors_total`, `app_request_seconds`) and JSON logs; the course VictoriaMetrics scrapes `/integration/metrics/{0,1}` and `/prod/metrics/{0,1}` over loopback while `edge` returns `403` to external requests carrying `X-Forwarded-For`.

## Local checks & notes

- `.env` and `*.tfstate*` are git-ignored and never committed; credentials are injected per run via GitHub Environments and OIDC.
- Local observability stack: `cd lab-06/obs && docker compose up` (Grafana on `:3000`, VictoriaMetrics on `:8428`).
