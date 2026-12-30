"""تفريغ عينات قصيرة من دروس الإذاعة لمقارنة الكلام بالعنوان. قراءة فقط."""
import gzip, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
JF, S, K = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); R = sys.argv[4]
N = int(os.environ.get('N', 0)); LIM = float(os.environ.get('LIM', 17000)); T0 = time.time()
J = json.load(gzip.open(JF, 'rt') if JF.endswith('gz') else open(JF))[S::K]
if N: J = J[:N]
B = [d for d in os.listdir(R) if d.startswith('sherpa-onnx-v') and 'tar' not in d][0]; D = f'{R}/sherpa-onnx-whisper-turbo'
E = dict(os.environ, LD_LIBRARY_PATH=f'{R}/{B}/lib'); W = f'/tmp/w{S}'; os.makedirs(W, exist_ok=True)


def cut(a):
    """ينزّل الملف ويقص عيناته"""
    n, u, ts = a; m = f'{W}/{n}.src'; o = []
    for i in range(4):
        if subprocess.run(['curl', '-sfL', '--retry', '2', '-m', '900', '-A', 'mirath-radio-check', '-o', m, u]).returncode == 0: break
        time.sleep(8 * (i + 1))
    for t in ts:
        f = f'{W}/{n}_{t}.wav'
        subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-ss', str(t), '-t', '29', '-i', m, '-map', '0:a:0', '-ac', '1', '-ar', '16000', f])
        o.append((t, f if os.path.exists(f) and os.path.getsize(f) > 30000 else None))
    if os.path.exists(m): os.remove(m)
    return n, o


def asr(fs):
    if not fs: return {}
    p = subprocess.run([f'{R}/{B}/bin/sherpa-onnx-offline', f'--whisper-encoder={D}/turbo-encoder.int8.onnx', f'--whisper-decoder={D}/turbo-decoder.int8.onnx', f'--tokens={D}/turbo-tokens.txt', '--whisper-language=ar', '--whisper-task=transcribe', '--num-threads=2'] + fs, env=E, capture_output=True, text=True)
    o, c = {}, None
    for l in (p.stdout + '\n' + p.stderr).splitlines():
        if l.startswith('{') and c:
            try: o[c] = json.loads(l)['text'].strip()
            except Exception: pass
            c = None
        elif l.strip() in fs: c = l.strip()
    for f in fs: os.remove(f)
    return o


O = {}; Q = 16
with ThreadPoolExecutor(6) as X, ThreadPoolExecutor(2) as Y:
    nx = None
    for i in range(0, len(J), Q):
        if time.time() - T0 > LIM: break
        job = nx or [X.submit(cut, (n, u, ts)) for n, (u, ts) in enumerate(J[i:i + Q], i)]
        nx = [X.submit(cut, (n, u, ts)) for n, (u, ts) in enumerate(J[i + Q:i + 2 * Q], i + Q)]
        r = [(n, t, f) for z in job for n, v in [z.result()] for t, f in v]; fs = [f for _, _, f in r if f]
        o = {}; [o.update(z) for z in Y.map(asr, [fs[::2], fs[1::2]])]
        for n, t, f in r: O.setdefault(J[n][0], []).append([t, o.get(f) if f else None])
        print(S, min(i + Q, len(J)), 'من', len(J), round(time.time() - T0), 'ثانية', flush=True)
        json.dump(O, gzip.open(f'/tmp/sama-{S}.json.gz', 'wt'), ensure_ascii=False, separators=(',', ':'))
print('تم', S, len(O), 'عينات تعذرت', sum(x[1] is None for v in O.values() for x in v))
