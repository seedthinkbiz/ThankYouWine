# -*- coding: utf-8 -*-
"""땡큐와인 네이버 블로그(middaynight109)에 새로 발행된 글만 사이트 글 원고(posts_raw)로 가져오기.

- 로그인 없이 공개 글 목록·본문만 읽어요(네이버 계정에는 손대지 않음).
- posts_raw/index.json에 이미 있는 글(숨김 글 포함)은 건너뛰고, 없는 글만 맨 앞에 끼워 넣어요.
  홈페이지 전용 글(native)은 그대로 둬요. index.json의 줄바꿈(CRLF)도 그대로 유지해요.
- 홈페이지 전용 글과 제목이 같은 네이버 글이면 새로 만들지 않고, 그 글 맨 아래에 네이버 원문 링크(naverUrl)만 붙여요.
- 사진은 posts_raw/img/에 받고, build.py가 assets/posts/로 줄여서 옮겨요.

사용: python tools/import_naver_new.py   (새 글이 있으면 끝에 'NEW=<개수>' 출력, 없으면 NEW=0)
GitHub Actions(.github/workflows/naver-import.yml)가 3시간마다 돌리고, 새 글이 있으면 build.py → main에 커밋해요.
"""
import os, sys, re, json, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = sys.argv[:1] + ['middaynight109']
import scrape_naver as sn  # noqa: E402  (BLOG=middaynight109, OUT=posts_raw)

OUT = sn.OUT
IDX = os.path.join(OUT, 'index.json')
MAX_NEW = int(os.environ.get('NAVER_IMPORT_MAX', '40'))


def norm(t):
    t = str(t or '').split('｜')[0].split('|')[0]
    t = re.sub(r'\s*:\s*네이버 블로그\s*$', '', t)
    return re.sub(r'[\s\W_]+', '', t).lower()


def main():
    raw = open(IDX, 'rb').read().decode('utf-8')
    crlf = '\r\n' in raw
    idx = json.loads(raw)
    have = {str(p['logNo']) for p in idx['posts']}

    natives = {}
    for p in idx['posts']:
        fn = os.path.join(OUT, p['logNo'] + '.json')
        if not str(p['logNo']).isdigit() and os.path.exists(fn):
            d = json.load(open(fn, encoding='utf-8'))
            if d.get('native'):
                natives[norm(d.get('title') or p.get('title'))] = (fn, d)

    listed = sn.list_posts()
    if not listed:
        print('네이버 글 목록을 못 읽었어요. 다음에 다시 해요.'); print('NEW=0'); return
    fresh = [p for p in listed if p['logNo'] not in have][:MAX_NEW]
    print(f'네이버 글 {len(listed)}편 중 사이트에 없는 글 {len(fresh)}편')

    added, linked, fails = [], [], []
    for p in reversed(fresh):  # 오래된 글부터 → 최신 글이 맨 앞
        nat = natives.get(norm(p['title']))
        if nat:
            fn, d = nat
            if not d.get('naverUrl'):
                d['naverUrl'] = f"https://blog.naver.com/{sn.BLOG}/{p['logNo']}"
                with open(fn, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=1)
                linked.append(p['logNo'])
            print('홈페이지 전용 글과 같은 글 → 원문 링크만 붙임:', p['title'][:40])
            have.add(p['logNo'])
            continue
        d = sn.fetch_post(p['logNo'])
        if not d or not d['blocks']:
            fails.append(p['logNo']); print('실패', p['logNo'], p['title'][:40]); continue
        if not re.match(r'\s*\d{4}\.', p['addDate'] or ''):   # '3시간 전'처럼 오늘 글은 오늘 날짜로
            p['addDate'] = time.strftime('%Y. %-m. %-d.', time.gmtime(time.time() + 9 * 3600))
        if d.get('date') and not re.match(r'\s*\d{4}\.', d['date']): d['date'] = ''
        d['listTitle'] = p['title']; d['addDate'] = p['addDate']; d['categoryNo'] = p['categoryNo']
        sn.download_images(d)
        with open(os.path.join(OUT, p['logNo'] + '.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        nimg = sum(1 for b in d['blocks'] if b['type'] == 'img')
        idx['posts'].insert(0, {'logNo': d['logNo'], 'title': d.get('title') or p['title'], 'date': d.get('date') or p['addDate'],
                                'category': d.get('category', ''), 'categoryNo': p['categoryNo'], 'blocks': len(d['blocks']), 'images': nimg})
        added.append(d['logNo'])
        print('추가', d['logNo'], (d.get('title') or p['title'])[:50], f'({nimg}장)')
        time.sleep(0.6)

    if added:
        idx['count'] = len(idx['posts'])
        out = json.dumps(idx, ensure_ascii=False, indent=1) + ('\n' if raw.endswith('\n') else '')
        if crlf: out = out.replace('\r\n', '\n').replace('\n', '\r\n')
        with open(IDX, 'wb') as f: f.write(out.encode('utf-8'))
    print(f'추가 {len(added)}편, 원문 링크만 {len(linked)}편, 실패 {len(fails)}편 {fails}')
    print(f'NEW={len(added) + len(linked)}')


if __name__ == '__main__':
    main()
