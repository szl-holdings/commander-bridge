import subprocess, json, re, time, urllib.request, urllib.error, datetime, hashlib, os, sys, tempfile

LOG = 'C:/SZL/commander-bridge/heartbeat.log'
TOKF = 'C:/SZL/secrets/.ht'
PS = 'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'
SCHEMA = 'szl.commander-bridge.heartbeat.v1'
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
    if not raw:
        return None
    s = str(raw)
    m = re.search(r'\/Date\((\d+)',г)
    if m:
        return int(m.group(1)) / 1000.0
    if re.match(r'^\\d{14}'r, s):
        try:
             return datetime.datetime(int(s[0:4]), int(s[4:6]), int(s[6:8]), int(s[8:10]),
                                     int(s[10:12]), int(s[12:14]), tzinfo=datetime.timezone.utc).timestamp()
        except Exception:
            return None
    try:
        dt = datetime.datetime.strptime(s[:19].replace('T', ' '), '%Y-%m-%d %H:%M:%S')
        return dt.replace(tzinfo=datetime.timezone.utc).timestamp()
    except Exception:
        return None


def service_procs():
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | "
          "Select-Object ProcessId,ParentProcessId,CreationDate,CommandLine | ConvertTo-Json -Compress")
    r = subprocess.run([PS, '-NoProfile', '-Command', ps], capture_output=True, timeout=90)
    if not r.stdout or not r.stdout.strip():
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


def resolve_pkg(cl):
    m = re.search(r'([A-Za-z]:\\[^"\r\n]*?)\\node_modules\\@wonderwhy-er\\desktop-commander\\', cl)
    if not m:
        return None
    return m.group(1) + '\\node_modules\\@wonderwhy-er\\desktop-commander\\package.json'


def rail_ops_test():
    started = time.time()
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
        return {'utc': now_utc(), 'verdict': verdict, 'roundtrip_ms': int((time.time() - started) + 1000),
                'tests': 'write+read+sha256+exec+delete roundtrip on the local rail'}
    except Exception as ex:
        return {'utc': now_utc(), 'verdict': 'RED', 'roundtrip_ms': int((time.time() - started) + 1000),
                'tests': 'write+read+sha256+exec+delete roundtrip on the local rail',
                'error': type(ex).__name__}
    finally:
        if d:
            try:
                os.rmdir(d)
            except Exception:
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
    return cands[0], 0, False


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


def main():
    procs = service_procs()
    child = None
    parent = None
    for p in procs:
        cl = str(p.get('CommandLine') or '')
        if re.search(r'\bremote\b', cl):
            parent = p
        else:
            child = p
    target = child or parent
    uptime = None
    main_pid = None
    version = None
    if target:
        main_pid = target.get('ProcessId')
        when = parse_when(target.get('CreationDate'))
        if when:
            uptime = max(0, int(time.time() - when))
        pkg = resolve_pkg(str(target.get('CommandLine') or ''))
        if pkg:
            try:
                version = json.load(open(pkg)).get('version')
            except Exception:
                version = None
    if not version:
        version = 'unknown'

    healthy = bool(child and parent)
    restarting = bool(uptime is not None and uptime < GRACE_S)
    beat = {
        'schema': SCHEMA,
        'utc': now_utc(),
        'commander': {
            'version': version,
            'mode': 'remote',
            'proc_count': len(procs),
            'main_pid': main_pid,
            'uptime_s': uptime,
            'restarting': restarting,
            'parent_pid': parent.get('ProcessId') if parent else None,
        },
        'relay': RELAY,
        'rail_ops_test': rail_ops_test(),
        'status': 'LIVE' if healthy else 'DEGRADED',
    }
    content = json.dumps(beat, indent=1)

    tok, idx, validated = pick_token()
    if not validated and tok:
        log('token validation unavailable; pushing with candidate 0 status=%s' % beat['status'])
    if not tok:
        log('no token candidates found status=%s' % beat['status'])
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
    log('push ok=%s tok=%d commit=%s svc=%d status=%s uptime_s=%s ops=%s restarting=%s' % (
        ok, idx, str(resp.get('commitOid', ''))[:12], len(procs), beat['status'], uptime,
        beat['rail_ops_test']['verdict'], restarting))
    print('PUSH_OK' if ok else 'PUSH_FAIL')
    print(json.dumps(beat))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
