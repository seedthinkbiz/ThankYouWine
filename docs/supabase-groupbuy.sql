-- 땡큐와인 '모이면 할인' 예약 공동구매 (2026-12-04 도하, 12/5 '모이면 발주'에서 이름 바꿈)
-- 수입사 할인은 6병·12병 이상 같은 수량 조건이 많아서, 예약을 먼저 받고 목표 병 수가 모이면 할인가로 한 번에 발주해요. 결제는 받지 않고 예약(요청)만 받아요.
-- 코르크매치와 같은 Supabase 프로젝트(bgkignhdshaclcgxrsbp). supabase-thankyou.sql · supabase-prices.sql 다음에 실행해요.
-- Supabase 대시보드 → SQL Editor → New query 에 전부 붙여넣고 Run. 여러 번 실행해도 괜찮아요.
--
-- 원칙
--  · 손님 화면에는 와인별 예약 병 수와 사람 수만 보여요. 누가 예약했는지(이름·번호)는 관리자만 봐요.
--  · 두 표 모두 브라우저에서 직접 읽고 쓸 수 없어요(관리자 제외). 손님은 아래 함수로만 예약·변경·취소해요.
--  · 특가 숫자는 여기에 두지 않아요. 정가만 두고, 특가는 승인된 회원이 ty_prices 에서 읽어요(supabase-prices.sql).
--  · 로그인하지 않아도 예약할 수 있어요. 예약을 바꾸거나 취소하는 건 예약한 기기(비밀값)나 같은 로그인 계정만 할 수 있어요.

