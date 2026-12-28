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

This source processes local operational heartbeat observations only; no patient, clinical, or PHI input is part of the proposed v2 contract. The legacy dataset is private; historical data has not been inspected or qualified.

## Public heartbeat contract (v2)

Exactly four top-level fields:

- `schema`: `szl.commander-bridge.heartbeat.v2`
- `utc`: canonical UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`)
- `status`: `LIVE` or `DEGRADED`, a local health observation only
- `rail_ops_test`: `verdict` (`GREEN` or `RED`) and nonnegative safe integer `roundtrip_ms` (null only for RED if unavailable)

The local producer requires exactly one unambiguous local parent/child pair with positive unique process IDs, an exact parent link, strictly later child creation (equal times are ambiguous), explicit-zone timestamps outside restart grace, and local write/read/hash/exec/delete test. Unknown observations degrade. Monotonic time measures duration. A local rail test is not proof of remote reachability, live device identity or continuous service.

The proposed minimized v2 output excludes process IDs, version, uptime, process counts, command lines, paths, device label, account information, relay and exception details. The publishing credential stays local. No unvalidated credential fallback.

No approved public v2 telemetry destination is configured. The dashboard's exact approved and configured source pins are both null; it performs no fetch or retries in that condition. The private legacy dataset is not a public feed and is never requested by this client. Any future minimized public destination requires separate owner/release approval and exact source pins; no query-string, storage or runtime URL overrides. The client permits only a canonical external HTTPS heartbeat URL matching both source pins. HF host families (including huggingface.co, hf.co, hf.space and their subdomains) and legacy dataset paths are blocked without exceptions; trailing-dot hosts, IP literals, nondefault ports, repeated slashes and escaped/nonliteral path segments are rejected. Credentials and referrer are omitted, redirects rejected, and response URL and JSON media type validated. This URL guard is not a DNS/ownership/visibility proof: any future external destination also requires separate review of aliases, ownership and authorization. Bounded streaming, duplicate decoded key rejection, 15-second timeout and serial polls (60 seconds after completion) are retained.

A missing/unreadable, invalid, contradictory, future-dated or unavailable heartbeat clears local verdict and displays UNAVAILABLE, not OFFLINE. Only a strict bounded v2 sample can establish FRESH or STALE (over 25 minutes). STALE never establishes a current LIVE/DEGRADED local verdict. A fresh valid observation may display LIVE (GREEN rail only) or DEGRADED. Source availability is not the internal service SLO: successful tool calls divided by attempts requires separate measured event evidence. This page reports neither success rate nor remote reachability.

## Release boundary — staged consumer-first HOLD

1. Keep source changes reviewed and synthetic CI green. Confirm exact source, intended authorized runtime, topology and publisher ownership separately.
2. Consumer-first rollout only under separately approved release control: unavailable and old v1 observations remain UNAVAILABLE, not interpreted as v2. Do not configure a public feed unless the separate destination approval and source/runtime parity are verified.
3. Separately qualify and roll out the v2 producer on an approved host; verify v2 payload allowlist, source/runtime parity, actual publisher result and browser behavior.
4. Preserve rollback; never fall back to interpreting stale or malformed v1 as LIVE.

No deployment or publishing is authorized by this source, README, or CI. Private legacy history remains unchanged and may contain earlier operational information; any remediation or publication requires a separate decision.

## Limitations

This static client is designed for periodic local observations; source is unavailable by default. It is not a remote session, live connectivity test, independently attested health proof, or deployment qualification. Production browser, Windows collector and publisher behavior remain unverified.

## Synthetic contract tests

```sh
python -B tests/test_heartbeat.py
python -B -O tests/test_heartbeat.py
node tests/test_dashboard.js
```

Fixtures only: Python mocks local subprocess/publisher, Node VM mocks fetch/DOM/timers. No real telemetry or token reads, provider network or release. Successful CI establishes source behavior only, not Windows PowerShell, browser or remote runtime admission.
