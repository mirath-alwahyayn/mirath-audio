"""يقرأ حال البث المباشر لقنوات الدروس ويكتب live.json: {t, on:[{i,k,v}], ok, er}. ما يبث أكثر من 12 ساعة متصلة لا يُعد درسًا."""
import concurrent.futures as F, json, re, subprocess, time

MX = {'mx-badr': 'albadrnet', 'mx-wasi': 'wahatualsunnah', 'mx-ruhaili': 'sualruhaily', 'mx-haram': 'twjehdm1'}
YT = {'yt-wmngovksa': 'UC0XNCc-DU8J5_ksR-eufPaw', 'yt-twjehdm': 'UC3QAoXf9GN9xeQYhk-AZbTg', 'yt-ibntaymiyya.office': 'UCPINod5VQ-GrabRlI_v0cUw',
      'yt-muhaymid': 'UCfrMyVMyuIGMiGBzs98rYRw', 'yt-durusbazmool': 'UC6pZkgMbw5p4kA-9KSC3VLA', 'yt-dr.rushaydan': 'UCu6yXKCJEh7nW5D1n4qQlBw',
      'yt-fawaidalqasim': 'UCUsUvtEnN2BYPt8vGcbyidA'}
CTL = 'UCos52azQNBgW63_9uDJoPDA'   # قناة تبث دائمًا: بها يُعرف أن قراءة يوتيوب سليمة، ولا تظهر في التنبيه
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
LONG = 12 * 3600


def get(u):
    for t in range(3):
        r = subprocess.run(['curl', '-sS', '-L', '-m', '25', '-A', UA, '-H', 'Accept-Language: en-US,en;q=0.9', '-w', '\n%{http_code}', '--', u], capture_output=True).stdout.decode('utf-8', 'replace')
        b, _, c = r.rpartition('\n')
        if c == '200' and b: return b
        time.sleep(3)
    return None


def mixlr(s):
    """None: لم يُعرف. False: لا يبث. True: يبث."""
    b = get('https://api.mixlr.com/users/' + s)
    try: v = json.loads(b)['is_live']
    except (TypeError, ValueError, KeyError): return None
    return bool(v), '', 0


def youtube(c):
    b = get('https://www.youtube.com/channel/%s/live?hl=en' % c)
    if b is None or 'ytInitialData' not in b and 'canonical' not in b: return None
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([\w-]{11})"', b)
    if not m: return False, '', 0   # لا بث: تفتح صفحة القناة
    v = m[1]
    if re.search(r'"isLiveNow":\s*true', b): on = True
    elif re.search(r'"isLiveNow":\s*false', b): on = False
    else:   # بث قائم «Started streaming»، بخلاف المجدول «Scheduled for» والمنتهي «Streamed live»
        on = bool(re.search(r'"dateText":\{"simpleText":"Started streaming', b))
    s = re.search(r'"startTimestamp":"([^"]+)"', b); age = 0
    if s:
        from datetime import datetime
        try: age = time.time() - datetime.fromisoformat(s[1].replace('Z', '+00:00')).timestamp()
        except ValueError: pass
    elif re.search(r'"Started streaming on ', b): age = LONG + 1   # بدأ في يوم سابق
    return on, v, age


def main():
    now = int(time.time())
    try: old = json.load(open('old.json', encoding='utf-8'))
    except ValueError: old = {}
    was = {x['i']: x for x in old.get('on', []) if isinstance(x, dict)}
    with F.ThreadPoolExecutor(6) as x:
        a = {i: x.submit(mixlr, s) for i, s in MX.items()}; b = {i: x.submit(youtube, c) for i, c in YT.items()}; ctl = x.submit(youtube, CTL)
    ctl = ctl.result(); ctl = bool(ctl and ctl[0]); on, er = [], []
    for i, f in list(a.items()) + list(b.items()):
        r = f.result()
        if r is None or i in YT and not r[0] and not ctl and i in was:
            if r is None: er.append(i)
            if i in was and now - was[i].get('c', 0) < 3600: on.append(was[i])   # تعذّرت القراءة مؤقتًا: تبقى الحال السابقة
            continue
        if not r[0] or r[2] > LONG: continue
        p = was.get(i); s = p['s'] if p and p.get('s') and (i in MX or p.get('v') == r[1]) else now
        if now - s > LONG: on.append(dict(i=i, k='', v='', s=s, c=now)); continue   # مستمر منذ 12 ساعة: يُتابع ولا يظهر
        on.append(dict(i=i, k=r[1] or '%s@%d' % (i, s), v=r[1], s=s, c=now))
    new = dict(t=now, on=on, ok=ctl, er=er)
    print('يبث الآن:', [x['i'] for x in on if x['k']] or 'لا أحد', '| قراءة يوتيوب', 'سليمة' if ctl else 'غير سليمة', '| لم يجب:', er or 'لا شيء')
    same = lambda d: json.dumps([sorted((x['i'], x['k']) for x in d.get('on', [])), d.get('ok'), d.get('er')])
    if same(new) != same(old) or now - old.get('t', 0) > 1500: json.dump(new, open('live.json', 'w', encoding='utf-8'), ensure_ascii=False)
    else: print('لا تغيير')


if __name__ == '__main__': main()
