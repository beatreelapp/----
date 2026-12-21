"""Troie chat (Dec 21 2026): the page https://beatreelapp.github.io/troie/ posts a comment
{"kind":"troie-request","id":...,"url":"<TikTok tutorial>","name":"<trend name>"} in the issue 'Troie · recettes'.
This script answers in the same issue with ONE comment {"kind":"troie-result",...} that it edits while it works:
download -> CapCut screen check (his rule: no CapCut editor inside the video = refused) -> voice (Whisper) -> screen (OCR) -> recipe.
No Gemini. Every failure is answered in red with the reason (never silence)."""
import os, json, re, time, glob, shutil, asyncio, logging, subprocess, urllib.request, traceback

REPO = os.environ['GITHUB_REPOSITORY']
TOKEN = os.environ['GH_TOKEN']
EV = json.load(open(os.environ['GITHUB_EVENT_PATH']))
ISSUE = EV['issue']['number']
REQ = json.JSONDecoder().raw_decode(EV['comment']['body'].strip())[0]  # only the JSON (a footer may follow)
RID = REQ.get('id')
STEPS = ['received', 'download', 'gate', 'voice', 'screen', 'done']
STATE = {'kind': 'troie-result', 'id': RID, 'name': REQ.get('name', ''), 'url': REQ.get('url', ''), 'status': 'working', 'step': 'received', 'started': int(time.time())}
CID = None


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
    say(screen=rows[:150], numbers=nums[:120], status='done', step='done', ended=int(time.time()))
    print('DONE', len(voice), 'voice parts,', len(rows), 'screen moments')
except SystemExit:
    raise
except Exception as e:
    traceback.print_exc()
    fail('خطأ غير متوقع: ' + str(e)[:200])
