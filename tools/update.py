"""Keeps gzzstudios.com up to date. Reads public pages only, no logins, no keys.
Writes latest.js (used by index.html) and the cover pictures in a/n/.
If a source cannot be read, its old content stays."""
import html, json, os, re, struct, sys, time, urllib.request

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
OUT, PICS = os.path.join(ROOT, 'latest.js'), os.path.join(ROOT, 'a', 'n')
KEEP_EPISODES, KEEP_SHORTS, KEEP_FILMS, KEEP_LOVE, KEEP_SONGS = 10, 10, 4, 10, 7
LONG = 180                      # seconds; anything shorter is not "long format"
NOT_LOVE = r'kunwari lang|every summer|mali ang na.?send'   # taken off the site by EJ
ALING = r'aling\s*rosing|tsinelas'   # EJ: no Aling Rosing content in the GZZFights section
OLDEST_FILM = 'RAPkFhpNspc'     # PAIN: The Debt. Older Stickroids videos stay off the row
EMOJI = r'[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u200d\ufe0f]+'
KEEP_CAPS = {'GZZ', 'MMA', 'UFC', 'NULL', 'VAI', 'APEX', 'PAIN', 'AI'}


def fetch(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'curl/8.5.0', 'Accept': '*/*', 'Accept-Language': 'en'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read(8_000_000)
        except Exception as e:
            err = e
            time.sleep(4 * (i + 1))
    raise err


def walk(o, keys):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in keys:
                yield v
            yield from walk(v, keys)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v, keys)


def channel(handle, tab, tries=5):
    """YouTube now and then answers with a page that has no list in it, so ask again."""
    for i in range(tries):
        try:
            return channel_once(handle, tab)
        except Exception as e:
            err = e
            if i < tries - 1:
                time.sleep(5 * (i + 1))
    raise ValueError(f'{handle}/{tab} after {tries} tries: {type(err).__name__} {err}')


def channel_once(handle, tab):
    s = fetch(f'https://www.youtube.com/@{handle}/{tab}').decode('utf8', 'replace')
    d = json.loads(re.search(r'var ytInitialData = (\{.*?\});</script>', s, re.S)[1])
    out = []
    if tab == 'videos':
        for v in walk(d, {'lockupViewModel'}):
            vid, title = v.get('contentId', ''), v['metadata']['lockupMetadataViewModel']['title']['content']
            m = re.search(r'"text": "((?:\d+:)?\d+:\d\d)"', json.dumps(v))   # no length = live or not out yet
            if m and re.fullmatch(r'[\w-]{11}', vid):
                sec = 0
                for p in m[1].split(':'):
                    sec = sec * 60 + int(p)
                out.append((vid, title, sec))
    else:
        for v in walk(d, {'shortsLockupViewModel'}):
            m = re.search(r'"videoId": "([\w-]{11})"', json.dumps(v))
            if m:
                out.append((m[1], v['overlayMetadata']['primaryText']['content'], 0))
    if not out:
        raise ValueError(f'no videos found on {handle}/{tab}')
    return out


def tidy(t):
    t = re.sub(r'#\w+', '', re.sub(EMOJI, ' ', t))
    t = re.sub(r'\bVS\b\.?', 'vs', t)
    t = re.sub(r'\bTO\b', 'to', t)
    t = re.sub(r"\b[A-Z][A-Z']{2,}\b", lambda m: m[0] if m[0] in KEEP_CAPS else m[0].capitalize(), t)
    return re.sub(r'\s+', ' ', t).strip(' |-:,')


def split_title(raw):
    """'Lola (ALING ROSING) vs Muay Thai: She Brought Slippers' -> ('Lola vs Muay Thai', 'She Brought Slippers')"""
    raw = re.sub(r'#\w+', '', raw).strip()
    par = re.search(r'\(([^)]*)\)\s*(?:' + EMOJI + r'|\s)*$', raw)
    body = re.sub(r'\([^)]*\)', ' ', raw)
    parts = [tidy(p) for p in re.split(r'[|]|:\s|' + EMOJI, body)]
    parts = [p for p in parts if p]
    return (parts[0] if parts else tidy(raw)), (parts[1] if len(parts) > 1 else tidy(par[1]) if par else '')


