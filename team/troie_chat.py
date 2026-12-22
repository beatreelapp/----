"""Troie chat (Dec 21 2026): the page https://beatreelapp.github.io/troie/ posts a comment
{"kind":"troie-request","id":...,"url":"<TikTok tutorial>","name":"<trend name>"} in the issue 'Troie · recettes'.
This script answers in the same issue with ONE comment {"kind":"troie-result",...} that it edits while it works:
download -> CapCut screen check (his rule: no CapCut editor inside the video = refused) -> voice (Whisper) -> screen (OCR) -> recipe.
No Gemini. Every failure is answered in red with the reason (never silence)."""
import os, sys, json, re, time, glob, shutil, asyncio, logging, subprocess, urllib.request, traceback

REPO = os.environ['GITHUB_REPOSITORY']
TOKEN = os.environ['GH_TOKEN']
try:
    EV = json.load(open(os.environ['GITHUB_EVENT_PATH']))
except Exception:
    EV = {}
EVC = EV.get('comment') or {}
REQ = json.JSONDecoder().raw_decode(EVC['body'].strip())[0] if EVC.get('body') else {'mode': 'scout'}  # only the JSON (a footer may follow)
ISSUE = (EV.get('issue') or {}).get('number') or int(os.environ.get('TROIE_ISSUE') or 0)
STATE, CID = {}, None


