"""يسمع آخر كل تلاوة: هل تُختم بجملة «صدق الله العظيم»، وأين تبدأ. قراءة فقط."""
import gzip, json, os, re, subprocess, sys, time, urllib.request
import numpy as np
from concurrent.futures import ThreadPoolExecutor
S, K, R = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; T0 = time.time(); LIM = float(os.environ.get('LIM', 17500)); API = os.environ.get('API', 'https://www.mp3quran.net/api/v3/reciters?language=ar')
B = [d for d in os.listdir(R) if d.startswith('sherpa-onnx-v') and 'tar' not in d][0]; E = dict(os.environ, LD_LIBRARY_PATH=f'{R}/{B}/lib'); W = f'/tmp/k{S}'; os.makedirs(W + '/q', exist_ok=True); SR = 16000; TL = 24
nz = lambda s: re.sub(r'[^ء-ي ]', '', re.sub('[أإآٱ]', 'ا', re.sub('[ً-ْ]', '', s or ''))).replace('ة', 'ه').replace('ى', 'ي')
HIT = re.compile(r'صد+ق[ا-ي]? ?(ا?لله|الل|لل)|صدقالل')
# لا تنتهي سورة بلفظ «العظيم» إلا التوبة والواقعة والحاقة، فما انتهى به من غيرها يُفحص
def sus(n, *T): return any(HIT.search(nz(t)) or (n not in (9, 56, 69) and re.search(r'عظيم\W*$', nz(t))) for t in T)

def asr(fs, m):
    """نص كل مقطع بنموذج small أو turbo"""
    if not fs: return {}
    D = f'{R}/sherpa-onnx-whisper-{m}/{m}-'
    def run(q):
        if not q: return {}
        p = subprocess.run([f'{R}/{B}/bin/sherpa-onnx-offline', f'--whisper-encoder={D}encoder.int8.onnx', f'--whisper-decoder={D}decoder.int8.onnx', f'--tokens={D}tokens.txt', '--whisper-language=ar', '--whisper-task=transcribe', '--num-threads=2'] + q, env=E, capture_output=True, text=True); o, c = {}, None
        for l in (p.stdout + '\n' + p.stderr).splitlines():
            if l.startswith('{') and c:
                try: o[c] = json.loads(l)['text'].strip()
                except Exception: pass
                c = None
            elif l.strip() in q: c = l.strip()
        return o
    o = {}
    with ThreadPoolExecutor(2) as Y: [o.update(z) for z in Y.map(run, [fs[::2], fs[1::2]])]
    return o

def tail(a):
    f, u = a
    for i in range(3):
        subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-user_agent', 'Mozilla/5.0 mirath-radio-check', '-rw_timeout', '30000000', '-sseof', f'-{TL}', '-i', u, '-map', '0:a:0', '-ac', '1', '-ar', str(SR), f])
        if os.path.exists(f) and os.path.getsize(f) > 16000: return True
        time.sleep(4 * (i + 1))
    return False