def jpeg_size(b):
    i = 2
    while i < len(b) - 9:
        if b[i] != 0xFF:
            i += 1
            continue
        if b[i + 1] in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack('>HH', b[i + 5:i + 9])
            return w, h
        i += 2 + struct.unpack('>H', b[i + 2:i + 4])[0]
    raise ValueError('not a picture')


def picture(name, urls):
    if name[0] in '_.-':          # GitHub Pages does not serve files that start with _
        name = 'v' + name
    path = os.path.join(PICS, name + '.jpg')
    if not os.path.exists(path):
        for u in urls:
            try:
                b = fetch(u, 2)
                if b[:2] == b'\xff\xd8' and jpeg_size(b)[0] > 200:
                    os.makedirs(PICS, exist_ok=True)
                    open(path, 'wb').write(b)
                    break
            except Exception:
                continue
        else:
            raise ValueError('no cover picture for ' + name)
    return f'a/n/{name}.jpg'


def wide(v):
    return picture(v, [f'https://i.ytimg.com/vi/{v}/{q}.jpg' for q in ('maxresdefault', 'hq720', 'sddefault')])


def tall(v):
    return picture(v, [f'https://i.ytimg.com/vi/{v}/{q}.jpg' for q in ('oardefault', 'oar2', 'hq720')])


