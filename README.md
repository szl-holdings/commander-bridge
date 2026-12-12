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

Public telemetry bridge for the SZL Desktop Commander rail (fleet device BETTERWITHAGE, device id 0db48ea2-42bb-4903-be97-0244dd293851).

## What this Space shows

Live health of the estate Desktop Commander 0.3.5 rail, running on the B1 device in remote mode through the official relay (mcp.desktopcommander.app). The dashboard fetches a sanitized heartbeat from the public dataset [SZLHOLDINGS/commander-bridge](https://huggingface.co/datasets/SZLHOLDINGS/commander-bridge) every 60 seconds and displays version, uptime, process count, main pid, heartbeat age, and the rail ops test verdict.

## Architecture

- **Back end**: Windows scheduled task SZLCommanderHeartbeat (every 15 minutes) runs heartbeat_push.py on the device. It reads commander process state via CIM, builds a sanitized heartbeat (schema szl.commander-bridge.heartbeat.v1, status LIVE or DEGRADED), and pushes it to the public dataset via the HF commit API. Every beat is also appended to a local log on the device.
- **Front end**: this Space. Client-only static HTML, no server, no build step. Fetches heartbeat.json from the public dataset and renders it.

## Fail-closed behavior

- OFFLINE if the heartbeat cannot be fetched.
- STALE if the heartbeat is older than 25 minutes (beats every 15, with slack).
- DEGRADED if the device reports the commander process chain is not healthy.
- No fabricated states, ever.

## Sanitization

The heartbeat publishes only: schema version, UTC timestamp, commander version, mode, process count, main pid, uptime seconds, relay URL, rail device id, ops test verdict, and status. No secrets, tokens, command lines, file paths, or account emails are published.

## Ops provenance

The rail was verified through the bridge on 2026-12-09: write + read + exec (SHA256 hash) + delete roundtrip, all green, exit 0. Ledger: LAP108H.

---
Governance: SZLHOLDINGS estate asset, provenance-governed (measured truth doctrine).
