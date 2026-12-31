"""دروس السيرة الجديدة للقناتين: أسماء الملفات، وأطوالها، ومواضع الكلام، وعينات مسموعة. قراءة فقط."""
import gzip, json, os, subprocess, sys, time, urllib.parse, urllib.request
import numpy as np
from concurrent.futures import ThreadPoolExecutor
S, K, R = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; T0 = time.time(); LIM = float(os.environ.get('LIM', 17500)); BA = os.environ.get('BA', 'https://archive.org')
sys.argv = ['x', '0', '1', R]; src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'khatm.py'), encoding='utf-8').read(); exec(src[:src.index('def tail(a)')].replace("S, K, R = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; ", ''))
I = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.environ.get('SJ', 'sira.json')))); W = f'/tmp/r{S}'; os.makedirs(W, exist_ok=True)
def meta(i):
    for n in range(int(os.environ.get("TR", 5))):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(f'{BA}/metadata/{i}', headers={'User-Agent': 'mirath-radio-check'}), timeout=60))['files']
        except Exception: time.sleep(6 * (n + 1))
    return []
def pick(F):
    A = [f for f in F if f['name'].lower().endswith('.mp3')]; g = {}
    for f in sorted(A, key=lambda f: f.get('source') != 'original'): g.setdefault(f['name'][:-4].replace('_vbr', '').replace('_64kb', ''), f)
    return list(g.values())
with ThreadPoolExecutor(4) as X: MT = dict(zip(I, X.map(meta, I)))
J = sorted((i, f['name'], int(f.get('size') or 0), f.get('title') or '') for i in I for f in pick(MT[i]))[S::K]
def one(a):
    n, (i, nm, sz, tt) = a; f = f'{W}/{n}.src'; u = f'{BA}/download/{i}/' + urllib.parse.quote(nm)
    for k in range(4):
        if subprocess.run(['curl', '-sfL', '--retry', '2', '-m', '900', '-A', 'mirath-radio-check', '-o', f, u]).returncode == 0: break
        time.sleep(8 * (k + 1))
    else: return n, None, []
    r = subprocess.run(['ffmpeg', '-v', 'quiet', '-threads', '1', '-i', f, '-map', '0:a:0', '-af', 'highpass=f=250,lowpass=f=3400', '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'], capture_output=True).stdout; x = np.frombuffer(r, np.float32); h = 400; m = len(x) // h; T = len(x) / 8000
    if m < 200: os.remove(f); return n, 0, []
    d = 10 * np.log10(np.mean(x[:m * h].reshape(-1, h) ** 2, 1) + 1e-11); q = m // 100; y = d[:q * 100].reshape(q, 100); c = np.percentile(y, 92, 1) - np.percentile(y, 8, 1); v = 10 * np.log10(np.mean(10 ** (y / 10), 1)); o = []
    for t in sorted({int(p) for p in (min(25, T * .2), T * .3, T * .6, max(0, T - 100))}):
        w = f'{W}/{n}_{t}.wav'; subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-ss', str(t), '-t', '29', '-i', f, '-map', '0:a:0', '-ac', '1', '-ar', '16000', w])
        if os.path.exists(w): o.append((t, w))
    os.remove(f); return n, [round(T, 1), [int(z) for z in np.clip(c, 0, 60)], [int(z) for z in v]], o
O = {}
for b in range(0, len(J), 12):
    if time.time() - T0 > LIM: break
    with ThreadPoolExecutor(5) as X: r = list(X.map(one, list(enumerate(J))[b:b + 12]))
    t = asr([w for _, _, o in r for _, w in o], 'turbo')
    for n, d, o in r:
        O[J[n][0] + '/' + J[n][1]] = {'t': J[n][3], 'z': J[n][2], 'd': d, 's': [[a, t.get(w)] for a, w in o]}
        for _, w in o: os.remove(w)
    json.dump(O, gzip.open(f'/tmp/sira-{S}.json.gz', 'wt'), ensure_ascii=False, separators=(',', ':')); print(S, min(b + 12, len(J)), 'من', len(J), round(time.time() - T0), flush=True)
json.dump(O, gzip.open(f'/tmp/sira-{S}.json.gz', 'wt'), ensure_ascii=False, separators=(',', ':')); print('تم', S, len(O), 'تعذر', sum(not v['d'] for v in O.values()))
