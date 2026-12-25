-- 땡큐와인 주간 뉴스레터(메일) 받는 사람 목록 (2026-12-22 도하: "일주일에 한 번 발송, 가입할 때 받을지 체크, 홈페이지에 이메일 등록 칸")
-- 코르크매치와 같은 Supabase 프로젝트(bgkignhdshaclcgxrsbp), supabase-thankyou.sql 다음에 실행해요.
-- SQL Editor → New query 에 전부 붙여넣고 Run. 여러 번 실행해도 괜찮아요.
--
-- 원칙
--  · 로그인 없이 이메일만으로 받을 수 있어요(홈 화면·/newsletter/). 회원은 가입할 때·내 정보에서 켜고 꺼요.
--  · 저장되는 건 이메일, 수신 동의 시각, 어디서 신청했는지, (회원이면) 회원 계정뿐이에요.
--  · 받는 사람 목록은 관리자만 봐요. 손님 브라우저는 '받기'·'그만 받기'·'내 상태 묻기' 함수만 써요.
--  · 메일마다 그 사람만의 수신거부 주소(token)가 들어가요. 누르면 바로 목록에서 지워져요(로그인 필요 없음).

create table if not exists public.ty_newsletter (
  email text primary key check (char_length(email) <= 200 and email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  token uuid not null default gen_random_uuid() unique,
  user_id uuid references auth.users(id) on delete set null,
  source text not null default '' check (char_length(source) <= 30),
  agreed_at timestamptz not null default now(),
  unsub_at timestamptz,
  updated_at timestamptz not null default now()
);
create index if not exists ty_newsletter_user on public.ty_newsletter(user_id);
alter table public.ty_newsletter enable row level security;
drop policy if exists ty_newsletter_admin on public.ty_newsletter;
create policy ty_newsletter_admin on public.ty_newsletter for all to authenticated
  using (public.is_admin()) with check (public.is_admin());

-- 받기(다시 받기 포함). 로그인한 상태면 회원 계정도 같이 적어요.
create or replace function public.ty_nl_subscribe(p_email text, p_source text default '')
returns boolean language plpgsql security definer set search_path = public as $$
declare e text := lower(trim(coalesce(p_email,'')));
begin
  if char_length(e) > 200 or e !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then return false; end if;
  insert into public.ty_newsletter(email, user_id, source)
  values (e, auth.uid(), left(coalesce(p_source,''), 30))
  on conflict (email) do update set
    agreed_at = case when ty_newsletter.unsub_at is not null then now() else ty_newsletter.agreed_at end,
    unsub_at = null,
    user_id = coalesce(auth.uid(), ty_newsletter.user_id),
    source = case when ty_newsletter.source = '' then excluded.source else ty_newsletter.source end,
    updated_at = now();
  return true;
end $$;
grant execute on function public.ty_nl_subscribe(text, text) to anon, authenticated;

-- 메일 속 수신거부 링크: 목록에서 지우고, 지운 이메일을 가려서 돌려줘요(예: ho***@gmail.com). 이미 지워졌으면 null.
create or replace function public.ty_nl_unsubscribe(p_token uuid)
returns text language plpgsql security definer set search_path = public as $$
declare e text;
begin
  delete from public.ty_newsletter where token = p_token returning email into e;
  if e is null then return null; end if;
  return left(split_part(e,'@',1), 2) || '***@' || split_part(e,'@',2);
end $$;
grant execute on function public.ty_nl_unsubscribe(uuid) to anon, authenticated;

-- 로그인한 회원: 내 뉴스레터 상태(회원 계정으로 받거나, 로그인 이메일과 같은 이메일)
create or replace function public.ty_nl_mine()
returns table(email text, subscribed boolean, agreed_at timestamptz)
language sql stable security definer set search_path = public as $$
  select n.email, n.unsub_at is null, n.agreed_at from public.ty_newsletter n
   where auth.uid() is not null
     and (n.user_id = auth.uid() or n.email = lower(coalesce(auth.jwt() ->> 'email', '')))
   order by (n.unsub_at is null) desc, n.updated_at desc;
$$;
grant execute on function public.ty_nl_mine() to authenticated;

-- 로그인한 회원: 그만 받기(내 계정에 묶인 것과 로그인 이메일 모두 지워요)
create or replace function public.ty_nl_stop_mine()
returns void language sql security definer set search_path = public as $$
  delete from public.ty_newsletter
   where auth.uid() is not null
     and (user_id = auth.uid() or email = lower(coalesce(auth.jwt() ->> 'email', '')));
$$;
grant execute on function public.ty_nl_stop_mine() to authenticated;

-- 보낸 기록(관리자만)
create table if not exists public.ty_nl_log (
  id bigint generated always as identity primary key,
  subject text not null check (char_length(subject) <= 200),
  test boolean not null default false,
  sent int not null default 0,
  failed int not null default 0,
  sent_at timestamptz not null default now(),
  sent_by uuid default auth.uid()
);
alter table public.ty_nl_log enable row level security;
drop policy if exists ty_nl_log_admin on public.ty_nl_log;
create policy ty_nl_log_admin on public.ty_nl_log for all to authenticated
  using (public.is_admin()) with check (public.is_admin());
