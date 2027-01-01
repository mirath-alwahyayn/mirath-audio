"""يبحث في archive.org عن نسخ كتب الدفعة المختارة ويجمع بياناتها. قراءة فقط: لا يرفع ولا يحذف ولا ينزّل كتبًا."""
import concurrent.futures as F, gzip, json, re, sys, time, urllib.error, urllib.parse as U, urllib.request as R
J = json.load(open(sys.argv[1], encoding='utf-8')); N = int(sys.argv[2]) if len(sys.argv) > 2 else 0
if N: J = J[:N]
UA = {'User-Agent': 'mirath-radio-check'}; ER = []


def get(u, head=None, n=None):
    for i in range(4):
        try:
            q = R.Request(u, headers=dict(UA, **(head or {})))
            with R.urlopen(q, timeout=60) as r: return r.read(n) if n else r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
            time.sleep(6 * (i + 1))
        except Exception: time.sleep(6 * (i + 1))
    ER.append(u[:160]); return None


def nz(t):
    if isinstance(t, list): t = ' '.join(map(str, t))
    t = re.sub('[\u064b-\u065f\u0670\u0640]', '', str(t or '')); t = re.sub('[أإآٱ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و')
    return re.sub(r'\s+', ' ', re.sub(r'[^\u0621-\u064aa-zA-Z0-9]', ' ', t)).strip()


def find(j):
    out = {}
    for q, rows in ((f"title:({j['n']}) AND (title:({j['a']}) OR creator:({j['a']})) AND mediatype:texts", 40), (f"title:({j['n']}) AND mediatype:texts", 40)):
        b = get('https://archive.org/advancedsearch.php?' + U.urlencode([('q', q), ('fl[]', 'identifier'), ('fl[]', 'title'), ('fl[]', 'creator'), ('fl[]', 'downloads'), ('sort[]', 'downloads desc'), ('rows', rows), ('output', 'json')]))
        try: D = json.loads(b)['response']['docs']
        except Exception: continue
        for d in D: out.setdefault(d['identifier'], d)
    al = [[w for w in a] for a in j['p']]
    good = [d for d in out.values() if any(all(w in nz(d.get('title')) + ' ' + nz(d.get('creator')) for w in a) for a in al)]
    good.sort(key=lambda d: -(d.get('downloads') or 0))
    ids = [d['identifier'] for d in good[:14]]
    return ids + [i for i in j['c'] if i not in ids]


def meta(i):
    b = get('https://archive.org/metadata/' + U.quote(i))
    try: d = json.loads(b)
    except Exception: return None
    m = d.get('metadata') or {}; fs = d.get('files') or []
    if not m: return None
    pdf = [[f['name'], int(f.get('size') or 0), f.get('title') or ''] for f in fs if f['name'].lower().endswith('.pdf') and f.get('source') == 'original']
    t = [f['name'] for f in fs if f['name'].endswith('_djvu.txt')]; x = ''
    if t:
        r = get(f"https://archive.org/download/{U.quote(i)}/{U.quote(sorted(t)[0])}", {'Range': 'bytes=0-6000'}, 6000)
        if r: x = re.sub(r'\s+', ' ', r.decode('utf-8', 'ignore'))[:1500]
    return dict(t=m.get('title'), cr=m.get('creator'), d=str(m.get('description') or '')[:300], pg=m.get('imagecount'), pdf=pdf[:60], np=len(pdf), res=bool(m.get('access-restricted-item')), dark=bool(d.get('is_dark')),
                sc=sum(f['name'].endswith('_scandata.xml') or f['name'].endswith('_scandata.zip') for f in fs), jp=sum(f['name'].lower().endswith(('_jp2.zip', '_jp2.tar')) for f in fs), lic=m.get('licenseurl'), x=x)


with F.ThreadPoolExecutor(5) as p: S = list(p.map(find, J))
ids = sorted({i for s in S for i in s}); print('كتب', len(J), 'نسخ', len(ids), flush=True)
with F.ThreadPoolExecutor(6) as p: M = dict(zip(ids, p.map(meta, ids)))
json.dump(dict(b=[dict(k=j['k'], ids=s) for j, s in zip(J, S)], m=M, er=ER), gzip.open('kutub.json.gz', 'wt', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
open('kutub-hal.txt', 'w').write(f"تم: {len(J)} كتابًا، و{len(ids)} نسخة، وبلا نسخ {sum(not s for s in S)}، وتعذر {len(ER)}\n"); print(open('kutub-hal.txt').read())
