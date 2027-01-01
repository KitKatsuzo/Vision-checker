"""Mision-Vision-Value（毎日の自動更新）の最新の「理念の言葉」と「言行照合の判定」を、このサイトの data/ に取り込む。
GitHub Actions（.github/workflows/sync-data.yml）から毎日動く。標準ライブラリだけで動く。
- 上場企業の理念の言葉（data/words.json）と、会社一覧（data/companies.json）の代表の言葉3つ・判定を入れ替える
- 最新データに言葉が無い会社は、今の言葉を残す（60字で切れた言葉だけは落とす）
- 取り込んだ量が急に減ったときは、読み込みの失敗とみなして何も変えない
- 前回の取り込みの後に、この data/ で直接直された会社（別の作業で手で直した会社）は上書きしない。
  前回取り込んだ中身の指紋を tools/sync_state.json に残し、今の中身と違えば手で直したとみなす
"""
import hashlib
import json
import os
import re
import sys
import urllib.request

MVV = os.environ.get('MVV_DATA', 'https://kitkatsuzo.github.io/Mision-Vision-Value/data/')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
FILES = ['words.json', 'companies.json', 'details.json', 'metrics.json', 'nonlisted.json', 'shokuba.txt']
CUT = re.compile(r'[。」）！!.?？』]$')


def get(name):
    if MVV.startswith('http'):
        with urllib.request.urlopen(MVV + name + '?t=' + os.urandom(4).hex(), timeout=120) as r:
            return json.loads(r.read().decode('utf-8'))
    return json.load(open(os.path.join(MVV, name), encoding='utf-8'))


def cut60(t):
    return len(t) == 60 and not CUT.search(t)


def fp(words, comp):
    """会社ごとの中身の指紋（言葉・代表の言葉・判定）。"""
    body = json.dumps([[w['t'], w['k'], w['th']] for w in words] + [comp.get('w'), comp.get('ck')], ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(body.encode()).hexdigest()[:12]


def main():
    meta, mwords, mrows = get('meta.json'), get('words.json'), {r['e']: r for r in get('companies.json')}
    wpath, cpath = os.path.join(DATA, 'words.json'), os.path.join(DATA, 'companies.json')
    old_words = json.load(open(wpath, encoding='utf-8'))
    comps = json.load(open(cpath, encoding='utf-8'))
    spath = os.path.join(ROOT, 'tools', 'sync_state.json')
    state = json.load(open(spath, encoding='utf-8')) if os.path.exists(spath) else {}
    cur_by = {}
    for w in old_words:
        cur_by.setdefault(w['e'], []).append(w)
    comp_by = {c['e']: c for c in comps}
    manual = {e for e, h in state.items() if e in comp_by and fp(cur_by.get(e, []), comp_by[e]) != h}
    listed = {c['e'] for c in comps}
    latest, kept = {}, {}
    for w in mwords:
        if w['e'] in listed and not cut60(w['t']):
            latest.setdefault(w['e'], []).append(w)
    for w in old_words:
        if not cut60(w['t']):
            kept.setdefault(w['e'], []).append(w)
    if sum(len(v) for v in latest.values()) < 0.7 * len(old_words):
        sys.exit(f'最新の言葉が少なすぎるので取り込みません（{sum(len(v) for v in latest.values())}件）')
    new_words = []
    for e in sorted(listed):
        src = cur_by.get(e, []) if e in manual else (latest.get(e) or kept.get(e) or [])
        for n, w in enumerate(src):
            new_words.append({'i': f'{e}-{n}', 'e': e, 't': w['t'], 'k': w['k'], 'th': w['th']})
    top = {}
    for w in new_words:
        top.setdefault(w['e'], []).append(w['t'])
    for c in comps:
        if c['e'] in manual:
            continue  # 手で直した会社は、代表の言葉も判定もそのまま
        c['w'] = top.get(c['e'], [])[:3]
        r = mrows.get(c['e'])
        if r and r.get('ck') is not None:
            c['ck'] = r['ck']
    new_by = {}
    for w in new_words:
        new_by.setdefault(w['e'], []).append(w)
    new_state = {c['e']: fp(new_by.get(c['e'], []), c) for c in comps}
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
    if manual:
        print(f'手で直された会社 {len(manual)}社は上書きしませんでした：', ' '.join(sorted(manual)[:20]))
    changed = False
    for path, obj in ((wpath, new_words), (cpath, comps)):
        txt = dump(obj)
        if open(path, encoding='utf-8').read() != txt:
            open(path, 'w', encoding='utf-8').write(txt)
            changed = True
    if dump(new_state) != dump(state):
        open(spath, 'w', encoding='utf-8').write(dump(new_state))
    if not changed:
        print('変更なし')
        return
    # 画面側：読み込むデータの版（キャッシュよけ）と、データの更新日
    ip = os.path.join(ROOT, 'index.html')
    s = open(ip, encoding='utf-8').read()
    ver = hashlib.sha1(b''.join(open(os.path.join(DATA, f), 'rb').read() for f in FILES)).hexdigest()[:10]
    s = re.sub(r"const DATA_VER='[0-9a-f]+';", f"const DATA_VER='{ver}';", s)
    day = meta.get('built', '')
    if re.fullmatch(r'\d{4}-\d\d-\d\d', day):
        s = re.sub(r'上場企業・理念の言葉は\d{4}-\d\d-\d\d、', f'上場企業・理念の言葉は{day}、', s)
        s = re.sub(r'`　データ更新：\d{4}-\d\d-\d\d（上場企業', f'`　データ更新：{day}（上場企業', s)
    open(ip, 'w', encoding='utf-8').write(s)
    print(f'取り込みました：言葉 {len(old_words)} → {len(new_words)}件／データ {day}／版 {ver}')


if __name__ == '__main__':
    main()