def pcm(f): return np.frombuffer(open(f, 'rb').read()[44:], np.int16).astype(np.float32) / 32768
def wav(f, x):
    import wave
    with wave.open(f, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

def onsets(x):
    """بدايات الكلام بعد كل وقفة، ونهاية الكلام، بالثواني"""
    h = SR // 50; n = len(x) // h; d = 10 * np.log10(np.mean(x[:n * h].reshape(-1, h) ** 2, 1) + 1e-9); d = np.convolve(np.pad(d, 2, 'edge'), np.ones(5) / 5, 'valid')
    top = np.percentile(d, 93); O = {}
    for g in (18, 24, 13):
        q = d < top - g; i = 0
        while i < n:
            if q[i]:
                j = i
                while j < n and q[j]: j += 1
                if j - i >= 9 and j < n: O.setdefault(round(j / 50, 2), round((j - i) / 50, 2))
                i = j
            else: i += 1
    v = np.where(d > top - 24)[0]
    return sorted(O.items(), reverse=True), (v[-1] + 1) / 50 if len(v) else n / 50

def locate(f):
    """موضع الجملة من آخر الملف بالثواني، أو None"""
    x = pcm(f); D = len(x) / SR; O, e = onsets(x); C = []
    for t, p in O:
        if C and C[-1][0] - t < .15: C[-1] = (C[-1][0], max(p, C[-1][1]))
        elif 1.2 <= e - t <= 11 and len(C) < 6: C.append((t, p))
    z = []
    for i, (t, p) in enumerate(C):
        g = f'{f[:-4]}.c{i}.wav'; wav(g, np.concatenate([np.zeros(SR // 4), x[int(max(0, t - .06) * SR):int(min(D, e + .3) * SR)], np.zeros(SR // 2)])); z.append(g)
    o = asr(z, 'turbo'); L = []
    for (t, p), g in zip(C, z):
        s = nz(o.get(g, '')).strip(); os.remove(g); L.append([t, p, s])
    # أبعد بداية يكون ما بعدها الجملة وحدها
    ok = [(t, p) for t, p, s in L if re.match(r'^[صس]', s) and re.search(r'صد+ق|عظيم', s) and len(s.replace(' ', '')) <= 26]
    if not ok: return None, L, D
    t, p = min(ok); return round(D - t + min(.2, p * .45), 2), L, D

M = json.load(urllib.request.urlopen(urllib.request.Request(API, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60))['reciters']
G = sorted([(m['server'].rstrip('/') + '/', r['name'], m['name'], [int(s) for s in str(m['surah_list']).split(',') if s]) for r in M for m in r['moshaf']])[S::K]
if os.environ.get('N'): G = G[:int(os.environ['N'])]
O = {}
def dump(): json.dump(O, gzip.open(f'/tmp/khatm-{S}.json.gz', 'wt'), ensure_ascii=False, separators=(',', ':'))
for gi, (srv, who, ms, L) in enumerate(G):
    if time.time() - T0 > LIM: break
    U = {f'{W}/{gi}_{n:03}.wav': (f'{srv}{n:03}.mp3', n) for n in L}
    with ThreadPoolExecutor(10) as X: ok = dict(zip(U, X.map(tail, [(f, u) for f, (u, n) in U.items()])))
    fs = [f for f in U if ok[f]]; t = asr(fs, 'small'); hit = [f for f in fs if sus(U[f][1], t.get(f))]
    # قارئ يقولها مرة: يُعاد سماع كل سوره بالنموذج الأدق
    if hit:
        t2 = asr(fs, 'turbo'); hit = [f for f in fs if sus(U[f][1], t.get(f), t2.get(f))]; t.update({f: t2.get(f) or t.get(f) for f in fs})
    H = {}; c = 0
    for f in hit:
        k, l, d = locate(f); H[U[f][1]] = [k, round(d, 2), t.get(f), l]
        if c < 5 or (k is None and c < 25): subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-i', f, '-c:a', 'libopus', '-b:a', '20k', f'{W}/q/{S}_{gi}_{U[f][1]:03}.ogg']); c += 1
    O[srv] = {'q': who, 'm': ms, 'n': len(L), 'x': [U[f][1] for f in U if not ok[f]], 'h': H, 's': {U[f][1]: (t.get(f) or '')[-70:] for f in fs[-3:]}, 'g': f'{S}_{gi}'}
    for f in fs: os.remove(f)
    print(S, gi + 1, 'من', len(G), who, ms, 'فيها', len(H), 'لم يُحدد', sum(v[0] is None for v in H.values()), 'تعذر', len(O[srv]['x']), round(time.time() - T0), flush=True); dump()
dump(); subprocess.run(['tar', 'czf', f'/tmp/khatmq-{S}.tgz', '-C', W, 'q']); print('تم', S)
