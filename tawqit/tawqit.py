"""توقيت أبيات المنظومات: يطابق نص كل بيت مع موضعه في الصوت، ثم يتحقق بسماع البيت وحده ومقارنته بنصه."""
import json, os, re, subprocess, sys
import numpy as np

ST = re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u0640\u200d]')


def letters(s, voc):
    s = ST.sub('', s); o = []
    for w in re.findall(r'[\u0621-\u064a\u0671]+', s):
        t = []
        for c in w:
            for d in (c, {'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ؤ': 'و', 'ئ': 'ي', 'ة': 'ه'}.get(c)):
                if d and d in voc: t.append(voc[d]); break
        if t:
            if o and '|' in voc: o.append(voc['|'])
            o += t
    return o


def align(E, toks, star, blank):
    """أفضل مسار: E [زمن×رموز]، toks رموز النص وفيها star (كلام ليس في النص). يعيد لكل رمز (أول إطار، آخر إطار)"""
    T, L = len(E), len(toks); S = 2 * L + 1
    lab = np.full(S, blank); lab[1::2] = toks
    sk = np.zeros(S, bool); sk[2:] = (np.arange(2, S) % 2 == 1) & (lab[2:] != lab[:-2])
    NEG = -1e9; a = np.full(S, NEG, np.float32); a[0] = E[0, lab[0]]; a[1] = E[0, lab[1]]
    bp = np.zeros((T, S), np.uint8)
    for t in range(1, T):
        b1 = np.r_[NEG, a[:-1]].astype(np.float32); b2 = np.r_[NEG, NEG, a[:-2]].astype(np.float32); b2[~sk] = NEG
        c = np.stack([a, b1, b2]); k = c.argmax(0); bp[t] = k; a = c[k, np.arange(S)] + E[t, lab]
    s = S - 1 if a[S - 1] >= a[S - 2] else S - 2; P = np.zeros(T, np.int64)
    for t in range(T - 1, -1, -1): P[t] = s; s -= int(bp[t, s])
    r = [None] * L
    for t, s in enumerate(P):
        if s % 2:
            i = s // 2; r[i] = (r[i][0], t) if r[i] else (t, t)
    return r


def greedy(E, inv, blank):
    o, p = [], -1
    for i in E.argmax(1):
        if i != p and i != blank: o.append(inv.get(int(i), ''))
        p = i
    return ''.join(o)


def cer(a, b):
    a, b = a.replace('|', ''), b.replace('|', ''); d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1] / max(1, len(a))


def times(E, blocks, voc, blank, fps):
    """blocks من ملف النص. النجمة قبل كل بيت يسبقه عنوان أو نثر، وفي الأول والآخر."""
    star = E.shape[1]; inv = {v: k for k, v in voc.items()}
    E = np.c_[E, np.full(len(E), -.35, np.float32)]
    toks, own, need = [], [], True; V = []
    for x in blocks:
        if x[0] != 'v': need = True; continue
        if need: toks.append(star); own.append(-1); need = False
        elif '|' in voc: toks.append(voc['|']); own.append(-1)
        l = letters(x[2] + ' ' + x[3], voc); V.append((x, l)); toks += l; own += [len(V) - 1] * len(l)
    toks.append(star); own.append(-1)
    r = align(E, np.array(toks), star, blank); sp = [[1e9, -1] for _ in V]
    for i, o in enumerate(own):
        if o >= 0 and r[i]: sp[o] = [min(sp[o][0], r[i][0]), max(sp[o][1], r[i][1])]
    out = []
    for i, (x, l) in enumerate(V):
        a, b = sp[i]; g = greedy(E[max(0, a - 3):b + 4, :star], inv, blank); c = cer(''.join(inv[k] for k in l), g)
        lo = sp[i - 1][1] if i else 0; hi = sp[i + 1][0] if i + 1 < len(V) else len(E)
        # حد القطع في السكتة بين البيتين
        A = max(a - .3 * fps, (lo + a) / 2) if i else max(0, a - .3 * fps); Z = min(b + .5 * fps, (b + hi) / 2)
        out.append([x[1], round(A / fps, 2), round(Z / fps, 2), round(c, 2)])
    return out


def emissions(f):
    import torch
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
    M = 'jonatasgrosman/wav2vec2-large-xlsr-53-arabic'
    if not hasattr(emissions, 'm'):
        emissions.p = Wav2Vec2Processor.from_pretrained(M); emissions.m = Wav2Vec2ForCTC.from_pretrained(M).eval()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True, check=True).stdout
    w = np.frombuffer(raw, np.int16).astype(np.float32) / 32768; R = 16000; C, O = 24 * R, 3 * R; o = []
    for s in range(0, len(w), C):   # نوافذ 24 ثانية بحواف 3 ثوان
        a = max(0, s - O); b = min(len(w), s + C + O); x = w[a:b]
        if len(w) - s < 400: break
        x = (x - x.mean()) / (x.std() + 1e-5)
        with torch.inference_mode(): e = torch.log_softmax(emissions.m(torch.from_numpy(x)[None]).logits[0].float(), -1).numpy()
        q = lambda t: round(t / 320); i = q(s - a); n = q(min(len(w), s + C) - s); o.append(e[i:i + n])
    return np.concatenate(o), emissions.p.tokenizer.get_vocab(), emissions.p.tokenizer.pad_token_id, len(w) / R


if __name__ == '__main__':
    J = json.load(open(sys.argv[1], encoding='utf-8')); OUT = {}; REP = {}
    for k, d in J.items():
        f = f'/tmp/{k}.mp3'; subprocess.run(['curl', '-sSL', '--retry', '5', '-m', '600', '-o', f, d['u']], check=True)
        E, voc, blank, dur = emissions(f); fps = len(E) / dur
        t = times(E, d['b'], voc, blank, fps); OUT[k] = {'u': d['u'], 'd': round(dur, 1), 't': t}
        c = [x[3] for x in t]; L = [x[2] - x[1] for x in t]
        REP[k] = {'n': len(t), 'dur': round(dur), 'cer_med': float(np.median(c)), 'cer>0.5': [x[0] for x in t if x[3] > .5][:40], 'len_med': round(float(np.median(L)), 1), 'len_odd': [[x[0], round(x[2] - x[1], 1)] for x in t if not .5 * np.median(L) < x[2] - x[1] < 1.9 * np.median(L)][:20], 'start': t[0][1], 'end': t[-1][2]}
        print(k, json.dumps(REP[k], ensure_ascii=False), flush=True)
        json.dump(OUT, open('tawqit.json', 'w'), ensure_ascii=False); json.dump(REP, open('taqrir-tawqit.json', 'w'), ensure_ascii=False, indent=1)
