"""سماع مواد الإصدار 59 كاملة، وقياس علو الصوت كل 0.05 ثانية لمعرفة السكتات. قراءة فقط."""
import base64, gzip, json, os, subprocess, sys, time, urllib.parse, zlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
JF, S, R = sys.argv[1], int(sys.argv[2]), sys.argv[3]; N = int(os.environ.get('N', 0))
J = json.load(open(JF)); W = f'/tmp/w59-{S}'; os.makedirs(W, exist_ok=True)
B = [d for d in os.listdir(R) if d.startswith('sherpa-onnx-v') and 'tar' not in d][0]; D = f'{R}/sherpa-onnx-whisper-turbo'
E = dict(os.environ, LD_LIBRARY_PATH=f'{R}/{B}/lib'); STEP, WIN = 28, 29
k, u, a, b = J[S]; m = f'{W}/src'; O = {'k': k, 'u': u, 'a': a, 'b': b, 't': [], 'err': ''}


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
    return o


for i in range(5):
    if subprocess.run(['curl', '-sfL', '--retry', '3', '-m', '2400', '-A', 'mirath-radio-check', '-o', m, u]).returncode == 0: break
    time.sleep(15 * (i + 1))
else: O['err'] = 'تعذر التنزيل'
if not O['err']:
    O['size'] = os.path.getsize(m)
    O['len'] = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', m], capture_output=True, text=True).stdout or 0)
    w = f'{W}/a.raw'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', m, '-map', '0:a:0', '-ac', '1', '-ar', '16000', '-f', 's16le', w], check=True)
    x = np.memmap(w, dtype='<i2', mode='r'); O['dec'] = len(x) / 16000
    if a == 0:  # علو الصوت للملف كله مرة واحدة
        n = len(x) // 800; v = np.empty(n, 'u1')
        for i in range(0, n, 20000):
            q = np.asarray(x[i * 800:min(n, i + 20000) * 800], dtype='f4').reshape(-1, 800); v[i:i + len(q)] = np.clip(20 * np.log10(np.sqrt((q * q).mean(1)) + 1e-3), 0, 99)
        O['db'] = base64.b64encode(zlib.compress(v.tobytes(), 9)).decode()
    T = list(range(a, int(min(b, O['dec'])), STEP)); T = T[:N] if N else T; G = 12
    import wave
    for i in range(0, len(T), G):
        fs = []
        for t in T[i:i + G]:
            f = f'{W}/{t}.wav'; g = wave.open(f, 'wb'); g.setnchannels(1); g.setsampwidth(2); g.setframerate(16000); g.writeframes(np.asarray(x[t * 16000:(t + WIN) * 16000]).tobytes()); g.close(); fs.append(f)
        o = {}
        with ThreadPoolExecutor(2) as Y: [o.update(z) for z in Y.map(asr, [fs[::2], fs[1::2]])]
        O['t'] += [[t, o.get(f'{W}/{t}.wav')] for t in T[i:i + G]]; [os.remove(f) for f in fs]
        print(k, min(i + G, len(T)), 'من', len(T), flush=True); json.dump(O, gzip.open(f'/tmp/s59-{S}.json.gz', 'wt'), ensure_ascii=False)
if S == 0:
    r = subprocess.run(['curl', '-sfL', '--retry', '3', '-m', '120', 'https://archive.org/metadata/Saaba52'], capture_output=True, text=True).stdout
    O['meta'] = [[f['name'], f.get('size'), f.get('length'), f.get('title')] for f in json.loads(r)['files'] if f['name'].lower().endswith('.mp3')] if r else None
json.dump(O, gzip.open(f'/tmp/s59-{S}.json.gz', 'wt'), ensure_ascii=False)
print('تم', k, O['err'], len(O['t']), 'تعذر', sum(t[1] is None for t in O['t']))
