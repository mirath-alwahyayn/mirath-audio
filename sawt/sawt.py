"""تنقية تسجيلات الدروس (المستوى أ) ورفعها نسخًا جديدة بوسوم مستقلة. لا يحذف الأصل ولا يغيره."""
import json, os, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.special import exp1
SR = 32000; N = 1024; H = 256; W = np.sqrt(np.hanning(N + 1)[:N]).astype(np.float32); FL = 10 ** (-10 / 20)
PRE = 'highpass=f=75:p=2,bandreject=f=50:t=h:w=3,bandreject=f=100:t=h:w=3,adeclick=w=55:o=75:t=4'
API = os.environ.get('API', 'https://api.github.com'); UP = os.environ.get('UPL', 'https://uploads.github.com'); WEB = os.environ.get('WEB', 'https://github.com')
REPO = os.environ.get('GITHUB_REPOSITORY', ''); TOK = os.environ.get('GH_TOKEN', '')


def seg(x):
    n = len(x); x = np.concatenate([np.zeros(N, np.float32), x, np.zeros(2 * N, np.float32)]); K = (len(x) - N) // H + 1; out = np.zeros(len(x), np.float32)
    F = np.fft.rfft(x[np.arange(K)[:, None] * H + np.arange(N)] * W, axis=1); P = (np.abs(F) ** 2 + 1e-12).astype(np.float64)
    S = uniform_filter1d(uniform_filter1d(P, 9, axis=0), 3, axis=1); Z = minimum_filter1d(S, int(2.5 * SR / H), axis=0) * 1.9; Z = np.maximum(uniform_filter1d(Z, 31, axis=0), 1e-10)
    g = np.minimum(P / Z, 1e3); G = np.empty(P.shape, np.float32); pr = np.ones(P.shape[1])
    for i in range(K):
        xi = np.maximum(.98 * pr + .02 * np.maximum(g[i] - 1, 0), 10 ** -2.5); r = xi / (1 + xi); v = r * g[i]
        q = np.minimum(r * np.exp(.5 * exp1(np.maximum(v, 1e-6))), 1); pr = q * q * g[i]
        p = 1 / (1 + (1 + xi) * np.exp(-np.minimum(v, 50)) * .5); G[i] = q ** p * FL ** (1 - p)
    y = (np.fft.irfft(F * np.maximum(G, FL), axis=1) * W).astype(np.float32)
    for i in range(K): out[i * H:i * H + N] += y[i]
    return (out / 2)[N:N + n]


def clean(x):
    st = 160 * SR; pad = 4 * SR; fd = SR; out = np.zeros(len(x), np.float32); ramp = np.linspace(0, 1, fd, dtype=np.float32)
    for a in range(0, len(x), st):
        b = min(len(x), a + st + fd); s = max(0, a - pad); y = seg(x[s:min(len(x), b + pad)])[a - s:b - s]
        if a: k = min(fd, len(y)); y[:k] *= ramp[:k]
        if b < len(x) or b == a + st + fd: y[st:] *= 1 - ramp[:len(y) - st]
        out[a:b] += y
        if b >= len(x): break
    return out


def level(x, target=-18, maxg=24):
    f = int(.4 * SR); m = len(x) // f + 1; e = np.array([np.sqrt(np.mean(np.square(x[i * f:(i + 1) * f], dtype=np.float64)) + 1e-12) if i * f < len(x) else 1e-6 for i in range(m)]); d = 20 * np.log10(e)
    ref = np.percentile(d, 85); act = d > ref - 16; g = np.empty(m); w = 25
    for i in range(m):
        s = slice(max(0, i - w), i + w + 1); a = d[s][act[s]]; g[i] = target - (10 * np.log10(np.mean(10 ** (a / 10))) if len(a) > 4 else ref)
    g = np.clip(uniform_filter1d(g, 15), -12, maxg); q = np.arange(m) * f + f / 2
    for a in range(0, len(x), 60 * SR):
        t = np.arange(a, min(len(x), a + 60 * SR)); x[a:a + 60 * SR] *= (10 ** (np.interp(t, q, g) / 20)).astype(np.float32)
    return x


def length(f): return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip() or 0)


def process(src, dst):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate', '-of', 'csv=p=0', src], capture_output=True, text=True).stdout.split(',')[0].strip(); hi = int(r or 0) > 24000
    raw = src + '.f32'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-map', '0:a:0', '-ac', '1', '-ar', str(SR), '-af', PRE, '-f', 'f32le', raw], check=True)
    x = np.fromfile(raw, np.float32); os.remove(raw)
    if len(x) < SR * 5: raise ValueError('قصير')
    np.nan_to_num(x, copy=False); a0 = float(np.sqrt(np.mean(np.square(x[::50], dtype=np.float64)))); n = len(x)
    if a0 < 1e-5: raise ValueError('صامت')
    x = level(clean(x))
    if not np.isfinite(x).all(): raise ValueError('قيم فاسدة')
    af = f'alimiter=limit=0.84:level=0:attack=4:release=80,aresample={44100 if hi else 24000},pan=stereo|c0=c0|c1=c0'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', af, '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '64k' if hi else '48k', '-joint_stereo', '1', dst], stdin=subprocess.PIPE)
    for a in range(0, n, 60 * SR): p.stdin.write(x[a:a + 60 * SR].tobytes())
    p.stdin.close()
    if p.wait(): raise ValueError('ترميز')
    d = length(dst)
    if abs(d - n / SR) > 1: raise ValueError(f'مدة {d} {n / SR}')
    return round(d, 2)


