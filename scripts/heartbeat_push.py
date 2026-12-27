import subprocess, json, re, time, urllib.request, urllib.error, datetime, hashlib, os, sys, tempfile, math

LOG = 'C:/SZL/commander-bridge/heartbeat.log'
TOKF = 'C:/SZL/secrets/.ht'
PS = 'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'
SCHEMA = 'szl.commander-bridge.heartbeat.v2'
RELAY = 'https://mcp.desktopcommander.app'
DATASET = 'SZLHOLDINGS/commander-bridge'
GRACE_S = 180
MAX_TOKEN_PROBES = 3
PROBE_TIMEOUT_S = 12
TOKEN_DEADLINE_S = 60


def now_utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())

def log(msg):
    try:
        with open(LOG, 'a') as f:
             f.write(now_utc() + ' ' + msg + chr(10))
    except Exception:
        pass

def parse_when(raw):
    """Accept explicit-zone Windows JSON, DMTF or ISO timestamps only."""
    if not isinstance(raw, str):
        return None
    try:
        m = re.fullmatch(r"/Date\((-?\d+)(?:[+-]\d{4})?\)/", raw)
        if m:
            return int(m.group(1)) / 1000.0
        m = re.fullmatch(r"(\d{14})\.(\d{6})([+-]\d{3})", raw)
        if m:
            dt = datetime.datetime.strptime(m[1] + m[2], "%Y%m%d%H%M%S%f")
            return dt.replace(tzinfo=datetime.timezone(
                datetime.timedelta(minutes=int(m[3])))).timestamp()
        dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.timestamp() if dt.tzinfo is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def service_procs():
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | "
          "Select-Object ProcessId,ParentProcessId,CreationDate,CommandLine | ConvertTo-Json -Compress")
    r = subprocess.run([PS, '-NoProfile', '-Command', ps], capture_output=True, timeout=90)
    if r.returncode != 0 or not r.stdout or not r.stdout.strip():
        return []
    try:
        procs = json.loads(r.stdout.decode('utf-8', 'replace'))
    except Exception:
        return []
    if isinstance(procs, dict):
        procs = [procs]
    out = []
    for p in procs:
        cl = str(p.get('CommandLine') or '')
        if '@wonderwhy-er' in cl and 'desktop-commander' in cl and 'index.js' in cl:
            out.append(p)
    return out


def rail_ops_test():
    started = time.monotonic()
    d = None
    try:
        d = tempfile.mkdtemp(prefix='szl-rail-')
        p = os.path.join(d, 'probe.bin')
        payload = ('szl-rail-probe-' + str(time.time())).encode()
        with open(p, 'wb') as f:
            f.write(payload)
        with open(p, 'rb') as f:
            back = f.read()
        digest_ok = hashlib.sha256(back).hexdigest() == hashlib.sha256(payload).hexdigest() and back == payload
        e = subprocess.run([PS, '-NoProfile', '-Command', 'Write-Output 1'], capture_output=True, timeout=45)
        exec_ok = e.returncode == 0 and e.stdout.strip() == b'1'
        os.remove(p)
        gone = not os.path.exists(p)
        verdict = 'GREEN' if (digest_ok and exec_ok and gone) else 'RED'
        return {'utc': now_utc(), 'verdict': verdict, 'roundtrip_ms': max(0, int((time.monotonic() - started) * 1000)),
                'tests': 'write+read+sha256+exec+delete roundtrip on the local rail'}
    except Exception as ex:
        return {'utc': now_utc(), 'verdict': 'RED', 'roundtrip_ms': max(0, int((time.monotonic() - started) * 1000)),
                'tests': 'write+read+sha256+exec+delete roundtrip on the local rail',
                'error': type(ex).__name__}
    finally:
        if d:
            try:
                candidate = os.path.join(d, 'probe.bin')
                if os.path.exists(candidate):
                    os.remove(candidate)
                os.rmdir(d)
            except OSError:
                pass


def token_candidates():
    try:
        with open(TOKF, 'r', errors='replace') as f:
            raw = f.read()
    except Exception:
        return []
    seen, out = set(), []
    for t in sorted(re.findall(r'[A-Za-z0-9_-]{25,}', raw), key=len, reverse=True):
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:8]


