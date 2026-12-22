"""May the automatic search run now? (Dec 22 2026: each round wakes the next one, GitHub's own clock skipped most hours.)
Prints go=true/false for the workflow. Stop / start: the owner's newest comment {"kind":"troie-control","auto":"off"|"on"} (button on the Troie page;
the repo is public, so only the owner's comments count). At most MAX rounds in 24 h, and GAP minutes between two starts."""
import json, os, sys, time, urllib.request

REPO, OWNER = os.environ['GITHUB_REPOSITORY'], os.environ['GITHUB_REPOSITORY_OWNER']
MAX, GAP = int(os.environ.get('TROIE_MAX') or 12), int(os.environ.get('TROIE_GAP') or 60)


def get(path):
    r = urllib.request.Request('https://api.github.com/repos/' + REPO + path, headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'})
    return json.load(urllib.request.urlopen(r, timeout=30))


def decide(comments, now, manual=False):
    auto, starts = 'on', []
    for c in comments:
        try:
            j = json.JSONDecoder().raw_decode(c['body'].strip())[0]
        except Exception:
            continue
        if not isinstance(j, dict):
            continue
        if j.get('kind') == 'troie-control' and c['user']['login'] == OWNER:
            auto = j.get('auto') or 'on'
        if j.get('kind') == 'troie-result' and j.get('mode') == 'scout' and j.get('started'):
            starts.append(j['started'])
    day = [t for t in starts if now - t < 86400]
    if auto == 'off':
        return False, 'stopped by the owner'
    if len(day) >= MAX:
        return False, '%d rounds in 24 h' % len(day)
    if not manual and starts and now - max(starts) < GAP * 60:
        return False, 'last round %d min ago' % ((now - max(starts)) / 60)
    return True, '%d rounds in 24 h' % len(day)


if __name__ == '__main__':
    n = next(i['number'] for i in get('/issues?state=all&per_page=100&creator=' + OWNER) if i['title'] == 'Troie · recettes' and not i.get('pull_request'))
    cs, p = [], 1
    while True:
        b = get('/issues/%d/comments?per_page=100&page=%d' % (n, p))
        cs += b
        if len(b) < 100:
            break
        p += 1
    go, why = decide(cs, time.time(), 'manual' in sys.argv)
    print('GATE', go, why)
    with open(os.environ.get('GITHUB_OUTPUT') or os.devnull, 'a') as f:
        f.write('go=%s\nstopped=%s\n' % (str(go).lower(), str(why.startswith('stopped')).lower()))
