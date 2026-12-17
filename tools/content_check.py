#!/usr/bin/env python3
"""올리기 전 자동 검증 (12/10 도하 '다 해봐').

build.py 로 사이트를 만든 뒤 돌려요. 문제가 있으면 목록을 보여 주고 1로 끝나요.
  1) 와인 카드의 블로그 연결: 연결된 글 페이지가 실제로 있는지, 글 제목에 그 와인 이름이 들어가는지
  2) 블로그 글의 네이버 원문 링크: 땡큐와인 블로그(middaynight109)만 (솔직한기록·도사장 등 다른 블로그 X)
  3) 블로그 글 본문에 가격(…원, …만 원)이 새어 나왔는지. '10만원대' 같은 가격대 표현, 참가비, posts_meta 의 keep_price 글은 예외
사용: python tools/content_check.py        (경고까지 보려면 -v)
"""
import json, os, re, sys, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWN_BLOG = 'middaynight109'
VERBOSE = '-v' in sys.argv

def read(p):
    with open(p, encoding='utf-8') as f: return f.read()

def text_of(page):
    m = re.search(r'<main[^>]*>(.*?)</main>', page, re.S)
    body = m.group(1) if m else page
    body = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', body, flags=re.S)
    return html.unescape(re.sub(r'<[^>]+>', ' ', body))

def norm(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())

PRICE = re.compile(r'(?<![\d.])(\d{1,3}(?:,\d{3})+|\d{4,})\s*원|(?<![\d.])\d+(?:\.\d+)?\s*만\s*원(?!\s*대)|₩\s*\d')

def main():
    errors, warns = [], []
    meta = json.load(open(os.path.join(ROOT, 'tools/posts_meta.json'), encoding='utf-8'))
    keep_slugs = {v.get('slug') for k, v in meta.items() if isinstance(v, dict) and v.get('keep_price')}

    # 1) 와인 카드 → 블로그 글
    wines = json.load(open(os.path.join(ROOT, 'tools/wines.json'), encoding='utf-8'))['wines']
    titles = {}
    for w in wines:
        post = (w.get('post') or '').strip()
        if not post: continue
        if post.startswith('http'):
            if OWN_BLOG not in post:
                errors.append(f"[카드 링크] {w['ko']}: 땡큐와인 블로그가 아닌 글에 연결됨 → {post}")
            continue
        fn = os.path.join(ROOT, post.strip('/'), 'index.html')
        if not os.path.exists(fn):
            errors.append(f"[카드 링크] {w['ko']}: 연결된 글 페이지가 없음 → {post}")
            continue
        if fn not in titles:
            titles[fn] = norm(text_of(read(fn)))
        t = titles[fn]
        # 와인 이름에서 뜻 있는 조각(2글자 이상) 하나라도 글 본문에 있으면 맞는 글로 봄
        parts = [norm(x) for x in re.split(r'[\s·,()/]+', w['ko']) if len(norm(x)) >= 2]
        if t and parts and not any(p in t for p in parts):
            warns.append(f"[카드↔글 이름] {w['ko']}: 글 본문에 와인 이름이 안 보임 → {post}")

    # 2)·3) 블로그 글 페이지
    pdir = os.path.join(ROOT, 'posts')
    for slug in sorted(os.listdir(pdir)):
        fn = os.path.join(pdir, slug, 'index.html')
        if not os.path.exists(fn): continue
        page = read(fn)
        for blog_id in set(re.findall(r'blog\.naver\.com/(?:PostView\.naver\?blogId=)?([A-Za-z0-9_-]+)', page)):
            if blog_id not in (OWN_BLOG, 'PostView'):
                errors.append(f"[다른 블로그 링크] posts/{slug}/: blog.naver.com/{blog_id}")
        if slug in keep_slugs: continue
        body = text_of(page)
        # 참가비(행사·강의)는 블로그 가격 금지의 예외(도하 규칙)
        hits = sorted({m.group(0) for m in PRICE.finditer(body) if '참가비' not in body[max(0, m.start()-80):m.start()]})
        if hits:
            errors.append(f"[가격 노출] posts/{slug}/: {', '.join(hits[:5])}")

    for e in errors: print('X', e)
    if VERBOSE or not errors:
        for w in warns: print('!', w)
    print(f"검사 끝: 문제 {len(errors)}건, 확인 권장 {len(warns)}건")
    sys.exit(1 if errors else 0)

if __name__ == '__main__':
    main()