-- ① 모으는 와인(회차). 와인 이름·사진·정가는 열 때 사이트 와인 목록에서 복사해 둬요(와인 이름이 바뀌어도 그대로 보이게).
create table if not exists public.ty_gb (
  id text primary key check (id ~ '^[a-z0-9][a-z0-9-]{2,39}$'),            -- 주소에 쓰는 짧은 이름(/together/#g-…)
  wine_key text not null check (char_length(wine_key) <= 40),              -- 사이트 와인 키(w + md5 10자리). 특가는 이 키로 ty_prices 에서
  title text not null check (char_length(title) between 1 and 120),
  meta text not null default '' check (char_length(meta) <= 120),          -- 스타일 · 나라
  img text not null default '' check (char_length(img) <= 200),            -- 병 사진 경로(assets/wines/…)
  url text not null default '' check (char_length(url) <= 200),            -- 와인 페이지 경로(wines/…/)
  list_price int check (list_price between 0 and 100000000),               -- 정가(로그인 전에도 보이는 값)
  goal int not null default 12 check (goal between 2 and 600),             -- 이만큼 모이면 발주
  closes_on date,                                                          -- 예약 마감일(한국 날짜, 그날 밤까지). 비우면 마감 없음
  note text not null default '' check (char_length(note) <= 200),          -- 한 줄 안내
  eta text not null default '' check (char_length(eta) <= 80),             -- 입고 안내(예: 발주 후 일주일쯤)
  status text not null default 'draft' check (status in ('draft','open','ordered','arrived','closed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.ty_gb enable row level security;
revoke all on public.ty_gb from anon;
drop policy if exists ty_gb_admin on public.ty_gb;
create policy ty_gb_admin on public.ty_gb for all to authenticated
  using (public.is_admin()) with check (public.is_admin());

create or replace function public.ty_gb_touch()
returns trigger language plpgsql as $$
begin new.updated_at := now(); return new; end $$;
drop trigger if exists ty_gb_touch on public.ty_gb;
create trigger ty_gb_touch before update on public.ty_gb for each row execute function public.ty_gb_touch();

-- ② 예약. 가격·결제 칸은 없어요. 전화번호는 숫자만(관리자가 카톡으로 받은 예약을 직접 넣을 때는 비워도 돼요).
create table if not exists public.ty_gb_rsv (
  id bigint generated always as identity primary key,
  gb_id text not null references public.ty_gb(id) on delete cascade,
  name text not null check (char_length(name) between 1 and 40),
  phone text not null default '' check (phone = '' or phone ~ '^01[0-9]{8,9}$'),
  qty int not null check (qty between 1 and 99),
  note text not null default '' check (char_length(note) <= 300),
  user_id uuid references auth.users(id) on delete set null,               -- 로그인한 채 예약했으면 그 회원
  secret uuid not null default gen_random_uuid(),                          -- 예약한 기기만 아는 값(변경·취소용)
  by_admin boolean not null default false,                                 -- 관리자가 직접 넣은 예약(카톡·전화로 받은 것)
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  cancelled_at timestamptz                                                 -- 취소한 예약은 지우지 않고 표시만(병 수에는 안 들어가요)
);
create unique index if not exists ty_gb_rsv_phone on public.ty_gb_rsv(gb_id, phone) where phone <> '';   -- 한 와인에 번호 하나당 예약 하나
create index if not exists ty_gb_rsv_gb on public.ty_gb_rsv(gb_id);
alter table public.ty_gb_rsv enable row level security;
revoke all on public.ty_gb_rsv from anon;
drop policy if exists ty_gb_rsv_admin on public.ty_gb_rsv;
create policy ty_gb_rsv_admin on public.ty_gb_rsv for all to authenticated
  using (public.is_admin()) with check (public.is_admin());

-- ③ 손님 화면 목록: 지금 모으는 와인과 예약 병 수·사람 수. 준비 중(draft)·끝난(closed) 것은 안 나와요.
--    마감일이 2주 넘게 지난 것, 발주·입고 표시한 지 30일 지난 것도 자동으로 빠져요.
--    special 은 회원 특가가 등록돼 있는지만 알려 줘요(있다/없다만, 숫자는 여기서 나가지 않아요).
--    (결과 모양이 바뀌면 drop 이 필요해서 먼저 지워요)
drop function if exists public.ty_gb_list();
create function public.ty_gb_list()
returns table(id text, wine_key text, title text, meta text, img text, url text, list_price int, goal int,
              closes_on date, note text, eta text, status text, reserved int, people int, open boolean, special boolean)
language sql stable security definer set search_path = public as $$
  with t as (select (now() at time zone 'Asia/Seoul')::date as today)
  select g.id, g.wine_key, g.title, g.meta, g.img, g.url, g.list_price, g.goal, g.closes_on, g.note, g.eta, g.status,
         coalesce(r.q, 0)::int, coalesce(r.n, 0)::int,
         (g.status = 'open' and (g.closes_on is null or g.closes_on >= t.today)),
         exists (select 1 from public.ty_prices p where p.wine_key = g.wine_key)
  from public.ty_gb g cross join t
  left join (select gb_id, sum(qty) q, count(*) n from public.ty_gb_rsv where cancelled_at is null group by gb_id) r on r.gb_id = g.id
  where (g.status = 'open' and (g.closes_on is null or g.closes_on >= t.today - 14))
     or (g.status in ('ordered','arrived') and g.updated_at > now() - interval '30 days')
  order by (g.status <> 'open'), (g.closes_on is not null and g.closes_on < t.today), g.closes_on nulls last, g.created_at desc;
$$;
grant execute on function public.ty_gb_list() to anon, authenticated;

-- ④ 예약하기·병 수 바꾸기. 돌려주는 값: ok, kind(new|change), total(지금까지 병 수), before(이 예약 전 병 수), goal, people, secret …
--    같은 번호로 이미 예약이 있으면, 예약한 기기(secret)나 같은 로그인 계정일 때만 바꿔 줘요. 아니면 'dup'.
create or replace function public.ty_gb_reserve(p_gb text, p_name text, p_phone text, p_qty int, p_note text default '', p_secret uuid default null)
returns jsonb language plpgsql security definer set search_path = public as $$
declare
  g public.ty_gb%rowtype;
  r public.ty_gb_rsv%rowtype;
  v_phone text := regexp_replace(coalesce(p_phone, ''), '\D', '', 'g');
  v_name text := btrim(regexp_replace(coalesce(p_name, ''), '\s+', ' ', 'g'));
  v_note text := left(btrim(coalesce(p_note, '')), 300);
  v_uid uuid := auth.uid();
  v_before int; v_total int; v_people int; v_prev int; v_recent int;
  v_kind text := 'new';
begin
  select * into g from public.ty_gb where id = p_gb;
  if not found or g.status <> 'open'
     or (g.closes_on is not null and g.closes_on < (now() at time zone 'Asia/Seoul')::date) then
    return jsonb_build_object('ok', false, 'reason', 'closed');
  end if;
  if char_length(v_name) < 1 or char_length(v_name) > 40 then return jsonb_build_object('ok', false, 'reason', 'name'); end if;
  if v_phone !~ '^01[0-9]{8,9}$' then return jsonb_build_object('ok', false, 'reason', 'phone'); end if;
  if p_qty is null or p_qty < 1 or p_qty > 24 then return jsonb_build_object('ok', false, 'reason', 'qty'); end if;

  select coalesce(sum(qty), 0) into v_before from public.ty_gb_rsv where gb_id = g.id and cancelled_at is null;

  select * into r from public.ty_gb_rsv where gb_id = g.id and phone = v_phone for update;
  if found then
    if r.cancelled_at is null then
      -- 본인 확인. user_id 가 비어 있으면(익명 예약) 비교 결과가 null 이 되므로 꼭 coalesce 로 false 처리해요.
      if not coalesce((p_secret is not null and r.secret = p_secret)
                      or (v_uid is not null and r.user_id is not null and r.user_id = v_uid), false) then
        return jsonb_build_object('ok', false, 'reason', 'dup');
      end if;
      v_prev := r.qty; v_kind := 'change';
      update public.ty_gb_rsv set name = v_name, qty = p_qty, note = v_note, user_id = coalesce(v_uid, user_id), updated_at = now()
        where id = r.id returning * into r;
    else   -- 취소했던 번호가 다시 예약: 새 예약으로
      update public.ty_gb_rsv set name = v_name, qty = p_qty, note = v_note, user_id = v_uid, secret = gen_random_uuid(),
          by_admin = false, cancelled_at = null, created_at = now(), updated_at = now()
        where id = r.id returning * into r;
    end if;
  else
    -- 장난 예약으로 표가 불어나지 않게: 한 와인에 10분 동안 새 예약 60건까지, 합계는 목표의 10배(최소 120병)까지
    select count(*) into v_recent from public.ty_gb_rsv where gb_id = g.id and created_at > now() - interval '10 minutes';
    if v_recent >= 60 or v_before + p_qty > greatest(g.goal * 10, 120) then
      return jsonb_build_object('ok', false, 'reason', 'busy');
    end if;
    begin
      insert into public.ty_gb_rsv(gb_id, name, phone, qty, note, user_id)
        values (g.id, v_name, v_phone, p_qty, v_note, v_uid) returning * into r;
    exception when unique_violation then
      return jsonb_build_object('ok', false, 'reason', 'dup');
    end;
  end if;

  select coalesce(sum(qty), 0), count(*) into v_total, v_people from public.ty_gb_rsv where gb_id = g.id and cancelled_at is null;
  return jsonb_build_object('ok', true, 'kind', v_kind, 'gb', g.id, 'title', g.title, 'wine_key', g.wine_key, 'goal', g.goal,
    'name', r.name, 'qty', r.qty, 'prev', v_prev, 'before', v_before, 'total', v_total, 'people', v_people, 'secret', r.secret);
end $$;
revoke all on function public.ty_gb_reserve(text, text, text, int, text, uuid) from public;
grant execute on function public.ty_gb_reserve(text, text, text, int, text, uuid) to anon, authenticated;

-- ⑤ 예약 취소: 발주 전(모으는 중)에만, 예약한 기기(secret)나 같은 로그인 계정만.
create or replace function public.ty_gb_cancel(p_gb text, p_secret uuid default null)
returns jsonb language plpgsql security definer set search_path = public as $$
declare
  g public.ty_gb%rowtype;
  r public.ty_gb_rsv%rowtype;
  v_uid uuid := auth.uid();
  v_total int; v_people int;
begin
  select * into g from public.ty_gb where id = p_gb;
  if not found then return jsonb_build_object('ok', false, 'reason', 'none'); end if;
  select * into r from public.ty_gb_rsv
    where gb_id = g.id and cancelled_at is null
      and coalesce((p_secret is not null and secret = p_secret)
                   or (v_uid is not null and user_id is not null and user_id = v_uid), false)
    order by id limit 1 for update;
  if not found then return jsonb_build_object('ok', false, 'reason', 'none'); end if;
  if g.status <> 'open' then return jsonb_build_object('ok', false, 'reason', 'ordered'); end if;
  update public.ty_gb_rsv set cancelled_at = now(), updated_at = now() where id = r.id;
  select coalesce(sum(qty), 0), count(*) into v_total, v_people from public.ty_gb_rsv where gb_id = g.id and cancelled_at is null;
  return jsonb_build_object('ok', true, 'gb', g.id, 'title', g.title, 'goal', g.goal,
    'name', r.name, 'phone', r.phone, 'qty', r.qty, 'total', v_total, 'people', v_people);
end $$;
revoke all on function public.ty_gb_cancel(text, uuid) from public;
grant execute on function public.ty_gb_cancel(text, uuid) to anon, authenticated;

-- ⑥ 내 예약: 이 기기가 가진 비밀값이나 로그인 계정으로 한 예약만 돌려줘요(화면에 '내 예약 N병' 표시, 바꿀 때 이름·번호·남긴 말 미리 채우기).
--    (결과 모양이 바뀌면 drop 이 필요해서 먼저 지워요)
drop function if exists public.ty_gb_mine(uuid[]);
create function public.ty_gb_mine(p_secrets uuid[] default null)
returns table(gb_id text, qty int, name text, phone text, note text, secret uuid)
language sql stable security definer set search_path = public as $$
  select r.gb_id, r.qty, r.name, r.phone, r.note, r.secret
  from public.ty_gb_rsv r
  where r.cancelled_at is null
    and coalesce(r.secret = any(coalesce(p_secrets, '{}'::uuid[]))
                 or (auth.uid() is not null and r.user_id is not null and r.user_id = auth.uid()), false);
$$;
revoke all on function public.ty_gb_mine(uuid[]) from public;
grant execute on function public.ty_gb_mine(uuid[]) to anon, authenticated;
