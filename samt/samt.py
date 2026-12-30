"""فحص دروس القناتين: طول كل ملف، وأين الكلام وأين الشريط الفارغ. قراءة فقط."""
import gzip, json, subprocess, sys, time, os
import numpy as np
from concurrent.futures import ThreadPoolExecutor
J = json.load(open(sys.argv[1])); S, K = int(sys.argv[2]), int(sys.argv[3]); T0 = time.time(); LIM = float(os.environ.get('LIM', 9000))
J = J[S::K]


def one(u):
    url = J_P[int(u.split('|')[0])] + u.split('|', 1)[1]; f = f'/tmp/s{abs(hash(u))}'
    for n in range(4):
        if time.time() - T0 > LIM: return u, None
        try:
            subprocess.run(['curl', '-sfL', '--retry', '2', '-m', '900', '-A', 'mirath-radio-check', '-o', f, url], check=True)
            r = subprocess.run(['ffmpeg', '-v', 'quiet', '-threads', '1', '-i', f, '-map', '0:a:0', '-af', 'highpass=f=250,lowpass=f=3400', '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'], capture_output=True).stdout
            x = np.frombuffer(r, np.float32); h = 400; m = len(x) // h
            if m < 100: raise ValueError
            d = 10 * np.log10(np.mean(x[:m * h].reshape(-1, h) ** 2, 1) + 1e-11); q = m // 100; y = d[:q * 100].reshape(q, 100)
            c = np.percentile(y, 92, 1) - np.percentile(y, 8, 1); v = 10 * np.log10(np.mean(10 ** (y / 10), 1)); os.remove(f)
            return u, [round(len(x) / 8000, 1), [int(a) for a in np.clip(c, 0, 60)], [int(a) for a in v]]
        except Exception:
            if os.path.exists(f): os.remove(f)
            time.sleep(8 * (n + 1))
    return u, 0


J_P = json.load(open(os.path.join(os.path.dirname(sys.argv[1]), 'p.json')))
O = {}
with ThreadPoolExecutor(5) as ex:
    for n, (u, r) in enumerate(ex.map(one, J), 1):
        O[u] = r
        if n % 40 == 0: print(S, n, 'من', len(J), round(time.time() - T0), 'ثانية', flush=True)
with gzip.open(f'/tmp/samt-{S}.json.gz', 'wt') as g: json.dump(O, g, separators=(',', ':'))
print('تم', S, len(O), 'تعذر', sum(not v for v in O.values()))
