-- 땡큐와인 주문 쿠폰 (2026-12-23 도하)
-- 첫 쿠폰: 나인톡 소식 받는 분·구매 이력 있는 분께 드리는 10% 할인 쿠폰. 5만원 이상 주문할 때, 할인은 최대 5만원, 2027-01-31까지.
-- 코르크매치와 같은 Supabase 프로젝트(bgkignhdshaclcgxrsbp). supabase-thankyou.sql 다음에 실행해요(is_admin 필요).
-- Supabase 대시보드 → SQL Editor → New query 에 전부 붙여넣고 Run. 여러 번 실행해도 괜찮아요.
--
-- 원칙
--  · 사이트는 결제를 받지 않아요. 쿠폰은 장바구니 주문 요청에 붙어 가고, 도하가 확인 연락 때 최종 금액에서 빼 드려요.
--  · 쿠폰 코드는 하나(나인톡 단체 발송용)이고, 휴대폰 번호 하나당 한 번만 써요.
--  · 두 표 모두 브라우저에서 직접 읽고 쓸 수 없어요(관리자 제외). 손님은 아래 함수로 확인만 하고, 사용 기록은 주문 요청 서버(api/submit.js)가 남겨요.

-- ① 쿠폰
create table if not exists public.ty_coupons (
  code text primary key check (code ~ '^[A-Z0-9]{4,20}$'),                  -- 대문자·숫자만(손님이 소문자로 써도 대문자로 바꿔서 찾아요)
  title text not null check (char_length(title) between 1 and 60),
  pct int not null check (pct between 1 and 90),                            -- 할인율(%)
  max_off int not null default 0 check (max_off between 0 and 10000000),    -- 할인 최대 금액(0이면 제한 없음)
  min_total int not null default 0 check (min_total between 0 and 100000000), -- 이 금액 이상 주문할 때만
  starts_on date,                                                           -- 한국 날짜. 비우면 바로
  ends_on date not null,                                                    -- 한국 날짜, 그날 밤까지
  per_phone int not null default 1 check (per_phone between 1 and 99),      -- 번호 하나당 쓸 수 있는 횟수
  active boolean not null default true,
  note text not null default '' check (char_length(note) <= 200),           -- 누구에게 드린 쿠폰인지 메모(관리자만 봐요)
  exclude_keys text[] not null default '{}',                                -- 쿠폰을 안 쓰는 와인(사이트 와인 키). 할인 뒤 마진이 15% 밑으로 가는 와인
  created_at timestamptz not null default now()
);
alter table public.ty_coupons add column if not exists exclude_keys text[] not null default '{}';
alter table public.ty_coupons enable row level security;
revoke all on public.ty_coupons from anon;
drop policy if exists ty_coupons_admin on public.ty_coupons;
create policy ty_coupons_admin on public.ty_coupons for all to authenticated
  using (public.is_admin()) with check (public.is_admin());

-- ② 사용 기록(주문 요청 1건 = 1줄). 주문이 취소되면 관리자 화면에서 '되돌리기' → 그 번호로 다시 쓸 수 있어요.
create table if not exists public.ty_coupon_uses (
  id bigint generated always as identity primary key,
  code text not null references public.ty_coupons(code) on delete cascade,
  phone text not null check (phone ~ '^01[0-9]{8,9}$'),
  name text not null default '' check (char_length(name) <= 40),
  wines text not null default '' check (char_length(wines) <= 2000),
  member_total int,                                                         -- 승인 회원이면 그때 계산한 회원 특가 합계(비회원은 비어 있어요)
  discount int,                                                             -- 그 합계로 계산한 할인 금액
  user_id uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  cancelled_at timestamptz
);
create index if not exists ty_coupon_uses_code_phone on public.ty_coupon_uses(code, phone);
alter table public.ty_coupon_uses enable row level security;
revoke all on public.ty_coupon_uses from anon;
drop policy if exists ty_coupon_uses_admin on public.ty_coupon_uses;
create policy ty_coupon_uses_admin on public.ty_coupon_uses for all to authenticated
  using (public.is_admin()) with check (public.is_admin());

-- ③ 확인: 장바구니 '적용' 버튼과 주문 요청 서버가 불러요. 번호를 주면 그 번호로 이미 썼는지도 봐요.
--    돌려주는 값: {ok:true, code,title,pct,max_off,min_total,ends_on} 또는 {ok:false, reason:'none'|'early'|'expired'|'used'}
create or replace function public.ty_coupon_check(p_code text, p_phone text default '')
returns jsonb language plpgsql stable security definer set search_path = public as $$
declare
  c public.ty_coupons;
  today date := (now() at time zone 'Asia/Seoul')::date;
  ph text := regexp_replace(coalesce(p_phone, ''), '\D', '', 'g');
  n int;
