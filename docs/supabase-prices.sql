-- 땡큐와인 특가: 로그인한 회원에게만 보여요 (2026-11-30 도하)
-- 사이트 HTML·구조화 데이터·llms.txt 에는 특가 숫자가 없어요. 로그인한 사람의 브라우저만 이 표를 읽어 화면에 채워요.
-- Supabase 대시보드 → SQL Editor → New query 에 붙여넣고 Run. 여러 번 실행해도 괜찮아요.
-- 값 넣기: python3 tools/prices_sql.py <프로젝트 파일 땡큐와인/특가/prices.json> > 붙여넣을.sql (특가 숫자는 공개 저장소에 두지 않아요)
create table if not exists public.ty_prices (
  wine_key text primary key check (char_length(wine_key) <= 40),   -- 사이트 와인 키(w + md5 10자리)
  price int not null check (price between 0 and 100000000),         -- 땡큐와인 특가(원)
  list_price int check (list_price between 0 and 100000000),        -- 정가(원)
  price_date date,
  updated_at timestamptz not null default now()
);
alter table public.ty_prices enable row level security;
revoke all on public.ty_prices from anon;
drop policy if exists ty_prices_member_read on public.ty_prices;
-- 2026-11-30 도하: 장부 구매 기록이 확인돼 관리자가 연결(승인)한 회원(ty_links)만 읽기
create policy ty_prices_member_read on public.ty_prices for select to authenticated
  using (exists (select 1 from public.ty_links l where l.user_id = auth.uid()) or public.is_admin());
drop policy if exists ty_prices_admin on public.ty_prices;
create policy ty_prices_admin on public.ty_prices for all to authenticated
  using (public.is_admin()) with check (public.is_admin());

-- 준회원가 (2026-12-27 도하): 가입은 했지만 구매 기록이 아직 확인 안 된(ty_links 없음) 회원을 '준회원'으로 보고,
-- 회원 특가에 10%를 더한 값(천원 단위 올림, 정가보다 높으면 정가)을 보여 줘요. 회원 특가 원본은 이 함수 밖으로 나가지 않아요.
-- 휴대폰 번호까지 남겨 가입을 마친 사람만(ty_profiles.phone). 한 번에 와인 200개까지.
-- 와인별로 도하가 준회원가를 따로 정하면 assoc_price 에 넣어요(예: 12/28 볼레 두 종 52,000). 비어 있으면 위 계산식.
alter table public.ty_prices add column if not exists assoc_price int check (assoc_price between 0 and 100000000);
create or replace function public.ty_assoc_prices(p_keys text[])
returns table (wine_key text, price int, list_price int)
language sql stable security definer set search_path = public as $$
  select p.wine_key,
         case when p.assoc_price is not null then p.assoc_price
              when coalesce(p.list_price, 0) > 0
              then least(p.list_price, (ceil(p.price * 1.1 / 1000.0) * 1000)::int)
              else (ceil(p.price * 1.1 / 1000.0) * 1000)::int end,
         p.list_price
  from public.ty_prices p
  where auth.uid() is not null
    and p.wine_key = any (p_keys[1:200])
    and exists (select 1 from public.ty_profiles f where f.id = auth.uid() and f.phone <> '');
$$;
revoke all on function public.ty_assoc_prices(text[]) from public, anon;
grant execute on function public.ty_assoc_prices(text[]) to authenticated;
