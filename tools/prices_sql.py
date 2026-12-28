"""땡큐와인 회원 특가 → Supabase ty_prices 맞추는 SQL 만들기 (2026-11-30 도하: 특가는 로그인 회원만).
특가 숫자는 공개 저장소에 두지 않아요. 원본은 프로젝트 파일 땡큐와인/특가/prices.json
  {"price_date":"YYYY-MM-DD","prices":{"<wine_key>":{"ko":..,"price":..,"list_price":..,"assoc_price":..(선택, 도하가 따로 정한 준회원가)}}}
쓰는 법: python3 tools/prices_sql.py /mnt/project-files/땡큐와인/특가/prices.json > /tmp/ty_prices.sql
        → Supabase SQL Editor 에 붙여넣고 Run (표에 없는 와인은 지워요).
사이트(wines.json)엔 같은 와인에 special: true 와 정가(list_price)만 넣어요."""
import json, sys
d=json.load(open(sys.argv[1],encoding='utf-8'))
pd=d.get('price_date'); P=d['prices']
q=lambda s:"'"+str(s).replace("'","''")+"'"
vals=',\n'.join(f"({q(k)},{int(v['price'])},{int(v['list_price']) if v.get('list_price') else 'null'},{int(v['assoc_price']) if v.get('assoc_price') else 'null'},{q(pd) if pd else 'null'})" for k,v in sorted(P.items()))
out=['begin;',
     'delete from public.ty_prices where wine_key not in ('+','.join(q(k) for k in sorted(P))+');',
     'insert into public.ty_prices(wine_key,price,list_price,assoc_price,price_date) values\n'+vals+
     '\non conflict (wine_key) do update set price=excluded.price,list_price=excluded.list_price,assoc_price=excluded.assoc_price,price_date=excluded.price_date,updated_at=now();',
     'commit;',
     f'select count(*) as 특가_와인_수 from public.ty_prices;  -- {len(P)} 이어야 해요']
sys.stdout.write('\n'.join(out)+'\n')