def req(m, u, data=None, typ='application/json', auth=True, raw=False, out=None):
    h = {'User-Agent': 'mirath-sawt'}
    if auth: h.update({'Authorization': 'Bearer ' + TOK, 'Accept': 'application/vnd.github+json'})
    if data is not None: h['Content-Type'] = typ
    err = None
    for n in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h, method=m), timeout=300) as r:
                if out:
                    with open(out, 'wb') as f:
                        while b := r.read(1 << 20): f.write(b)
                    return True
                b = r.read(); return b if raw else json.loads(b or b'{}')
        except urllib.error.HTTPError as e:
            err = e; t = e.read()[:200]
            if e.code in (404, 422): return None
            w = e.headers.get('Retry-After'); time.sleep(min(900, int(w) if w and w.isdigit() else (300 if e.code in (403, 429) else 5 * (n + 1))))
        except Exception as e: err = e; time.sleep(5 * (n + 1))
    raise RuntimeError(f'{m} {u.split("?")[0]} {err}')


def release(tag, make):
    r = req('GET', f'{API}/repos/{REPO}/releases/tags/{tag}')
    if not r and make:
        r = req('POST', f'{API}/repos/{REPO}/releases', json.dumps({'tag_name': tag, 'name': tag, 'body': 'نسخة منقاة. الأصل محفوظ في وسمه.', 'make_latest': 'false'}).encode())
        r = r or req('GET', f'{API}/repos/{REPO}/releases/tags/{tag}')
    if not r: return None, {}
    A = {}; p = 1
    while True:
        l = req('GET', f'{API}/repos/{REPO}/releases/{r["id"]}/assets?per_page=100&page={p}') or []
        for a in l: A[a['name']] = a
        if len(l) < 100: return r['id'], A
        p += 1


def work(j):
    tag, name, url, auth = j; s = f'/tmp/w/{tag}-{name}'; d = s[:-4] + '-n.mp3'
    try:
        if not req('GET', url, auth=False, out=s): return j, None, 'غير موجود'
        try: return j, process(s, d), ''
        except Exception as e:
            # ما لا يقبل المعالجة يُرفع أصله كما هو حتى لا ينقص الكتاب
            L = length(s); os.replace(s, d) if L else None
            return j, (round(L, 2) or None), 'خطأ: ' + str(e).split('[')[0][:80]
    except Exception as e: return j, None, 'شبكة: ' + str(e)[:80]
    finally:
        if os.path.exists(s): os.remove(s)
        if os.path.exists(s + '.f32'): os.remove(s + '.f32')


def main(jobs, shard, shards, limit):
    t0 = time.time(); os.makedirs('/tmp/w', exist_ok=True); L = json.load(open(jobs)); left = 0; done = 0; miss = 0; bad = []; durs = {}; last = [0.0]
    for g in L:
        out = g['out']; src = g.get('src'); have = None
        if src:
            _, have = release(src, False)
        rid, A = release(out, shard == 0)
        if not rid:
            time.sleep(20); rid, A = release(out, True)
        todo = []
        for f in g['f']:
            nm = f'{f[0]:05d}.mp3'
            if f[0] % shards != shard: continue
            if nm in A and A[nm].get('state') == 'uploaded': continue
            if nm in A: req('DELETE', f'{API}/repos/{REPO}/releases/assets/{A[nm]["id"]}')
            if src and (nm not in have or have[nm].get('state') != 'uploaded'): miss += 1; continue
            todo.append((out, nm, f[1] if len(f) > 1 else f'{WEB}/{REPO}/releases/download/{src}/{nm}', 0))
        if not todo: continue
        if time.time() - t0 > limit: left += len(todo); continue
        print(out, 'المطلوب', len(todo), flush=True)
        with ProcessPoolExecutor(min(4, os.cpu_count() or 2)) as ex:
            it = iter(todo); run = {ex.submit(work, j) for j in [x for _, x in zip(range(5), it)]}
            while run:
                r = next(as_completed(run)); run.discard(r)
                try: j, d, e = r.result()
                except Exception as z: print('عطل', z, flush=True); left += 1; j = None
                if j:
                    p = f'/tmp/w/{j[0]}-{j[1]}'[:-4] + '-n.mp3'
                    if d:
                        w = 15 - (time.time() - last[0]); time.sleep(max(0, w)); last[0] = time.time()
                        if req('POST', f'{UP}/repos/{REPO}/releases/{rid}/assets?name={j[1]}', open(p, 'rb').read(), 'audio/mpeg'): done += 1; durs[j[0] + '/' + j[1]] = d
                        else: left += 1
                    elif e.startswith('شبكة'): left += 1
                    if e: bad.append([j[0], j[1], e]); print('  ', j[0], j[1], e, flush=True)
                    if os.path.exists(p): os.remove(p)
                    if done % 20 == 0 and d: print('  ', out, 'رُفع', done, round((time.time() - t0) / 60), 'دقيقة', flush=True)
                if time.time() - t0 < limit:
                    j = next(it, None)
                    if j: run.add(ex.submit(work, j))
            left += sum(1 for _ in it)
    json.dump({'done': done, 'left': left, 'miss': miss, 'bad': bad, 'durs': durs, 'min': round((time.time() - t0) / 60)}, open(f'/tmp/nat-{shard}.json', 'w'), ensure_ascii=False)
    print('رُفع', done, 'بقي', left, 'لم يصل أصله بعد', miss, 'تعذر', len(bad), flush=True)


if __name__ == '__main__': main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else 18000)