def whoami_ok(tok):
    req = urllib.request.Request('https://huggingface.co/api/whoami-v2')
    req.add_header('Authorization', 'Bearer ' + tok)
    try:
        with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT_S) as r:
            j = json.loads(r.read().decode())
        return bool(j.get('name') or j.get('id'))
    except Exception:
        return False


def pick_token():
    cands = token_candidates()
    if not cands:
        return None, None, False
    deadline = time.time() + TOKEN_DEADLINE_S
    for i, t in enumerate(cands[:MAX_TOKEN_PROBES]):
        if time.time() >= deadline:
            break
        if whoami_ok(t):
            return t, i, True
    return None, None, False


def push(tok, content, attempts=3):
    l1 = json.dumps({'key': 'header', 'value': {'summary': 'commander heartbeat ' + now_utc(),
                                                'description': 'SZL commander-bridge scheduled heartbeat'}})
    l2 = json.dumps({'key': 'file', 'value': {'path': 'heartbeat.json', 'content': content}})
    body = (l1 + chr(10) + l2 + chr(10)).encode()
    url = 'https://huggingface.co/api/datasets/' + DATASET + '/commit/main'
    last = None
    for a in range(attempts):
        try:
            req = urllib.request.Request(url, data=body, method='POST')
            req.add_header('Content-Type', 'application/x-ndjson')
            req.add_header('Authorization', 'Bearer ' + tok)
            with urllib.request.urlopen(req, timeout=90) as rr:
                return json.loads(rr.read().decode())
        except Exception as ex:
            last = ex
            if a < attempts - 1:
                time.sleep(5 * (a + 1))
    raise last


def build_heartbeat(procs, ops, *, now=None):
    """Public v2 is an allowlist, not a projection of process details."""
    parents, children, own_pids = [], [], set()
    now = time.time() if now is None else now
    valid = isinstance(procs, list) and isinstance(now, (int, float)) and math.isfinite(now)
    for p in procs if isinstance(procs, list) else []:
        if not isinstance(p, dict):
            valid = False
            continue
        pid = p.get('ProcessId')
        when = parse_when(p.get('CreationDate'))
        cl = p.get('CommandLine')
        if (type(pid) is not int or pid <= 0 or pid in own_pids
                or when is None or not math.isfinite(when)
                or not valid or now - when < GRACE_S
                or not isinstance(cl, str) or not cl):
            valid = False
            continue
        own_pids.add(pid)
        if re.search(r'\bremote\b', cl):
            parents.append((pid, when))
        else:
            linked = p.get('ParentProcessId')
            if type(linked) is not int or linked <= 0 or linked == pid:
                valid = False
                continue
            children.append((linked, when))
    ops = ops if isinstance(ops, dict) else {}
    measured = ops.get('roundtrip_ms')
    duration_valid = type(measured) is int and 0 <= measured <= 2**53 - 1
    rail = 'GREEN' if ops.get('verdict') == 'GREEN' and duration_valid else 'RED'
    # Ambiguous or equal-time pairs cannot rule out stale observations/PID reuse.
    healthy = (valid and len(parents) == len(children) == 1
               and parents[0][0] == children[0][0]
               and children[0][1] > parents[0][1] and rail == 'GREEN')
    return {
        'schema': SCHEMA,
        'utc': now_utc(),
        'rail_ops_test': {'verdict': rail,
                          'roundtrip_ms': measured if duration_valid else None},
        'status': 'LIVE' if healthy else 'DEGRADED',
    }


def main():
    try:
        procs = service_procs()
    except Exception:
        procs = []
    beat = build_heartbeat(procs, rail_ops_test())

    content = json.dumps(beat, indent=1)

    tok, idx, validated = pick_token()
    if not tok or not validated:
        log('no validated token status=%s' % beat['status'])
        print('PUSH_FAIL')
        print(json.dumps(beat))
        return 1
    try:
        resp = push(tok, content)
    except Exception as ex:
        log('push failed after retries: %s status=%s' % (type(ex).__name__, beat['status']))
        print('PUSH_FAIL')
        print(json.dumps(beat))
        return 1
    ok = resp.get('success') is True
    log('push ok=%s status=%s ops=%s' % (
        ok, beat['status'], beat['rail_ops_test']['verdict']))
    print('PUSH_OK' if ok else 'PUSH_FAIL')
    print(json.dumps(beat))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