begin
  select * into c from public.ty_coupons where code = upper(regexp_replace(coalesce(p_code, ''), '\s', '', 'g')) and active;
  if not found then return jsonb_build_object('ok', false, 'reason', 'none'); end if;
  if c.starts_on is not null and today < c.starts_on then return jsonb_build_object('ok', false, 'reason', 'early'); end if;
  if today > c.ends_on then return jsonb_build_object('ok', false, 'reason', 'expired', 'ends_on', c.ends_on); end if;
  if ph <> '' then
    select count(*) into n from public.ty_coupon_uses u where u.code = c.code and u.phone = ph and u.cancelled_at is null;
    if n >= c.per_phone then return jsonb_build_object('ok', false, 'reason', 'used'); end if;
  end if;
  return jsonb_build_object('ok', true, 'code', c.code, 'title', c.title, 'pct', c.pct, 'max_off', c.max_off,
                            'min_total', c.min_total, 'ends_on', c.ends_on, 'exclude', to_jsonb(c.exclude_keys));
end $$;
revoke all on function public.ty_coupon_check(text, text) from public;
grant execute on function public.ty_coupon_check(text, text) to anon, authenticated;

-- ④ 사용 기록 남기기: 주문 요청이 도하에게 전달된 뒤 서버(api/submit.js)가 불러요.
--    같은 번호로 횟수를 넘으면 기록하지 않고 {ok:false, reason:'used'}.
create or replace function public.ty_coupon_use(p_code text, p_phone text, p_name text, p_wines text,
                                                p_member_total int default null, p_discount int default null)
returns jsonb language plpgsql volatile security definer set search_path = public as $$
declare
  chk jsonb;
  ph text := regexp_replace(coalesce(p_phone, ''), '\D', '', 'g');
  cd text := upper(regexp_replace(coalesce(p_code, ''), '\s', '', 'g'));
  new_id bigint;
begin
  if ph !~ '^01[0-9]{8,9}$' then return jsonb_build_object('ok', false, 'reason', 'phone'); end if;
  perform pg_advisory_xact_lock(hashtext('ty_coupon:' || cd || ':' || ph));   -- 같은 번호로 동시에 두 번 눌러도 한 번만
  chk := public.ty_coupon_check(cd, ph);
  if not (chk->>'ok')::boolean then return chk; end if;
  insert into public.ty_coupon_uses(code, phone, name, wines, member_total, discount, user_id)
  values (cd, ph, left(coalesce(p_name, ''), 40), left(coalesce(p_wines, ''), 2000), p_member_total, p_discount, auth.uid())
  returning id into new_id;
  return jsonb_build_object('ok', true, 'id', new_id);
end $$;
revoke all on function public.ty_coupon_use(text, text, text, text, int, int) from public;
grant execute on function public.ty_coupon_use(text, text, text, text, int, int) to anon, authenticated;

-- ⑤ 첫 쿠폰(12/23 도하): 10% 할인, 최대 5만원, 5만원 이상 주문, 2027-01-31까지, 번호당 1번
--    제외 9종: 쿠폰을 쓰면 마진이 15% 밑으로 가는 와인(12/23 장부 원가 기준 계산)
--    디디에 아미오 끌로 드 라 로쉬 GC · 포지오 레 볼피 로마 로쏘 · 프리시전 네비게이터 까쇼 · 클라우디 베이 펠로루스 · 텍스트북 까쇼
--    샤또 보빌라쥬 · 테라스 가우다 리아스 바이샤스 · 클라우디 베이 SB · 샹동 브뤼 야라 밸리
insert into public.ty_coupons(code, title, pct, max_off, min_total, ends_on, per_phone, note, exclude_keys)
values ('THANKYOU10', '땡큐와인 감사 쿠폰 10%', 10, 50000, 50000, '2027-01-31', 1, '나인톡 소식 받는 분 · 구매 이력 있는 분께 (2026-12-23 도하)',
        array['we34f1ae2a7','w8ef45148ed','w39d6eb9b6f','w019133d43e','w78cd239d0d','w1f0d998e63','w9b60526489','w907729c01a','w189c094ac2'])
on conflict (code) do update set exclude_keys = excluded.exclude_keys;
