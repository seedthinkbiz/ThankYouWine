"""땡큐와인 '모이면 할인' 회차를 한 번에 여는 SQL 만들기 (2026-12-05 도하: 6병·12병 발주 조건 할인이 올라오면 바로 목록을 만들고 알림).
수입사 행사(6병 이상, 12병 이상 같은 수량 조건)를 홈피 와인 목록에 올린 뒤에 써요. 와인 이름·사진·정가는 관리자 화면(/admin/ 4번)과
똑같이, 빌드된 admin/index.html 의 와인 색인에서 가져와요. 특가 숫자는 다루지 않아요(회원 특가는 ty_prices 에 따로 올려요).

쓰는 법 (저장소 맨 위에서, python3 tools/build.py 를 돌린 뒤):
  python3 tools/together_sql.py --goal 6 --until 2026-12-16 "로맹 트리보" > gb_open.sql
  python3 tools/together_sql.py --goal 12 --until 2026-12-29 --note "수입사 12월 할인, 12병이 모여야 받을 수 있어요" "베르비니 모스카토" w1a2b3c4d5e >> gb_open.sql
  → 나온 SQL 을 Supabase SQL Editor 에 붙여넣고 Run. 여러 번 실행해도 겹치지 않아요(이미 모으는 중·준비 중인 와인은 건너뛰어요).
찾는 말은 와인 이름의 일부(띄어쓰기·대소문자 무시)나 와인 키(w + 10자리)예요. 한 낱말에 여러 와인이 걸리면 모두 열어요.
고른 와인은 화면(표준 오류)에 보여 주니, 붙여넣기 전에 맞는지 확인해요.
옵션: --goal 목표 병 수(기본 12) · --until 예약 마감일 YYYY-MM-DD(없으면 마감 없음) · --note 한 줄 안내 · --eta 입고 안내 · --draft 준비만 해 두기(손님 화면에 안 보임)"""
import argparse, datetime, hashlib, json, os, re, sys

ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALPHA='abcdefghijkmnpqrstuvwxyz23456789'   # 관리자 화면이 만드는 이름과 같은 글자(헷갈리는 l·o·0·1 없음)

def wine_index():
    fn=os.path.join(ROOT,'admin','index.html')
    m=re.search(r'<script type="application/json" id="gb-wine-index">(.*?)</script>',open(fn,encoding='utf-8').read(),re.S)
    if not m: sys.exit('admin/index.html 에서 와인 색인을 찾지 못했어요. python3 tools/build.py 를 먼저 돌려 주세요.')
    return json.loads(m.group(1).replace('<\\/','</'))
norm=lambda s:re.sub(r'\s+','',str(s or '')).lower()
q=lambda s:"'"+str(s).replace("'","''")+"'"
def kst_today(): return (datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=9)).date()

def main(argv=None):
    ap=argparse.ArgumentParser(description="'모이면 할인' 회차를 한 번에 여는 SQL 만들기")
    ap.add_argument('terms',nargs='+',help='와인 이름의 일부 또는 와인 키(w + 10자리)')
    ap.add_argument('--goal',type=int,default=12); ap.add_argument('--until',default='')
    ap.add_argument('--note',default=''); ap.add_argument('--eta',default=''); ap.add_argument('--draft',action='store_true')
    a=ap.parse_args(argv)
    today=kst_today()
    if not 2<=a.goal<=600: sys.exit('목표 병 수는 2병부터 600병 사이로 적어 주세요.')
    if a.until:
        try: until=datetime.date.fromisoformat(a.until)
        except ValueError: sys.exit('마감일은 YYYY-MM-DD 로 적어 주세요.')
        if until<today: sys.exit('마감일은 오늘이나 그 뒤 날짜로 적어 주세요.')
    if len(a.note)>200: sys.exit('한 줄 안내는 200자까지예요.')
    if len(a.eta)>80: sys.exit('입고 안내는 80자까지예요.')
    idx=wine_index()
    picked=[]
    for t in a.terms:
        if re.fullmatch(r'w[0-9a-f]{10}',t): hit=[t] if t in idx else []
        else: hit=[k for k,w in idx.items() if norm(t) and norm(t) in norm(w.get('k'))]
        hit=[k for k in hit if not idx[k].get('d')]   # 수입사 단종 와인은 빼요(관리자 화면과 같아요)
        if not hit: sys.exit(f"'{t}' 에 맞는 와인이 홈피 와인 목록에 없어요. 먼저 와인 목록에 올리고 빌드해 주세요.")
        picked+=[k for k in hit if k not in picked]
    day=today.strftime('%y%m%d'); status='draft' if a.draft else 'open'
    rows=[]; ids=[]
    for k in picked:
        w=idx[k]
        h=hashlib.md5((k+day).encode()).digest()
        gid=day+'-'+''.join(ALPHA[b%32] for b in h[:4])   # 같은 날 같은 와인은 같은 이름 → 다시 실행해도 겹치지 않아요
        ids.append(gid)
        meta=' · '.join(x for x in (w.get('s'),w.get('c')) if x)
        lp=int(w.get('l') or 0)
        rows.append('  ('+', '.join([q(gid),q(k),q(str(w['k'])[:120]),q(meta[:120]),q(str(w.get('i') or '')[:200]),q(str(w.get('u') or '')[:200]),
            (str(lp)+'::int') if lp else 'null::int',str(a.goal)+'::int',(q(a.until)+'::date') if a.until else 'null::date',q(a.note),q(a.eta),q(status)])+')')
        sys.stderr.write(f"  {gid}  {w['k']}  ({meta}, 정가 {lp:,}원{'' if w.get('x') else ', 회원 특가 없음: 손님 화면엔 가격은 확인 연락 때 알려 드려요로 보여요'})\n")
    sys.stderr.write(f"→ {len(rows)}종, 목표 {a.goal}병, 마감 {a.until or '없음'}, {'준비만' if a.draft else '손님 화면에 바로 열기'}\n")
    cols='id, wine_key, title, meta, img, url, list_price, goal, closes_on, note, eta, status'
    out=[f"-- 모이면 할인: 회차 {len(rows)}종 한 번에 열기 (tools/together_sql.py, {today.isoformat()})",
         '-- 이미 모으는 중(open)이거나 준비 중(draft)인 와인은 건너뛰어요. 여러 번 실행해도 겹치지 않아요.',
         f'insert into public.ty_gb ({cols})',
         f'select {", ".join("v."+c for c in cols.split(", "))} from (values',
         ',\n'.join(rows),
         f') as v({cols})',
         "where not exists (select 1 from public.ty_gb g where g.wine_key = v.wine_key and g.status in ('open','draft'))",
         'on conflict (id) do nothing;',
         '-- 확인: 방금 연 회차와, 회원 특가가 올라가 있는지(없으면 손님 화면에 가격 대신 안내 문구가 보여요)',
         'select g.id, g.title, g.goal, g.closes_on, g.status, exists (select 1 from public.ty_prices p where p.wine_key = g.wine_key) as "회원 특가 있음"',
         'from public.ty_gb g where g.id in ('+', '.join(q(i) for i in ids)+') order by g.title;']
    sys.stdout.write('\n'.join(out)+'\n')

if __name__=='__main__': main()
