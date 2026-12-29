"""يجمع أسماء ملفات الإذاعة وأحجامها وبصماتها من archive.org ومن إصدارات المستودع. قراءة فقط، ولا ينزل الصوت."""
import gzip, json, os, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
IA = os.environ.get('IA', 'https://archive.org'); GH = os.environ.get('GH', 'https://api.github.com')
REPO = os.environ.get('GITHUB_REPOSITORY', ''); TOK = os.environ.get('GH_TOKEN', ''); LIMIT = float(os.environ.get('LIMIT', 4500)); T0 = time.time()
AUD = re.compile(r'\.(mp3|m4a|m4b|aac|wma|wav|ogg|opus|amr|flac|rm|ram|ra|mp2|aif|aiff)$', re.I)
wait = [0.0]; lk = threading.Lock()


def get(u, h={}):
    for n in range(6):
        if time.time() - T0 > LIMIT: return 'time'
        w = wait[0] - time.time()
        if w > 0: time.sleep(w)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'mirath-radio-check', **h}), timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 403) and u.startswith(IA): return None
            if e.code in (429, 503):
                with lk: wait[0] = time.time() + 30 * (n + 1)   # يهدأ الجميع حين يطلب الموقع ذلك
            else: time.sleep(3 * (n + 1))
        except Exception: time.sleep(3 * (n + 1))
    return 'fail'


def files(i):
    j = get(IA + '/metadata/' + urllib.parse.quote(i, safe='') + '/files')
    if not isinstance(j, dict): return i, j or 'none'
    o = []
    for f in j.get('result') or []:
        if AUD.search(f.get('name', '')): o.append([f['name'], int(f.get('size') or 0), f.get('sha1', ''), f.get('length', ''), f.get('title', ''), 1 if f.get('source') == 'original' else 0])
    return i, o


def search(q):
    j = get(IA + '/advancedsearch.php?' + urllib.parse.urlencode([('q', q + ' AND mediatype:(audio)'), ('fl[]', 'identifier'), ('fl[]', 'title'), ('fl[]', 'creator'), ('rows', '300'), ('output', 'json')]))
    return j['response']['docs'] if isinstance(j, dict) and 'response' in j else []


def releases():
    H = {'Authorization': 'Bearer ' + TOK, 'Accept': 'application/vnd.github+json'}; o = []; p = 1
    while True:
        R = get(f'{GH}/repos/{REPO}/releases?per_page=100&page={p}', H)
        if not isinstance(R, list): return o, False
        for r in R:
            q = 1
            while True:
                a = get(f"{GH}/repos/{REPO}/releases/{r['id']}/assets?per_page=100&page={q}", H)
                if not isinstance(a, list): return o, False
                o += [[r['tag_name'], x['name'], x['size'], (x.get('digest') or '').replace('sha256:', ''), x.get('label') or ''] for x in a]
                if len(a) < 100: break
                q += 1
        if len(R) < 100: return o, True
        p += 1


if __name__ == '__main__':
    I = json.load(open(sys.argv[1])); OUT = {'full': {}, 'rest': {}, 'miss': {}, 'new': []}
    OUT['gh'], OUT['gh_ok'] = releases(); print('إصدارات المستودع:', len(OUT['gh']), OUT['gh_ok'], flush=True)
    have = set(I['all']) | set(I['full']); new = {}
    for q in I['q']:
        d = search(q); print('بحث', q, len(d), flush=True)
        for x in d: new.setdefault(x['identifier'], [x['identifier'], x.get('title'), x.get('creator'), q])
    OUT['new'] = [x for i, x in new.items() if i not in have]
    full = set(I['full']) | {x[0] for x in OUT['new']}; n = 0
    with ThreadPoolExecutor(6) as ex:
        for i, f in ex.map(files, sorted(full) + sorted(set(I['all']) - full)):
            n += 1
            if isinstance(f, str): OUT['miss'][i] = f
            elif i in full: OUT['full'][i] = f
            else: OUT['rest'][i] = [[x[2][:12], x[1]] for x in f if x[5]]
            if n % 500 == 0: print(n, round(time.time() - T0), 'ثانية، تعذر', len(OUT['miss']), flush=True)
    with gzip.open('muqarana.json.gz', 'wt', encoding='utf-8') as g: json.dump(OUT, g, ensure_ascii=False, separators=(',', ':'))
    print('العناصر', n, 'الملفات', sum(map(len, OUT['full'].values())) + sum(map(len, OUT['rest'].values())), 'تعذر', len(OUT['miss']), 'جديد', len(OUT['new']), 'الحجم', os.path.getsize('muqarana.json.gz'))
    if len(OUT['miss']) > .3 * n: sys.exit('تعذر كثير من العناصر')
