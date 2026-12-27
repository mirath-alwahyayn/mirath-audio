"""صفحات المصحف بالدقة الأعلى، مقصوصة على حدود الصفحات الحالية نفسها.
لا يقبل صفحة إلا إذا طابقت مقابلتها الحالية. إن لم تطابق كلها لا يحفظ شيئًا."""
import concurrent.futures as F, json, os, subprocess, sys, time
import cv2, numpy as np

U = os.environ.get('SRC', 'https://archive.org/download/qalooon-jam2/%03d.jpg')
CUR, OUT, TMP = os.environ.get('CUR', 'mushaf'), os.environ.get('OUT', 'mushaf-hd'), os.environ.get('TMPJ', '/tmp/jpg')
N = int(os.environ.get('N', '602'))
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
cv2.setNumThreads(1)


def get(p):
    f = f'{TMP}/{p:03d}.jpg'
    for t in range(6):
        if os.path.exists(f) and os.path.getsize(f) > 20000 and cv2.imread(f) is not None: return f
        subprocess.run(['curl', '-sS', '-L', '-m', '90', '-o', f, U % p]); time.sleep(t * 4)
    return None


def ncc(a, b):
    a = a.astype(np.float32) - a.mean(); b = b.astype(np.float32) - b.mean()
    return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))


def loc(cur, src, q, ks):
    """أفضل مقاس وموضع: الصفحة الحالية تُكبَّر k مرة وتُطلب داخل الأصل، والكل مصغر q مرة"""
    s = cv2.resize(src, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_AREA); pad = int(40 / q)
    s = cv2.copyMakeBorder(s, pad, pad, pad, pad, cv2.BORDER_REPLICATE); best = (-1, 0, 0, 0)
    for k in ks:
        w, h = round(cur.shape[1] * k / q), round(cur.shape[0] * k / q)
        if w > s.shape[1] or h > s.shape[0]: continue
        r = cv2.matchTemplate(s, cv2.resize(cur, (w, h), interpolation=cv2.INTER_AREA), cv2.TM_CCOEFF_NORMED)
        _, v, _, m = cv2.minMaxLoc(r)
        if v > best[0]: best = (v, k, (m[0] - pad) * q, (m[1] - pad) * q)
    return best


def one(p):
    f = get(p)
    if not f: return p, 0, 'لم تُجلب'
    src, cur = cv2.imread(f), cv2.imread(f'{CUR}/{p:03d}.webp')
    if cur is None: return p, 0, 'لا مقابل لها'
    gs, gc = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY), cv2.cvtColor(cur, cv2.COLOR_BGR2GRAY)
    _, k, _, _ = loc(gc, gs, 6, np.arange(.9, 1.62, .02))
    if not k: return p, 0, 'لا موضع'
    _, k, _, _ = loc(gc, gs, 3, np.arange(k - .02, k + .021, .004))
    _, k, x, y = loc(gc, gs, 1.5, np.arange(k - .004, k + .0041, .002))
    # ضبط دقيق لما دون النقطة، ثم قص بلا إعادة رسم
    M = np.array([[k, 0, x], [0, k, y]], np.float32)
    try: _, M = cv2.findTransformECC(gc, gs, M, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-6), None, 5)
    except cv2.error: return p, 0, 'تعذر الضبط'
    if abs(M[0, 1]) > .004 or abs(M[1, 0]) > .004: return p, 0, f'ميل {M[0,1]:.4f},{M[1,0]:.4f}'
    w, h, x, y = round(float(M[0, 0]) * cur.shape[1]), round(float(M[1, 1]) * cur.shape[0]), round(float(M[0, 2])), round(float(M[1, 2]))
    l, t = max(0, -x), max(0, -y); r, b = max(0, x + w - src.shape[1]), max(0, y + h - src.shape[0])
    if max(l, t, r, b) > 8: return p, 0, f'خارج الحدود {l},{t},{r},{b}'
    im = cv2.copyMakeBorder(src, t, b, l, r, cv2.BORDER_REPLICATE)[y + t:y + t + h, x + l:x + l + w]
    v = ncc(cv2.cvtColor(cv2.resize(im, (cur.shape[1], cur.shape[0]), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY), gc)
    cv2.imwrite(f'{OUT}/{p:03d}.webp', im, [cv2.IMWRITE_WEBP_QUALITY, 80])
    return p, round(v, 4), [round(k, 3), w, h]


R = {}
with F.ThreadPoolExecutor(int(os.environ.get('W', '4'))) as ex:
    for p, v, i in ex.map(one, range(1, N + 1)):
        R[p] = [v, i]
        if p % 50 == 0: print(p, flush=True)
bad = {p: x for p, x in R.items() if x[0] < .93}
# الترتيب: كل صفحة أشبه بمقابلتها من جارتيها
order = []
g = lambda d, p: cv2.resize(cv2.imread(f'{d}/{p:03d}.webp', 0), (270, 370), interpolation=cv2.INTER_AREA)
if not bad:
    C = {p: g(CUR, p) for p in R}
    for p in R:
        a = g(OUT, p); s = ncc(a, C[p])
        if any(q in C and ncc(a, C[q]) >= s for q in (p - 1, p + 1)): order.append(p)
sz = sum(os.path.getsize(f'{OUT}/{p:03d}.webp') for p in R if os.path.exists(f'{OUT}/{p:03d}.webp'))
T = {'pages': len(R), 'ok': len(R) - len(bad), 'min': min(x[0] for x in R.values()), 'bad': bad, 'order': order, 'mb': round(sz / 1e6, 1),
     'low': sorted((x[0], p) for p, x in R.items())[:8], 'k': [min(x[1][0] for x in R.values() if type(x[1]) is list), max(x[1][0] for x in R.values() if type(x[1]) is list)]}
json.dump(T, open('taqrir-mushaf.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(T, ensure_ascii=False))
sys.exit(1 if bad or order or len(R) != N else 0)
