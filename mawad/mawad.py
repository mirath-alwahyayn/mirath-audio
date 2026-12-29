"""مدد المقاطع لقناتي الإذاعة: أسماء ملفات archive.org ومددها، ومدد السور القصيرة لقراء المكتبة الصوتية. قراءة فقط."""
import gzip, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
IA = os.environ.get('IA', 'https://archive.org'); Q = os.environ.get('MQ', 'https://www.mp3quran.net/api/v3'); T0 = time.time(); LIMIT = 4000
AUD = re.compile(r'\.(mp3|m4a|ogg)$', re.I); wait = [0.0]; lk = threading.Lock()
WHO = 'الحصري|المنشاوي|الحذيفي|السديس|الشريم|القاسم|علي جابر|محمد أيوب|المعيقلي|الأخضر|الدوكالي|الثبيتي|البدير|الجهني|القطامي|الغامدي|الأحمد|بن حميد|خياط|السبيل|الخليفي|قراءة الشيخ خليل'
SUR = [1, 32, 36, 44, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 61, 62, 63, 64, 65, 66] + list(range(67, 115))


def get(u):
    for n in range(6):
        if time.time() - T0 > LIMIT: return None
        w = wait[0] - time.time()
        if w > 0: time.sleep(w)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'mirath-radio-check'}), timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if e.code in (429, 503):
                with lk: wait[0] = time.time() + 30 * (n + 1)
            else: time.sleep(3 * (n + 1))
        except Exception: time.sleep(3 * (n + 1))


def files(i):
    j = get(IA + '/metadata/' + urllib.parse.quote(i, safe='') + '/files')
    if not isinstance(j, dict) or 'result' not in j: return i, None
    return i, [[f['name'], int(f.get('size') or 0), f.get('length', ''), f.get('title', ''), 1 if f.get('source') == 'original' else 0] for f in j['result'] if AUD.search(f.get('name', ''))]


def dur(x):
    for n in range(3):
        try:
            r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration,size,bit_rate', '-of', 'json', x[3]], capture_output=True, text=True, timeout=60)
            f = json.loads(r.stdout)['format']; return x + [round(float(f['duration']), 1), int(f.get('size') or 0)]
        except Exception: time.sleep(2)
    return x + [0, 0]


if __name__ == '__main__':
    I = json.load(open(sys.argv[1]))['ids']; OUT = {'items': {}, 'miss': [], 'quran': []}
    with ThreadPoolExecutor(6) as ex:
        for n, (i, f) in enumerate(ex.map(files, I), 1):
            if f is None: OUT['miss'].append(i)
            else: OUT['items'][i] = f
            if n % 200 == 0: print(n, 'من', len(I), round(time.time() - T0), 'ثانية', flush=True)
    R = (get(Q + '/reciters?language=ar') or {}).get('reciters') or []; J = []
    print('القراء', len(R), flush=True)
    for r in R:
        if not re.search(WHO, r['name']): continue
        for m in r.get('moshaf') or []:
            if not re.search('مرتل', m['name']): continue
            have = {int(x) for x in m['surah_list'].split(',') if x}
            J += [[r['name'], m['name'], s, m['server'].rstrip('/') + f'/{s:03d}.mp3'] for s in SUR if s in have]
    print('سور للقياس', len(J), flush=True)
    with ThreadPoolExecutor(12) as ex: OUT['quran'] = list(ex.map(dur, J))
    with gzip.open('mawad.json.gz', 'wt', encoding='utf-8') as g: json.dump(OUT, g, ensure_ascii=False, separators=(',', ':'))
    print('العناصر', len(OUT['items']), 'تعذر', len(OUT['miss']), 'السور', sum(x[4] > 0 for x in OUT['quran']), 'من', len(J), 'الحجم', os.path.getsize('mawad.json.gz'))
    if len(OUT['miss']) > .3 * len(I): sys.exit('تعذر كثير من العناصر')
