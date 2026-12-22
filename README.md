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

Public telemetry bridge for the SZL Desktop Commander rail (fleet device BETTERWITHAGE).

## Scope and data boundary

The published heartbeat is limited to schema version, UTC timestamp, commander version, mode, process count, main pid, parent pid, uptime seconds, restarting flag, relay URL, rail ops test result, and status. It excludes secrets, tokens, command lines, file paths, account emails, and stable device identifiers. Whether the repository is non-clinical or has a patient-data or PHI boundary is UNKNOWN because the excerpt does not state one.

## What this Space shows

Live health of the estate Desktop Commander rail, running on fleet device BETTERWITHAGE in remote mode through the official relay (mcp.desktopcommander.app). The commander version is not pinned in this card; it is measured from the running installation on every heartbeat (0.3.9 alpha as of 2026-12-22; 0.3.6 as of 2026-12-16). The dashboard fetches a sanitized heartbeat from the public dataset [SZLHOLDINGS/commander-bridge](https://huggingface.co/datasets/SZLHOLDINGS/commander-bridge) every 60 seconds and displays version, uptime, process count, main pid, heartbeat age, and the rail ops test verdict.

## Architecture

- **Back end**: Windows scheduled task SZLCommanderHeartbeat (every 15 minutes) runs scripts/heartbeat_push.py on the device (vendored in this repo; the HF token is read from a device-local file at runtime and is never committed). It reads commander process state via CIM, builds a sanitized heartbeat (schema szl.commander-bridge.heartbeat.v1, status LIVE or DEGRADED), re-measures a write+read+sha256+exec+delete roundtrip on the local rail on every push, and pushes the heartbeat to the public dataset via the HF commit API. Every beat is also appended to a local log on the device.
- **Front end**: this Space. Client-only static HTML, no server, no build step. Fetches heartbeat.json from the public dataset and renders it.

## Fail-closed behavior

- OFFLINE if the heartbeat cannot be fetched.
- STALE if the heartbeat is older than 25 minutes (beats every 15, with slack).
- DEGRADED if the device reports the commander process chain is not healthy.
- No fabricated states, ever.

## Sanitization

The heartbeat publishes only: schema version, UTC timestamp, commander version, mode, process count, main pid, parent pid, uptime seconds, restarting flag, relay URL, rail ops test result, and status. No secrets, tokens, command lines, file paths, account emails, or stable device identifiers are published. The rail device id was removed from the published heartbeat on 2026-12-14 (correlatable exposure without added signal); the publisher no longer emits it and the consumer renders it absent.

## Ops provenance

The relay path was verified end-to-end on 2026-12-09: write + read + exec (SHA256 hash) + delete roundtrip, all green, exit 0. Ledger: LAP108H. Heartbeat field semantics were corrected on 2026-12-13: process counting previously included transient shells that merely mentioned the install path, the version was read from an unrelated cached install, and the rail ops verdict was a fixed 2026-12-09 literal; each is now measured per run. Re-verified seat-side on 2026-12-16 through the dc_e8b5 relay: device betterwithage online (app 0.3.6), get_config OK (win32, node 24.19.0, python 3.12.10), directory read OK, exec OK (exit 0), heartbeat LIVE with rail ops test GREEN. Re-verified seat-side on 2026-12-22 via the dc_e8b5 relay: device betterwithage online (app 0.3.9, alpha track; latest stable release v0.3.7), exec OK (exit 0), heartbeat LIVE / rail ops GREEN at 2026-12-22T02:28:56Z.

## Source

This repository is the source mirror of HF Space SZLHOLDINGS/commander-bridge (estate GitHub/HF alignment 2026-12-13). The dataset card at https://huggingface.co/datasets/SZLHOLDINGS/commander-bridge documents the telemetry schema and field semantics.

---
Governance: SZL Holdings estate asset, provenance-governed (measured truth doctrine).

## What this is NOT

- It is not a direct front-end connection to the device; the static Space fetches heartbeat.json from the public SZLHOLDINGS/commander-bridge dataset.
- It is not a continuous heartbeat feed; the device task runs every 15 minutes, the dashboard fetches every 60 seconds, and heartbeats older than 25 minutes are STALE.
- It is not a server-backed or built application; the Space is client-only static HTML with no server and no build step.
- It is not a publisher of secrets, tokens, command lines, file paths, account emails, or stable device identifiers.
- It does not fabricate health states; fetch failure produces OFFLINE, and an unhealthy commander process chain produces DEGRADED.
