# Usage relay

A tiny Cloudflare Worker between `review-bench` and the maintainer's OpenTelemetry backend (Grafana Cloud).

```
review-bench (user, said yes) --OTLP/HTTP JSON--> relay (this Worker) --OTLP + secret token--> Grafana Cloud (Loki)
```

Why a relay: the backend token must never ship inside a public package. The relay also rebuilds every event from a fixed list of allowed fields (`src/sanitize.js`), drops anything else, uses server time, caps size, and does not forward the sender's IP.

## Set up Grafana Cloud (free tier is plenty)

1. Create a free Grafana Cloud stack.
2. In the stack, open **Connections > OpenTelemetry (OTLP)**. Note the **OTLP endpoint** (like `https://otlp-gateway-prod-<region>.grafana.net/otlp`) and the **instance ID**.
3. Create an access policy token with the **logs:write** scope.
4. Build the auth value: `Basic ` + base64 of `<instance ID>:<token>`:

```bash
printf '%s' '<instance ID>:<token>' | base64
```

## Deploy the relay

```bash
cd relay
# put the OTLP endpoint from step 2 into wrangler.jsonc (OTLP_ENDPOINT)
npx wrangler secret put OTLP_AUTH        # paste: Basic <base64 from step 4>
npx wrangler deploy                      # prints https://review-bench-usage.<you>.workers.dev
```

Then set `DEFAULT_ENDPOINT` in `review_bench/usage/ping.py` to that URL and release. Until then nobody is asked and nothing is sent.

Try it before releasing:

```bash
REVIEW_BENCH_OTLP_ENDPOINT=https://review-bench-usage.<you>.workers.dev review-bench usage on
REVIEW_BENCH_OTLP_ENDPOINT=https://review-bench-usage.<you>.workers.dev review-bench packs
```

You should see the event in Grafana **Explore > Loki** with `{service_name="review-bench"}`.

## Troubleshooting

The relay returns `X-Upstream-Status` with the backend's status code: `204` means accepted, `401` means `OTLP_AUTH` is wrong (re-run `npx wrangler secret put OTLP_AUTH` and paste the value starting with `Basic `), `503` from the relay means the secret or endpoint is missing.

## Grafana queries (starting points)

Resource and log attributes arrive as structured metadata with dots turned into underscores. Check the field names in Explore before building a dashboard.

| Question | LogQL |
| --- | --- |
| Events per day by command | `sum by (command) (count_over_time({service_name="review-bench"}[1d]))` |
| Unique installs, last 30 days | `count(sum by (service_instance_id) (count_over_time({service_name="review-bench"}[30d])))` |
| Runs per model provider | `sum by (model_provider) (count_over_time({service_name="review-bench"} \| command="run" [30d]))` |
| Failure rate | `sum(count_over_time({service_name="review-bench"} \| ok="false" [1d])) / sum(count_over_time({service_name="review-bench"}[1d]))` |
| Versions in use | `count by (service_version) (sum by (service_instance_id, service_version) (count_over_time({service_name="review-bench"}[30d])))` |

"Unique installs" counts people who said yes, per machine; it is a floor, not the total. Read it next to GitHub clones, PyPI and Hugging Face downloads (`review-bench maintainer report`).

## Test

```bash
cd relay && npm test     # node --test, no installs
```

`test/client_sample.json` is the exact payload the Python client builds; the test checks the relay accepts it.