def minutes(sec):
    m = max(1, sec // 60)
    return f'{m} minute' + ('' if m == 1 else 's')


esc = lambda t: html.escape(t, quote=True)


def aling_rosing(new, old):
    eps = []
    for v, t, sec in channel('GZZStudios', 'videos'):
        m = re.search(r'S(\d+)\s*E(\d+)\s*\|\s*([^|]+)', t)
        if m and 'aling rosing' in t.lower() and sec >= LONG:
            name = tidy(re.sub(r'\([^)]*\)', ' ', m[3]))
            eps.append({'id': v, 's': int(m[1]), 'n': int(m[2]), 't': esc(name), 'sec': sec, 'u': f'https://www.youtube.com/watch?v={v}'})
    if not eps:
        raise ValueError('no Aling Rosing episodes')
    eps.sort(key=lambda e: (-e['s'], -e['n']))
    for i, e in enumerate(eps[:KEEP_EPISODES]):
        season = f"Season {e['s']}, " if e['s'] > 1 else ''
        e['k'] = f"New: {season}Episode {e['n']}" if i == 0 else f"{season}Episode {e['n']}, {minutes(e['sec'])}"
        e['i'] = wide(e['id'])
    new['ar'] = eps[:KEEP_EPISODES]


def aling_songs(new, old):
    """Official Aling Rosing music videos, shown in her row after the newest episode."""
    row = []
    for v, t, sec in channel('GZZStudios', 'videos'):
        m = re.search(r'aling rosing\s*\|\s*([^|(]+)\(official music video\)', t, re.I)
        if m:
            row.append({'id': v, 't': esc(tidy(m[1])), 'k': 'Official music video', 'u': f'https://www.youtube.com/watch?v={v}', 'i': wide(v)})
    new['mv'] = row[:2]


def aoi(new, old):
    """'AOI ADVENTURES | S01E01 - Just Me, Apparently.' Newest first; the site shows the first one big."""
    eps = []
    for v, t, sec in channel('GZZStudios', 'videos'):
        m = re.search(r'aoi adventures.*?S0*(\d+)\s*E0*(\d+)\s*[\u2014\u2013|:-]+\s*([^|]+)', t, re.I)
        if m:
            eps.append({'id': v, 's': int(m[1]), 'n': int(m[2]), 't': esc(tidy(m[3])), 'min': minutes(sec), 'u': f'https://www.youtube.com/watch?v={v}'})
    if not eps:
        raise ValueError('no Aoi episodes')
    eps.sort(key=lambda e: (-e['s'], -e['n']))
    for e in eps[:KEEP_EPISODES]:
        e['k'] = (f"Season {e['s']}, " if e['s'] > 1 else '') + f"Episode {e['n']}, {e['min']}"
        e['i'] = wide(e['id'])
    new['ao'] = eps[:KEEP_EPISODES]


def stickroids(new, old):
    vids = [x for x in channel('stickroids', 'videos') if x[2] >= 120]
    eps, films = [], []
    for v, t, sec in vids:
        m = re.search(r'S(\d+)\s*(?:E|Ep\.?|Episode)\s*(\d+)\s*[:|]\s*([^|]+)', t, re.I)
        if m:
            eps.append({'id': v, 's': int(m[1]), 'n': int(m[2]), 't': esc(tidy(m[3])), 'min': minutes(sec), 'u': f'https://www.youtube.com/watch?v={v}'})
        elif not re.search(r'album|music|visualizer|playlist', t, re.I):
            films.append((v, t, sec))
    ids = [f[0] for f in films]
    films = films[:ids.index(OLDEST_FILM) + 1] if OLDEST_FILM in ids else films
    if eps:
        eps.sort(key=lambda e: (-e['s'], -e['n']))
        eps[0]['i'] = wide(eps[0]['id'])
        new['ep'] = eps[0]
    row = [{'id': e['id'], 't': e['t'], 'k': f"Season {e['s']}, Episode {e['n']}", 'u': e['u'], 'i': wide(e['id'])} for e in eps[1:KEEP_FILMS + 1]]
    for v, t, sec in films[:KEEP_FILMS]:
        name = tidy(t.split('|')[0])
        row.append({'id': v, 't': esc(name), 'k': f'Film, {minutes(sec)}', 'u': f'https://www.youtube.com/watch?v={v}', 'i': wide(v)})
    new['st'] = row


def fights(new, old):
    """New Shorts from both channels. YouTube does not say when a Short came out, so the first time it is seen counts."""
    lists = [channel('GZZFights', 'shorts'), channel('GZZStudios', 'shorts')]
    lists = [[x for x in l if not re.search(ALING, x[1], re.I)] for l in lists]
    seen, titles = list(old.get('seen', [])), {v: t for l in lists for v, t, _ in l}
    fresh = [v for l in lists for v, _, _ in l if v not in seen]
    seen = [v for v in fresh + seen if v in titles]
    row = []
    for v in seen[:KEEP_SHORTS]:
        t, k = split_title(titles[v])
        row.append({'id': v, 't': esc(t), 'k': esc(k) or 'Quick fight', 'u': f'https://www.youtube.com/shorts/{v}', 'i': tall(v)})
    new['fi'], new['seen'] = row, seen


def gzzflix(new, old):
    """Gi-hoon and So-yeon Shorts, newest first."""
    row = []
    for v, raw, _ in channel('GZZFlixStudios', 'shorts'):
        if re.search(NOT_LOVE, raw, re.I) or len(row) >= KEEP_LOVE:
            continue
        parts = [re.sub(r'\s+', ' ', re.sub(EMOJI, ' ', re.sub(r'#\w+', '', p))).strip() for p in raw.split('|')]
        parts = [p for p in parts if p and not re.fullmatch(r'gzz ?flix', p, re.I)]
        line = re.sub(r'^POV:\s*(\w)', lambda m: m[1].upper(), parts[0])
        if len(parts) > 1 and not re.match(r'gi-?hoon', parts[1], re.I):
            t, k = parts[1], line                                   # 'He won't let her reach the star | Top of the Tree'
        else:
            q = re.match(r'["\u201c](.+?)["\u201d]\s+(.+)', line)     # '"Is That a Potato?" He Kept Her Drawing Anyway'
            t, k = (q[1], q[2]) if q else (line, 'Gi-hoon and So-yeon')
        row.append({'id': v, 't': esc(t), 'k': esc(k), 'u': f'https://www.youtube.com/shorts/{v}', 'i': tall(v)})
    if not row:
        raise ValueError('no GZZFlix Shorts')
    new['gf'] = row


def iceeyxxx(new, old):
    songs, eps, names = [], [], set()
    for v, raw, sec in channel('iceeyxxx', 'videos'):
        m = re.match(r'ICEEYXXX\s*[-\u2013]\s*([^|(]+)', raw)
        name = re.sub(EMOJI, '', m[1]).strip() if m else ''
        if not name or name in names:
            continue
        names.add(name)
        if re.search(r'full (ep|album)', raw, re.I):
            eps.append({'id': v, 't': esc(name), 'k': f"Full {'album' if 'album' in raw.lower() else 'EP'}, {sec // 60} min"})
        else:
            songs.append({'id': v, 't': esc(name), 'k': 'Music video' if 'music video' in raw.lower() else f'{sec // 60}:{sec % 60:02d}'})
    if not songs:
        raise ValueError('no songs')
    new['tr'] = songs[:KEEP_SONGS] + eps[:1]


def instagram(new, old):
    s = fetch('https://www.instagram.com/gzzstudios/embed/').decode('utf8', 'replace')
    c = json.loads(json.loads('"' + re.search(r'"contextJSON":"((?:[^"\\]|\\.)*)"', s)[1] + '"'))
    posts = [p['shortcode_media'] for p in c['context']['graphql_media']]
    says = lambda p: ' '.join(e['node']['text'] for e in (p.get('edge_media_to_caption') or {}).get('edges') or [])
    posts = [p for p in posts if not re.search(ALING, says(p), re.I)]
    if not posts:
        raise ValueError('only Aling Rosing posts there now')
    p = max(posts, key=lambda p: p.get('taken_at_timestamp') or int(p['id']))
    edges = (p.get('edge_media_to_caption') or {}).get('edges') or []
    cap = edges[0]['node']['text'] if edges else ''
    lines = [re.sub(r'\s+', ' ', re.sub(EMOJI, ' ', re.sub(r'[#@][\w.]+', '', l))).strip() for l in cap.split('\n')]
    lines = [l for l in lines if re.search(r'\w', l)]
    title = re.sub(r'[.\s]*$', '', lines[0]) if lines else 'New from the arena'
    if not re.search(r'[!?]$|[.!?]["\u201d]$', title):
        title += '.'
    text = ''
    for l in lines[1:]:
        if re.match(r'(new fight from|watch it with|made (with|in|on|by)|follow|link in)', l, re.I):
            continue
        if len(text) + len(l) > 190:
            break
        text = (text + ' ' + l).strip()
    pic = picture('ig_' + p['shortcode'], [p['display_url']])
    w, h = jpeg_size(open(os.path.join(ROOT, pic), 'rb').read())
    new['ig'] = {'id': p['shortcode'], 't': esc(title), 'p': esc(text), 'u': f"https://www.instagram.com/p/{p['shortcode']}/", 'i': pic, 'w': w, 'h': h}


def main():
    try:
        old = json.loads(open(OUT, encoding='utf8').read().split('=', 1)[1].strip().rstrip(';'))
    except Exception:
        old = {}
    new = dict(old)
    for job in (aling_rosing, aling_songs, aoi, stickroids, fights, gzzflix, iceeyxxx, instagram):
        try:
            part = dict(new)
            job(part, old)
            new = part
            print('ok     ', job.__name__)
        except Exception as e:
            print(f'::warning::{job.__name__} could not be read, old content kept: {type(e).__name__} {str(e)[:160]}')
    if new != old:
        body = json.dumps(new, ensure_ascii=False, indent=0).replace('</', '<\\/')
        open(OUT, 'w', encoding='utf8').write('window.LATEST=' + body + ';\n')
    used = {os.path.basename(x['i']) for k in ('ar', 'mv', 'ao', 'st', 'fi', 'gf') for x in new.get(k, [])} | {os.path.basename(new[k]['i']) for k in ('ep', 'ig') if k in new}
    for f in os.listdir(PICS) if os.path.isdir(PICS) else []:
        if f not in used:
            os.remove(os.path.join(PICS, f))


if __name__ == '__main__':
    main()
