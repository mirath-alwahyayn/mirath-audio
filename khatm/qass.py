"""تحديد موضع «صدق الله العظيم» بدقة في السور التي وُجدت فيها، والتحقق من أن ما قبله تلاوة وما بعده الجملة وحدها. قراءة فقط."""
import gzip, json, os, re, subprocess, sys, time
import numpy as np
S, K, R = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; HERE = os.path.dirname(os.path.abspath(__file__)); src = open(HERE + '/khatm.py', encoding='utf-8').read()
sys.argv = ['x', str(S), str(K), R]; exec(src[:src.index('def onsets(x)')]); os.makedirs(W + '/q', exist_ok=True)
# الحرف الأول قد يُسمع على غير وجهه بعد القص
PH = re.compile(r'^\S{0,3}[دطبدلر]?[قكخغ]? ?ا?ل?له ?ا?(لعلي )?ا?ل?لعظيم$'); FULL = re.compile(r'صد+ق ?ا?ل?لله|صد+ق له')
sp = lambda s: re.sub(r' +', ' ', nz(s)).strip()

def lev(x):
    h = SR // 50; n = len(x) // h; d = 10 * np.log10(np.mean(x[:n * h].reshape(-1, h) ** 2, 1) + 1e-9)
    return np.convolve(np.pad(d, 1, 'edge'), np.ones(3) / 3, 'valid')

def cands(x):
    """بدايات بعد وقفات: [الموضع، طول الوقفة]"""
    d = lev(x); n = len(d); top = np.percentile(d, 97); O = {}
    for g in (14, 18, 24, 32, 42):
        q = d < top - g; i = 0
        while i < n:
            if q[i]:
                j = i
                while j < n and q[j]: j += 1
                if j - i >= 8 and j < n and i > 0:
                    k = next((t for t in O if abs(t - j / 50) < .12), None)
                    if k is None: O[j / 50] = (j - i) / 50
                    else: O[k] = max(O[k], (j - i) / 50)
                i = j
            else: i += 1
    v = np.where(d > max(top - 42, -58))[0]; e = (v[-1] + 1) / 50 if len(v) else n / 50
    return sorted((t, p) for t, p in O.items() if .7 <= e - t <= 14)[-9:], e

def piece(f, n, x, a, b):
    g = f'{f[:-4]}.{n}.wav'; y = x[int(max(0, a) * SR):int(b * SR)]; m = np.abs(y).max() if len(y) else 0
    wav(g, np.concatenate([np.zeros(SR // 3), y * (.7 / m if m > .001 else 1), np.zeros(SR // 2)])); return g

def find(f):
    x = pcm(f); D = len(x) / SR; C, e = cands(x)
    if not C: return None, [], '', '', D
    z = [piece(f, i, x, t - .06, e + .3) for i, (t, p) in enumerate(C)]; o = asr(z, 'turbo'); L = []
    for (t, p), g in zip(C, z): L.append([round(t, 2), round(p, 2), sp(o.get(g, ''))]); os.remove(g)
    ok = [a for a in L if PH.match(a[2])]
    if not ok: return None, L, '', '', D
    # الوقفة الأطول هي ما بين الآية والجملة
    t, p, _ = max(ok, key=lambda a: a[1]); c = t - min(.22, p * .45)
    g = [piece(f, 'a', x, max(0, c - 14), c), piece(f, 'b', x, c, e + .3)]; o = asr(g, 'turbo'); a, b = sp(o.get(g[0], '')), sp(o.get(g[1], '')); [os.remove(i) for i in g]
    good = not re.search(r'صد+ق ?ا?ل?له|(?<!الفضل )(?<!العلي )(?<!الفوز )لله العظيم$', a) and bool(PH.match(b))
    return [round(D - c, 2), good], L, a, b, D

def save(u, f, r):
    k = r[0][0] if r[0] else None; D = r[4]
    ss = max(0, D - k - 7) if k else max(0, D - 20)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-ss', str(ss), '-t', '14' if k else '20', '-i', f, '-c:a', 'libopus', '-b:a', '20k', f'{W}/q/' + re.sub(r'^.*/audio/', '', u).replace('/', '_')[:-4] + '.ogg'])

def main():
    J = json.load(open(HERE + '/qass.json'))[S::K]; O = {}
    for i, u in enumerate(J):
        f = f'{W}/{i}.wav'
        if not tail((f, u)): O[u] = None; continue
        r = find(f); O[u] = r
        save(u, f, r); os.remove(f)
        print(S, i + 1, len(J), u[-40:], r[0], r[2][-30:], '|', r[3], flush=True); json.dump(O, gzip.open(f'/tmp/qass-{S}.json.gz', 'wt'), ensure_ascii=False)
    subprocess.run(['tar', 'czf', f'/tmp/qassq-{S}.tgz', '-C', W, 'q']); print('تم', S, sum(1 for v in O.values() if v and v[0] and v[0][1]), 'من', len(J))

if __name__ == '__main__': main()
