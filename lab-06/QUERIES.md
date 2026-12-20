# Lab 6 — PromQL Queries

> Update the observed values below from `https://grizik.tech/obs/vmui/` once the stack is deployed and scraped.

## 1. Error rate by environment

```promql
sum by (env) (rate(app_errors_total{student="govua"}[5m])) / sum by (env) (rate(app_requests_total{student="govua"}[5m]))
```

Answer: `<pending live scrape>`

## 2. p95 latency by environment

```promql
histogram_quantile(0.95, sum by (le, env) (rate(app_request_seconds_bucket{student="govua"}[5m])))
```

Answer: `<pending live scrape>`

## 3. Request rate by route and environment

```promql
sum by (env, route) (rate(app_requests_total{student="govua"}[5m]))
```

Answer: `<pending live scrape>`