def gh(method, path, data=None):
    req = urllib.request.Request('https://api.github.com/repos/' + REPO + path, method=method,
                                 data=json.dumps(data).encode() if data is not None else None,
                                 headers={'Authorization': 'Bearer ' + TOKEN, 'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b'{}')


def say(**kw):
    """write the current state into the one answer comment (created at the first call)"""
    global CID
    STATE.update(kw)
    body = json.dumps(STATE, ensure_ascii=False)
    if len(body) > 64000:  # GitHub comment limit
        for k in ('voice', 'screen'):
            while len(json.dumps(STATE, ensure_ascii=False)) > 64000 and STATE.get(k):
                STATE[k] = STATE[k][:int(len(STATE[k]) * .8)]
        body = json.dumps(STATE, ensure_ascii=False)
    for t in range(3):
        try:
            if CID is None:
                CID = gh('POST', '/issues/%d/comments' % ISSUE, {'body': body})['id']
            else:
                gh('PATCH', '/issues/comments/%d' % CID, {'body': body})
            return
        except Exception as e:
            print('comment retry', e); time.sleep(2 + t * 3)


def fail(why):
    say(status='failed', reason=why, ended=int(time.time()))
    print('FAILED', why)
    raise SystemExit(0)


# CapCut's editor words (EN / FR / ES / AR ...): if they show on the screen in several moments, the editor is inside the video
UI = ['split', 'speed', 'animation', 'audio', 'text', 'effects', 'filters', 'overlay', 'canvas', 'keyframe', 'volume', 'delete', 'graphs',
      'curve', 'montage', 'hero', 'bullet', 'flash in', 'flash out', 'transitions', 'adjust', 'mask', 'reverse', 'freeze', 'crop', 'replace',
      'duplicate', 'export', 'edit', 'stickers', 'retouch', 'normal', 'custom', 'opacity', 'blend', 'zoom', 'scale', 'position', 'rotation',
      'diviser', 'vitesse', 'modifier', 'effets', 'filtres', 'superposition', 'supprimer', 'courbe', 'graphiques', 'ajuster', 'masque',
      'inverser', 'figer', 'recadrer', 'remplacer', 'dupliquer', 'exporter', 'velocidad', 'dividir', 'efectos', 'filtros', 'superponer',
      'eliminar', 'curva', 'تقسيم', 'السرعة', 'تأثيرات', 'فلاتر', 'تراكب', 'حذف', 'منحنى', 'تحرير']
TIMECODE = re.compile(r'\b\d{2}:\d{2}\s*/\s*\d{2}:\d{2}\b|\b00:\d{2}\b')
NUM = re.compile(r'(?<![\w.])(\d+(?:[.,]\d+)?\s?(?:%|s|x|°)(?![\w])|\d{1,2}:\d{2})')


def ui_words(lines):
    low = ' | '.join(lines).lower()
    return sorted(set(w for w in UI if re.search(r'(?<![a-z])' + re.escape(w) + r'(?![a-z])', low)))


def read_one(req):
    """read one tutorial: download -> CapCut gate -> Whisper -> OCR; one result comment updated while it works"""
    global STATE, CID
    STATE = {'kind': 'troie-result', 'id': req.get('id'), 'name': req.get('name', ''), 'url': req.get('url', ''), 'status': 'working', 'step': 'received', 'started': int(time.time())}
    if req.get('auto'):
        STATE['auto'] = True
    if req.get('vid'):
        STATE['vid'] = str(req['vid'])
    CID = req.get('cid')
    REQ = req
    shutil.rmtree('fr', ignore_errors=True)
    if os.path.exists('v.mp4'):
        os.remove('v.mp4')
    try:
        say()
        # ---------- 1. download: several doors into TikTok (his idea). yt-dlp first, TikTokApi if it fails ----------
        say(step='download')
        U = (REQ.get('url') or '').strip()
        if not re.match(r'^https?://([a-z]+\.)?tiktok\.com/', U):
            fail('الرابط ليس رابط TikTok.')
        if 'vm.tiktok.com' in U or 'vt.tiktok.com' in U:
            try:
                r = urllib.request.urlopen(urllib.request.Request(U, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
                U = r.geturl().split('?')[0]
            except Exception as e:
                print('short link not resolved here, the doors will try it', e)
        meta, doors = {}, []

        def door_ytdlp():
            """yt-dlp (open source): the video + description, hashtags, sound, numbers"""
            out = subprocess.run(['yt-dlp', '--no-warnings', '--no-playlist', '-J', U], capture_output=True, text=True, timeout=120)
            if out.returncode != 0:
                raise RuntimeError((out.stderr or 'yt-dlp failed').strip()[-200:])
            m = json.loads(out.stdout)
            d = subprocess.run(['yt-dlp', '--no-warnings', '--no-playlist', '-f', 'best[vcodec^=h264]/best', '-o', 'v.mp4', '--force-overwrites', U],
                               capture_output=True, text=True, timeout=300)
            if d.returncode != 0 or not os.path.exists('v.mp4'):
                raise RuntimeError((d.stderr or 'download failed').strip()[-200:])
            desc = m.get('description') or m.get('title') or ''
            meta.update(author=m.get('uploader') or m.get('channel'), desc=desc,
                        hashtags=sorted(set(re.findall(r'#(\w+)', desc))),
                        music={'title': m.get('track'), 'author': m.get('artist') or m.get('creator')},
                        views=m.get('view_count'), likes=m.get('like_count'), shares=m.get('repost_count'),
                        created=m.get('timestamp'), duration=m.get('duration'))

        def door_tiktokapi():
            from TikTokApi import TikTokApi
            logging.disable(logging.CRITICAL)

            async def get():
                async with TikTokApi() as api:
                    await api.create_sessions(num_sessions=1, sleep_after=3, executable_path=shutil.which('google-chrome'), override_browser_args=['--headless'])
                    v = api.video(url=U)
                    m = await v.info()
                    b = await v.bytes()
                    open('v.mp4', 'wb').write(b)
                    st = m.get('stats') or m.get('statsV2') or {}
                    mu = m.get('music') or {}
                    tags = [t.get('hashtagName') for t in (m.get('textExtra') or []) if t.get('hashtagName')]
                    meta.update(author=(m.get('author') or {}).get('uniqueId'), desc=m.get('desc'), hashtags=tags,
                                music={'title': mu.get('title'), 'author': mu.get('authorName'), 'id': mu.get('id')},
                                views=st.get('playCount'), likes=st.get('diggCount'), shares=st.get('shareCount'),
                                created=m.get('createTime'), duration=(m.get('video') or {}).get('duration'))
            asyncio.run(get())

        for name, fn in (('yt-dlp', door_ytdlp), ('TikTokApi', door_tiktokapi)):
            try:
                if os.path.exists('v.mp4'):
                    os.remove('v.mp4')
                fn()
                if os.path.exists('v.mp4') and os.path.getsize('v.mp4') > 20000:
                    doors.append({'door': name, 'ok': True})
                    break
                raise RuntimeError('empty file')
            except Exception as e:
                doors.append({'door': name, 'ok': False, 'why': str(e)[:160]})
                print('DOOR', name, 'failed:', e)
        say(doors=doors)
        if not doors or not doors[-1]['ok']:
            fail('كل الأبواب إلى TikTok فشلت (الفيديو محذوف أو خاص، أو TikTok رفض): ' + ' / '.join(d['door'] + ': ' + d.get('why', '') for d in doors)[:300])
        say(meta=meta, url=U)

        # ---------- 2. his rule: CapCut's editor must be inside the video ----------
        say(step='gate')
        import imageio_ffmpeg
        import numpy as np
        from PIL import Image
        from rapidocr_onnxruntime import RapidOCR
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        os.makedirs('fr', exist_ok=True)
        subprocess.run([ff, '-v', 'error', '-i', 'v.mp4', '-vf', 'fps=2', '-q:v', '2', 'fr/%05d.jpg'], check=True)
        files = sorted(glob.glob('fr/*.jpg'))
        if not files:
            fail('الفيديو لا يحتوي صورًا يمكن قراءتها.')
        eng = RapidOCR()
        pick = [files[int(i * (len(files) - 1) / 11)] for i in range(12)] if len(files) >= 12 else files
        hits, seen = 0, set()
        for f in pick:
            res, _ = eng(f)
            lines = [str(t).strip() for b, t, sc in (res or []) if float(sc) > .6]
            w = ui_words(lines)
            tc = any(TIMECODE.search(x) for x in lines)
            if len(w) >= 2 or (w and tc):
                hits += 1
                seen.update(w)
        gate = {'frames': len(pick), 'with_capcut': hits, 'words': sorted(seen)[:20]}
        if hits < 2:
            say(gate=gate)
            fail('لم أجد شاشة CapCut داخل الفيديو (وجدتها في %d من %d لقطات). حسب قاعدتك: لا يُقبل.' % (hits, len(pick)))
        say(gate=gate, step='voice')

        # ---------- 3. voice (Whisper small, CPU) ----------
        from faster_whisper import WhisperModel
        wm = WhisperModel('small', device='cpu', compute_type='int8')
        segs, info = wm.transcribe('v.mp4', vad_filter=True)
        voice = [{'t': round(s.start, 1), 'text': s.text.strip()} for s in segs if s.text.strip()]
        say(voice=voice[:150], lang=info.language, step='screen')

        # ---------- 4. screen (OCR at 2 pictures a second, only new words) ----------
        prev, rows, last = set(), [], None
        for i, f in enumerate(files):
            t = round(i / 2, 1)
            small = np.asarray(Image.open(f).convert('L').resize((90, 160)), dtype=np.int16)
            if last is not None and np.abs(small - last).mean() < 1.2:
                continue
            last = small
            res, _ = eng(f)
            lines = [(int(b[0][1]), str(x).strip()) for b, x, sc in (res or []) if float(sc) > .6 and str(x).strip()]
            now = set(x for _, x in lines)
            new = [x for y, x in sorted(lines) if x not in prev]
            prev = now
            keep = [x for x in new if ui_words([x]) or NUM.search(x)]  # only tool names and numbers (the recipe), not the video's own words
            if keep:
                rows.append({'t': t, 'text': ' | '.join(keep)[:200]})
        nums = []
        for r in rows:
            for n in NUM.findall(r['text']):
                nums.append({'t': r['t'], 'n': n})
        say(screen=rows[:150], numbers=nums[:120], step='sheet')
        sh = sheet(STATE, files)
        if sh:
            say(sheet=sh)
            if STATE.get('auto') and sh.get('name'):
                say(name=sh['name'])
        say(status='done', step='done', ended=int(time.time()))
        print('DONE', len(voice), 'voice parts,', len(rows), 'screen moments')
    except SystemExit:
        raise
    except Exception as e:
        traceback.print_exc()
        fail('خطأ غير متوقع: ' + str(e)[:200])


# ---------- the sheet: what the tutorial does, written with BeatReel's own tools (Dec 22 2026) ----------
SITE = 'https://raw.githubusercontent.com/beatreelapp/beatreelapp.github.io/main/'
CAT = None


def catalog():
    """BeatReel's real lists, read from the app itself (always the newest version)"""
    global CAT
    if CAT is None:
        get = lambda f: urllib.request.urlopen(SITE + f, timeout=60).read().decode('utf-8', 'replace')
        h = get('index.html')
        lk = h[h.index('LKF='):][:2500]
        rc = h[h.index('const RC={'):]
        rc = rc[:rc.index('const RCW')]
        CAT = {'effects': list(dict.fromkeys(re.findall(r"\['([A-Z0-9][^']{1,24})',\d+,'@?\w+'", h))),
               'transitions': sorted(json.loads(get('fx/tr.json'))['t']) + ['fade', 'blur', 'zoom', 'whip', 'flash', 'shake', 'spin', 'glitch', 'light leak'],
               'looks': re.findall(r"\['([A-Z][^']{2,14})',", lk)[:20], 'edits': re.findall(r"n:'([^']+)'", rc),
               'moves': ['in', 'out', 'inout', 'beat', 'slide', 'drift']}
        print('CATALOG', {k: len(v) for k, v in CAT.items()})
    return CAT


HAVE = """BeatReel also has: split, speed 0.1x-100x, speed curves (Montage, Hero, Bullet, Jump cut, Flash in, Flash out, custom), keyframes on zoom / position / rotation / opacity
with easing graphs, mirror, masks (line, mirror, circle, feather, with keyframes), layers (photo or video on top), title text, auto beat cutting, music pieces, sound per clip.
BeatReel does NOT have: freeze frame, reverse, background removal, blend modes, keyframes on an effect's values (beat effects already fade by themselves), camera tracking, 3D zoom, AI generated video or pictures."""


# CapCut names -> ours, sure pairs (the AI sometimes misses a name that is in the list)
ALIAS = [('omnifle', 'Omniflexion', 'same'), ('oblique blur', 'Oblique blur', 'same'), ('pixel stretch', 'Pixel stretch', 'same'), ('ripple', 'Ripple', 'near'), ('negative', 'Invert', 'same'),
         ('pull in', 'PullIn', 'same'), ('cross shake', 'Camera kick', 'near'), ('turbulence', 'Turbulence', 'near'), ('intense focus', 'Intense focus', 'near'), ('color strobe', 'Strobe', 'near'),
         ('jitter', 'Jolt', 'near'), ('tyndall', 'Light rays', 'near'), ('tindall', 'Light rays', 'near'), ('wide angle', 'Fisheye', 'near'), ('wide-angle', 'Fisheye', 'near'), ('neon', 'Neon edges', 'near'),
         ('motion blur', 'Motion blur', 'near'), ('white flash', 'Cinema flash', 'near'), ('hard shake', 'Shake combo', 'near'), ('effects shake', 'Shake combo', 'near'), ('shake effect', 'Shake combo', 'near')]
KEY = re.compile(r'freez|revers|remov\w* b|background|blend|echo|effect|transition|animation|filter|shake|blur|flash|strobe|glitch|mask|curve|track', re.I)


def sheet(st, files=()):
    """one light Gemini request per tutorial: steps -> our nearest tools, what is missing, a draft card. Names are checked against the real lists; the percentage is counted here, not by the AI."""
    try:
        C = catalog()
    except Exception as e:
        print('SHEET no catalog', e)
        return None
    import base64, io
    voice, rows = st.get('voice') or [], st.get('screen') or []
    said = ' '.join(v['text'] for v in voice)
    silent = len(said) < 150 or len(ui_words([said])) < 3
    images = []
    if files:
        from PIL import Image
        n = 14 if silent else 5
        T = [int(r['t'] * 2) for r in rows] or list(range(len(files)))
        T = sorted(set(T[int(i * (len(T) - 1) / max(1, n - 1))] for i in range(n)))
        for i in T:
            if i < len(files):
                b = io.BytesIO()
                im = Image.open(files[i]).convert('RGB')
                im.thumbnail((540, 960))
                im.save(b, 'JPEG', quality=70)
                images.append(('Picture at %.1f s:' % (i / 2), base64.b64encode(b.getvalue()).decode()))
    m = st.get('meta') or {}
    a = gem("""You are a video editor. Below is a CapCut tutorial from TikTok, as text heard, words seen on the CapCut screen%s.
Write what the tutorial really does, step by step, and translate each step to the tools of our app BeatReel.
Rules: only steps you have evidence for (heard or seen); never invent values; if you are not sure, leave the step out. If the tutorial needs AI generated video or pictures set needs_ai true.
"ours" must be copied exactly from the lists, or one of BeatReel's tools named below, or empty if nothing is near. The same step repeated on other clips is written ONCE. Name the exact CapCut effect / transition / filter in "capcut".
"how": same = we have it, near = ours looks similar, missing = we cannot do it.
The trend name is a proper name (song, character, person, place or special name), short (Choso, not Choso Jujutsu Kaisen), never words like Song, edit, tutorial, shake; a song written in the creator's text counts (\"Song: X\" -> X); empty if unknown.
%s
Effects: %s
Looks: %s
Transitions: %s
Edits we already have: %s
Answer JSON only:
{"name":"","kind":"song|character|special|effect|unknown","needs_ai":false,"understood":0-100,"steps":[{"t":seconds,"capcut":"tool and values, short English","ours":"","how":"same|near|missing","ar":"same step in very simple Arabic, max 8 words"}],
"card":{"beats_per_cut":1,"speed":1.0,"curve":"","move":"%s or empty","transition":"","drop_transition":"","effects":[["name",strength 0-1]],"look":""},
"same_as":"one of the edits we already have if it is the same style, else empty","summary_ar":"one very simple Arabic sentence: what the edit looks like"}

Creator: %s
Text: %s
Song: %s
Heard: %s
Screen: %s""" % (', and pictures of its screen' if images else '', HAVE, ', '.join(C['effects']), ', '.join(C['looks']), ', '.join(C['transitions']), ', '.join(C['edits']),
                 '|'.join(C['moves']), m.get('author'), m.get('desc'), json.dumps(m.get('music'), ensure_ascii=False),
                 ' '.join('[%s] %s' % (v['t'], v['text']) for v in voice)[:9000], ' '.join('[%s] %s' % (r['t'], r['text']) for r in rows)[:7000]), images, 6000)
    if not isinstance(a, dict):
        return None
    low = {x.lower().replace(' ', ''): x for k in ('effects', 'looks', 'transitions') for x in C[k]}
    fix = lambda x: low.get(str(x or '').lower().replace(' ', '').strip(), '')
    tools = 'split speed curve montage hero bullet jump cut flash in flash out keyframe zoom position rotation opacity mirror mask layer title beat music sound graph'.split()
    steps = []
    for q in (a.get('steps') or [])[:24]:
        if not isinstance(q, dict) or not q.get('capcut'):
            continue
        ours, how = str(q.get('ours') or '').strip(), q.get('how') if q.get('how') in ('same', 'near', 'missing') else 'missing'
        if fix(ours):
            ours = fix(ours)
        elif not any(w in ours.lower() for w in tools):
            ours, how = '', 'missing'  # a name we do not have
        lowc = str(q['capcut']).lower()
        for k, v, h in ALIAS:
            if k in lowc and (how != 'same' or not fix(ours)) and v in C['effects'] + C['transitions']:
                ours, how = v, h
                break
        if re.search(r'freez|\brevers|remov\w* (the )?b(ack)?g|blend', lowc) and how != 'missing' and not fix(ours):
            how = 'missing'
        if how == 'missing':
            ours = ''
        try:
            t = round(float(q.get('t') or 0), 1)
        except Exception:
            t = 0
        if any(z['capcut'].lower() == lowc or (z['ours'] and z['ours'] == ours and z['how'] == how and KEY.search(lowc) is None) for z in steps):
            continue  # a repeated step
        steps.append({'t': t, 'capcut': str(q['capcut'])[:120], 'ours': ours[:60], 'how': how, 'ar': str(q.get('ar') or '')[:80]})
    if not steps:
        return None
    c = a.get('card') if isinstance(a.get('card'), dict) else {}
    fx = [[fix(e[0]), round(max(.1, min(1, float(e[1]))), 2)] for e in (c.get('effects') or []) if isinstance(e, list) and len(e) == 2 and fix(e[0]) in C['effects'] and isinstance(e[1], (int, float))]
    num = lambda v, d, lo, hi: max(lo, min(hi, v)) if isinstance(v, (int, float)) else d
    card = {'cut': num(c.get('beats_per_cut'), 1, .5, 8), 'speed': num(c.get('speed'), 1, .3, 3), 'curve': str(c.get('curve') or '')[:20], 'move': c.get('move') if c.get('move') in C['moves'] else '',
            'transition': fix(c.get('transition')), 'drop': fix(c.get('drop_transition')), 'effects': fx[:5], 'look': '' if fix(c.get('look')) == 'None' else fix(c.get('look'))}
    # the steps that make the look (effects, freeze, reverse...) count three times more than split / keyframe steps
    wt = [3 if KEY.search(q['capcut']) else 1 for q in steps]
    can = round(100 * sum(w * {'same': 1, 'near': .6, 'missing': 0}[q['how']] for w, q in zip(wt, steps)) / sum(wt))
    if a.get('needs_ai'):
        can = min(can, 20)
    name = str(a.get('name') or '').strip()
    if name.lower() in GENERIC or name.lower() in ('song', 'shake', 'edit', 'unknown', 'none'):
        name = ''
    print('SHEET', name, 'can', can, 'steps', len(steps), 'pictures', len(images), 'silent', silent)
    # a sheet by the spare AI is weaker: it stays version 1, so Gemini writes it again when it is free
    return {'v': 2 if WHO['ai'] == 'gemini' else 1, 'by': WHO['ai'], 'name': name[:40], 'kind': a.get('kind') or 'unknown', 'can': can, 'ai': bool(a.get('needs_ai')), 'sure': int(num(float(re.sub(r'[^0-9.]', '', str(a.get('understood') or 0)) or 0), 0, 0, 100)), 'silent': silent, 'pics': len(images),
            'same': a.get('same_as') if a.get('same_as') in C['edits'] else '', 'say': str(a.get('summary_ar') or '')[:200], 'steps': steps, 'card': card}


def backfill(n):
    """tutorials read before the sheets existed: with a voice -> from their text; silent ones -> watched again (their comment is updated)"""
    global STATE, CID
    todo, p = [], 1
    while True:
        b = gh('GET', '/issues/%d/comments?per_page=100&page=%d' % (ISSUE, p))
        for c in b:
            try:
                j = json.JSONDecoder().raw_decode(c['body'].strip())[0]
            except Exception:
                continue
            if isinstance(j, dict) and j.get('kind') == 'troie-result' and j.get('status') == 'done' and j.get('meta') and (j.get('sheet') or {}).get('v') != 2 and (j.get('tries') or 0) < 2:
                todo.append((c['id'], j))
        if len(b) < 100:
            break
        p += 1
    todo.sort(key=lambda z: -((z[1].get('meta') or {}).get('likes') or 0))
    print('BACKFILL', len(todo), 'without a sheet')
    for cid, j in todo[:n]:
        said = ' '.join(v['text'] for v in j.get('voice') or [])
        if len(said) < 150 or len(ui_words([said])) < 3:
            try:
                read_one({'id': j['id'], 'url': j['url'], 'name': j.get('name'), 'auto': j.get('auto'), 'vid': j.get('vid') or j['url'].split('?')[0].rsplit('/', 1)[-1], 'cid': cid})
            except SystemExit:
                pass
            continue
        STATE, CID = j, cid
        sh = sheet(j)
        if sh:
            say(sheet=sh, tries=(j.get('tries') or 0) + (sh['v'] != 2), **({'name': sh['name']} if j.get('auto') and sh['name'] else {}))
        else:
            say(tries=(j.get('tries') or 0) + 1)


# ---------- the scout (automatic search, his 'wide net' + cheap filters + fingerprints), then read the best few ----------
GENERIC = {'fyp', 'foryou', 'foryoupage', 'viral', 'capcut', 'edit', 'edits', 'trend', 'trending', 'tiktok', 'xyzbca', 'fy', 'tutorial',
           'capcuttutorial', 'tuto', 'edittutorial', 'capcutedit', 'foru', 'explore', 'capcuttutorials', 'tutorialcapcut', 'editing', 'editor', 'capcutpioneer', 'capcut_edit', 'videoediting',
           'capcutediting', 'edittutorialcapcut', 'editingtutorial', 'tutorials', 'capcuttips', 'fypシ', 'parati', 'trendedit', 'edittrend', 'capcuttrend'}
TAGS = ['capcuttutorial', 'edittutorial', 'capcutedit', 'tutorialcapcut', 'capcuttutorials', 'edittutorialcapcut', 'editingtutorial',
        'velocityedit', 'animeedit', 'footballedit', 'movieedit', 'capcuttips']
TERMS = ['capcut-edit-tutorial', 'capcut-anime-edit-tutorial', 'anime-edit-tutorial', 'velocity-edit-tutorial-capcut', 'football-edit-tutorial',
         'movie-edit-tutorial', 'capcut-tutorial-edit', 'edit-tutorial-capcut-trend', 'capcut-shake-tutorial', 'capcut-transition-tutorial']
CREATORS = ['hamproject016', 'kyhfx', 'demonslayereditz_1']  # the best tutorial makers found so far (no limit per creator)
BAD = re.compile(r'template|link in bio|lien en bio|plantilla|قالب', re.I)


def find_issue():
    for p in range(1, 5):
        for i in gh('GET', '/issues?state=all&per_page=100&page=%d' % p):
            if i.get('title') == 'Troie · recettes' and not i.get('pull_request'):
                return i['number']
    return gh('POST', '/issues', {'title': 'Troie · recettes', 'body': 'Troie requests and recipes.'})['number']


STOP = set('the a an and or of to in on for with my your this that is are how make edit edits video videos tutorial tuto part new trend trending'
           ' viral like follow comment share capcut fyp foryou de la le les et du des un une el los para con en por que'
           ' you hope find useful more tutorials free style hard how this these here was'.split())
TECH = set('velocity shake transition transitions intro outro flash zoom blur glow capcutphoto 3d slowmo smooth'.split())  # techniques, not trend names
NOSONG = re.compile(r'original sound|son original|sonido original|suara asli|som original|оригинальный|原声|オリジナル', re.I)


CATEG = set('anime football soccer movie movies film series game gaming manga kpop music dance roblox fortnite minecraft funny love sad aesthetic'.split())
GLUE = re.compile(r'(edits?|tiktok|capcut|tutorials?|tuto|trends?|fyp|viral|editor|editing)$|^(capcut|edit|tiktok)')


def tag_clean(t):
    t = (t or '').lower()
    if t in GENERIC or t in STOP:
        return ''
    for _ in range(3):
        t2 = GLUE.sub('', t).strip('_')
        if t2 == t:
            break
        t = t2
    return '' if len(t) < 3 or t in GENERIC or t in STOP or t in CATEG else t


NLP = None


def proper_names(desc):
    """the language teacher: names (Lucia, Godzilla, Toc Toc) and not plain nouns (edit, tutorial); spaCy multilingual, free"""
    global NLP
    if NLP is None:
        try:
            import spacy
        except ImportError:
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'spacy',
                            'https://github.com/explosion/spacy-models/releases/download/xx_ent_wiki_sm-3.8.0/xx_ent_wiki_sm-3.8.0-py3-none-any.whl'], timeout=300)
        try:
            import spacy
            NLP = spacy.load('xx_ent_wiki_sm')
        except Exception as e:
            print('SPACY', e)
            NLP = False
    if not NLP or not desc:
        return []
    out = []
    for e in NLP(re.sub(r'[@#][^\s]+', ' ', desc)).ents:
        w = [z for z in re.findall(r"[^\W_][\w'’.-]*", e.text) if z.lower() not in GENERIC and z.lower() not in STOP and z.lower() not in TECH
             and z.lower() not in ('tutorial', 'in', 'free', 'audio', 'link', 'trend', 'trending', 'follow')]
        n = ' '.join(w).strip(" '’.-")
        if len(n) >= 3 and n.lower() not in [o.lower() for o in out]:
            out.append(n)
    return out


def clues(x):
    """the suspects of one video: hashtags that are not generic, words of the text, the song"""
    tags = {tag_clean(t) for t in x.get('hashtags') or []} - {''}
    words = {w for w in re.findall(r"[^\W\d_][\w']{2,}", (x.get('desc') or '').lower()) if w not in STOP and w not in GENERIC}
    words -= {w for w in words if any(w in t for t in tags)}
    mu = x.get('music') or ''
    song = '' if not mu or NOSONG.search(mu) else mu.strip()
    return tags, words, song


WHO = {'ai': 'gemini'}


def zai(prompt, images=(), tokens=4000):
    """the spare when Gemini is full: Z.ai's free models (secret ZAI_API_KEY; public tutorials only, never users' videos)"""
    key = os.environ.get('ZAI_API_KEY', '').strip()
    if not key:
        return None
    parts = [{'type': 'text', 'text': prompt}]
    images = list(images)
    if len(images) > 8:  # its free server refuses heavy requests when busy
        images = [images[int(i * (len(images) - 1) / 7)] for i in range(8)]
    for label, data in images:
        parts += [{'type': 'text', 'text': label}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + data}}]
    body = {'model': 'glm-4.6v-flash' if images else 'glm-4.7-flash', 'messages': [{'role': 'user', 'content': parts if images else prompt}], 'max_tokens': tokens, 'temperature': .3, 'thinking': {'type': 'disabled'}}
    for t in range(4):
        try:
            rq = urllib.request.Request('https://api.z.ai/api/paas/v4/chat/completions', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
            txt = json.load(urllib.request.urlopen(rq, timeout=180))['choices'][0]['message']['content']
            a = json.JSONDecoder().raw_decode(txt[min(i for i in (txt.find('{'), txt.find('[')) if i >= 0):])[0]
            print('ZAI', body['model'], 'answered')
            WHO['ai'] = 'zai'
            return a
        except Exception as e:
            print('ZAI', body['model'], str(e)[:150])
            time.sleep(15 + 25 * t)
    return None


def gem(prompt, images=(), tokens=4000):
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key:
        return zai(prompt, images, tokens)
    # only the light models: their free allowance is large; the bigger ones (few a day) are kept for the app's assistant
    for model in ('gemini-3.1-flash-lite', 'gemini-3.5-flash-lite'):
        try:
            parts = [{'text': prompt}]
            for label, data in images:
                parts += [{'text': label}, {'inline_data': {'mime_type': 'image/jpeg', 'data': data}}]
            body = {'contents': [{'parts': parts}], 'generationConfig': {'responseMimeType': 'application/json', 'maxOutputTokens': tokens,
                                                                                    'thinkingConfig': {'thinkingLevel': 'low'}}}
            rq = urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent' % model, data=json.dumps(body).encode(),
                                        headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
            j = json.load(urllib.request.urlopen(rq, timeout=90))
            WHO['ai'] = 'gemini'
            return json.loads(''.join(q.get('text', '') for q in j['candidates'][0]['content']['parts'] if not q.get('thought')))
        except Exception as e:
            print('GEMINI', model, str(e)[:150])
    return zai(prompt, images, tokens)


def named(desc):
    d = desc or ''
    m = re.search(r"[‘'\"“]([^’'\"”“]{3,40})[’'\"”“]", d)
    if m:
        return m.group(1).strip()
    m = re.search(r"([^|()\n#!.,:]{3,60}?)\s+(?:dance\s+|edit\s+|anime\s+)?trend\b", d, re.I)
    if m:
        w = [z for z in m.group(1).split() if z.lower() not in STOP and z.lower() not in GENERIC and z.lower() not in ('viral', 'anime', 'tutorial')]
        return ' '.join(w[-4:]) if w else ''
    return ''


def name_trends(items, history):
    """the detective: a word written by several creators who do not know each other = the trend's name.
    Evidence: text + hashtags + song, counted across creators (this round + earlier rounds); Gemini only reads the meaning."""
    pool = {x['vid']: x for x in history}
    pool.update({x['vid']: x for x in items})
    by = {}
    for x in pool.values():
        t, w, song = clues(x)
        if 'names' not in x:
            x['names'] = proper_names(x.get('desc'))
        for k in t | w | ({song.lower()} if song else set()) | {n.lower() for n in x['names']}:
            by.setdefault(k, set()).add(x.get('author') or '')
    strong = sorted(((k, len(a)) for k, a in by.items() if len(a) >= 2), key=lambda z: -z[1])[:40]
    print('SUSPECTS', strong[:15])
    ai = gem("""You name TikTok edit trends. Each item is a CapCut tutorial (text written by its creator, hashtags, song).
Think like a detective and a language teacher: the trend name is a PROPER NOUN (a person, character, song, place, special name), never a plain noun like edit or tutorial.
"names" = proper nouns already found in the text by a language model (may contain mistakes).
Find the name people use for the trend it teaches: the most famous of a song title, a character/person, or a special trend name.
Ignore generic words (capcut, edit, tutorial, fyp, anime, velocity, transition...). Words used by several different creators are strong evidence.
Answer JSON only: [{"i":index,"name":"short trend name or empty if unknown","kind":"song|character|special|unknown","why":"the words that prove it","conf":0-100}]
Words written by several creators (word, number of creators): %s
Items: %s""" % (json.dumps(strong, ensure_ascii=False),
                json.dumps([{'i': i, 'text': x.get('desc'), 'hashtags': x.get('hashtags'), 'song': clues(x)[2], 'names': x.get('names')} for i, x in enumerate(items)], ensure_ascii=False)))
    got = {}
    if isinstance(ai, list):
        for a in ai:
            try:
                got[int(a.get('i'))] = a
            except Exception:
                pass
    fam = {}
    for i, x in enumerate(items):
        t, w, song = clues(x)
        a = got.get(i) or {}
        name = (a.get('name') or '').strip()
        if name:
            tr = {'name': name[:40], 'kind': a.get('kind') or 'unknown', 'why': (a.get('why') or '')[:120], 'conf': int(a.get('conf') or 0), 'by': 'ai'}
        elif any(len(by.get(n.lower(), ())) >= 2 for n in x['names']):  # a proper name written by several creators
            n = max(x['names'], key=lambda n: len(by.get(n.lower(), ())))
            tr = {'name': n, 'kind': 'special', 'why': 'name written by %d creators' % len(by[n.lower()]), 'conf': min(90, 30 * len(by[n.lower()])), 'by': 'names'}
        elif named(x.get('desc')):  # no AI answer: a name the creator put in quotes, or the words before 'trend'
            tr = {'name': named(x.get('desc')), 'kind': 'special', 'why': 'written by the creator', 'conf': 60, 'by': 'text'}
        elif x['names']:
            tr = {'name': x['names'][0], 'kind': 'special', 'why': 'proper name in the text', 'conf': 45, 'by': 'names'}
        else:  # the word most creators wrote
            best = max(((k, len(by.get(k, ()))) for k in t | w | ({song.lower()} if song else set())), key=lambda z: z[1], default=(None, 0))
            if not best[0] or best[1] < 2:
                continue
            tr = {'name': best[0], 'kind': 'unknown', 'why': 'written by %d creators' % best[1], 'conf': min(90, 25 * best[1]), 'by': 'count'}
        words = {z for z in re.findall(r'\w+', tr['name'].lower()) if len(z) > 2}
        tr['creators'] = len(set().union(*[by.get(z, set()) for z in words])) if words else 1
        x['trend'] = tr
        fk = tr['name'].lower()
        fk = next((k for k in fam if min(k, fk, key=len) not in TECH and len(k) >= 4 and len(fk) >= 4 and (k in fk or fk in k)), fk)  # 'imitadora funk' = 'imitadora funk velocity'
        f = fam.setdefault(fk, {'name': tr['name'], 'kind': tr['kind'], 'videos': [], 'authors': set(), 'likes': 0})
        f['videos'].append(x['vid'])
        f['authors'].add(x.get('author'))
        f['likes'] += x.get('likes') or 0
    out = [{'name': f['name'], 'kind': f['kind'], 'videos': f['videos'], 'creators': len(f['authors']), 'likes': f['likes']} for f in fam.values()]
    out.sort(key=lambda f: (-f['creators'], -f['likes']))
    print('TRENDS', [(f['name'], f['creators']) for f in out[:10]])
    return out[:20]


def scout(max_read=3):
    global STATE, CID
    rid = int(time.time() * 1000)
    STATE = {'kind': 'troie-result', 'id': rid, 'mode': 'scout', 'auto': True, 'name': '🤖 جولة بحث', 'status': 'working', 'step': 'download', 'started': int(time.time())}
    CID = None
    say()
    done_ids, old = set(), {}
    try:
        for p in range(1, 40):
            b = gh('GET', '/issues/%d/comments?per_page=100&page=%d' % (ISSUE, p))
            for c in b:
                try:
                    j = json.JSONDecoder().raw_decode(c['body'].strip())[0]
                except Exception:
                    continue
                if j.get('vid'):
                    done_ids.add(str(j['vid']))
                if j.get('mode') == 'scout':
                    for x in j.get('top') or []:
                        if x.get('vid') and str(x['vid']) not in old:
                            old[str(x['vid'])] = x
            if len(b) < 100:
                break
    except Exception as e:
        print('history', e)
    found = []
    from TikTokApi import TikTokApi
    logging.disable(logging.CRITICAL)

    async def collect():
        async with TikTokApi() as api:
            await api.create_sessions(num_sessions=1, sleep_after=3, executable_path=shutil.which('google-chrome'), override_browser_args=['--headless'])
            for tag in TAGS:
                n = 0
                try:
                    async for v in api.hashtag(name=tag).videos(count=30):
                        found.append((tag, v.as_dict))
                        n += 1
                except Exception as e:
                    print('TAG', tag, 'failed', str(e)[:120])
                print('TAG', tag, n)
                await asyncio.sleep(2)
    try:
        asyncio.run(collect())
    except Exception as e:
        print('collect failed', e)
    # door 2: TikTok /discover pages in a real browser (worked in troie-fresh), door 3: yt-dlp on the best tutorial creators
    links = {}

    async def discover():
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            br = await p.chromium.launch(executable_path=shutil.which('google-chrome'))
            pg = await br.new_page()
            for term in TERMS:
                try:
                    await pg.goto('https://www.tiktok.com/discover/' + term, wait_until='domcontentloaded', timeout=20000)
                    loc = pg.locator('a[href*="/video/"]')
                    await loc.first.wait_for(state='attached', timeout=8000)
                    rows = await loc.evaluate_all('els=>els.map(a=>[a.href,a.querySelector("img")?.alt||a.innerText||""])')
                except Exception as e:
                    print('DISCOVER', term, 'failed', type(e).__name__)
                    continue
                n = 0
                for u, alt in rows:
                    u = u.split('?')[0]
                    if re.fullmatch(r'https://www\.tiktok\.com/@[\w.-]+/video/\d+', u) and u not in links:
                        links[u] = ('discover:' + term, alt)
                        n += 1
                print('DISCOVER', term, len(rows), 'new', n)
            await br.close()
    try:
        asyncio.run(discover())
    except Exception as e:
        print('discover failed', e)
    for cr in CREATORS:
        try:
            r = subprocess.run(['yt-dlp', '--flat-playlist', '--playlist-end', '12', '-J', 'https://www.tiktok.com/@' + cr], capture_output=True, text=True, timeout=90)
            ents = (json.loads(r.stdout).get('entries') or []) if r.returncode == 0 else []
        except Exception as e:
            ents = []
            print('CREATOR', cr, 'failed', str(e)[:100])
        n = 0
        for e in ents:
            u = e.get('url') or e.get('webpage_url') or ''
            if '/video/' in u:
                links.setdefault(u.split('?')[0], ('creator:' + cr, e.get('title') or ''))
                n += 1
        print('CREATOR', cr, n)
    # cheap filters BEFORE asking for details: age from the video id, no template words
    pre = []
    for u, (src, alt) in links.items():
        vid = u.rsplit('/', 1)[-1]
        if vid in done_ids or BAD.search(alt or ''):
            continue
        days = (time.time() - (int(vid) >> 32)) / 86400
        if days <= 150:
            pre.append((days, u, src))
    pre.sort()
    print('PRE', len(links), 'links', len(pre), 'recent')
    for days, u, src in pre[:int(os.environ.get('TROIE_DETAILS') or 45)]:
        try:
            r = subprocess.run(['yt-dlp', '-J', '--no-warnings', u], capture_output=True, text=True, timeout=60)
            j = json.loads(r.stdout) if r.returncode == 0 else None
        except Exception:
            j = None
        if not j:
            continue
        desc = j.get('description') or ''
        found.append((src, {'id': j.get('id'), 'desc': desc, 'createTime': j.get('timestamp'),
                            'stats': {'diggCount': j.get('like_count'), 'playCount': j.get('view_count')},
                            'video': {'duration': j.get('duration')}, 'author': {'uniqueId': j.get('uploader') or u.split('/@')[1].split('/')[0]},
                            'music': {'id': j.get('track') or j.get('artist'), 'title': j.get('track')},
                            'textExtra': [{'hashtagName': t} for t in re.findall(r'#(\w+)', desc)]}))
    STATE['doors'] = {'tiktokapi': sum(1 for t, _ in found if not ':' in t), 'links': len(links), 'recent': len(pre)}
    now, cands = time.time(), {}
    for tag, d in found:
        vid = str(d.get('id') or '')
        if not vid or vid in done_ids:
            continue
        st = d.get('stats') or d.get('statsV2') or {}
        likes, views = int(st.get('diggCount') or 0), int(st.get('playCount') or 0)
        ct, dur, desc = int(d.get('createTime') or 0), int((d.get('video') or {}).get('duration') or 0), d.get('desc') or ''
        if likes < 1000 or (ct and now - ct > 150 * 86400) or not (15 <= dur <= 300) or BAD.search(desc):
            continue
        au = (d.get('author') or {}).get('uniqueId') or ''
        mu = d.get('music') or {}
        tags = [t.get('hashtagName') for t in (d.get('textExtra') or []) if t.get('hashtagName')]
        key = (au, dur, str(mu.get('id')))  # fingerprint: same creator + same length + same sound = the same video re-uploaded
        item = dict(vid=vid, url='https://www.tiktok.com/@%s/video/%s' % (au, vid), author=au, likes=likes, views=views,
                    days=round((now - ct) / 86400, 1) if ct else None, dur=dur, hashtags=tags[:8], music=mu.get('title'),
                    tutorial=bool(re.search(r'tuto|how to|شرح|explica|step', desc, re.I)), desc=desc[:140], tag=tag)
        if key in cands and cands[key]['likes'] >= likes:
            continue
        cands[key] = item
    kept = sorted(cands.values(), key=lambda x: (x['tutorial'], x['likes'] / max(1.0, x['days'] or 1.0)), reverse=True)
    say(found=len(found), kept=len(kept), step='naming')
    trends = name_trends(kept[:40], list(old.values()))
    say(found=len(found), kept=len(kept), top=kept[:40], trends=trends, status='done', step='done', ended=int(time.time()))
    print('SCOUT found', len(found), 'kept', len(kept))
    # never idle: after this round's new ones, the unread ones of older rounds (best likes per day first), tutorials only
    back = sorted((x for v, x in old.items() if v not in done_ids and v not in {k['vid'] for k in kept} and x.get('tutorial') and x.get('url')),
                  key=lambda x: (x.get('likes') or 0) / max(1.0, x.get('days') or 1.0), reverse=True)
    queue = [x for x in kept if x['tutorial']] + back + [x for x in kept if not x['tutorial']]
    print('QUEUE new', len(kept), 'older unread', len(back))
    for x in queue[:max_read]:
        name = (x.get('trend') or {}).get('name') or next((t for t in x['hashtags'] if t and t.lower() not in GENERIC), x['author'])
        try:
            read_one({'id': int(time.time() * 1000), 'url': x['url'], 'name': name, 'auto': True, 'vid': x['vid']})
        except SystemExit:
            pass
    try:
        backfill(5)
    except Exception as e:
        print('BACKFILL', e)


if REQ.get('mode') == 'scout':
    if not ISSUE:
        ISSUE = find_issue()
    if os.environ.get('TROIE_ONLY') == 'sheets':
        backfill(int(os.environ.get('TROIE_READ') or 2))
    else:
        scout(int(os.environ.get('TROIE_READ') or 2))
else:
    try:
        read_one(REQ)
    except SystemExit:
        pass
