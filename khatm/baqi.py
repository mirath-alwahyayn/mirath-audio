"""بقية القراء الذين لم تتسع لهم المهمة الأولى. قراءة فقط."""
import os
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "qass.py"), encoding="utf-8").read().split("\nif __name__")[0])
DONE = set(json.load(open(HERE + "/fahis.json"))); sus_ = sus
M = json.load(urllib.request.urlopen(urllib.request.Request(API, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60))['reciters']
G = sorted([(m['server'].rstrip('/') + '/', r['name'], m['name'], [int(s) for s in str(m['surah_list']).split(',') if s]) for r in M for m in r['moshaf'] if m['server'].rstrip('/') + '/' not in DONE])[S::K]
if os.environ.get('N'): G = G[:int(os.environ['N'])]
O = {}
def dump(): json.dump(O, gzip.open(f'/tmp/baqi-{S}.json.gz', 'wt'), ensure_ascii=False, separators=(',', ':'))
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
        H[U[f][1]] = z = find(f); k = z[0]
        save(U[f][0], f, z)
    O[srv] = {'q': who, 'm': ms, 'n': len(L), 'x': [U[f][1] for f in U if not ok[f]], 'h': H, 's': {U[f][1]: (t.get(f) or '')[-70:] for f in fs[-3:]}, 'g': f'{S}_{gi}'}
    for f in fs: os.remove(f)
    print(S, gi + 1, 'من', len(G), who, ms, 'فيها', len(H), 'لم يُحدد', sum(v[0] is None for v in H.values()), 'تعذر', len(O[srv]['x']), round(time.time() - T0), flush=True); dump()
dump(); subprocess.run(['tar', 'czf', f'/tmp/qassq-b{S}.tgz', '-C', W, 'q']); print('تم', S)
