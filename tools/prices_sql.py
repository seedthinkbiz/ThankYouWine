"""땡큐와인 특가 → Supabase ty_prices 맞추는 SQL 만들기 (2026-11-30 도하: 특가는 로그인 회원만).
쓰는 법: 루트에서  python3 tools/prices_sql.py > /tmp/ty_prices.sql  → Supabase SQL Editor 에 붙여넣고 Run.
wines.json 에 price 가 있는 와인만 넣고, 가격이 빠진 와인은 표에서 지워요."""
import json, os, sys, hashlib
HERE=os.path.dirname(os.path.abspath(__file__))
d=json.load(open(os.path.join(HERE,'wines.json'),encoding='utf-8'))
key=lambda ko:'w'+hashlib.md5(ko.encode('utf-8')).hexdigest()[:10]   # build.py wine_key 와 같은 규칙
pd=d.get('price_date')
rows=[(key(w['ko']),int(w['price']),int(w['list_price']) if w.get('list_price') else None,w['ko']) for w in d['wines'] if w.get('price')]
q=lambda s:"'"+str(s).replace("'","''")+"'"
out=['begin;']
out.append('delete from public.ty_prices where wine_key not in ('+','.join(q(r[0]) for r in rows)+');' if rows else 'delete from public.ty_prices;')
for k,p,lp,ko in rows:
    out.append(f"insert into public.ty_prices(wine_key,price,list_price,price_date,updated_at) values ({q(k)},{p},{'null' if lp is None else lp},{q(pd) if pd else 'null'},now())"
               f" on conflict (wine_key) do update set price=excluded.price,list_price=excluded.list_price,price_date=excluded.price_date,updated_at=now(); -- {ko.replace(chr(10),' ')}")
out.append('commit;')
out.append(f'select count(*) as 특가_와인_수 from public.ty_prices;  -- {len(rows)} 이어야 해요')
sys.stdout.write('\n'.join(out)+'\n')
