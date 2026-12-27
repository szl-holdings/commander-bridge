---
license: apache-2.0
title: commander-bridge
emoji: 🛰
colorFrom: green
colorTo: gray
sdk: static
pinned: false
---

# commander-bridge

Source mirror of the SZLHOLDINGS/commander-bridge static Space and local heartbeat publisher. The source v2 contract below is **deployment HOLD** until independently approved and verified.

## Scope and data boundary

This source processes local operational heartbeat observations only; no patient, clinical, or PHI input is part of the proposed v2 contract. Historical public data has not been inspected or qualified.

## Public heartbeat contract (v2)

Exactly four top-level fields:

- `schema`: `szl.commander-bridge.heartbeat.v2`
- `utc`: canonical UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`)
- `status`: `LIVE` or `DEGRADED`, a local health observation only
- `rail_ops_test`: `verdict` (`GREEN` or `RED`) and nonnegative safe integer `roundtrip_ms` (null only for RED if unavailable)

The local producer requires exactly one unambiguous local parent/child pair with positive unique process IDs, an exact parent link, strictly later child creation (equal times are ambiguous), explicit-zone timestamps outside restart grace, and local write/read/hash/exec/delete test. Unknown observations degrade. Monotonic time measures duration. A local rail test is not proof of remote reachability, live device identity or continuous service.

The public v2 output excludes process IDs, version, uptime, process counts, command lines, paths, device label, account information, relay and exception details. The publishing credential stays local. No unvalidated credential fallback.

The client fetches heartbeat.json from [the public dataset](https://huggingface.co/datasets/SZLHOLDINGS/commander-bridge) serially with a timeout, omits credentials, and caps decoded response input at 4096 bytes before JSON parsing, scheduling the next request 60 seconds after completion. Duplicate decoded JSON object keys (including escaped aliases) are rejected without imposing key order or whitespace. Missing/malformed/pre-v2/fetch failures clear the display and show OFFLINE; future and over-25-minute timestamps cannot turn LIVE; a RED rail or DEGRADED producer cannot produce LIVE. The dashboard displays only heartbeat age and local rail verdict.

## Release boundary — staged consumer-first HOLD

1. Keep source changes reviewed and synthetic CI green. Confirm exact source, intended authorized runtime, topology and publisher ownership separately.
2. Consumer-first rollout only under separately approved release control: old v1 observations are intentionally OFFLINE, not interpreted as v2.
3. Separately qualify and roll out the v2 producer on an approved host; verify v2 payload allowlist, source/runtime parity, actual publisher result and browser behavior.
4. Preserve rollback; never fall back to interpreting stale or malformed v1 as LIVE.

No deployment or publishing is authorized by this source, README, or CI. Prior public history remains unchanged and might contain earlier operational information; any remediation requires a separate decision.

## Limitations

This is a static readback of periodic local observations, not a remote session, live connectivity test, independently attested health proof, or deployment qualification. Production browser, Windows collector and publisher behavior remain unverified.

## Synthetic contract tests

```sh
python -B tests/test_heartbeat.py
python -B -O tests/test_heartbeat.py
node tests/test_dashboard.js
```

Fixtures only: Python mocks local subprocess/publisher, Node VM mocks fetch/DOM/timers. No real telemetry or token reads, provider network or release. Successful CI establishes source behavior only, not Windows PowerShell, browser or remote runtime admission.
