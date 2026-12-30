# -*- coding: utf-8 -*-
"""땡큐와인 정적 사이트 생성기.
python3 tools/build.py            → 저장소 루트(사이트 폴더)에 HTML 생성 (Vercel이 그대로 배포)
python3 tools/build.py --preview  → tools/preview/ 에 아티팩트 미리보기용 HTML 생성
문구·주소·영업시간은 아래 SITE 블록만 고치고 다시 실행하면 돼요."""
import collections
import os, json, datetime, re as _re, shutil
from urllib.parse import quote

HERE=os.path.dirname(os.path.abspath(__file__))   # tools/
SITEDIR=os.path.dirname(HERE)                   # 저장소 루트 = 사이트 폴더
ROOT=SITEDIR
TODAY=datetime.date(2026,11,3)
PRIVACY_DATE=datetime.date(2026,12,22)    # 개인정보처리방침 내용을 바꿀 때만 고쳐요(11/24 회원 '내 와인', 11/26 앱 알림, 12/5 모이면 할인 예약, 12/22 뉴스레터 추가)

# ───────────────── 여기만 고치면 돼요 ─────────────────
SITE=dict(
  name='땡큐와인', en='THANK YOU WINE',
  base='https://thankyouwine.com',                   # 11/25 도메인 연결(옛 thankyouwine.vercel.app 은 vercel.json 에서 이 주소로 넘김)
  phone='010-8078-7493',
  email='info@thankyouwine.com',
  address='서울 성동구 성덕정길 109 2층',
  hours='',                                          # 예: '화~일 12:00~21:00 · 월요일 휴무'  (비워 두면 안 보임)
  naver_place='',                                    # 네이버 플레이스 링크 (비워 두면 주소 검색 링크로 대신)
  kakao='',                                          # 카카오톡 채널 링크 pf.kakao.com/... (비워 두면 '번호로 친구 추가' 안내)
  blog='https://blog.naver.com/middaynight109',
  insta='https://www.instagram.com/thankyouwine/',
  insta_id='thankyouwine',
  corkmatch='https://corkmatch.com/',
  owner='한낮의밤', ceo='이도하', regno='482-11-01565', mailorder='제2024-서울성동-0327호',
)
# 회원 '내 와인'(로그인·산 와인 모아 보기·별점). Supabase 설정(docs/members.md)을 마친 뒤 True 로 두면 메뉴에 '내 와인'이 보여요.
MEMBERS_OPEN=True
SUPABASE_REGION='미국'  # 회원 저장 서버(Supabase) 국가. 코르크매치 build.py 와 같은 값으로(대시보드 → Project Settings → General → Region)
# ──────────────────────────────────────────────────

BASE=SITE['base']
PHONE=SITE['phone']
MAP_NAVER=SITE['naver_place'] or 'https://map.naver.com/p/search/'+quote(SITE['address'])
MAP_KAKAO='https://map.kakao.com/?q='+quote(SITE['address'])

import hashlib as _hl
def _asset_v():
    h=_hl.md5()
    for f in ('site.css','site.js','app.js','members.js','together.js','gb-admin.js','push-admin.js','coupon-admin.js','nl-admin.js','giftset.js','yeokyung.js','winemap.js'):   # members.js 도 넣어야 고친 게 바로 보여요(11/30)
        try: h.update(open(os.path.join(SITEDIR,'assets',f),'rb').read())
        except OSError: pass
    return h.hexdigest()[:8]
ASSET_V=_asset_v()   # 캐시 무효화용(css/js 바뀌면 값이 바뀜)
GLASS_SVG='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 2.5h10.8l-.7 6.6a4.7 4.7 0 0 1-9.4 0L6.6 2.5z" fill="#7a1f33"/><path d="M12 13.8v5.6M8.2 20.6h7.6" stroke="#7a1f33" stroke-width="1.9" stroke-linecap="round"/></svg>'
# 하트 와인잔 마크(로고_1116/AC세트/ac.html의 #heart 심볼과 동일)
HEART_PATHS=('<path d="M75 118 C 30 88 14 62 22 38 C 30 14 62 12 75 36 C 88 12 120 14 128 38 C 136 62 120 88 75 118 Z" fill="none" stroke="#7A1F33" stroke-width="7" stroke-linejoin="round"/>'
             '<path d="M30 64 C 50 70 100 70 120 64 C 112 82 96 98 75 112 C 54 98 38 82 30 64 Z" fill="#7A1F33"/>'
             '<line x1="75" y1="118" x2="75" y2="170" stroke="#1a1a1a" stroke-width="6"/>'
             '<line x1="48" y1="174" x2="102" y2="174" stroke="#1a1a1a" stroke-width="6" stroke-linecap="round"/>')
HEART_SVG='<svg class="mark" viewBox="10 8 130 172" aria-hidden="true">'+HEART_PATHS+'</svg>'
# 찜 하트: 카드마다 path를 반복하지 않고 머리글의 심볼 하나를 씀(12/25 페이지 용량 줄이기)
SAVE_HEART='<svg viewBox="10 8 130 120" aria-hidden="true"><use href="#hz"/></svg>'
HEART_SYMBOL='<svg width="0" height="0" style="position:absolute" aria-hidden="true"><symbol id="hz" viewBox="10 8 130 120"><path d="M75 118 C 30 88 14 62 22 38 C 30 14 62 12 75 36 C 88 12 120 14 128 38 C 136 62 120 88 75 118 Z"/></symbol></svg>'
WORDMARK='<span class="wordmark"><span class="en">THANK YOU WINE</span><span class="ko">땡큐와인</span></span>'
# 검색엔진 소유 확인 태그 (구글 서치콘솔 2026-11-19; 네이버 서치어드바이저는 등록 시 추가)
VERIFY_META=['<meta name="google-site-verification" content="AcdmXdyKv493Pcbqy103hmzLdd3vwIC6El_rb6pzydE">']
GOOGLE_VERIFY_FILE='google14be0bc5848b85b8.html'
CART_SVG='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h2.2l2.1 10.2a1.6 1.6 0 0 0 1.6 1.3h8.4a1.6 1.6 0 0 0 1.6-1.2L20.6 8H6.1" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9.5" cy="19.6" r="1.5" fill="currentColor"/><circle cx="17" cy="19.6" r="1.5" fill="currentColor"/></svg>'
MENU_SVG='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>'

PAGES={
 'index':     dict(path='',           title='땡큐와인 · 성수동 와인 토탈 서비스, 모임·행사 와인과 기업 선물', desc='성수동의 와인 토탈 서비스 땡큐와인. 집에서 마실 한 병부터 송년회 와인, 거래처 명절 선물까지 인원과 예산에 맞춰 골라 드려요. 와인잔 대여, 와인 강의·시음회.'),
 'gathering': dict(path='gathering/', title='모임·행사 와인 견적 · 땡큐와인', desc='송년회, 동호회, 회사 모임 와인. 인원과 예산에 맞춘 구성, 와인잔 대여와 배송·수거까지. 견적을 요청하세요.'),
 'gift':      dict(path='gift/',      title='기업·명절 선물 와인 · 땡큐와인', desc='거래처 명절 선물, 임직원 선물, 감사 인사 한 병. 보르도 5대 샤토부터 데일리 와인까지 예산에 맞춰 고르고 세금계산서를 발행해 드려요.'),
 'wines':     dict(path='wines/',     title='와인 목록 · 땡큐와인이 소개하고 판매한 와인 찾기', desc='땡큐와인에서 지금 만날 수 있는 와인과 지금까지 소개·판매한 와인 목록. 이름·나라·스타일로 찾고, 와인별 가격도 확인하세요.'),
 'winemap':   dict(path='wines/map/', date='2026-12-17', title='와인 지도 · 땡큐와인 와인은 어디서 왔을까 | 땡큐와인', desc='땡큐와인이 소개하고 판매한 와인을 산지 지도로 봐요. 프랑스 부르고뉴·보르도부터 칠레·호주·뉴질랜드까지, 핀을 누르면 그 지역 와인이 나와요.'),
 'giftset':   dict(path='giftset/',   date='2026-12-11', title='2027 설·연말연초 와인 선물세트 예약 · 땡큐와인', desc='땡큐와인이 엄선한 설·연말연초 와인 선물세트 27종. 오버추어·보카스텔부터 2병 세트까지 선물 케이스에 담아 드려요. 세트와 수량을 예약하면 견적을 보내 드리고, 매장 픽업이나 택배로 받으실 수 있어요.'),
 'yeokyung':  dict(path='yeokyung/',  date='2026-12-16', title='여경협 송년회 와인 특가 · 땡큐와인', desc='12월 15일 한국여성경제인협회 서울지회 송년회에서 함께 마신 와인과 논알콜 칵테일을 모아서 주문할 수 있게 열었어요.'),
 'together':  dict(path='together/',  date='2026-12-05', title='모이면 할인 · 6병·12병이 모이면 할인받는 와인 예약 | 땡큐와인', desc='좋은 할인은 6병, 12병처럼 정해진 병 수 이상을 주문해야 받을 수 있는 경우가 많아요. 땡큐와인이 예약을 먼저 받고 목표 병 수가 모이면 할인가로 한 번에 발주해요. 와인별로 지금까지 모인 병 수를 보고 예약하세요. 예약할 때는 결제하지 않아요.'),
 'taste':     dict(path='taste/',     title='와인 심리테스트 · 나와 닮은 와인 유형 찾기 | 땡큐와인', desc='둘 중 하나만 고르는 8가지 질문으로 알아보는 나의 와인 유형. 결과에 맞춰 땡큐와인이 엄선한 추천 와인 3병을 알려 드려요.'),
 'delivery':  dict(path='delivery/', date='2026-12-30', title='배송 안내 · 와인 택배·퀵은 매장 결제 후에 | 땡큐와인', desc='와인 같은 주류는 국세청 주류 통신판매 규정으로 방문 없는 비대면 판매가 막혀 있어요. 매장에 오셔서 결제하시면 퀵이나 택배로 보내 드려요. 논알콜 와인은 방문 없이 택배 가능.'),
 'shop':      dict(path='shop/',      title='매장 안내 · 땡큐와인', desc='서울 성동구 성덕정길 109 2층. 매장 픽업, 멤버 시음회·모임 안내.'),
 'about':     dict(path='about/',     title='소개 · 땡큐와인과 와인 컨설턴트 이도하', desc='땡큐와인은 모임·행사·기업 선물 와인부터 와인 강의·시음회까지 맡는 성수동의 와인 토탈 서비스예요. 운영하는 와인 컨설턴트 이도하 소개.'),
 'blog':      dict(path='blog/',      title='블로그 · 땡큐와인', desc='땡큐와인의 와인 소개·와인 이야기·모임·선물 글을 사이트에서 읽어요. 글마다 한 줄 요약부터.'),
 'occasions': dict(path='occasions/', title='상황별 와인 고르기 · 송년회·거래처 선물·고기·해산물 와인 | 땡큐와인', desc='회사 송년회 몇 병, 거래처 명절 선물 예산, 고기 굽는 날 레드, 해산물 화이트, 생빈티지 선물까지. 땡큐와인의 와인 컨설턴트가 상황별 고르는 기준을 정리했어요.'),
 'faq':       dict(path='faq/',       title='자주 묻는 질문 · 땡큐와인', desc='가격, 모임 와인 병 수, 와인잔 대여, 세금계산서, 멤버에 대해 자주 묻는 질문.'),
 'ebook':     dict(path='ebook/',     date='2026-12-13', title='와인 컨설턴트의 그림 와인 수업 · 53쪽 PDF 전자책 | 땡큐와인', desc='포도, 양조, 품종 16가지, 와인 지도, 맛보는 법, 라벨 읽기와 페어링까지 손그림으로 한 쪽에 하나씩. 한식과 와인, 3만 원 이하 와인 찾기 부록까지 담은 53쪽 PDF 전자책, 12,900원.'),
 'privacy':   dict(path='privacy/',   title='개인정보처리방침 · 땡큐와인', desc='땡큐와인 개인정보처리방침'),
 'login':     dict(path='login/',     title='로그인 · 땡큐와인', desc='카카오·구글로 로그인하고 내가 산 와인을 모아 보세요.'),
 'me':        dict(path='me/',        title='내 와인 · 땡큐와인', desc='땡큐와인에서 산 와인을 모아 보고 별점과 한 줄 메모를 남겨요.'),
 'cart':      dict(path='cart/',      title='장바구니 · 땡큐와인', desc='담아 둔 와인을 한 번에 주문 요청해요. 확인 연락 후 계좌이체 또는 매장 결제, 매장 픽업이나 퀵으로 받아요.'),
 'admin':     dict(path='admin/',     title='회원 연결 · 땡큐와인', desc='관리자 전용'),
 'newsletter':dict(path='newsletter/', date='2026-12-22', title='땡큐와인 뉴스레터 · 매주 한 번 새 와인·특가·행사 소식', desc='매주 한 번, 땡큐와인에 새로 들어온 와인과 회원 특가, 시음회·모임 소식을 메일로 보내 드려요. 이메일만 적으면 되고 언제든 수신거부할 수 있어요.'),
 'app':       dict(path='app/',       title='땡큐와인 앱 받기 · 특가·신규 입고 알림', desc='앱스토어 없이 땡큐와인을 휴대폰 홈 화면에 추가하고, 알림을 켜 두면 특가와 새로 들어온 와인 소식을 먼저 받아요. 무료, 로그인 없이 돼요.'),
 '404':       dict(path='404.html',   title='페이지를 찾을 수 없어요 · 땡큐와인', desc='땡큐와인'),
}

MEMBER_PAGES=('login','me','admin','cart')   # 검색에 안 나오고 사이트맵·llms.txt 에도 안 넣어요
PAGE_OG={'yeokyung':dict(image=BASE+'/assets/yeokyung/og.jpg')}   # 페이지 전용 공유 썸네일(12/16 도하 '여경협 썸네일')
HIDDEN_PAGES=('yeokyung','together')   # 링크로만 들어오는 행사 페이지: 검색·사이트맵·llms.txt 에 안 넣어요(회원 스크립트는 안 붙임)
NOINDEX_PAGES=MEMBER_PAGES+HIDDEN_PAGES
def rel_for(path):
    return '../'*path.count('/')

ORG_ID=BASE+'/#org'; PERSON_ID=BASE+'/about/#person'; SITE_ID=BASE+'/#website'
KNOWS=["와인","와인 추천","모임 와인","송년회 와인","기업 선물 와인","명절 선물 와인","샴페인","부르고뉴 와인","보르도 와인","나파밸리 와인","와인 페어링","와인잔 대여"]

def ld_org():
    same=[SITE['blog'],SITE['insta']]+([SITE['naver_place']] if SITE['naver_place'] else [])
    return {"@context":"https://schema.org","@type":["LiquorStore","LocalBusiness"],"@id":ORG_ID,"name":"땡큐와인","alternateName":["Thank You Wine"],
      "url":BASE+'/',"logo":BASE+'/assets/logo.png',"image":[BASE+'/assets/og.png?v=20261225',BASE+'/assets/logo.png'],
      "description":"서울 성수동의 와인 토탈 서비스. 모임·행사 와인과 기업·명절 선물 와인을 인원과 예산에 맞춰 구성하고, 와인잔 대여와 와인 강의·시음회까지 해 드려요. 와인 컨설턴트 이도하가 운영해요.",
      "telephone":"+82-"+PHONE[1:],"email":SITE['email'],"priceRange":"₩₩",
      "address":{"@type":"PostalAddress","streetAddress":"성덕정길 109 2층","addressLocality":"성동구","addressRegion":"서울","addressCountry":"KR"},
      "areaServed":{"@type":"City","name":"서울"},"founder":{"@id":PERSON_ID},"knowsAbout":KNOWS,"sameAs":same,
      "makesOffer":[{"@type":"Offer","itemOffered":{"@type":"Service","name":"모임·행사 와인 구성과 견적","url":BASE+'/gathering/',"description":"인원과 예산에 맞춘 와인 구성, 와인잔 대여, 행사장 배송과 수거"}},
                    {"@type":"Offer","itemOffered":{"@type":"Service","name":"기업·명절 선물 와인","url":BASE+'/gift/',"description":"거래처·임직원 선물 와인 선정과 포장, 예산에 맞춘 제안"}},
                    {"@type":"Offer","itemOffered":{"@type":"Service","name":"신규 오픈 매장 와인리스트 컨설팅","url":BASE+'/about/#consulting',"description":"와인샵·와인바·식당을 여는 매장의 와인리스트 구성, 판매가 표, 메뉴판, 직원용 와인 설명 카드"}}]}
def ld_website():
    return {"@context":"https://schema.org","@type":"WebSite","@id":SITE_ID,"url":BASE+'/',"name":"땡큐와인","alternateName":"Thank You Wine","inLanguage":"ko-KR","publisher":{"@id":ORG_ID}}
def ld_person():
    return {"@context":"https://schema.org","@type":"Person","@id":PERSON_ID,"name":"이도하","alternateName":"Doha Lee","jobTitle":"와인 컨설턴트","url":BASE+'/about/',"image":BASE+'/assets/img/doha.webp',
      "description":"성수동의 와인 토탈 서비스 땡큐와인을 운영하는 와인 컨설턴트. 모임·행사·기업 선물 와인 구성과 견적, 와인 매너·와인 인문학 강의와 시음회 진행, 와인 수입사 선샤인와인 운영.",
      "worksFor":{"@id":ORG_ID},"knowsAbout":KNOWS,"sameAs":[SITE['blog'],SITE['insta'],SITE['corkmatch']]}
def ld_faq(items):
    return {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in items]}
def ld_breadcrumb(items):
    return {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i+1,"name":n,"item":u} for i,(n,u) in enumerate(items)]}
def ld_service(name,path,desc,stype):
    return {"@context":"https://schema.org","@type":"Service","@id":BASE+'/'+path+'#service',"name":name,"serviceType":stype,"url":BASE+'/'+path,"description":desc,
            "provider":{"@id":ORG_ID},"areaServed":{"@type":"City","name":"서울"},"availableChannel":{"@type":"ServiceChannel","serviceUrl":BASE+'/'+path,"servicePhone":{"@type":"ContactPoint","telephone":PHONE,"contactType":"상담"}}}
def ld_page(key):
    """모임·선물·매장·소개·FAQ 페이지 구조화 데이터 (AI 검색이 '누가 무엇을 하는지'를 바로 읽도록)."""
    p=PAGES.get(key); 
    if not p or key in ('index','404','privacy'): return None
    bc=ld_breadcrumb([('홈',BASE+'/'),(p['title'].split(' · ')[0],BASE+'/'+p['path'])])
    if key=='gathering':
        return [ld_service('모임·행사 와인 구성과 견적','gathering/',p['desc'],'모임·행사 와인 케이터링'),ld_faq(FAQ_GATHERING),bc]
    if key=='gift':
        return [ld_service('기업·명절 선물 와인','gift/',p['desc'],'기업 선물 와인'),ld_faq(FAQ_GIFT),bc]
    if key=='shop':
        return [ld_org(),bc]
    if key=='together':
        return [ld_faq(FAQ_TOGETHER),bc]
    if key=='delivery':
        return [ld_faq(FAQ_DELIVERY),bc]
    if key=='giftset':
        return [ld_giftset(),ld_faq(FAQ_GIFTSET),bc]
    if key=='ebook':
        return [{"@context":"https://schema.org","@type":"Book","name":"와인 컨설턴트의 그림 와인 수업","bookFormat":"https://schema.org/EBook","numberOfPages":53,"inLanguage":"ko","image":BASE+'/assets/ebook/cover.jpg',"publisher":{"@id":ORG_ID},"offers":{"@type":"Offer","price":12900,"priceCurrency":"KRW","availability":"https://schema.org/InStock","url":BASE+'/ebook/'}},ld_faq(FAQ_EBOOK),bc]
    return [bc]
def ld_script(objs):
    return ''.join('<script type="application/ld+json">'+json.dumps(o,ensure_ascii=False)+'</script>\n' for o in objs if o)

def head(key, rel, page=None, ld=None, og=None):
    p=page or PAGES[key]
    canon=BASE+'/'+(p['path'] if p['path']!='404.html' else '')
    lds=list(ld or [])
    if key=='index': lds=[ld_org(),ld_website()]+lds
    elif key=='about': lds=[ld_org(),ld_person()]+lds
    elif key=='faq': lds=[ld_faq(FAQ_ALL)]+lds
    og=og or {}
    img=og.get('image') or BASE+'/assets/og.png?v=20261225'
    extra=''
    if og.get('type')=='article':
        extra=''.join(f'<meta property="article:{k}" content="{v}">\n' for k,v in (('published_time',og.get('published')),('modified_time',og.get('modified')),('author',BASE+'/about/'),('section',og.get('section'))) if v)
        extra+=''.join(f'<meta property="article:tag" content="{esc(t)}">\n' for t in og.get('tags',[])[:10])
        extra+='<meta name="author" content="이도하">\n'
    cfg=json.dumps({"phone":PHONE,"kakao":SITE['kakao'],"email":SITE['email'],"insta":SITE['insta'],"posts":[x['logNo'] for x in POSTS]},ensure_ascii=False)
    title=esc(p['title']); desc=esc(p['desc'])
    return f'''<!doctype html>
<html lang="ko" data-rel="{rel}"{" data-preview" if PREVIEW else ""}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="{'noindex,nofollow' if key in NOINDEX_PAGES else 'index,follow,max-snippet:-1,max-image-preview:large,max-video-preview:-1'}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="{og.get('type','website')}">
<meta property="og:site_name" content="땡큐와인">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{img}">
<meta property="og:locale" content="ko_KR">
{extra}<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ffffff">
{"".join(VERIFY_META)}
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="{rel}favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/app/icon-192.png" sizes="192x192" type="image/png">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/assets/app/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="땡큐와인">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<link rel="alternate" type="application/rss+xml" title="땡큐와인 블로그" href="{BASE}/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600&family=Noto+Sans+KR:wght@400;500;700&family=Noto+Serif+KR:wght@600;700&display=swap">
<link rel="stylesheet" href="{rel}assets/site.css?v={ASSET_V}">
<script>window.TYW={cfg}</script>
{MEMBER_SCRIPTS.format(rel=rel,v=ASSET_V) if (key in MEMBER_PAGES or (MEMBERS_OPEN and key in ('wines','wine','taste','together'))) else ''}
{ld_script(lds)}</head>
<body>
'''

MEMBER_SCRIPTS='<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.min.js" defer></script>\n<script src="{rel}assets/members.js?v={v}" defer></script>'
def header(rel, current):
    def a(href,label,k):
        cur=' aria-current="page"' if k==current else ''
        return f'<a href="{href}"{cur}>{label}</a>'
    home=rel if rel else './'
    return f'''{HEART_SYMBOL}<header class="top">
  <div class="wrap wide">
    <a class="logo" href="{home}" aria-label="땡큐와인 홈">{HEART_SVG}{WORDMARK}</a>
    <button class="sharebtn" type="button" data-pageshare aria-label="이 페이지 공유·링크 복사" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg><span>공유</span></button>
    <a class="cartbtn" href="{rel}cart/" aria-label="장바구니" data-cart-link{' aria-current="page"' if current=='cart' else ''}>{CART_SVG}<span class="cartn" data-cart-n hidden></span></a>
    <button class="navbtn" type="button" aria-expanded="false" aria-controls="nav" aria-label="메뉴">{MENU_SVG}</button>
    <nav class="nav" id="nav" aria-label="주요 메뉴">
      {a(rel+'gathering/','모임·행사 와인','gathering')}
      {a(rel+'gift/','기업·명절 선물','gift')}
      {a(rel+'wines/','와인 목록','wines')}
      {a(rel+'shop/','매장 안내','shop')}
      {a(rel+'blog/','블로그','blog')}
      {a(rel+'about/','소개','about')}
      {a(rel+'me/','내 와인','me') if MEMBERS_OPEN else ''}
      <a class="btn wine sm" href="#contact" data-contact>문의하기</a>
    </nav>
  </div>
</header>
'''

def contact_dialog():
    kakao_row = (f'''<div class="ch"><div><b>카카오톡</b><span>채널에서 1:1로 대화해요</span></div><div class="acts"><a class="btn wine sm" href="{SITE['kakao']}" target="_blank" rel="noopener">채널 열기</a></div></div>'''
                 if SITE['kakao'] else
                 f'''<div class="ch"><div><b>카카오톡</b><span>카카오톡에서 {PHONE} 을 친구로 추가하고 메시지 주세요</span></div><div class="acts"><button class="btn wine sm" type="button" data-copy-text="{PHONE}">번호 복사</button></div></div>''')
    return f'''<dialog class="cd" id="contact" aria-labelledby="cd-title">
  <div class="cdhead"><span id="cd-title">문의하기</span><button class="cdclose" type="button" id="cd-close" aria-label="닫기">×</button></div>
  <div class="cdbody">
    <p class="cdlead">카톡이나 문자로 편하게 남겨 주세요. 어떤 자리인지, 무엇과 드실지, 편한 가격대만 알려 주시면 돼요.</p>
    {kakao_row}
    <div class="ch"><div><b>문자 · 전화</b><span>{PHONE}</span></div><div class="acts"><a class="btn line sm" href="sms:{PHONE.replace('-','')}">문자 보내기</a><a class="btn line sm" href="tel:{PHONE.replace('-','')}">전화</a><button class="btn line sm" type="button" data-copy-text="{PHONE}">복사</button></div></div>
    <div class="ch"><div><b>이메일</b><span>{SITE['email']}</span></div><div class="acts"><a class="btn line sm" href="mailto:{SITE['email']}">메일 쓰기</a><button class="btn line sm" type="button" data-copy-text="{SITE['email']}">복사</button></div></div>
    <div class="ch"><div><b>인스타그램</b><span>@{SITE['insta_id']}</span></div><div class="acts"><a class="btn line sm" href="{SITE['insta']}" target="_blank" rel="noopener">DM 보내기</a></div></div>
  </div>
</dialog>
'''

# '모이면 할인'(2026-12-04 도하, 12/5 '모이면 발주'에서 이름 바꿈) 화면 스크립트: 홈·와인 목록·와인 페이지·모이면 할인 화면에서만 읽어요(build() 의 GB_PAGES)
GB_SCRIPT='\n<script src="{rel}assets/together.js?v={v}" defer></script>'
GB_PAGES=('together',)   # 2026-12-29 도하: 모이면 할인은 그만하고 '12병 이상 특가'로. 홈·와인 목록 띠는 끔(관리자·지난 예약 확인용 /together/ 만 남김)
def footer(rel, gb=False):
    return f'''<footer>
  <div class="wrap">
    <p class="fname"><span class="logo">{HEART_SVG}{WORDMARK}</span></p>
    <p class="warn">지나친 음주는 뇌졸중, 기억력 손상이나 치매를 유발합니다. 임신 중 음주는 기형아 출생 위험을 높입니다.</p>
    <p>땡큐와인은 만 19세 이상만 이용할 수 있어요. 와인 가격은 와인 목록과 선물세트 예약에 적힌 것 말고는 카카오톡으로 1:1 안내해 드려요.</p>
    <p>상호 {SITE['owner']} · 대표 {SITE['ceo']} · 사업자등록번호 {SITE['regno']} · 통신판매업 신고번호 {SITE['mailorder']}<br>{SITE['address']} · {PHONE} · {SITE['email']}</p>
    <p class="frow"><a href="{rel}gathering/">모임·행사 와인</a><a href="{rel}gift/">기업·명절 선물</a><a href="{rel}giftset/">설 선물세트 예약</a><a href="{rel}wines/">와인 목록</a><a href="{rel}shop/">매장 안내</a><a href="{rel}occasions/">상황별 와인 고르기</a><a href="{rel}faq/">자주 묻는 질문</a><a href="{rel}newsletter/">뉴스레터 받기</a><a href="{rel}app/">앱 받기·알림</a><a href="{rel}privacy/">개인정보처리방침</a><a href="{SITE['blog']}" target="_blank" rel="noopener">블로그</a><a href="{SITE['insta']}" target="_blank" rel="noopener">인스타그램</a><a href="{SITE['corkmatch']}" target="_blank" rel="noopener">코르크매치</a></p>
    <p>© <span class="year">2026</span> 땡큐와인</p>
  </div>
</footer>
{contact_dialog()}
<script src="{rel}assets/site.js?v={ASSET_V}" defer></script>
<script src="{rel}assets/app.js?v={ASSET_V}" defer></script>{GB_SCRIPT.format(rel=rel,v=ASSET_V) if gb else ''}
</body>
</html>
'''

FAQ_DELIVERY=[
 ('와인을 택배로 받을 수 있나요?','네, 매장에 오셔서 결제하신 와인은 퀵이나 택배로 원하시는 곳에 보내 드려요. 다만 매장 방문 없이 카톡·전화로 주문하고 이체만 해서 택배로 받는 건 안 돼요. 와인 같은 주류는 국세청 「주류의 통신판매에 관한 명령위임 고시」에 따라 전통주 등 일부를 빼고는 비대면 통신판매가 금지돼 있어요.'),
 ('그냥 택배로 보내 주시면 안 되나요?','매장에서 결제하지 않은 와인을 택배로 보내 달라고 하시는 건 법을 어겨 달라고 부탁하시는 것이라 받아 드릴 수 없어요. 판매한 매장이 처분을 받을 수 있는 일이라 단골 손님께도 똑같이 안내드리고 있어요. 한 번 매장에 오셔서 결제해 주시면 그 와인은 택배로 보내 드려요.'),
 ('온라인으로 미리 결제하면 되지 않나요?','2020년부터 앱·온라인으로 미리 주문하고 결제하는 건 허용됐어요(스마트오더). 이때는 와인을 매장에서 직접 받으셔야 해요. 미리 결제하시고 예약한 시간에 오셔서 받아 가시면 돼요.'),
 ('택배비는 얼마인가요?','6,000원부터예요. 받으시는 지역과 수량(박스 수)에 따라 달라서 주문하실 때 정확히 안내드려요. 퀵은 거리에 따라 따로 안내드려요.'),
 ('논알콜 와인도 매장에 가야 하나요?','아니요. 논알콜 와인(알코올 1% 미만)은 주류가 아니라서 매장 방문 없이 결제하고 택배나 퀵으로 받으실 수 있어요.'),
]
FAQ_ALL=[
 ('블로그에 소개한 와인을 사고 싶은데 어디서 살 수 있나요?','서울 성수동 땡큐와인 매장(성동구 성덕정길 109 2층)에서 살 수 있어요. 블로그에 소개한 와인은 대부분 매장에 있거나 주문할 수 있으니, 카카오톡으로 와인 이름을 보내 주시면 입고 상황과 가격을 바로 알려 드려요. 매장에서 바로 가져가시거나 미리 주문해 두실 수 있어요.'),
 ('와인 가격은 어디서 보나요?','가격이 정해진 와인은 와인 목록과 와인별 페이지에 가격을 적어 두었어요. 나머지는 입고 시기에 따라 자주 바뀌어서 카카오톡으로 1:1 안내해 드려요. 어떤 자리인지, 무엇과 드실지, 편한 가격대만 알려 주시면 맞는 와인을 골라 가격과 함께 보내 드릴게요.'),
 ('모임 와인은 몇 병을 준비하면 될까요?','한 병(750ml)은 보통 5~6잔이 나와요. 식사 중심으로 건배와 한두 잔이면 2~3명에 1병, 식사와 대화가 길어지는 자리면 2명에 1병, 와인이 주인공인 모임이면 1명에 1병을 추천해요. 인원만 알려 주시면 1인 1병과 2인 1병 두 가지로 나란히 견적을 드려요.'),
 ('와인잔도 빌릴 수 있나요?','네. 인원만큼 와인잔을 준비해 드리고 행사가 끝나면 수거해요. 잔 포함과 잔 미포함으로 견적을 따로 드리니 비교해 보고 정하시면 돼요. 배송과 수거 방법은 견적 때 함께 안내드려요.'),
 ('세금계산서가 발행되나요?','네. 사업자(회사·단체·개인사업자)라면 세금계산서를 발행해 드려요. 사업자등록번호를 알려 주시면 되고, 결제는 계좌이체가 기본이에요. 개인 구매는 요청하시면 현금영수증을 발행해 드려요.'),
 ('와인을 잘 몰라도 괜찮나요?','그럼요. 세 가지만 알려 주세요. 어떤 자리인지, 어떤 음식과 함께인지, 어느 가격대가 편하신지. 이 세 가지만 알면 만족도가 가장 높은 와인을 찾아 드릴 수 있어요. 단 와인이 싫다거나 묵직한 레드가 좋다 같은 취향도 알려 주시면 더 좋아요.'),
 ('멤버는 어떻게 되나요?','땡큐와인 멤버십은 10만원 상당의 혜택을 담았어요. 정가는 10만원이고, 지금은 초대제로 운영하며 누적 구매 금액에 따라 혜택을 드려요. 멤버에게는 좋은 와인이 들어올 때와 시음회·모임을 열 때 카카오톡으로 먼저 알려 드리고, 사이트의 내 와인에서 산 와인을 모아 보고 별점과 메모를 남길 수 있어요.'),
 ('매장에서 마셔 볼 수 있나요?','멤버 시음회와 모임을 매장에서 열어요. 일정은 카카오톡과 인스타그램으로 알려 드리고, 멤버에게 먼저 초대를 드려요.'),
 ('미리 주문하고 찾아갈 수 있나요?','네. 카톡으로 미리 주문해 두면 매장에서 바로 가져가실 수 있어요. 모임·행사 와인은 행사장으로 배송하고, 잔을 빌리셨으면 수거까지 해 드려요.'),
 ('매장에 안 가고 퀵으로 받을 수 있나요?','퀵·택배는 매장에서 결제하신 뒤에 보내 드려요. 미리 결제하신 와인은 예약한 시간에 매장에 오셔서 받아 가시면 돼요.'),
 ('그냥 택배로 보내 주시면 안 되나요?','매장에 오셔서 결제하신 와인은 퀵이나 택배로 보내 드려요. 다만 매장 결제 없이 카톡·이체만으로 택배를 보내 달라고 하시는 건 주류법(국세청 주류 통신판매 규정) 위반을 부탁하시는 것이라 받아 드릴 수 없어요. 논알콜 와인(알코올 1% 미만)은 방문 없이 택배로 받으실 수 있어요. 자세한 내용은 thankyouwine.com/delivery/ 에 정리해 두었어요.'),
 ('12병 이상 특가가 뭔가요?','한 번에 여러 병을 사시면 병당 더 싸게 드리는 회원 가격이에요. 와인 페이지에 1병 특가와 12병 이상 특가(와인에 따라 6병 이상)를 따로 적어 두었어요. 같은 와인을 그 병 수만큼 담으면 장바구니에 바로 그 값으로 계산되고, 섞어서 담아도 되는 와인은 화면에 따로 알려 드려요. 이미 병 수 할인이 들어간 값이라 쿠폰은 함께 쓸 수 없어요.'),
 ('미성년자도 살 수 있나요?','아니요. 땡큐와인은 만 19세 이상만 이용할 수 있어요. 모임과 시음회 참석자도 모두 만 19세 이상이어야 해요.'),
]
# '모이면 할인'(2026-12-04 도하) 화면의 질문. 결제·취소·받는 방법은 장바구니 주문 요청과 같은 원칙(확인 연락 뒤 계좌이체 또는 매장 결제, 방문 전 예약, 무료 배송 없음).
FAQ_TOGETHER=[
 ('예약하면 바로 결제되나요?','아니요. 예약은 사겠다는 뜻만 남기는 거예요. 목표 병 수가 모이면 카톡이나 문자로 확인 연락을 드리고, 결제는 그때 계좌이체나 매장 결제로 안내해 드려요.'),
 ('목표 병 수가 안 모이면 어떻게 되나요?','마감일까지 모이지 않으면 할인 조건이 되지 않아 발주하지 않을 수 있어요. 그때는 예약하신 분들께 따로 알려 드려요. 미리 결제한 것이 없으니 따로 하실 일은 없어요.'),
 ('예약을 바꾸거나 취소할 수 있나요?','주문 확정 전까지는 예약한 휴대폰이나 컴퓨터에서 병 수를 바꾸거나 취소할 수 있어요. 다른 기기에서는 카톡이나 문자로 알려 주시면 바꿔 드려요. 주문을 확정한 뒤에는 취소가 어려워요.'),
 ('가격은 어떻게 되나요?','와인마다 정가가 적혀 있고, 모였을 때 드리는 할인가는 로그인한 회원에게 함께 보여요(구매 기록이 확인된 회원은 회원 특가, 가입만 한 준회원은 준회원가). 로그인하지 않으셨거나 가격이 적혀 있지 않은 와인은 확인 연락 때 가격을 알려 드려요.'),
 ('와인은 어떻게 받나요?','와인이 들어오면 연락드려요. 방문 시간을 예약하고 성수동 매장에서 받아 가시면 돼요. 매장에서 결제하신 와인은 원하시는 곳으로 퀵으로 보내 드리고, 배송비는 따로 안내드려요. 무료 배송은 없어요.'),
]
FAQ_GATHERING=[
 ('송년회 와인은 몇 병 준비하면 되나요?','한 병(750ml)은 5~6잔이 나와요. 식사 중심으로 건배와 한두 잔이면 2~3명에 1병, 식사와 대화가 길어지는 자리면 2명에 1병, 와인이 주인공인 모임이면 1명에 1병으로 잡아요. 땡큐와인 구성 예시로는 25명 송년회에 10병, 40명 송년회에 16병을 준비해요.'),
 ('모임 와인은 어떤 순서로 내면 좋나요?','건배는 스파클링으로 시작해서 화이트로 가볍게 이어가다가, 메인 요리가 나올 때 레드로 마무리하는 흐름이 가장 무난해요. 단 와인이 싫다, 묵직한 레드가 좋다 같은 취향을 알려 주시면 구성에 반영해요.'),
 ('행사 때 와인잔도 빌릴 수 있나요?','네. 인원만큼 와인잔을 빌려 드리고 행사가 끝나면 수거해요. 잔 포함과 잔 미포함 견적을 나란히 드리니 비교해 보고 정하시면 돼요.'),
 ('행사장으로 와인을 배송해 주나요?','네. 행사장으로 배송해 드리고, 성수동 매장 픽업도 돼요. 원하시면 자리에서 와인을 짧게 소개해 드리고, 와인 매너 미니 클래스도 할 수 있어요.'),
 ('견적은 어떻게 받나요?','견적 요청 폼이나 카카오톡으로 인원, 날짜, 장소, 예산을 알려 주세요. 영업일 하루 안에 1인 1병과 2인 1병처럼 구성 두세 가지와 견적을 보내 드려요. 회사·단체는 세금계산서를 발행해 드려요.'),
]
FAQ_GIFT=[
 ('거래처 명절 선물 와인은 어떻게 고르나요?','1병 예산, 수량, 받는 분, 필요한 날을 알려 주세요. 같은 예산이라도 이름이 알려진 와인과 숨은 보석 같은 와인은 느낌이 달라서, 받는 분들의 성향을 듣고 예산 안에서 두세 가지를 골라 와인마다 고른 이유와 함께 카카오톡으로 보내 드려요.'),
 ('VIP나 대표님께 드릴 와인은 무엇이 좋나요?','보르도 5대 샤토, 나파밸리, 빈티지 샴페인처럼 받자마자 알아보는 와인을 많이 찾으세요. 태어난 해 빈티지처럼 이야기가 있는 와인도 찾아 드려요.'),
 ('와인을 잘 모르는 분께 선물해도 괜찮을까요?','네. 와인마다 산지와 맛, 어울리는 음식을 적은 소개 카드를 함께 넣어 드려서, 받는 분이 와인을 잘 몰라도 편하게 드실 수 있어요.'),
 ('기업 선물 와인도 세금계산서가 되나요?','네. 계좌이체로 결제하시면 세금계산서를 발행해 드려요.'),
 ('선물 와인은 어떻게 전달되나요?','매장 픽업, 사무실 배송으로 전달하고, 수량이 많으면 원하시는 곳으로 바로 배송해 드릴 수 있어요.'),
]
def faq_html(items):
    return '<div class="faq">'+''.join(f'<details><summary>{q}</summary><p>{a}</p></details>' for q,a in items)+'</div>'

PRIVACY_SNIPPET='''<details class="policy"><summary>내용 보기</summary>
            <p><b>수집 항목</b> {items}<br><b>이용 목적</b> 문의 확인, 견적·추천 상담 및 연락<br><b>보유 기간</b> 상담 종료 후 1년, 요청 시 즉시 삭제<br>동의하지 않을 수 있지만, 이 경우 폼으로는 접수할 수 없어요. <a class="textlink" href="{rel}privacy/" target="_blank" rel="noopener">개인정보처리방침</a></p>
          </details>'''

def bottle(rel, key, caption):
    return f'<figure><img src="{rel}assets/img/{key}.jpg" alt="{caption}" loading="lazy"><figcaption>{caption}</figcaption></figure>'

HERO_BOTTLES=[('sedici','세디치 브뤼 스푸만테'),('airen','라스 쿠아트로 에스타시오네스 아이렌'),('colombard','바롱 드 보삭 콜롬바드 소비뇽'),('beauvillage','샤또 보빌라쥬 메독'),('seguin-vv','조나단 세갱 부르고뉴 VV')]
SET_BOTTLES=[('pinfleur','바론 도베른 · 그랑 크뤼 샴페인'),('macon','피에르 아르망 · 부르고뉴 화이트'),('seguin-vv','조나단 세갱 · 부르고뉴 피노 누아'),('loufrejau','루 프레조 · 샤토뇌프 뒤 파프'),('papillon','오린 스위프트 파피용 · 나파 밸리')]
GIFT_BOTTLES=[('pinfleur','그랑 크뤼 샴페인'),('1865','칠레 까베르네 소비뇽'),('seguin-clos','부르고뉴 피노 누아'),('tarapaca','그란 리제르바 레드'),('auslese','독일 스위트 와인')]

# ---------------- 주간 뉴스레터 (2026-12-22 도하: 일주일에 한 번 발송, 가입할 때 받을지 체크, 홈에 이메일 등록 칸, 등록하는 김에 회원가입) ----------------
# 받는 사람은 Supabase ty_newsletter(docs/supabase-newsletter.sql). 등록은 assets/site.js 가 로그인 없이 ty_nl_subscribe 를 불러요.
# 등록하면 바로 /login/?nl=done 으로 넘어가 회원가입을 이어서 하게 해요(뉴스레터 받기는 미리 체크).
# 보내기: 관리자 화면 6번(assets/nl-admin.js) → api/newsletter.js(지메일). 수신거부: 메일 속 링크 → /newsletter/?unsub=…
NL_POLICY='''<details class="policy"><summary>내용 보기</summary>
            <p><b>수집 항목</b> 이메일, 수신 동의 일시<br><b>이용 목적</b> 땡큐와인 뉴스레터(새 와인·특가·행사 소식, 광고성 정보) 발송<br><b>보유 기간</b> 수신거부할 때까지(수신거부하면 바로 지워요)<br>동의하지 않을 수 있지만, 이 경우 뉴스레터를 받을 수 없어요. <a class="textlink" href="{rel}privacy/#newsletter" target="_blank" rel="noopener">개인정보처리방침</a></p>
          </details>'''
def newsletter_form(rel, src):
    return f'''<form class="nlform" data-nl-form data-nl-src="{src}" novalidate>
      <div class="nlrow"><label class="sr" for="nl-{src}">이메일</label><input id="nl-{src}" type="email" name="email" inputmode="email" autocomplete="email" maxlength="200" placeholder="이메일 주소" required><button class="btn wine" type="submit">뉴스레터 받기</button></div>
      <div class="hp" aria-hidden="true"><label>홈페이지<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
      <label class="check"><input type="checkbox" name="ad" required><span>[필수] 땡큐와인 뉴스레터(새 와인·특가·행사 소식, 광고성 정보)를 메일로 받을게요.</span></label>
      <label class="check"><input type="checkbox" name="privacy" required><span>[필수] 이메일 수집·이용에 동의해요.</span></label>
      {NL_POLICY.format(rel=rel)}
      <p class="small nlmsg" data-nl-msg aria-live="polite"></p>
    </form>'''
def newsletter_band(rel):
    return f'''<section class="sec band nlband" id="newsletter">
  <div class="wrap">
    <div class="nlgrid">
      <div>
        <span class="kicker">뉴스레터</span>
        <h2>매주 한 번,<br>새 와인 소식을 메일로 받아 보세요</h2>
        <p>새로 들어온 와인, 회원 특가로 열린 와인, 시음회·모임 소식을 일주일에 한 번 모아 보내 드려요. 이메일을 등록하면 이어서 1분 회원가입으로 회원 특가까지 볼 수 있어요.</p>
      </div>
      {newsletter_form(rel,'home')}
    </div>
  </div>
</section>'''
def page_newsletter(rel):
    return f'''
<section class="sec tight">
  <div class="wrap narrow" data-nl-page>
    <div class="nlunsub" data-nl-unsub hidden role="status"></div>
    <span class="kicker">뉴스레터</span>
    <h1>매주 한 번,<br>땡큐와인 소식을 메일로</h1>
    <p class="lead2">와인 컨설턴트 이도하가 일주일에 한 번, 땡큐와인에 새로 들어온 와인과 지금 열린 특가, 시음회·모임 소식을 모아 보내 드려요.</p>
    <ul class="checks one" style="margin:18px 0 24px">
      <li>이번 주 새로 소개하는 와인과 특가로 열린 와인</li>
      <li>모이면 할인처럼 함께 모아서 사는 와인 소식</li>
      <li>새 블로그 글과 시음회·모임 일정</li>
      <li>일주일에 한 번만 보내고, 메일 아래 수신거부를 누르면 바로 멈춰요</li>
    </ul>
    <div class="formbox">{newsletter_form(rel,'page')}</div>
    <p class="muted small" style="margin-top:16px">이미 회원이세요? <a class="textlink" href="{rel}me/">내 정보</a>에서 뉴스레터 받기를 켜고 끌 수 있어요.</p>
  </div>
</section>'''

def members_section(rel):
    return f'''<section class="sec band" id="members">
  <div class="wrap">
    <div class="head">
      <span class="kicker">멤버</span>
      <h2>한 번 사 보시면,<br>다음부터 더 편해져요</h2>
      <p>땡큐와인 멤버십은 10만원 상당의 혜택을 담았어요. 정가는 10만원이고, 지금은 초대제로 운영해요. 혜택은 누적 구매 금액에 따라 달라져요. 멤버가 되면 이런 게 달라져요.</p>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>좋은 와인 소식을 먼저</h3><p>귀한 와인이 들어오거나 특가를 열면 멤버에게 카카오톡으로 먼저 알려 드려요. 수량이 적은 와인은 먼저 아는 분이 가져가세요.</p></div>
      <div class="step"><span class="n">2</span><h3>시음회·모임에 먼저 초대</h3><p>매장에서 여는 시음회와 모임에 멤버를 먼저 초대해요.</p></div>
      <div class="step"><span class="n">3</span><h3>내가 산 와인을 기록</h3><p>사이트의 '내 와인'에서 산 와인을 모아 보고 별점과 메모를 남길 수 있어요. 다음에 고를 때 그 기록을 보고 골라 드려요.</p></div>
    </div>
    <div class="ctas"><a class="btn wine" href="#contact" data-contact>카톡으로 물어보기</a><a class="btn line" href="{rel}faq/">자주 묻는 질문</a></div>
  </div>
</section>'''

def hours_html():
    return f'<p class="hours">{SITE["hours"]}</p>' if SITE['hours'] else ''

# ---------------- 홈 ----------------
# ── 다가오는 행사(홈 첫 화면·관련 글에 신청 링크. until이 지나면 다음 빌드에서 자동으로 빠짐. 11/19 도하: 와인 인문학 강의는 코르크매치 행사 페이지로) ──
EVENTS=[dict(id='wine-humanities-1127',title='와인 인문학 - 삶을 품격있게 만들다',when='11월 27일(금) 19:00~21:30',where='강남역 라임스퀘어',
             who='박찬준 대표님(아시아 와인 트로피 아시아 디렉터)',url='https://corkmatch.com/events/wine-humanities-1127/',until='2026-11-27',
             posts=('224466864886','224479046305','tw20261126awt'),cta='코르크매치에서 보고 신청하기')]
def live_events():
    t=datetime.date.today()
    return [e for e in EVENTS if datetime.date.fromisoformat(e['until'])>=t]
def eventbar_html():
    return ''.join(f'<a class="eventbar" href="{e["url"]}" target="_blank" rel="noopener"><span class="ev-k">행사</span><span class="ev-t"><b>{esc(e["title"])}</b><span>{esc(e["when"])} · {esc(e["where"])} · {esc(e["who"])}</span></span><span class="ev-c">{esc(e["cta"])} →</span></a>' for e in live_events())
def eventbox_html(p):
    return ''.join(f'<aside class="eventbox"><b>신청은 코르크매치 행사 페이지에서</b><p>{esc(e["title"])}<br>{esc(e["when"])} · {esc(e["where"])} · {esc(e["who"])}</p><a class="btn wine" href="{e["url"]}" target="_blank" rel="noopener">{esc(e["cta"])}</a></aside>' for e in live_events() if p['logNo'] in e.get('posts',()))
# ── 홈 구매 전환(2026-12-16 도하 "랜딩이 주문에 도움이 안 돼"): 첫 화면에 지금 매장에 있는 와인을 담기 버튼과 함께 ──
def home_picks():
    """홈 추천 와인 8병: 지금 매장에 있고(now) 사진·회원 특가가 있는 와인 중 최근 3개월 많이 팔린 순 5병 + 연말 특가 2병 + 스파클링 1병.
    재고(wines.json now/soldout)가 바뀌면 빌드 때 자동으로 바뀌어요."""
    c=[w for w in WINES if w['now'] and not w.get('soldout') and not w.get('disc') and w.get('img') and w.get('special')]
    sold=lambda w:(BUYS.get(wine_key(w['ko'])) or {}).get('b90',0)
    c.sort(key=lambda w:(-sold(w),not w.get('promo'),w['ko']))
    promo=[w for w in c if w.get('promo')][:2]
    picks=[w for w in c if w not in promo][:5]+promo
    if not any(w['style']=='스파클링' for w in picks):
        sp=[w for w in c if w['style']=='스파클링' and w not in picks]
        if sp: picks.append(sp[0])
    for w in c:
        if len(picks)>=8: break
        if w not in picks: picks.append(w)
    # 꼭 넣는 와인(12/16 도하 '요즘 권하는 와인에 3L 모엣샹동도 넣어줘'): 매장에 있을 때만, 맨 앞에
    force=[w for w in c if w['ko'] in HOME_PICK_FORCE]
    picks=force+[w for w in picks if w not in force]
    return picks[:8]
HOME_PICK_FORCE=('모엣 & 샹동 임페리얼 브뤼 3L',)
HOME_NOW=[   # 지금 진행 중(홈 첫 화면 오른쪽). until 지나면 빌드 때 빠져요.
    dict(k='연말 특가',t='땡큐와인 연말 특가',d='12월 한 달만 특가로 드리는 와인이에요.',href='wines/?q=%EC%97%B0%EB%A7%90%20%ED%8A%B9%EA%B0%80',until='2026-12-31'),
    dict(k='설 선물',t='2027 설 선물세트 예약',d='오버추어부터 2병 세트까지 27종, 가격을 적어 두었어요.',href='giftset/',until='2027-02-10'),
]
def home_now_html(rel):
    t=datetime.date.today()
    out=[]
    for x in HOME_NOW:
        if datetime.date.fromisoformat(x['until'])<t: continue
        out.append(f'<a class="hnow" href="{rel}{x["href"]}"><span class="hk">{esc(x["k"])}</span><b>{esc(x["t"])}</b><span class="hd">{esc(x["d"])}</span><span class="more">보기 →</span></a>')
    return ''.join(out)
HOME_SHORTCUTS=[('연말 특가','연말 특가'),('스파클링·샴페인','스파클링'),('화이트','화이트'),('레드','레드'),('논알콜','논알콜')]
def home_cuts_html(rel):
    from urllib.parse import quote
    return ''.join(f'<a class="chip" href="{rel}wines/?q={quote(q)}">{esc(l)}</a>' for l,q in HOME_SHORTCUTS)+f'<a class="chip strong" href="{rel}wines/">와인 전체 보기 →</a>'
def page_index(rel):
    picks=home_picks()
    return f'''
<section class="hero hbuy">
  <div class="wrap wide">
    <div class="herogrid">
      <div>
        <h1>지금 매장에 있는 와인,<br>담아서 바로 주문하세요</h1>
        <p class="lead">와인을 담고 주문 요청을 남기시면 재고와 가격을 확인해 바로 연락드려요. <b>회원으로 주문하시면 회원 특가</b>로 살 수 있어요. 결제한 뒤 성수동 매장에서 가져가시거나, 매장에서 결제하고 퀵으로 받으실 수 있어요.</p>
        <div class="ctas">
          <a class="btn wine" href="#picks">추천 와인 보고 담기</a>
          <a class="btn line" href="{rel}wines/">와인 전체 보기</a>
          <a class="textlink" href="{rel}gathering/">모임·선물 견적 받기 →</a>
        </div>
        {eventbar_html()}
        <div data-gb-home></div>
      </div>
      <div class="hnows">
        <p class="hnow-h">지금 진행 중</p>
        {home_now_html(rel)}
      </div>
    </div>
  </div>
</section>

<section class="sec tight" id="picks">
  <div class="wrap wide">
    <div class="head">
      <span class="kicker">지금 매장에</span>
      <h2>요즘 땡큐와인이 권하는 와인</h2>
      <p>요즘 가장 많이 찾으시는 와인과 땡큐와인 연말 특가 와인이에요. 담아 두고 한 번에 주문 요청하시면 돼요. 회원가입하면 회원 특가가 보이고, 그 가격으로 주문할 수 있어요.</p>
    </div>
    <ul class="wines hpicks">{''.join(wine_card(rel,w) for w in picks)}</ul>
    <div class="hcuts" aria-label="와인 빠르게 찾기">{home_cuts_html(rel)}</div>
  </div>
</section>

{newsletter_band(rel)}

<section class="sec" id="howbuy">
  <div class="wrap">
    <div class="head">
      <span class="kicker">주문 방법</span>
      <h2>담고, 주문 요청하고, 받으세요</h2>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>와인을 담아요</h3><p>마음에 드는 와인의 '담기'를 누르세요. 몇 병이든 장바구니에 모아 두면 돼요.</p></div>
      <div class="step"><span class="n">2</span><h3>회원 또는 비회원으로 주문해요</h3><p>회원은 로그인하고 회원 특가로 주문하세요. 비회원은 이름과 휴대폰 번호, 받는 방법만 남기면 돼요. 회원가입하면 다음 주문부터 특가로 살 수 있어요.</p></div>
      <div class="step"><span class="n">3</span><h3>결제하고 받아요</h3><p>확인 연락 때 오실 시간을 정해요. 미리 계좌이체하고 픽업하시거나, 매장에서 결제하고 가져가시거나 퀵으로 받으세요.</p></div>
    </div>
    <div class="ctas"><a class="btn wine" href="{rel}cart/">장바구니로 가기</a><a class="btn line" href="{rel}login/">회원가입하고 특가 보기</a><a class="textlink" href="#contact" data-contact>카톡으로 물어보기 →</a></div>
  </div>
</section>

<section class="sec" id="services">
  <div class="wrap">
    <div class="head">
      <span class="kicker">이런 자리에</span>
      <h2>와인이 필요한 자리마다<br>맞는 방법이 있어요</h2>
    </div>
    <div class="doors">
      <a class="door" href="{rel}gathering/"><h3>모임·행사 와인</h3><p>송년회, 동호회 정모, 회사 모임. 인원과 예산에 맞춰 스파클링·화이트·레드를 짜고, 와인잔 대여와 배송·수거까지 한 번에 준비해요.</p><span class="more">견적 받기 →</span></a>
      <a class="door" href="{rel}gift/"><h3>기업·명절 선물</h3><p>거래처 명절 선물부터 임직원 선물까지. 보르도 5대 샤토부터 데일리 와인까지 예산에 맞춰 고르고, 세금계산서를 발행해 드려요.</p><span class="more">선물 문의 →</span></a>
      <a class="door" href="{rel}shop/"><h3>오늘 마실 한 병</h3><p>성수동 매장에서 어떤 자리인지, 무엇과 드실지 듣고 한 병을 골라 드려요. 카톡으로 미리 주문해 두고 들러 가셔도 돼요.</p><span class="more">매장 안내 →</span></a>
    </div>
  </div>
</section>

<section class="sec" id="how">
  <div class="wrap">
    <div class="head">
      <span class="kicker">진행 방법</span>
      <h2>세 가지만 알려 주시면 돼요</h2>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>자리를 알려 주세요</h3><p>인원, 날짜, 예산, 그리고 어떤 자리인지. 식사가 중심인지, 와인이 주인공인지에 따라 병 수와 구성이 달라져요.</p></div>
      <div class="step"><span class="n">2</span><h3>구성과 견적을 받아 보세요</h3><p>1인 1병과 2인 1병, 잔 포함과 잔 미포함처럼 두세 가지를 나란히 비교할 수 있게 정리해 드려요.</p></div>
      <div class="step"><span class="n">3</span><h3>받으시는 방법을 정해요</h3><p>매장 픽업, 행사장 배송, 잔 대여 시 수거까지. 기업·단체는 세금계산서를 발행해 드려요.</p></div>
    </div>
  </div>
</section>

<section class="sec" id="blog">
  <div class="wrap">
    <div class="head">
      <span class="kicker">블로그</span>
      <h2>요즘 매장에 있는 와인,<br>글로 먼저 만나 보세요</h2>
      <p>와인 소개와 와인 이야기를 블로그에 꾸준히 올려요. 발행한 글은 사이트에서도 그대로 읽을 수 있어요.</p>
    </div>
    <div class="posts" id="posts-home">{posts_cards(rel,POSTS[:6])}</div>
    <div class="morerow"><a class="btn line" href="{rel}blog/">글 전체 보기</a><a class="textlink" href="{SITE['blog']}" target="_blank" rel="noopener">네이버 블로그로 가기 →</a></div>
  </div>
</section>

{taste_teaser(rel)}
<section class="sec" id="shop">
  <div class="wrap">
    <div class="shopgrid">
      <div>
        <span class="kicker">매장</span>
        <h2>성수동에서 뵐게요</h2>
        <p class="addr">{SITE['address']}</p>
        {hours_html()}
        <div class="ctas"><a class="btn line" href="{MAP_NAVER}" target="_blank" rel="noopener">네이버 지도</a><a class="btn line" href="{MAP_KAKAO}" target="_blank" rel="noopener">카카오맵</a><a class="textlink" href="{rel}shop/">매장 안내 →</a></div>
      </div>
      <ul class="shoplist">
        <li><b>매장 픽업</b><span>홈페이지에서 담아 주문 요청하거나 카톡으로 미리 주문해 두고 들러 가세요. 취향을 말씀해 주시면 자리에서 골라 드려요.</span></li>
        <li><b>시음회 · 모임</b><span>멤버 시음회와 모임을 매장에서 열어요.</span></li>
      </ul>
    </div>
  </div>
</section>

{members_section(rel)}

<section class="sec" id="faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h2>궁금한 점</h2>
    </div>
    {faq_html(FAQ_ALL[:4])}
    <div class="morerow"><a class="textlink" href="{rel}faq/">질문 전체 보기 →</a></div>
  </div>
</section>

<section class="sec">
  <div class="wrap">
    <div class="final">
      <h2>와인은 취하려고가 아니라<br>대화를 풍성하게 하려고 마시는 거니까요</h2>
      <p>필요하실 때 함께 고민해 드릴게요. 언제든 편하게 연락 주세요.</p>
      <div class="ctas"><a class="btn wine" href="#contact" data-contact>문의하기</a><a class="btn line" href="{rel}gathering/">모임 와인 견적 받기</a></div>
    </div>
  </div>
</section>
<nav class="mbar" aria-label="빠른 주문"><a class="btn wine" href="{rel}cart/" data-cart-link>장바구니<span data-cart-n hidden></span></a><a class="btn line" href="#contact" data-contact>카톡 문의</a></nav>'''

# ---------------- 모임·행사 와인 ----------------
def page_gathering(rel):
    pol=PRIVACY_SNIPPET.format(items='연락처, 인원, 날짜, 장소, 예산, 요청 내용',rel=rel)
    return f'''
<section class="sec tight" id="gathering">
  <div class="wrap">
    <div class="head">
      <span class="kicker">모임·행사 와인</span>
      <h1>인원과 예산만 알려 주세요.<br>와인부터 잔까지 맞춰 드릴게요</h1>
      <p>송년회, 동호회 정모, 회사 워크숍, 비즈니스 모임. 몇 병이 필요한지, 예산 안에서 어떤 와인을 고를지, 잔은 어떻게 할지까지 한 번에 정리해 드려요.</p>
    </div>
    <div class="ctas" style="margin-top:0"><a class="btn wine" href="#quote">견적 요청하기</a><a class="btn line" href="#contact" data-contact>카톡으로 바로 문의</a></div>
  </div>
</section>

<section class="sec" id="howmany">
  <div class="wrap">
    <div class="head">
      <span class="kicker">몇 병이 필요할까</span>
      <h2>한 병은 5~6잔,<br>자리에 따라 이렇게 잡아요</h2>
    </div>
    <div class="tablebox">
      <table>
        <thead><tr><th>자리</th><th>추천 비율</th><th>20명이면</th></tr></thead>
        <tbody>
          <tr><td>식사 중심, 건배와 한두 잔</td><td class="us">2~3명에 1병</td><td>7~10병</td></tr>
          <tr><td>식사와 대화가 길어지는 자리</td><td class="us">2명에 1병</td><td>10병</td></tr>
          <tr><td>와인이 주인공인 모임·파티</td><td class="us">1명에 1병</td><td>20병</td></tr>
        </tbody>
      </table>
    </div>
    <p class="postsnote">건배는 스파클링으로 시작해서 화이트로 가볍게 이어가다가, 메인 요리가 나올 때 레드로 마무리하는 흐름이 가장 무난해요.</p>
  </div>
</section>

<section class="sec" id="sets">
  <div class="wrap">
    <div class="head">
      <span class="kicker">구성 예시</span>
      <h2>인원별로 이렇게 짜 드려요</h2>
      <p>모임 성격에 맞춰 짠 예시예요. 가격은 카톡으로 안내드리고, 잔 대여는 따로 안내드려요. 예산과 취향, 음식에 따라 구성은 얼마든지 바꿔 드려요.</p>
    </div>
    <div class="sets">
      <div class="set"><span class="who">10명 홈파티</span><span class="range">6병</span><ul><li>마리 드메 뀌베 19세기 샴페인<b>1</b></li><li>피에르 아르망 마콩 빌라주<b>2</b></li><li>조나단 세갱 부르고뉴 피노 누아 VV<b>2</b></li><li>그랜드 바로사 까베르네 소비뇽<b>1</b></li></ul></div>
      <div class="set"><span class="who">25명 송년회</span><span class="range">10병</span><ul><li>세디치 브뤼 스푸만테<b>2</b></li><li>샤또 드 말리니 샤블리<b>3</b></li><li>타라파카 그란 레세르바 까베르네 소비뇽<b>3</b></li><li>그랜드 바로사 까베르네 소비뇽<b>2</b></li></ul></div>
      <div class="set"><span class="who">30명 기업 송년회</span><span class="range">12병</span><ul><li>바론 도베른 그랑 크뤼 샴페인<b>3</b></li><li>샤또 드 말리니 샤블리<b>3</b></li><li>루 프레조 샤토뇌프 뒤 파프<b>3</b></li><li>오베하 네그라 그란 레세르바<b>3</b></li></ul></div>
      <div class="set"><span class="who">40명 VIP·비즈니스 모임</span><span class="range">16병</span><ul><li>바론 도베른 그랑 크뤼 샴페인<b>4</b></li><li>피에르 아르망 마콩 빌라주<b>4</b></li><li>프로두토리 델 바르바레스코<b>4</b></li><li>오린 스위프트 파피용<b>4</b></li></ul></div>
    </div>
    <div class="setbottles">{''.join(bottle(rel,k,c) for k,c in SET_BOTTLES)}</div>
    <p class="postsnote">부담 없는 데일리 와인으로 인원을 넉넉히 맞추거나, 보르도 그랑 크뤼·빈티지 샴페인으로 더 특별하게 짜는 것도 돼요. 예산만 알려 주세요. <a class="textlink" href="{rel}wines/">와인 목록 보기 →</a></p>
  </div>
</section>

<section class="sec" id="with">
  <div class="wrap">
    <div class="head">
      <span class="kicker">함께 준비해 드리는 것</span>
      <h2>와인만이 아니라 자리 전체를</h2>
    </div>
    <ul class="checks">
      <li>인원만큼 와인잔을 빌려 드리고, 행사가 끝나면 수거해요. 플라스틱 컵에 마시는 와인은 그 맛이 안 나니까요.</li>
      <li>1인 1병과 2인 1병, 잔 포함과 잔 미포함처럼 두세 가지 견적을 나란히 드려요.</li>
      <li>행사장으로 배송해 드리고, 매장 픽업도 돼요.</li>
      <li>원하시면 자리에서 와인을 짧게 소개해 드려요. 와인 매너 미니 클래스도 가능해요.</li>
      <li>회사·단체는 세금계산서를 발행해 드려요.</li>
      <li>단 와인이 싫다, 묵직한 레드가 좋다 같은 취향을 알려 주시면 구성에 반영해요.</li>
    </ul>
  </div>
</section>

<section class="sec" id="faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h2>많이 물어보시는 것</h2>
    </div>
    {faq_html(FAQ_GATHERING)}
  </div>
</section>
<section class="sec" id="quote">
  <div class="wrap">
    <div class="head">
      <span class="kicker">견적 요청</span>
      <h2>견적 요청을 남겨 주세요</h2>
      <p>영업일 하루 안에 구성 두세 가지와 견적을 보내 드려요. 받아 보고 정하셔도 돼요.</p>
    </div>
    <div class="formbox">
      <form id="f-party" data-kind="party" novalidate="">
        <div class="row">
          <label>인원<input id="p-people" type="number" min="2" inputmode="numeric" placeholder="예: 25" required></label>
          <label>날짜<input id="p-date" type="text" placeholder="예: 12월 12일 금요일 저녁"></label>
        </div>
        <div class="row">
          <label>장소<input id="p-place" type="text" placeholder="예: 성수동 레스토랑, 회사 회의실"></label>
          <label>자리 성격<select id="p-type"><option>식사 중심 (건배와 한두 잔)</option><option selected>식사와 대화가 길어지는 자리</option><option>와인이 주인공인 모임·파티</option></select></label>
        </div>
        <div class="row">
          <label>예산<input id="p-budget" type="text" placeholder="예: 총 30만원, 또는 1인 2만원"></label>
          <label>와인잔 대여<select id="p-glass"><option>필요해요</option><option>필요 없어요</option><option selected>아직 모르겠어요</option></select></label>
        </div>
        <label>함께 나올 음식<input id="p-food" type="text" placeholder="예: 한식 코스, 치킨·피자, 핑거푸드"></label>
        <label>연락처<input id="p-contact" type="text" placeholder="이름, 휴대폰 번호 또는 카카오톡 ID" required autocomplete="tel"></label>
        <label>남기실 말<textarea id="p-note" placeholder="예: 단 와인 싫어하는 분이 많아요, 잔 수거는 다음 날 오전에 가능해요"></textarea></label>
        <div class="hp" aria-hidden="true"><label>홈페이지<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
        <div class="consent">
          <label class="check"><input id="p-privacy" type="checkbox" required><span>[필수] 개인정보 수집·이용에 동의해요.</span></label>
          {pol}
        </div>
        <button class="btn wine" type="submit">견적 요청하기</button>
      </form>
      <div class="done" hidden role="status"></div>
    </div>
    <p class="formalt">폼이 번거로우시면 카톡으로 인원·날짜·예산만 보내 주셔도 돼요. <a class="textlink" href="#contact" data-contact>문의하기</a></p>
  </div>
</section>'''

# ---------------- 기업·명절 선물 ----------------
FAQ_EBOOK=[
 ('종이책인가요?','아니요. PDF 파일이에요. 휴대폰, 태블릿, 컴퓨터에서 볼 수 있고, 요약표와 시음 노트는 A4나 레터 용지에 인쇄해서 쓰시면 돼요.'),
 ('어떻게 받나요?','카카오톡으로 구매 의사를 남겨 주시면 계좌를 알려 드리고, 입금이 확인되면 PDF 파일을 카카오톡이나 이메일로 보내 드려요.'),
 ('와인을 전혀 몰라도 읽을 수 있나요?','네. 처음 와인을 알아 가는 분을 위해 만들었어요. 한 쪽에 주제 하나, 그림 하나라서 아무 쪽이나 펼쳐 읽어도 돼요.'),
 ('선물로 보낼 수 있나요?','네. 받으실 분의 카카오톡이나 이메일을 알려 주시면 그쪽으로 보내 드려요.'),
 ('환불이 되나요?','파일을 보내 드린 뒤에는 환불이 어려워요. 미리 보기 쪽을 충분히 살펴보고 구매해 주세요.'),
]
EBOOK_PAGES=[('cover','표지'),('steps','모든 와인의 5단계'),('grapes','먼저 알아 둘 품종 여섯'),('france','와인 지도: 프랑스'),('label','라벨 읽기'),('temperature','알맞은 온도로'),('pairing','페어링 한눈 표')]
def page_ebook(rel):
    shots=''.join(f'<figure><a href="{rel}assets/ebook/{k}.jpg" target="_blank" rel="noopener"><img src="{rel}assets/ebook/{k}.jpg" alt="전자책 미리 보기: {t}" loading="lazy" width="900" height="1165"></a><figcaption>{t}</figcaption></figure>' for k,t in EBOOK_PAGES[1:])
    return f'''
<style>#ebook .eb-top{{display:grid;grid-template-columns:1fr 340px;gap:40px;align-items:center}}#ebook .eb-top img{{width:100%;height:auto;border-radius:6px;box-shadow:0 10px 30px rgba(60,20,30,.18)}}#ebook .price{{font-size:1.6rem;font-weight:800;color:var(--wine);margin:14px 0 4px}}#ebook .price small{{font-size:.9rem;color:var(--muted);font-weight:500;margin-left:8px}}.eb-shots{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}}.eb-shots img{{width:100%;height:auto;border:1px solid #e8e0d6;border-radius:4px;display:block}}.eb-shots figcaption{{font-size:.88rem;color:var(--muted);margin-top:6px;text-align:center}}.eb-toc{{display:grid;grid-template-columns:repeat(2,1fr);gap:10px 28px;padding:0;list-style:none}}.eb-toc li{{border-top:1px solid #eadfd3;padding:10px 0}}.eb-toc b{{display:block}}.eb-toc span{{color:var(--muted);font-size:.92rem}}@media(max-width:820px){{#ebook .eb-top{{grid-template-columns:1fr}}#ebook .eb-top img{{max-width:260px}}.eb-shots{{grid-template-columns:repeat(2,1fr)}}.eb-toc{{grid-template-columns:1fr}}}}</style>
<section class="sec tight" id="ebook">
  <div class="wrap eb-top">
    <div>
      <div class="head" style="text-align:left;margin-bottom:0">
        <span class="kicker">와인 컨설턴트가 만든 PDF 전자책</span>
        <h1>와인 컨설턴트의<br>그림 와인 수업</h1>
        <p>와인 매장 진열대 앞에서 뭘 골라야 할지 막막했다면. 포도 한 알부터 라벨 읽기, 오늘 저녁 메뉴에 맞는 한 병까지 손그림으로 한 쪽에 하나씩 담았어요.</p>
      </div>
      <p class="price">12,900원<small>53쪽 PDF · 한식 페어링·요약표·시음 노트 포함</small></p>
      <div class="ctas"><a class="btn wine" href="#contact" data-contact>카톡으로 구매하기</a><a class="btn line" href="#inside">미리 보기</a></div>
    </div>
    <img src="{rel}assets/ebook/cover.jpg" alt="와인 컨설턴트의 그림 와인 수업 표지" width="900" height="1165">
  </div>
</section>

<section class="sec" id="inside">
  <div class="wrap">
    <div class="head">
      <span class="kicker">미리 보기</span>
      <h2>한 쪽에 주제 하나, 그림 하나</h2>
      <p>외울 필요 없이 그림으로 한 번에 보이게 만들었어요. 눌러서 크게 보세요.</p>
    </div>
    <div class="eb-shots">{shots}</div>
  </div>
</section>

<section class="sec" id="toc">
  <div class="wrap">
    <div class="head">
      <span class="kicker">차례</span>
      <h2>여섯 장과 부록</h2>
    </div>
    <ul class="eb-toc">
      <li><b>1장 포도나무와 포도</b><span>포도 한 알 속, 포도밭의 1년, 서늘한 곳과 따뜻한 곳, 떼루아</span></li>
      <li><b>2장 포도에서 잔까지</b><span>모든 와인의 5단계, 레드와 화이트, 거품, 스위트 와인, 오크통</span></li>
      <li><b>3장 알아 둘 품종 16가지</b><span>먼저 알 여섯, 레드 여섯, 화이트 넷, 바디 순서, 이게 좋다면 이것도</span></li>
      <li><b>4장 와인 지도</b><span>프랑스, 이탈리아, 스페인·포르투갈, 독일·오스트리아, 미국, 남미, 호주·뉴질랜드</span></li>
      <li><b>5장 맛보는 법</b><span>제대로 맛보기, 혀가 재는 다섯 가지, 향을 표현하는 말, 상한 와인 구별</span></li>
      <li><b>6장 사고, 따르고, 곁들이기</b><span>라벨 읽기, 가격 차이, 온도, 잔과 코르크, 보관, 페어링, 레스토랑 주문</span></li>
      <li><b>부록</b><span>인쇄용 한 장 요약표, 용어집, 한식과 와인, 3만 원 이하 좋은 와인 찾기, 와인 컨설턴트의 습관 열 가지, 시음 노트 2쪽</span></li>
    </ul>
  </div>
</section>

<section class="sec" id="flow">
  <div class="wrap">
    <div class="head">
      <span class="kicker">받는 방법</span>
      <h2>카톡 한 번이면 돼요</h2>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>카톡으로 구매 의사</h3><p>'와인 전자책 구매'라고 남겨 주세요. 받으실 카톡이나 이메일도 함께요.</p></div>
      <div class="step"><span class="n">2</span><h3>계좌이체</h3><p>계좌를 알려 드려요. 12,900원을 보내 주시면 돼요.</p></div>
      <div class="step"><span class="n">3</span><h3>PDF 받기</h3><p>입금을 확인하면 PDF 파일을 보내 드려요. 받은 날부터 계속 보실 수 있어요.</p></div>
    </div>
  </div>
</section>

<section class="sec" id="faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h2>많이 물어보시는 것</h2>
    </div>
    {faq_html(FAQ_EBOOK)}
    <div class="ctas" style="justify-content:center;margin-top:28px"><a class="btn wine" href="#contact" data-contact>카톡으로 구매하기</a></div>
  </div>
</section>
'''
def page_gift(rel):
    pol=PRIVACY_SNIPPET.format(items='회사·이름, 연락처, 수량, 예산, 요청 내용',rel=rel)
    return f'''
<section class="sec tight" id="gift">
  <div class="wrap">
    <div class="head">
      <span class="kicker">기업·명절 선물</span>
      <h1>보르도 5대 샤토부터 데일리까지,<br>예산에 맞춰 골라 드려요</h1>
      <p>거래처 명절 선물, 임직원 선물, 감사 인사 한 병. 받는 분과 예산을 알려 주시면 두세 가지로 추려 제안드리고, 세금계산서도 발행해 드려요.</p>
    </div>
    <div class="ctas" style="margin-top:0"><a class="btn wine" href="#ask">선물 문의하기</a><a class="btn line" href="#contact" data-contact>카톡으로 바로 문의</a></div>
    <a class="gsband" href="{rel}giftset/"><b>2027 설·연말연초 선물세트 예약</b><span>케이스에 담긴 1병·2병 세트 27종, 구성을 보고 예약하면 견적을 보내 드려요 →</span></a>
  </div>
</section>

<section class="sec" id="kinds">
  <div class="wrap">
    <div class="head">
      <span class="kicker">이런 선물</span>
      <h2>받는 분에 따라 다르게 골라요</h2>
    </div>
    <div class="gifts">
      <div class="gift"><span class="tag">명절 · 연말</span><h3>거래처 선물</h3><p>같은 예산이라도 이름이 알려진 와인과 숨은 보석 같은 와인은 느낌이 달라요. 받는 분들의 성향을 듣고 골라요. 수량이 많으면 원하시는 곳으로 바로 배송해 드릴 수 있어요.</p></div>
      <div class="gift"><span class="tag">임직원 · VIP</span><h3>특별한 한 병</h3><p>보르도 5대 샤토, 나파밸리, 빈티지 샴페인처럼 받자마자 알아보는 와인. 태어난 해 빈티지처럼 이야기가 있는 와인도 찾아 드려요.</p></div>
      <div class="gift"><span class="tag">감사 · 축하</span><h3>마음을 담은 한 병</h3><p>와인마다 산지와 맛, 어울리는 음식을 적은 소개 카드를 함께 넣어 드려요. 받는 분이 와인을 잘 몰라도 편하게 드실 수 있게요.</p></div>
    </div>
  </div>
</section>

<section class="sec" id="range">
  <div class="wrap">
    <div class="head">
      <span class="kicker">예산별 제안</span>
      <h2>예산을 말씀해 주시면<br>그 안에서 가장 좋은 걸 찾아요</h2>
      <p>정확한 가격은 카카오톡으로 안내드려요. 수량이 많으면 수량에 맞춰 다시 맞춰 드려요.</p>
    </div>
    <dl class="ranges">
      <div><dt>부담 없는 선물</dt><dd><b>여러 분께 드리는 명절 선물</b><span>데일리로 즐기기 좋은 와인</span></dd></div>
      <div><dt>기본 선물</dt><dd><b>호텔에 납품되는 와인</b><span>선물로 건네도 손색없는 한 병</span></dd></div>
      <div><dt>특별한 분께</dt><dd><b>그랑 크뤼 샴페인 · 부르고뉴 · 나파밸리</b><span>이름만 들어도 아는 산지</span></dd></div>
      <div><dt>프리미엄</dt><dd><b>보르도 5대 샤토 · 빈티지 샴페인</b><span>VIP·대표님께 드리는 한 병</span></dd></div>
    </dl>
    <div class="setbottles">{''.join(bottle(rel,k,c) for k,c in GIFT_BOTTLES)}</div>
  </div>
</section>

<section class="sec" id="flow">
  <div class="wrap">
    <div class="head">
      <span class="kicker">진행 순서</span>
      <h2>문의부터 받으실 때까지</h2>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>예산과 수량, 받는 분</h3><p>1병 예산, 몇 병인지, 누가 받으시는지 알려 주세요. 필요한 날짜도요.</p></div>
      <div class="step"><span class="n">2</span><h3>두세 가지 제안</h3><p>예산 안에서 두세 가지를 골라 가격과 함께 카톡으로 보내 드려요. 와인마다 왜 골랐는지도 적어 드려요.</p></div>
      <div class="step"><span class="n">3</span><h3>세금계산서와 전달</h3><p>계좌이체로 결제하시면 세금계산서를 발행해 드려요. 매장 픽업, 사무실 배송, 수량이 많으면 직접 배송으로 전달해요.</p></div>
    </div>
  </div>
</section>

<section class="sec" id="faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h2>많이 물어보시는 것</h2>
    </div>
    {faq_html(FAQ_GIFT)}
  </div>
</section>
<section class="sec" id="ask">
  <div class="wrap">
    <div class="head">
      <span class="kicker">선물 문의</span>
      <h2>견적 요청을 남겨 주세요</h2>
      <p>영업일 하루 안에 제안을 보내 드려요.</p>
    </div>
    <div class="formbox">
      <form id="f-gift" data-kind="gift" novalidate="">
        <div class="row">
          <label>회사·이름<input id="g-name" type="text" placeholder="예: OO주식회사 김OO" required autocomplete="organization"></label>
          <label>수량<input id="g-qty" type="text" placeholder="예: 12병, 30세트" required></label>
        </div>
        <div class="row">
          <label>1병 예산<input id="g-budget" type="text" placeholder="예: 1병 5만원, 또는 총 100만원"></label>
          <label>필요한 날<input id="g-date" type="text" placeholder="예: 설 일주일 전, 12월 20일"></label>
        </div>
        <label>받는 분<input id="g-to" type="text" placeholder="예: 거래처 대표님들, 임직원, 와인 좋아하는 분"></label>
        <div class="row">
          <label>세금계산서<select id="g-tax"><option selected>필요해요</option><option>필요 없어요</option></select></label>
          <label>연락처<input id="g-contact" type="text" placeholder="휴대폰 번호 또는 이메일" required autocomplete="tel"></label>
        </div>
        <label>남기실 말<textarea id="g-note" placeholder="예: 선물 포장이 필요해요, 받는 분이 단 와인을 좋아해요"></textarea></label>
        <div class="hp" aria-hidden="true"><label>홈페이지<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
        <div class="consent">
          <label class="check"><input id="g-privacy" type="checkbox" required><span>[필수] 개인정보 수집·이용에 동의해요.</span></label>
          {pol}
        </div>
        <button class="btn wine" type="submit">선물 문의하기</button>
      </form>
      <div class="done" hidden role="status"></div>
    </div>
    <p class="formalt">폼이 번거로우시면 카톡으로 예산·수량만 보내 주셔도 돼요. <a class="textlink" href="#contact" data-contact>문의하기</a></p>
  </div>
</section>'''

# ---------------- 매장 안내 ----------------
def page_delivery(rel):
    return f'''
<section class="sec tight" id="delivery">
  <div class="wrap">
    <div class="head">
      <span class="kicker">배송 안내</span>
      <h1>매장에서 결제하시면<br>퀵·택배로 보내 드려요</h1>
      <p>와인 같은 주류는 법으로 방문 없는 비대면 판매가 막혀 있어요. 그래서 와인은 한 번 매장에 오셔서 결제하신 뒤에 받는 방법을 고르실 수 있어요.</p>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>매장 픽업</h3><p>카톡으로 주문하고 방문 시간을 예약해 주세요. 미리 결제하셔도 되고, 오셔서 결제하셔도 돼요.</p></div>
      <div class="step"><span class="n">2</span><h3>매장 결제 후 퀵·택배</h3><p>매장에서 결제하신 와인은 원하시는 곳으로 퀵이나 택배로 보내 드려요. 택배비는 6,000원부터(지역·수량에 따라 달라요), 퀵은 따로 안내드려요.</p></div>
      <div class="step"><span class="n">3</span><h3>논알콜 와인은 택배 가능</h3><p>알코올 1% 미만 논알콜 와인은 주류가 아니라서 방문 없이 결제하고 택배로 받으실 수 있어요. <a href="{rel}wines/?q=논알콜">논알콜 와인 보기 →</a></p></div>
    </div>
  </div>
</section>

<section class="sec" id="law">
  <div class="wrap doc">
    <div class="head">
      <span class="kicker">왜 매장 결제가 필요한가요?</span>
      <h2>주류 통신판매 규정</h2>
    </div>
    <p>국세청 「주류의 통신판매에 관한 명령위임 고시」는 전화·인터넷 등으로 주문받아 주류를 파는 통신판매를 전통주 등 일부만 허용하고 있어요. 와인, 위스키, 맥주 같은 일반 주류는 매장 방문 없이 카톡·전화로 주문받고 이체받아 택배로 보내는 판매가 금지돼 있어요.</p>
    <p>2020년 4월부터는 앱·온라인으로 미리 주문하고 결제하는 '스마트오더'가 허용됐어요. 하지만 이때도 주류는 손님이 매장에 와서 직접 받아야 해요. 판매자가 손님 얼굴을 보고 성인인지 확인하라는 뜻이에요.</p>
    <p class="note" style="margin-top:18px"><b>"그냥 택배로 보내 주세요"는 받아 드릴 수 없어요.</b> 매장에서 결제하지 않은 와인을 택배로 보내 달라고 하시는 건 법을 어겨 달라고 부탁하시는 것이에요. 판매한 매장이 처분을 받을 수 있는 일이라, 오래 거래한 손님께도 똑같이 안내드리고 있어요. 매장에 한 번 오셔서 결제해 주시면 그 와인은 택배로 보내 드려요.</p>
  </div>
</section>

<section class="sec" id="delivery-faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h2>배송 문의</h2>
    </div>
    {faq_html(FAQ_DELIVERY)}
    <div class="ctas"><a class="btn wine" href="{rel}shop/">매장 위치·영업시간 보기</a><a class="btn line" href="#contact" data-contact>카톡으로 주문하기</a></div>
  </div>
</section>'''

def page_shop(rel):
    return f'''
<section class="sec tight" id="shop">
  <div class="wrap">
    <div class="shopgrid">
      <div>
        <span class="kicker">매장 안내</span>
        <h1>성수동 땡큐와인</h1>
        <p class="addr">{SITE['address']}</p>
        {hours_html()}
        <p class="muted small" style="margin-top:10px">연락처 {PHONE}</p>
        <div class="ctas"><a class="btn wine" href="{MAP_NAVER}" target="_blank" rel="noopener">네이버 지도에서 보기</a><a class="btn line" href="{MAP_KAKAO}" target="_blank" rel="noopener">카카오맵</a><button class="btn line" type="button" data-copy-text="{SITE['address']}">주소 복사</button></div>
      </div>
      <ul class="shoplist">
        <li><b>한 병 고르기</b><span>어떤 자리인지, 무엇과 드실지, 편한 가격대. 세 가지만 말씀해 주시면 자리에서 골라 드려요.</span></li>
        <li><b>매장 픽업</b><span>카톡으로 미리 주문해 두면 들르셔서 바로 가져가실 수 있어요.</span></li>
        <li><b>시음회 · 모임</b><span>멤버 시음회와 모임을 매장에서 열어요. 일정은 카카오톡과 인스타그램으로 알려 드려요.</span></li>
        <li><b>모임·선물 상담</b><span>모임 와인과 기업 선물은 카톡으로 먼저 상담해 주세요.</span></li>
      </ul>
    </div>
  </div>
</section>

<section class="sec" id="order">
  <div class="wrap">
    <div class="head">
      <span class="kicker">픽업·배송 안내</span>
      <h2>카톡으로 주문, 예약하고 방문</h2>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>카톡·문자로 주문</h3><p>와인 이름만 보내 주시면 준비해 둘게요.</p></div>
      <div class="step"><span class="n">2</span><h3>방문 예약</h3><p>땡큐와인은 방문 전 예약이 꼭 필요해요. 오실 시간을 카톡으로 정해 주세요.</p></div>
      <div class="step"><span class="n">3</span><h3>결제하고 받기</h3><p>미리 결제하고 매장에서 받아 가셔도 되고, 오셔서 결제하셔도 돼요. 매장에서 결제하신 와인은 원하시는 곳으로 퀵이나 택배로 보내 드려요. 배송비는 따로 안내드려요.</p></div>
    </div>
    <p class="note" style="margin-top:18px"><b>와인은 매장 결제 후에 퀵·택배로 보내 드려요.</b> 주류는 법(국세청 주류 통신판매 규정)으로 방문 없는 비대면 판매가 막혀 있어요. 매장에서 결제하지 않은 와인을 "그냥 택배로 보내 달라"고 하시는 건 주류법 위반을 부탁하시는 것이라 받아 드릴 수 없어요. <a href="{rel}delivery/">배송 안내 자세히 보기 →</a></p>
    <p class="note" style="margin-top:10px">논알콜 와인(알코올 1% 미만)은 매장 방문 없이 결제하고 택배나 퀵으로 받아 보실 수 있어요. 배송비는 따로 안내드려요.</p>
  </div>
</section>

{members_section(rel)}

<section class="sec" id="follow">
  <div class="wrap">
    <div class="head">
      <span class="kicker">소식</span>
      <h2>새 와인과 행사 소식은 여기서</h2>
    </div>
    <div class="ctas" style="margin-top:0"><a class="btn line" href="{SITE['blog']}" target="_blank" rel="noopener">네이버 블로그</a><a class="btn line" href="{SITE['insta']}" target="_blank" rel="noopener">인스타그램 @{SITE['insta_id']}</a><a class="btn line" href="{rel}blog/">사이트에서 글 보기</a></div>
  </div>
</section>'''

# ---------------- 소개 ----------------
# 신규 오픈 매장 와인리스트 컨설팅(유료, 11/26 도하). 가격과 구성은 여기 한 곳에서 고쳐요.
CONSULT=[
 ('리스트','50만 원','어떤 와인을 들일지 정해 드려요',
  ['상담 1회 (60분, 온라인 가능)','와인 15종까지, 스타일과 가격대를 고르게','와인마다 한 줄 설명, 권장 판매가, 수입사 안내','7일 안에 전달, 수정 1회']),
 ('리스트와 메뉴판','100만 원','메뉴판과 직원 설명까지 준비해 드려요',
  ['와인 20종까지, 위 구성 전부','원가·판매가·마진 표','인쇄용 메뉴판 (PDF)','직원용 와인 설명 카드','첫 발주 수량 제안','14일 안에 전달, 수정 2회']),
 ('오픈 동행','150만 원','오픈 전 교육과 오픈 뒤 점검까지',
  ['와인 30종까지, 위 구성 전부','직원 교육 1회 (방문 또는 온라인)','와인잔·보관·서빙 준비 점검','오픈 한 달 뒤 리스트 조정 1회']),
]
CONSULT_LINE='리스트 '+CONSULT[0][1]+', 리스트와 메뉴판 '+CONSULT[1][1]+', 오픈 동행 '+CONSULT[2][1]+'(부가세 별도)'
def consult_section(rel):
    cards=''.join(f'<div class="set"><span class="who">{n}</span><span class="range">{pr}</span><span class="one">{one}</span><ul>{"".join("<li>"+i+"</li>" for i in items)}</ul></div>' for n,pr,one,items in CONSULT)
    return f'''
<section class="sec tight" id="consulting">
  <style>#consulting .sets{{grid-template-columns:repeat(3,1fr)}}#consulting .set ul li{{display:block;position:relative;border:0;padding:0 0 0 14px;color:var(--ink)}}#consulting .set ul li::before{{content:"";position:absolute;left:0;top:.72em;width:5px;height:5px;border-radius:50%;background:var(--wine)}}#consulting .set .one{{color:var(--muted);font-size:.92rem}}@media(max-width:820px){{#consulting .sets{{grid-template-columns:1fr}}}}</style>
  <div class="wrap">
    <div class="head">
      <span class="kicker">신규 오픈 매장 와인리스트 컨설팅</span>
      <h2>새로 여는 매장의 와인리스트를<br>처음부터 같이 짜 드려요</h2>
      <p>와인샵, 와인바, 식당을 여는 사장님께. 매장 콘셉트와 손님, 음식, 가격대를 듣고 팔리는 구성으로 리스트를 만들어 드려요. 상담과 전달은 온라인으로도 가능해요.</p>
    </div>
    <div class="sets">{cards}</div>
    <p class="postsnote">문의, 상담, 리스트 초안, 수정, 최종본 전달 순서로 진행해요. 부가세 별도이고, 와인 값과 메뉴판 인쇄비는 포함되지 않아요.</p>
    <div class="ctas"><a class="btn wine" href="#contact" data-contact>컨설팅 문의하기</a></div>
  </div>
</section>'''

def page_about(rel):
    return f'''
<section class="sec tight" id="about">
  <div class="wrap">
    <div class="head">
      <span class="kicker">땡큐와인 소개</span>
      <h1>와인을 고르는 일부터<br>자리를 준비하는 일까지</h1>
      <p>땡큐와인은 서울 성수동에서 와인을 파는 데서 그치지 않고, 모임과 행사에 맞는 와인 구성, 기업·명절 선물, 와인잔 대여, 와인 강의와 시음회까지 한 사람이 끝까지 맡는 <b>와인 토탈 서비스</b>예요. 집에서 마실 한 병을 고르는 손님부터 30명 송년회, 거래처 여러 곳에 보내는 명절 선물까지 같은 방식으로 챙겨요.</p>
    </div>
    <ul class="checks">
      <li>모임·행사 와인 구성과 견적, 와인잔 대여, 행사장 배송·수거</li>
      <li>기업·명절 선물 와인 구성과 제안</li>
      <li>매장 구매와 미리 주문(성동구 성덕정길 109 2층), 와인 목록에 없는 가격은 카카오톡 1:1 안내</li>
      <li>와인 매너·와인 인문학 강의, 시음회 진행</li>
      <li><span>신규 오픈 매장 <a class="textlink" href="#consulting">와인리스트 컨설팅</a>(유료)</span></li>
      <li>멤버 시음회·모임(멤버십은 현재 초대제로 운영)</li>
      <li><span>와인 수입사 <b>선샤인와인</b>, 와인 강사·인플루언서 매칭 <a class="textlink" href="{SITE['corkmatch']}" target="_blank" rel="noopener">코르크매치</a>와 함께</span></li>
    </ul>
    <div class="ctas"><a class="btn wine" href="{rel}gathering/">모임 와인 견적 받기</a><a class="btn line" href="{rel}gift/">기업·명절 선물 문의</a><a class="btn line" href="{rel}shop/">매장 안내</a></div>
  </div>
</section>{consult_section(rel)}
<section class="sec" id="doha">
  <div class="wrap">
    <div class="aboutgrid">
      <figure class="portrait"><img src="{rel}assets/img/doha.webp" alt="와인잔을 든 와인 컨설턴트 이도하" width="760" height="1168"><figcaption>와인 컨설턴트 이도하 · Wine Consultant</figcaption></figure>
      <div class="abouttext">
        <span class="kicker">대표 소개</span>
        <h2 class="big">와인은 취하려고가 아니라<br>대화를 풍성하게 하려고<br>마시는 거예요</h2>
        <p>안녕하세요, 땡큐와인을 운영하는 와인 컨설턴트 이도하입니다. 와인바로 시작했다가, 한자리에 머물기보다 사람들을 만나 그 자리에 맞는 와인을 골라 드리는 일이 더 맞는다는 걸 알고 지금의 땡큐와인으로 바꿨어요. 지금은 모임과 회사, 대표님들의 와인을 담당하고 있어요.</p>
        <p>땡큐와인에서는 세 가지만 여쭤봐요. 어떤 자리인지, 무엇과 함께 드실지, 어느 정도 예산이 편하신지. 이 세 가지만 알면 만족도가 가장 높은 와인을 찾아 드릴 수 있거든요. 와인을 잘 몰라도 괜찮아요. 아는 척하지 않아도 되는 자리를 만드는 게 제 일이에요.</p>
        <h3>하는 일</h3>
        <ul class="checks one">
          <li>땡큐와인 운영, 모임·행사·기업 선물 와인 컨설팅</li>
          <li>와인 매너, 와인 인문학 강의와 시음회 진행</li>
          <li>와인 수입사 선샤인와인 운영</li>
          <li><span>와인 강사·인플루언서 매칭 <a class="textlink" href="{SITE['corkmatch']}" target="_blank" rel="noopener">코르크매치</a> 운영</span></li>
        </ul>
        <h3>2027년 6월, 와이너리 크루즈</h3>
        <p>땡큐와인 멤버들과 크루즈를 타고 와이너리를 둘러보는 여행을 준비하고 있어요. 각자 예약하고 같이 떠나는 모임이에요. 궁금하시면 카톡으로 물어봐 주세요.</p>
        <div class="ctas"><a class="btn wine" href="#contact" data-contact>문의하기</a><a class="btn line" href="{rel}p/121-fe658d91b7e590dc/">121 미팅 자료</a><a class="btn line" href="{SITE['blog']}" target="_blank" rel="noopener">블로그</a><a class="btn line" href="{SITE['insta']}" target="_blank" rel="noopener">인스타그램</a></div>
      </div>
    </div>
  </div>
</section>'''

# ---------------- 블로그 글 (posts_raw/ → /posts/<slug>/) ----------------
import html as _html
POSTS=[]
POSTS_RAW=os.path.join(HERE,'posts_raw')
SERVICE={'gathering':('모임 와인 견적 받기','gathering/','모임에 이 와인을 쓰고 싶으시면 인원과 예산만 알려 주세요. 구성과 가격은 카톡으로 1:1 안내해 드려요.'),
         'gift':('선물 와인 문의하기','gift/','선물로 생각하신다면 수량과 예산만 알려 주세요. 가격은 카톡으로 1:1 안내해 드려요.'),
         'shop':('매장 안내 보기','shop/','이 와인이 궁금하시면 카톡으로 물어봐 주세요. 가격은 1:1로 안내해 드려요.'),
         'app':('앱 받기·알림 켜기','app/','특가·신규 입고 소식을 먼저 받고 싶으시면 홈 화면에 추가하고 알림을 켜 주세요. 궁금한 점은 카톡으로 물어봐 주세요.')}
PRICE_RE=_re.compile(r'\d{1,3}(?:,\d{3})+\s*원|\d+\s*만\s*\d*\s*천?\s*원(?!대)')
WARNINGS=[]

# ── 글 속 금액 정리 (사이트 원칙: 가격은 가격대만, 택배 안내 없음) ──
# PRICE_MODE  'none' = 금액·가격대가 든 문장을 통째로 삭제, 택배 문장도 삭제 (기본. 2026-11-15 도하: 블로그·인스타엔
#                      와인 가격도 '몇만원대' 같은 가격대도 쓰지 않음. 시음회·강의 참가비, 멤버 등록 기준 문장은 남김)
#             'band' = 1만원 이상 금액을 '8만원대'처럼 가격대로 바꾸고 택배 문장은 삭제 (11/3~11/15 방식)
#             'wine' = 1만5천원 이상(와인값으로 보이는 금액)만 가격대로, 택배비·콜키지는 그대로
#             'keep' = 네이버 글 그대로
PRICE_MODE='none'
_ANY_AMT=_re.compile(r'\d{1,3}(?:,\d{3})+\s*원|\d{4,}\s*원|\d+\s*만\s*\d*\s*천?\s*원|\d+\s*천\s*원|만원대|천원대|원대')
_FEE_KEEP=_re.compile(r'참가비|회비|수강료|강의료|강의|클래스|세미나|워크숍|멤버')
def sanitize_title(t):
    if PRICE_MODE!='none' or not t: return sanitize_text(t)
    t=t.replace('와인 디렉터','와인 컨설턴트').replace('와인디렉터','와인 컨설턴트')
    for a,b in WORD_RULES: t=t.replace(a,b)
    t=_re.sub(r'(?:\d[\d,]*\s*[~∼〜\-–]\s*)?\d[\d,]*\s*(?:만\s*\d*\s*천?\s*|천\s*)?원대?\s*(?:이하|이상|미만|이내|안팎|내외|정도|선|대)?\s*(?:의|짜리|에)?','',t)
    return _re.sub(r'\s{2,}',' ',t).strip(' ,·|-~')
SANITIZE_STATS={'amounts':0,'parcel':0}
_AMT=r'(\d{1,3}(?:,\d{3})+|\d{4,})'
_MAN=r'(\d+)\s*만\s*(\d)?\s*천?'
_KEEP=r'(?!\s*(?:대|이상|이하|미만|이내|초과|안팎|내외|정도|선에|선으로|부터|까지|쯤|가량|넘))'   # 이미 범위 표현이면 그대로
def _won(s): return int(s.replace(',',''))
def _band(won): return f'{won//10000}만원대'
def sanitize_text(t,mode=None):
    mode=mode or PRICE_MODE
    if not t: return t
    t=t.replace('와인 디렉터','와인 컨설턴트').replace('와인디렉터','와인 컨설턴트').replace('Wine Director','Wine Consultant')   # 직함은 와인 컨설턴트(11/2 도하)
    for a,b in WORD_RULES: t=t.replace(a,b)
    if mode=='keep': return t
    thr=10000 if mode=='band' else 15000
    out=[]
    if mode=='none':
        for ln in t.split('\n'):
            kept=[]
            for x in _re.split(r'(?<=[.!?。])\s+',ln):
                if _PARCEL.search(x): SANITIZE_STATS['parcel']+=1; continue
                if _ANY_AMT.search(x) and (not _FEE_KEEP.search(x) or '가입비' in x): SANITIZE_STATS['amounts']+=1; continue
                kept.append(x)
            ln=' '.join(kept).strip()
            if ln: out.append(ln)
        return '\n'.join(out)
    for ln in t.split('\n'):
        if mode=='band' and '택배' in ln:
            sents=_re.split(r'(?<=[.!?。])\s+',ln)
            kept=[x for x in sents if '택배' not in x]
            SANITIZE_STATS['parcel']+=len(sents)-len(kept)
            ln=' '.join(kept).strip()
            if not ln: continue
        def rng(m):
            a,b=_won(m.group(1)),_won(m.group(2))
            if a<thr or b<thr: return m.group(0)
            SANITIZE_STATS['amounts']+=1; return f'{a//10000}만~{b//10000}만원대'
        ln=_re.sub(_AMT+r'\s*[~∼〜\-–]\s*'+_AMT+r'\s*원'+_KEEP,rng,ln)
        def one(m):
            w=_won(m.group(1))
            if w<thr: return m.group(0)
            SANITIZE_STATS['amounts']+=1; return _band(w)
        ln=_re.sub(_AMT+r'\s*원'+_KEEP,one,ln)
        def man(m):
            w=int(m.group(1))*10000+(int(m.group(2))*1000 if m.group(2) else 0)
            if w<thr: return m.group(0)
            SANITIZE_STATS['amounts']+=1; return _band(w)
        ln=_re.sub(_MAN+r'\s*원'+_KEEP,man,ln)
        out.append(ln)
    return '\n'.join(out)
def sanitize_blocks(blocks,mode=None):
    res=[]
    for b in blocks:
        b=dict(b)
        for k in ('text','caption','alt'):
            if isinstance(b.get(k),str): b[k]=sanitize_text(b[k],mode)
        if b.get('type') in ('p','quote','h2') and not (b.get('text') or '').strip(): continue   # 택배 문장만 있던 문단은 통째로 제거
        if b.get('type') in ('p','quote') and _OLD_LINES.match(strip_md(b.get('text') or '').strip()): continue   # 옛 꼬리 안내 줄 제거
        res.append(b)
    return res

def esc(s): return _html.escape(str(s if s is not None else ''),quote=True)
def short(t,n=150):
    t=(t or '').strip()
    if len(t)<=n+5: return t
    cut=t[:n]; i=max(cut.rfind('. '),cut.rfind('요. '),cut.rfind('다. '))
    return (cut[:i+1] if i>40 else cut.rstrip()+'…')
def strip_md(t): return _re.sub(r'\*\*|==','',t or '')
def inline(t):
    t=esc(t)
    t=_re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',t,flags=_re.S)
    t=_re.sub(r'==(.+?)==',r'<mark>\1</mark>',t,flags=_re.S)
    return t
def parse_date(s):
    m=_re.search(r'(\d{4})\D+(\d{1,2})\D+(\d{1,2})',str(s or ''))
    return f'{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}' if m else ''
def kdate(iso):
    if not iso: return ''
    y,m,d=iso.split('-'); return f'{int(y)}년 {int(m)}월 {int(d)}일'
def split_title(t):
    t=_re.sub(r'\s*:\s*네이버 블로그\s*$','',str(t or '')).strip()
    i=t.find('｜')
    if i<0: i=t.find('|')
    return (t[:i].strip(),t[i+1:].strip()) if i>0 else (t,'')
BULLET=_re.compile(r'^[•·▪◦‣\-–]\s*(.+)$')
def para_html(text):
    out=[];buf=[];ul=[]
    def flush_p():
        if buf: out.append('<p>'+'<br>'.join(inline(x) for x in buf)+'</p>'); buf.clear()
    def flush_ul():
        if ul: out.append('<ul>'+''.join('<li>'+inline(x)+'</li>' for x in ul)+'</ul>'); ul.clear()
    for ln in (text or '').split('\n'):
        s=ln.strip()
        if not s: continue
        m=BULLET.match(s)
        if m: flush_p(); ul.append(m.group(1))
        else: flush_ul(); buf.append(s)
    flush_p(); flush_ul()
    return ''.join(out)
def facts_from(texts):
    rows=[]
    for text in texts:
        for ln in text.split('\n'):
            s=strip_md(ln.strip()); s=BULLET.sub(r'\1',s)
            m=_re.match(r'^([^:：]{1,14})\s*[:：]\s*(.+)$',s)
            if m: rows.append((m.group(1).strip(),m.group(2).strip()))
    return rows
def faq_from(texts):
    pairs=[]; q=None; a=[]
    for text in texts:
        for ln in text.split('\n'):
            s=ln.strip()
            if not s: continue
            isq=(s.startswith('**') and s.endswith('**')) or (s.endswith('?') and len(s)<80 and q is None) or (s.endswith('?') and a)
            if isq:
                if q and a: pairs.append((strip_md(q),' '.join(a)))
                q=strip_md(s).strip(); a=[]
            elif q: a.append(strip_md(s))
    if q and a: pairs.append((q,' '.join(a)))
    return pairs

# ── 네이버 글 정리: 공통 꼬리말(연락처·배송 안내) 제거, 해시태그 → 태그, 관련 글 링크 정리 ──
FOOTER_MARKS=('🥂 와인으로 연결되는 사람과 경험','와인으로 연결되는 사람과 경험','방문 픽업 및 배송 방법 안내','방문 픽업 및 택배·퀵 배송 안내','✔ 택배& 퀵 배송 안내','✔ 업장 방문하여 결제 또는 픽업 필수','📩 상담 · 문의','🍷땡큐와인 멤버십 가입','땡큐와인 멤버십 가입')
BAN_TAG=('택배','배송','답례품','웨딩','결혼','배달','원대','만원','가격','와인샵')          # 사이트 원칙: 택배·배달 안내 없음, 웨딩 답례품 언급 없음
EXCLUDE_TITLE=_re.compile(r'택배|배송 안내|배송 방법')
HASHTAG_LINE=_re.compile(r'^(#\S+\s*)+$')
URL_ONLY=_re.compile(r'^https?://\S+$')
NAVER_CATS={'멤버십 와인 커뮤니티 땡큐와인'}
_NOT_HEAD=_re.compile(r'^[\d@+]|[●○★☆]|^\d{2,3}-\d{3,4}-\d{4}$')
# 옛 글 표현 정리(2026-11-19 도하 OK): 땡큐와인을 가리키는 '와인샵'은 땡큐와인/매장으로, 답례품은 선물로. 일반적인 뜻의 '와인샵'(에노테카 뜻풀이, '일반 와인샵')은 그대로
WORD_RULES=[('땡큐와인(성수동 와인샵)','땡큐와인(성수동 매장)'),('서울숲 와인샵 땡큐와인','서울숲 땡큐와인'),('와인샵 땡큐와인','땡큐와인'),
 ('성수동 와인샵&바 한낮의밤','성수동 땡큐와인 · 한낮의밤'),('성수동 와인샵,','성수동 땡큐와인,'),('성수동 와인샵','성수동 땡큐와인'),('와인샵 겸 바 한낮의밤','와인 매장 겸 바 한낮의밤'),
 ('작은 와인샵이에요','작은 와인 매장이에요'),('와인샵이라 와인은','와인 매장이라 와인은'),('와인샵 공간이라','와인을 파는 공간이라'),('요즘 와인샵에서','요즘 매장에서'),
 ('와인샵에서 가장 자주 듣는','매장에서 가장 자주 듣는'),('막상 와인샵에 가면','막상 매장에 오시면'),('단순한 와인샵을 넘어','단순히 와인을 파는 곳을 넘어'),
 (', 결혼식 답례품',''),('결혼식 답례품','기념 선물'),('웨딩 답례품','기념 선물'),('기업 답례품','기업 선물'),('비즈니스 답례품','비즈니스 선물'),('선물이나 답례품으로','선물이나 행사 기념품으로'),('답례품','선물'),
 ('인스타그램 @middaynight109','인스타그램 @thankyouwine'),('thankyouwine@gmail.com',SITE['email'])]   # 옛 글 메일도 도메인 메일로(11/29)
# 옛 글(한낮의밤 시절) 꼬리 안내 줄: 옛 영업시간·휴무, 택배 안내, 옛 서명 줄은 사이트에 싣지 않음(영업시간은 사이트에 안 넣기로, 11/19 도하)
_OLD_LINES=_re.compile(r'^(와인 재고 확인 & 가격 문의|010-8078-7493|영업시간\s*:?|오후 5시 ~ 12시|정기휴무\s*:?|매주 화요일|예약 및 문의\s*:?|매장 방문 결제시 전국 배송 가능.*|6병 이상 구매시 서울 전지역 퀵\s?배송비 무료)$')
_PARCEL=_re.compile(r'택배|전국 ?배송|무료 ?배송|무료로 배송|비대면 배송|예약 시 서울 전 ?지역 퀵')   # 방문 결제 없이 퀵 보내는 것처럼 읽히는 문장(11/27)
_SENT_END=_re.compile(r'[.,。!…:]$|(?:요|다|죠|까|네|니다|세요|어요|아요|해요|예요|에요|습니다)$')
def _bold_line(b):
    raw=(b.get('text') or '').strip()
    return b.get('type')=='p' and raw.startswith('**') and raw.endswith('**') and raw.count('**')==2 and '\n' not in raw
def clean_blocks(blocks):
    cut=len(blocks)
    for i,b in enumerate(blocks):
        t=strip_md(b.get('text') or '').strip()
        if b.get('type') in ('h2','p') and t and any(t.startswith(m) or m in t[:40] for m in FOOTER_MARKS): cut=i; break
    blocks=list(blocks[:cut])
    while blocks and blocks[-1].get('type')=='hr': blocks.pop()
    out=[]; tags=[]
    for i,b in enumerate(blocks):
        if b.get('type')=='p':
            sline=strip_md(b.get('text') or '').strip()
            if HASHTAG_LINE.match(sline):
                tags+=[w.lstrip('#') for w in sline.split()]; continue
            if URL_ONLY.match(sline):
                nxt=blocks[i+1] if i+1<len(blocks) else None
                if not (nxt and nxt.get('type')=='link' and nxt.get('href')): out.append({'type':'link','href':sline})
                continue
            if sline.startswith('▲ 관련 글') and any(x.get('type')=='link' or URL_ONLY.match(strip_md(x.get('text') or '').strip()) for x in blocks[i+1:i+3]): continue
            raw=(b.get('text') or '').strip()
            if _bold_line(b) and 2<len(sline)<=60 and not sline.endswith('?') and not _SENT_END.search(sline) and not _NOT_HEAD.search(sline):
                nxt=next((x for x in blocks[i+1:i+4] if x.get('type') in ('p','quote','li','h2')),None)
                if len(sline)<=24 or not (nxt and _bold_line(nxt)):      # 굵은 문장이 줄줄이 이어지면 강조 본문이지 소제목이 아님
                    b=dict(b); b['type']='h2'; b['text']=sline
        if b.get('type')=='h2':
            sline=strip_md(b.get('text') or '').strip()
            if len(sline)>45 or (len(sline)>24 and _SENT_END.search(sline)) or _NOT_HEAD.search(sline):   # 긴 문장·연락처·평점 줄은 소제목이 아니라 강조 본문
                b=dict(b); b['type']='p'; b['text']='**'+sline+'**'
        out.append(b)
    tags=[x for x in dict.fromkeys(tags) if x and not any(bw in x for bw in BAN_TAG)]
    return out,tags
def _has_batchim(ch):
    o=ord(ch)
    if 0xAC00<=o<=0xD7A3: return (o-0xAC00)%28!=0
    if ch.isdigit(): return ch in '013678'
    return False
def eun_neun(w): return '은' if w and _has_batchim(w[-1]) else '는'
def ieyo(w): return '이에요' if w and _has_batchim(w[-1]) else '예요'
def point_summary(main,blocks):
    for i,b in enumerate(blocks[:-1]):
        t=strip_md(b.get('text') or '').strip()
        if t.startswith('무엇보다 중요한 포인트는 바로') and blocks[i+1].get('type') in ('p','h2'):
            pt=strip_md(blocks[i+1].get('text') or '').strip().rstrip('.')
            pt=_re.sub(r'(이)?라는\s*(것|점)$','',pt).strip()
            if not pt: return ''
            if _re.search(r'(다|요)$',pt): return f'{main}{eun_neun(main)} {pt}.'
            return f'{main}{eun_neun(main)} {pt}{ieyo(pt)}.'
    return ''
def guess_category(main,title):
    t=title
    if any(k in t for k in ('선물','답례품','기업','행사','모임','송년회','명절','연말','납품','특판','단체','파티','시음회')): return '모임·선물'
    if '｜' not in title and '|' not in title and any(k in main for k in ('이야기','방법','차이','뜻','기초','용어','고르','읽는','보관','온도','디캔팅','페어링','추천','이유','역사')): return '와인 이야기'
    return '와인 소개'

def _meta_all():
    fn=os.path.join(HERE,'posts_meta.json')
    if not os.path.exists(fn): return {}
    return {k:v for k,v in json.load(open(fn,encoding='utf-8')).items() if not k.startswith('_')}
def _find_meta(meta,logNo,title):
    if logNo in meta: return meta[logNo]
    for k,v in meta.items():
        if v.get('match') and v['match'] in title: return v
    return {}

def _first_sentence(blocks):
    # 첫 문단(20자 넘는 p)부터 문장이 끝날 때까지 줄을 이어 붙여 한 줄 요약으로
    texts=[(b['type'],strip_md(b.get('text') or '').split('\n')[0].strip()) for b in blocks if b.get('type') in ('p','quote','li','h2')]
    start=next((i for i,(t,x) in enumerate(texts) if t=='p' and len(x)>20),None)
    if start is None: start=next((i for i,(t,x) in enumerate(texts) if len(x)>15),None)
    if start is None: return ''
    acc=''
    for t,x in texts[start:start+4]:
        if not x: break
        acc=(acc+' '+x).strip()
        if _re.search(r'[.!?。…]$|(?:요|다|죠|까|니다)$',x) or len(acc)>=120: break
    return acc
HIDE_LOGNOS={'224240070422','224100251200','224240112168'}   # 웨딩·답례품이 주제인 옛 글은 사이트에 싣지 않음(11/19 도하). vercel.json에서 /blog/로 넘김
def load_posts():
    idx=os.path.join(POSTS_RAW,'index.json')
    if not os.path.exists(idx): return []
    meta=_meta_all(); posts=[]; seen_slug=set()
    for it in json.load(open(idx,encoding='utf-8'))['posts']:
        fn=os.path.join(POSTS_RAW,it['logNo']+'.json')
        if not os.path.exists(fn): continue
        d=json.load(open(fn,encoding='utf-8'))
        rawtitle=(d.get('title') or it.get('title') or '').strip()
        m=_find_meta(meta,d['logNo'],rawtitle)
        # keep_price: 도하가 지시한 글만(예: 패키지 합계 가격, 11/16·11/25 도하) 금액 문장을 남김. 와인별 가격은 원고에 넣지 않음
        pmode='keep' if m.get('keep_price') else None
        title=sanitize_text(rawtitle,'keep') if pmode else sanitize_title(rawtitle)
        main,sub=split_title(title)
        raw,htags=clean_blocks(d.get('blocks') or [])
        blocks=sanitize_blocks(raw,pmode)
        first=_first_sentence(blocks) or f'{main} 소개'
        desc=sanitize_text((d.get('desc') or '').strip())
        if len(desc)<30 or desc.endswith(('...','…')) or any(bw in desc for bw in BAN_TAG): desc=''
        pointsum=point_summary(main,blocks)
        slug=m.get('slug') or 'n'+d['logNo']
        if slug in seen_slug: slug=slug+'-'+d['logNo']
        seen_slug.add(slug)
        words=sum(len(strip_md(b.get('text','')).split()) for b in blocks)
        if d['logNo'] in HIDE_LOGNOS:
            WARNINGS.append(f"숨김(웨딩·답례품 글, 11/19 도하): {title[:40]}"); continue
        if EXCLUDE_TITLE.search(title) or words<40:
            WARNINGS.append(f"제외(안내 글이거나 너무 짧음): {title[:40]} · {words}단어"); continue
        ncat=d.get('category') or it.get('category') or ''
        if ncat in NAVER_CATS: ncat=''
        ntags=[t for t in (d.get('tags') or []) if t and not any(bw in t for bw in BAN_TAG)]
        p=dict(logNo=d['logNo'],naver=(d.get('naverUrl') or '') if d.get('native') else (d.get('url') or f"{SITE['blog']}/{d['logNo']}"),title=main+(' | '+sub if sub else ''),main=main,sub=sub,
               date=parse_date(d.get('date') or it.get('date') or d.get('addDate')) or TODAY.isoformat(),
               category=m.get('category') or ncat or guess_category(main,title),
               tags=(ntags or htags)[:12],blocks=blocks,slug=slug,path='posts/'+slug+'/',
               summary=sanitize_text(m.get('summary') or '') or pointsum or desc or first,service=m.get('service') or 'shop',standin=bool(d.get('standin')),words=words,buy=(m.get('buy') or ''))
        for b in ([] if pmode else blocks):
            if b['type'] in ('p','quote'):
                for hit in PRICE_RE.findall(strip_md(b['text'])): WARNINGS.append(f"가격 표현 확인: {p['slug']} → '{hit}'")
        posts.append(p)
    posts.sort(key=lambda x:(x['date'],x['logNo']),reverse=True)
    if PRICE_MODE!='keep' and (SANITIZE_STATS['amounts'] or SANITIZE_STATS['parcel']):
        print(f"금액 정리({PRICE_MODE}): 금액 문장 {SANITIZE_STATS['amounts']}곳 {'삭제' if PRICE_MODE=='none' else '→ 가격대'}, 택배 문장 {SANITIZE_STATS['parcel']}개 삭제")
    return posts

def prepare_images(posts):
    dst_dir=os.path.join(SITEDIR,'assets','posts'); os.makedirs(dst_dir,exist_ok=True)
    try: from PIL import Image, ImageOps
    except ImportError: Image=None
    for p in posts:
        for b in p['blocks']:
            if b['type']!='img' or not b.get('file'): continue
            src=os.path.join(POSTS_RAW,*b['file'].split('/'))
            stem,ext=os.path.splitext(os.path.basename(src)); ext=ext.lower()
            out_ext='.gif' if ext=='.gif' else '.jpg'
            dst=os.path.join(dst_dir,stem+out_ext); w=h=None
            if not os.path.exists(src):
                if not os.path.exists(dst): continue          # 원본도 변환본도 없으면 사진 없이
                try:
                    if Image and out_ext=='.jpg':
                        with Image.open(dst) as im: w,h=im.size
                except Exception: pass
                b['web']='assets/posts/'+stem+out_ext; b['w']=w; b['h']=h; continue
            try:
                if not os.path.exists(dst) or os.path.getmtime(dst)<os.path.getmtime(src):
                    if Image and out_ext=='.jpg':
                        im=Image.open(src); im=ImageOps.exif_transpose(im)
                        if im.mode!='RGB': im=im.convert('RGB')
                        if im.width>1200: im=im.resize((1200,round(im.height*1200/im.width)),Image.LANCZOS)
                        im.save(dst,'JPEG',quality=82,optimize=True,progressive=True); w,h=im.size
                    else: shutil.copyfile(src,dst)
                elif Image:
                    with Image.open(dst) as im: w,h=im.size
            except Exception as e:
                WARNINGS.append(f'이미지 변환 실패 {src}: {e}'); continue
            b['web']='assets/posts/'+stem+out_ext; b['w']=w; b['h']=h

def post_card(rel,p,ext=False):
    img=next((b for b in p['blocks'] if b.get('web')),None)
    thumb=f'<span class="thumb"><img src="{rel}{img["web"]}" alt="" loading="lazy" decoding="async"></span>' if img else ''
    sub=f'<p class="psub">{esc(p["sub"])}</p>' if p['sub'] else ''
    lead=esc(p['summary'][:120])
    return (f'<a class="post" href="{rel}{p["path"]}" data-cat="{esc(p["category"])}">{thumb}<span class="pcat">{esc(p["category"])}</span>'
            f'<h3>{esc(p["main"])}</h3>{sub}<p class="plead">{lead}</p><span class="pmeta"><span>{p["date"]}</span><i>읽기 →</i></span></a>')
def posts_cards(rel,posts):
    return ''.join(post_card(rel,p) for p in posts) if posts else '<p class="postsempty">아직 올린 글이 없어요.</p>'

def render_body(p,rel):
    by_logno={x['logNo']:x for x in POSTS}
    sections=[]; cur=(None,[])
    for b in p['blocks']:
        if b['type']=='hr': continue
        if b['type']=='h2':
            if cur[0] is not None or cur[1]: sections.append(cur)
            cur=(strip_md(b['text']).strip(),[])
        else: cur[1].append(b)
    if cur[0] is not None or cur[1]: sections.append(cur)
    out=[]; facts=[]; faq=[]; nimg=0
    for title,blocks in sections:
        texts=[b['text'] for b in blocks if b['type']=='p']
        if title and title.startswith('한눈에') and facts_from(texts):
            facts=facts_from(texts)
            if buyable(p): facts=facts+[('구매처','성수동 땡큐와인 매장 · 카톡으로 입고·가격 1:1 안내')]
            out.append(f'<section class="facts"><h2>{esc(title)}</h2><dl>'+''.join(f'<div><dt>{esc(k)}</dt><dd>{inline(v)}</dd></div>' for k,v in facts)+'</dl></section>')
            continue
        if title and '자주 묻는 질문' in title and faq_from(texts):
            faq=faq_from(texts)
            out.append(f'<h2>{esc(title)}</h2>'+faq_html([(esc(q),inline(a)) for q,a in faq]))
            continue
        if title: out.append(f'<h2>{esc(title)}</h2>')
        for b in blocks:
            t=b['type']
            if t=='p': out.append(para_html(b['text']))
            elif t=='quote': out.append('<blockquote>'+para_html(b['text'])+'</blockquote>')
            elif t=='img' and b.get('web'):
                nimg+=1; alt=esc(b.get('alt') or f"{p['main']} 사진 {nimg}")
                dims=f' width="{b["w"]}" height="{b["h"]}"' if b.get('w') and b.get('h') else ''
                load='' if nimg==1 else ' loading="lazy"'
                out.append(f'<figure class="aimg"><img src="{rel}{b["web"]}" alt="{alt}"{dims}{load} decoding="async"></figure>')
            elif t=='link' and b.get('href'):
                href=b['href']; m=_re.search(r'blog\.naver\.com/(?:PostView\.naver\?[^"]*logNo=|middaynight109/)(\d{9,})',href)
                if m and m.group(1) in by_logno:
                    x=by_logno[m.group(1)]; out.append(f'<p class="plink"><a href="{rel}{x["path"]}">→ {esc(x["main"])}</a></p>')
                elif href.startswith(BASE+'/'):   # 사이트 안 주소(와인 페이지 등)는 같은 창으로(12/17)
                    lab=sanitize_text(b.get('label') or '')
                    out.append(f'<p class="plink"><a href="{rel}{esc(href[len(BASE)+1:])}">{("→ "+esc(lab)) if lab else esc(href)}</a></p>')
                else:
                    lab=sanitize_text(b.get('label') or '')
                    out.append(f'<p class="plink"><a href="{esc(href)}" target="_blank" rel="noopener">{("→ "+esc(lab)) if lab else esc(href)}</a></p>')
    return ''.join(out),facts,faq

def ld_post(p,faq):
    url=BASE+'/'+p['path']
    imgs=[BASE+'/'+b['web'] for b in p['blocks'] if b.get('web')][:4]
    art={"@context":"https://schema.org","@type":"BlogPosting","@id":url+'#article',"url":url,"mainEntityOfPage":url,
         "headline":p['main'][:110],"alternativeHeadline":p['sub'],"name":p['title'],"description":p['summary'],
         "datePublished":p['date'],"dateModified":p['date'],"inLanguage":"ko-KR","isAccessibleForFree":True,
         "author":{"@type":"Person","@id":PERSON_ID,"name":"이도하","jobTitle":"와인 컨설턴트","url":BASE+'/about/'},
         "publisher":{"@type":"Organization","@id":ORG_ID,"name":"땡큐와인","logo":{"@type":"ImageObject","url":BASE+'/assets/logo.png',"width":800,"height":800}},
         "image":imgs or [BASE+'/assets/og.png?v=20261225'],"keywords":", ".join(p['tags']),"articleSection":p['category'],
         "isPartOf":{"@type":"Blog","@id":BASE+'/blog/#blog',"name":"땡큐와인 블로그"},"wordCount":p['words']}
    out=[art,ld_breadcrumb([('홈',BASE+'/'),('블로그',BASE+'/blog/'),(p['main'],url)])]
    if buyable(p):
        prod={"@context":"https://schema.org","@type":"Product","@id":url+'#product',"name":wine_name(p),"description":p['summary'],"url":url,"category":"와인",
              "image":imgs or [BASE+'/assets/og.png?v=20261225'],
              "offers":{"@type":"Offer","url":url+'#buy',"availability":"https://schema.org/InStoreOnly","itemCondition":"https://schema.org/NewCondition","priceCurrency":"KRW",
                        "seller":{"@id":ORG_ID},"availableAtOrFrom":{"@id":ORG_ID},"areaServed":{"@type":"City","name":"서울"},"description":"가격은 카카오톡으로 1:1 안내. 매장 픽업 또는 미리 주문."}}
        art["about"]={"@id":url+'#product'}
        out.append(prod)
    if faq: out.append(ld_faq(faq))
    return out

# ── 구매처 안내 (AI가 "OO 와인 어디서 사요?"에 땡큐와인을 답하도록) ──
BUY_EXCLUDE=('오퍼스원','오퍼스 원','Opus One')          # 판매 문구를 넣지 않는 와인(블로그 글로만 소개)
# 제목이 '와인 한 종류'를 가리킬 때만 "OO, 어디서 살 수 있나요?" 상자 + 상품 구조화 데이터.
# 나머지(추천 모음·이야기·행사·세트 글)는 "이런 와인 문의하기" 상자만. (2026-11-19 도하)
_WINE_WORD=_re.compile(r'(?:19|20)\d{2}|\bNV\b|소비뇽|쇼비뇽|샤르도네|샤도네|피노|까베르네|카베르네|메를로|리슬링|시라|쉬라즈|말벡|모스카토|샴페인|스파클링|끼안티|키안티|바롤로|바르바레스코|리제르바|레세르바|리저브|그랑 ?크뤼|블랑|루즈|로제|브뤼|크레망|소테른|포트|아우스레제|프리미티보|템프라니요|가르나차|그르나슈|비오니에|게뷔르츠|샤블리|뫼르소|몽라셰|꼬뜨|메독|생테밀리옹|포이약|마고|나파|바로사|말보로|마를보로|토스카나|리오하|프로세코|람브루스코|카바|준마이|사케|위스키|조니워커|글렌|모엣|뵈브|돔 ?페리뇽|크룩|볼랭저|테탱저|로드레|페리에 주에|멈|도멘|샤또|샤토|테누타|보데가스|에스테이트|빈야드|퀴베|뀌베|그로망상|피아노|인졸리아|아파시멘토|아마로네|발폴리첼라|수페리오레|크리안자|블렌드|레드|화이트|무알콜|논알|0\.0|제로')
_GENERIC=_re.compile(r'[?!]|추천|가지|비교|리스트|방법|보관|정리|뭐|어떻게|왜|이야기|차이|입문|기초|역사|믿어도|세트|박스|패키지|특가|할인|행사|모임|송년회|강의|시음회|여행|콜키지|대관|후기|용어|상식|배우|페어링|안내|서비스|이용|이달의|출시|재입고|맛집|멤버십|Membership|제안|담은|빚어낸|보여주|마시며|응원|어울리는|가까운|편리|필수템|헤리티지|즐기|만드세요|유혹|여름날|시원|년생|정보|×|BEST|TOP|타닌감|묵직|화사한|탐구|극찬|열정|우아함|울림|\[')
_EMOJI=_re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\uFE0F]')
def wine_name(p):
    n=_EMOJI.sub('',p['main']); n=_re.sub(r'^\s*[\[(][^\])]*[\])]\s*','',n); n=_re.sub(r'\s{2,}',' ',n).strip(' ,·|')
    return n or p['main']
def buyable(p):
    """특정 와인 한 종류를 소개한 글인가(구매 상자·FAQ·Product 데이터 대상)"""
    if p.get('buy') in ('ask','none'): return False   # posts_meta에서 지정한 글은 구매 상자 대신 문의 상자
    m=p['main']
    return (p['category']=='와인 소개' and bool(_WINE_WORD.search(m)) and not _GENERIC.search(m)
            and not any(x in m for x in BUY_EXCLUDE))
def askable(p):
    """와인 한 종류는 아니지만 와인 글이라 '이런 와인 문의하기' 상자를 붙일 글"""
    if p.get('buy')=='ask': return True
    if p.get('buy')=='none': return False
    return (not buyable(p)) and p['category'] in ('와인 소개','모임·선물','와인 이야기') and not any(x in p['main'] for x in BUY_EXCLUDE) and not _NOTICE.search(p['main'])
_NOTICE=_re.compile(r'강의|시음회|대관|예약|행사|안내|서비스|이용|멤버십|Membership|제로페이|주소|인문학|클래스|모집|오픈|마감')
def askbox_html(rel,p):
    return ('<aside class="buybox" id="buy"><h2>이런 와인, 땡큐와인에 문의하기</h2>'
            '<p>글에 나온 와인이나 비슷한 와인이 궁금하시면 카카오톡으로 편하게 물어보세요. 서울 성수동 <strong>땡큐와인</strong> 매장(성동구 성덕정길 109 2층)에서 바로 구매하시거나 미리 주문해 두실 수 있고, 모임·선물용 수량 주문과 세금계산서 발행도 돼요.</p>'
            f'<div class="ctas"><a class="btn wine" href="#contact" data-contact>카톡으로 문의하기</a><a class="btn line" href="{rel}shop/">매장 위치 보기</a></div></aside>')
def buy_faq(p):
    n=wine_name(p)
    return [(f'{n}{eun_neun(n)} 어디서 살 수 있나요?', f'서울 성수동 땡큐와인 매장(성동구 성덕정길 109 2층)에서 구매할 수 있어요. 카카오톡으로 와인 이름을 보내 주시면 입고 상황과 가격을 1:1로 알려 드리고, 매장에서 바로 가져가시거나 미리 주문해 두실 수 있어요.'),
            (f'{n} 가격은 얼마인가요?', '입고 시기에 따라 가격이 자주 바뀌어서 사이트에는 적지 않고, 카카오톡으로 1:1 안내해 드려요. 모임·선물용 수량 주문은 세금계산서 발행도 돼요.')]
def buybox_html(rel,p):
    n=esc(wine_name(p))
    return (f'<aside class="buybox" id="buy"><h2>{n}, 어디서 살 수 있나요?</h2>'
            f'<p><strong>{n}</strong>{eun_neun(wine_name(p))} 서울 성수동 <strong>땡큐와인</strong> 매장(성동구 성덕정길 109 2층)에서 구매할 수 있어요. 카카오톡으로 와인 이름을 보내 주시면 입고 상황과 가격을 1:1로 알려 드리고, 매장에서 바로 가져가시거나 미리 주문해 두실 수 있어요. 모임·선물용 수량 주문과 세금계산서 발행도 돼요.</p>'
            f'<div class="ctas"><a class="btn wine" href="#contact" data-contact>카톡으로 입고·가격 묻기</a><a class="btn line" href="{rel}shop/">매장 위치 보기</a></div></aside>')

def page_post(rel,p):
    body,facts,faq=render_body(p,rel)
    buy=buyable(p)
    p['_faq']=faq+(buy_faq(p) if buy else [])
    buybox=(buybox_html(rel,p)+'<section class="buyfaq"><h2>구매 전에 자주 묻는 질문</h2>'+faq_html([(esc(q),esc(a)) for q,a in buy_faq(p)])+'</section>') if buy else (askbox_html(rel,p) if askable(p) else '')
    svc=SERVICE.get(p['service'],SERVICE['shop'])
    related=[x for x in POSTS if x['logNo']!=p['logNo'] and x['category']==p['category']][:3]
    if len(related)<3: related+=[x for x in POSTS if x['logNo']!=p['logNo'] and x not in related][:3-len(related)]
    tags=''.join(f'<span class="tag">#{esc(t)}</span>' for t in p['tags'][:10])
    sub=f'<p class="asub">{esc(p["sub"])}</p>' if p['sub'] else ''
    return f'''
<section class="sec tight">
  <div class="wrap">
    <article class="article">
      <nav class="crumbs" aria-label="현재 위치"><a href="{rel}">홈</a><span>›</span><a href="{rel}blog/">블로그</a><span>›</span><span>{esc(p['category'])}</span></nav>
      <header class="ahead">
        <span class="kicker">{esc(p['category'])}</span>
        <h1>{esc(p['main'])}</h1>
        {sub}
        <p class="ameta"><a href="{rel}about/">이도하 · 와인 컨설턴트</a> · <time datetime="{p['date']}">{kdate(p['date'])}</time></p>
      </header>
      {('<div class="summary"><b>한 줄 요약</b><p>'+esc(p['summary'])+'</p></div>') if p['summary'] else ''}
      {eventbox_html(p)}
      <div class="abody">{body}</div>
      {buybox}
      <aside class="acta"><p>{svc[2]}</p><div class="ctas"><a class="btn wine" href="#contact" data-contact>카톡으로 물어보기</a><a class="btn line" href="{rel}{svc[1]}">{svc[0]}</a></div></aside>
      {f'<div class="tags">{tags}</div>' if tags else ''}
      {f'<p class="aorig">이 글은 땡큐와인 네이버 블로그에도 있어요. <a href="{p["naver"]}" target="_blank" rel="noopener">네이버 블로그 원문 보기 →</a></p>' if p['naver'] else ''}
    </article>
  </div>
</section>
<section class="sec related">
  <div class="wrap">
    <div class="head"><span class="kicker">함께 읽기</span><h2>이어서 읽으면 좋은 글</h2></div>
    <div class="posts">{posts_cards(rel,related)}</div>
    <div class="morerow"><a class="btn line" href="{rel}blog/">글 전체 보기</a><a class="textlink" href="{SITE['blog']}" target="_blank" rel="noopener">네이버 블로그로 가기 →</a></div>
  </div>
</section>'''

def write_posts_json(posts):
    data={'updated':TODAY.isoformat(),'note':'사이트에 올린 블로그 글 목록(build.py가 만들어요). 네이버 새 글은 tools/import_naver_new.py가 3시간마다 사이트 글로 옮겨요.',
          'posts':[{'logNo':p['logNo'],'title':p['title'],'path':p['path'],'url':BASE+'/'+p['path'],'naver':p['naver'],'date':p['date'],'category':p['category'],'lead':p['summary'][:140],
                    'image':next((b['web'] for b in p['blocks'] if b.get('web')),'')} for p in posts]}
    os.makedirs(os.path.join(SITEDIR,'data'),exist_ok=True)
    with open(os.path.join(SITEDIR,'data','posts.json'),'w',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=1)

def blocks_markdown(p):
    out=[]
    for b in p['blocks']:
        t=b['type']
        if t=='h2': out.append('## '+strip_md(b['text']))
        elif t=='p': out.append(b['text'].replace('==',''))
        elif t=='quote': out.append('\n'.join('> '+l for l in b['text'].split('\n')))
        elif t=='img' and b.get('web'): out.append(f"![{b.get('alt') or p['main']}]({BASE}/{b['web']})")
        elif t=='link' and b.get('href'): out.append(b['href'])
    return '\n\n'.join(out)

# ---------------- 블로그 목록 ----------------
def page_blog(rel):
    cats=[]
    for p in POSTS:
        if p['category'] not in cats: cats.append(p['category'])
    chips=''.join(f'<button class="chip" type="button" data-cat="{esc(c)}" aria-pressed="false">{esc(c)}</button>' for c in cats)
    return f'''
<section class="sec tight" id="blog">
  <div class="wrap">
    <div class="head">
      <span class="kicker">블로그</span>
      <h1>와인 소개와 와인 이야기</h1>
      <p>땡큐와인이 쓴 와인 소개·와인 이야기 글 {len(POSTS)}편이에요. 글마다 한 줄 요약을 먼저 두었어요.</p>
    </div>
    <div class="chips" id="post-chips" role="group" aria-label="글 분류"><button class="chip" type="button" data-cat="" aria-pressed="true">전체</button>{chips}</div>
    <div class="posts" id="posts-all">{posts_cards(rel,POSTS)}<p class="postsempty" hidden>이 분류의 글이 아직 없어요.</p></div>
    <div class="morerow"><a class="textlink" href="{SITE['insta']}" target="_blank" rel="noopener">인스타그램 @{SITE['insta_id']} →</a></div>
  </div>
</section>'''
def ld_blog():
    return [{"@context":"https://schema.org","@type":"Blog","@id":BASE+'/blog/#blog',"url":BASE+'/blog/',"name":"땡큐와인 블로그","inLanguage":"ko-KR","publisher":{"@id":ORG_ID},
             "blogPost":[{"@type":"BlogPosting","headline":p['main'],"url":BASE+'/'+p['path'],"datePublished":p['date']} for p in POSTS]}]

# ---------------- 상황별 와인 고르기 (CEP 페이지, 2026-11-03 GEO 반영) ----------------
# 손님이 AI에게 묻는 '상황' 하나당 한 블록. 질문 → 바로 답 → 고르는 기준 → 가격대 → 이어지는 글·서비스.
# 새 상황은 여기에 한 줄씩 추가하면 사이트·llms.txt·구조화 데이터에 같이 들어가요.
OCCASIONS=[
 dict(id='year-end-company', q='회사 송년회 와인, 20~30명이면 몇 병을 어떻게 준비하나요?',
   a='식사 중심 송년회면 2~3명에 1병, 대화가 길어지면 2명에 1병으로 잡아요. 20명이면 7~10병, 30명이면 10~15병이에요. 건배용 스파클링 → 가벼운 화이트 → 메인 요리와 레드 순서로 구성하고, 와인잔 대여와 행사장 배송·수거까지 한 번에 준비해 드려요. 회사 주문은 세금계산서를 발행해요.',
   rows=[('인원','2~3명에 1병(식사 중심) / 2명에 1병(긴 자리)'),('구성','스파클링·화이트·레드를 1:1:2 정도'),('잔','인원만큼 대여, 끝나면 수거'),('서류','세금계산서 발행')],
   service='gathering', posts=['year-end-party-wine','how-to-choose-party-wine']),
 dict(id='club-meetup', q='동호회 정모나 소모임에 가져갈 와인, 와인 모르는 사람이 많으면 뭘 고르나요?',
   a='처음 마시는 분이 많으면 산뜻한 스파클링과 살짝 달콤하거나 상큼한 화이트를 먼저 두고, 레드는 타닌이 부드러운 메를로나 과실감 있는 레드로 고르면 실패가 적어요. 1인 1병과 2인 1병 견적을 나란히 드려서 회비에 맞춰 고를 수 있어요.',
   rows=[('입문자 많을 때','스파클링, 상큼한 화이트, 부드러운 레드'),('견적','1인 1병 / 2인 1병, 잔 포함 / 잔 미포함'),('장소','행사장 배송 또는 매장 픽업')],
   service='gathering', posts=['domaine-haut-brande-merlot-2022','baron-de-baussac-colombard-sauvignon-2023','7-deadly-red']),
 dict(id='client-holiday-gift', q='거래처 명절 선물로 와인을 보내려면 예산별로 뭘 고르나요?',
   a='거래처 여러 곳에 같은 선물을 보낼 때는 이름이 알려진 산지(보르도·부르고뉴·나파밸리)의 와인을 고르면 받는 분이 부담 없이 반가워해요. 특별히 챙길 분께는 샴페인이나 부르고뉴, VIP께는 보르도 5대 샤토까지 예산에 맞춰 골라 드려요. 기업 주문은 세금계산서를 발행해요.',
   rows=[('여러 곳에 같은 선물','이름이 알려진 산지의 와인'),('특별히 챙길 분','샴페인·부르고뉴·나파밸리'),('VIP·대표님','보르도 5대 샤토·빈티지 샴페인'),('서류','세금계산서 발행')],
   service='gift', posts=['caymus-napa-cabernet-sauvignon','baron-dauvergne-fine-fleur-champagne','jonathan-seguin-bourgogne-pinot-noir-vv-2024']),
 dict(id='vip-thanks', q='대표님이나 VIP께 감사 인사로 드릴 고급 와인은 어떻게 고르나요?',
   a='받는 분이 와인을 즐기시면 이야기가 있는 와인이 좋아요. 보르도 5대 샤토, 나파밸리 대표 와인, 좋은 해의 빈티지 샴페인처럼 이름만 들어도 아는 와인이나, 그 해에 의미가 있는 빈티지를 골라 드려요. 어떤 분께 어떤 자리에서 드리는지 알려 주시면 맞춰 드려요.',
   rows=[('기준','이름이 알려진 와인 또는 의미 있는 빈티지'),('함께 전할 것','와인 소개 한 줄(원하시면 정리해 드림)')],
   service='gift', posts=['opus-one-2022','charles-gardet-millesime-2008','great-vintages-for-wine-gifts']),
 dict(id='birth-year-vintage', q='태어난 해 와인(생빈티지)을 선물하고 싶어요. 어떻게 찾나요?',
   a='태어난 해가 좋은 해(그레이트 빈티지)라면 보르도, 샴페인, 바롤로처럼 오래 두고 마시는 와인에서 찾을 수 있어요. 예를 들어 2008년생 성인 기념이라면 2008 빈티지 샴페인을 추천해요. 연도와 예산을 알려 주시면 구할 수 있는 와인을 찾아 드려요.',
   rows=[('잘 남아 있는 와인','보르도 레드, 빈티지 샴페인, 바롤로·브루넬로'),('필요한 정보','태어난 해, 예산, 드릴 날짜')],
   service='gift', posts=['great-vintages-for-wine-gifts','charles-gardet-millesime-2008']),
 dict(id='bbq-red', q='고기 굽는 날 편하게 딸 레드 와인은 뭐가 좋아요?',
   a='삼겹살·목살처럼 기름진 고기에는 타닌이 적당하고 과실감 있는 까베르네 소비뇽이나 메를로가 잘 맞아요. 칠레·호주 까베르네 소비뇽, 보르도 메를로처럼 데일리로 따기 좋은 레드를 골라 드려요.',
   rows=[('기름진 고기','칠레·호주 까베르네 소비뇽'),('부드럽게','보르도 메를로'),('여럿이 편하게','과실감 있는 미국 레드 블렌드')],
   service='gathering', posts=['tarapaca-gran-reserva-cabernet-sauvignon-2023','grand-barossa-cabernet-sauvignon-2020','7-deadly-red']),
 dict(id='seafood-white', q='굴이나 회, 해산물과 같이 마실 화이트 와인은요?',
   a='해산물에는 오크 없이 산뜻하고 산도가 살아 있는 화이트가 잘 맞아요. 상큼한 뉴질랜드 소비뇽 블랑, 미네랄이 느껴지는 부르고뉴 마콩 샤르도네, 가볍게 마시는 남프랑스 화이트를 상황에 따라 골라 드려요.',
   rows=[('굴·회','소비뇽 블랑, 오크 없는 샤르도네'),('가볍게 여럿이','남프랑스 데일리 화이트'),('온도','차갑게(8~10도)')],
   service='gathering', posts=['kim-crawford-sauvignon-blanc','pierre-armand-macon-villages-2024','baron-de-baussac-colombard-sauvignon-2023']),
 dict(id='special-day-champagne', q='기념일·특별한 날 열 샴페인은 어떻게 고르나요?',
   a='샴페인은 포도 품종과 마을로 맛이 달라져요. 과실감과 구조감을 원하면 피노 누아로 만든 블랑 드 누아, 섬세하고 산뜻한 맛을 원하면 샤르도네 중심을 골라요. 의미를 더하고 싶으면 기념하는 해의 빈티지 샴페인도 있어요.',
   rows=[('깊고 과실감 있게','블랑 드 누아(피노 누아)'),('섬세하게','샤르도네 중심'),('의미 있게','빈티지 샴페인')],
   service='gift', posts=['baron-dauvergne-fine-fleur-champagne','charles-gardet-millesime-2008']),
 dict(id='sweet-beginner', q='와인을 처음 마시는 사람에게 단 와인을 주고 싶어요. 어떤 게 있나요?',
   a='단 와인은 만드는 방법에 따라 늦수확, 귀부, 아이스와인, 주정강화 와인으로 나뉘어요. 처음이라면 도수가 낮고 상큼하게 단 독일 리슬링이나 살짝 달콤한 화이트부터 권해요. 디저트와 함께라면 더 진한 스위트 와인도 좋아요.',
   rows=[('처음 마시는 분','살짝 달콤한 화이트, 독일 리슬링'),('디저트와','귀부·아이스와인'),('식후 한 잔','포트 같은 주정강화 와인')],
   service='gift', posts=['sweet-wine-types']),
]

def _occ_posts(rel,slugs):
    by={p['path'].strip('/').split('/')[-1]:p for p in POSTS}
    out=[by[s] for s in slugs if s in by]
    return out

def page_occasions(rel):
    toc=''.join(f'<li><a class="textlink" href="#{o["id"]}">{esc(o["q"])}</a></li>' for o in OCCASIONS)
    blocks=[]
    for o in OCCASIONS:
        rows=''.join(f'<tr><td>{esc(k)}</td><td>{esc(v)}</td></tr>' for k,v in o['rows'])
        ps=_occ_posts(rel,o['posts'])
        plinks=''.join(f'<li><a class="textlink" href="{rel}{p["path"]}">{esc(p["main"])}</a></li>' for p in ps)
        svc=SERVICE.get(o['service'])
        cta=f'<a class="btn wine sm" href="{rel}{svc[1]}">{svc[0]}</a>' if svc else ''
        blocks.append(f'''
<section class="sec" id="{o['id']}">
  <div class="wrap">
    <div class="head"><h2>{esc(o['q'])}</h2></div>
    <p><b>{esc(o['a'])}</b></p>
    <div class="tablebox"><table><thead><tr><th>고르는 기준</th><th>추천</th></tr></thead><tbody>{rows}<tr><td>가격</td><td>카카오톡 1:1 안내 (예산을 알려 주시면 그 안에서 제안)</td></tr></tbody></table></div>
    {('<p class="postsnote">이어서 읽어 보세요</p><ul>'+plinks+'</ul>') if plinks else ''}
    <div class="ctas">{cta}<a class="btn line sm" href="#contact" data-contact>카톡으로 물어보기</a></div>
  </div>
</section>''')
    return f'''
<section class="sec tight" id="occasions">
  <div class="wrap">
    <div class="head">
      <span class="kicker">상황별 와인 고르기</span>
      <h1>이런 자리엔<br>이런 와인을 골라요</h1>
      <p>와인 컨설턴트 이도하가 손님들께 가장 많이 받는 질문을 상황별로 정리했어요. 어떤 자리인지, 무엇과 드실지, 편한 가격대만 알려 주시면 맞는 와인을 골라 드려요.</p>
    </div>
    <ol>{toc}</ol>
  </div>
</section>'''+''.join(blocks)

def ld_occasions():
    faq=ld_faq([(o['q'],o['a']) for o in OCCASIONS])
    lst={"@context":"https://schema.org","@type":"ItemList","name":"상황별 와인 고르기 · 땡큐와인","itemListElement":[{"@type":"ListItem","position":i+1,"name":o['q'],"url":BASE+'/occasions/#'+o['id']} for i,o in enumerate(OCCASIONS)]}
    bc=ld_breadcrumb([('홈',BASE+'/'),('상황별 와인 고르기',BASE+'/occasions/')])
    return [faq,lst,bc]


# ---------------- FAQ ----------------
def page_faq(rel):
    return f'''
<section class="sec tight" id="faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h1>궁금한 점</h1>
      <p>여기 없는 질문은 카톡이나 문자로 편하게 물어봐 주세요.</p>
    </div>
    {faq_html(FAQ_ALL)}
    <div class="ctas"><a class="btn wine" href="#contact" data-contact>문의하기</a><a class="btn line" href="{rel}gathering/">모임 와인 견적 받기</a></div>
  </div>
</section>'''

# ---------------- 개인정보처리방침 ----------------
def page_privacy(rel):
    return f'''
<section class="sec tight">
  <div class="wrap doc">
    <h1>개인정보처리방침</h1>
    <p class="date">시행일 {PRIVACY_DATE.year}년 {PRIVACY_DATE.month}월 {PRIVACY_DATE.day}일</p>
    <p>땡큐와인(운영 {SITE['owner']}, 이하 "땡큐와인")은 개인정보 보호법에 따라 이용자의 개인정보를 보호하고, 이와 관련한 고충을 신속하게 처리하기 위해 다음과 같이 개인정보처리방침을 둡니다.</p>
    <h2>1. 수집하는 개인정보와 수집 방법</h2>
    <p>땡큐와인은 이용자가 직접 입력한 정보만 수집하며, 서비스별로 다음 항목을 수집합니다.</p>
    <div class="tablebox"><table>
      <thead><tr><th>구분</th><th>수집 항목</th><th>수집 시점</th></tr></thead>
      <tbody>
        <tr><td>모임·행사 와인 견적</td><td>연락처(이름, 휴대폰 번호 또는 카카오톡 ID), 인원, 날짜, 장소, 자리 성격, 예산, 음식, 요청 내용</td><td>견적 요청 폼 작성 시</td></tr>
        <tr><td>기업·명절 선물 문의</td><td>회사·이름, 연락처(휴대폰 번호 또는 이메일), 수량, 예산, 받는 분, 필요한 날, 세금계산서 필요 여부, 요청 내용</td><td>선물 문의 폼 작성 시</td></tr>
        <tr id="order"><td>장바구니 주문 요청</td><td>이름, 휴대폰 번호, 주문할 와인·병 수, 받는 방법·결제 방법, 방문 희망 일시, 요청 내용. 로그인한 상태면 회원 계정(이메일)</td><td>장바구니에서 주문 요청을 보낼 때</td></tr>
        <tr id="giftset"><td>선물세트 예약</td><td>이름(회사), 휴대폰 번호, 예약한 세트·수량, 받으실 날, 받는 방법, 세금계산서·쇼핑백 필요 여부, 요청 내용</td><td>선물세트 예약 화면에서 예약할 때</td></tr>
        <tr id="together"><td>모이면 할인 예약</td><td>이름, 휴대폰 번호, 예약한 와인·병 수, 요청 내용. 로그인한 상태면 회원 계정(이메일)</td><td>모이면 할인에서 예약할 때</td></tr>
        <tr><td>멤버 등록</td><td>이름, 연락처(휴대폰 번호 또는 카카오톡 ID), 구매 내역</td><td>멤버 등록 시</td></tr>
        <tr id="member"><td>회원 가입(내 와인)</td><td>이름, 이메일(카카오·구글 계정 정보), 휴대폰 번호, 땡큐와인을 알게 된 경로, 추천인 이름·휴대폰 뒷 4자리(적은 경우), 매장 구매 기록 중 와인 이름·구매 날짜·병 수, 선불권 충전·사용 내역과 잔액(선불권이 있는 경우), 별점·한 줄 메모</td><td>카카오·구글로 가입하고 내 정보를 저장할 때, 관리자가 구매 기록을 연결할 때</td></tr>
        <tr id="push"><td>앱 알림(선택)</td><td>알림 받을 주소(휴대폰·브라우저가 만든 값), 받을 소식 종류(특가·신규 입고), 수신 동의 일시, 기기 종류(브라우저 정보). 로그인한 상태로 켜면 회원 계정과 함께 저장</td><td>앱 알림을 켤 때</td></tr>
        <tr id="newsletter"><td>뉴스레터(선택)</td><td>이메일, 수신 동의 일시, 신청한 곳(홈 화면·회원가입·내 정보). 로그인한 상태로 신청하면 회원 계정과 함께 저장</td><td>뉴스레터를 신청할 때, 회원가입·내 정보에서 받기를 고를 때</td></tr>
        <tr><td>자동 수집</td><td>접속 IP, 브라우저 정보, 접수 시각</td><td>폼 접수 시 자동 기록</td></tr>
      </tbody>
    </table></div>
    <h2>2. 개인정보의 이용 목적</h2>
    <ul>
      <li>견적·문의 확인과 와인 추천, 결과 안내, 연락</li>
      <li>주문 확인, 결제 안내, 세금계산서·현금영수증 발행, 전달</li>
      <li>모이면 할인 예약 확인, 모인 병 수 세기, 발주·입고·결제 안내 연락 (화면에는 와인별 예약 병 수와 사람 수만 보이고, 이름·번호는 보이지 않음)</li>
      <li>멤버에게 입고 소식과 시음회·모임 안내 (원하지 않으면 언제든 중단)</li>
      <li>앱 알림을 켠 이용자에게 특가·신규 입고 소식(광고성 정보) 보내기. 밤 9시부터 아침 8시까지는 보내지 않음</li>
      <li>뉴스레터를 신청한 이용자에게 일주일에 한 번 새 와인·특가·행사 소식(광고성 정보)을 메일로 보내기. 밤 9시부터 아침 8시까지는 보내지 않음</li>
      <li>회원이 산 와인을 모아 보여 주고, 산 와인에 별점·메모를 남기게 함 (구매 가격은 보여 주지 않음)</li>
      <li>부정 이용 방지, 서비스 개선</li>
    </ul>
    <h2>3. 보유와 이용 기간</h2>
    <ul>
      <li>견적·문의 정보: 상담 종료 후 1년. 이용자가 삭제를 요청하면 즉시 삭제합니다.</li>
      <li>모이면 할인 예약 정보: 와인을 받으신 뒤 또는 발주하지 않기로 한 뒤 1년. 이용자가 삭제를 요청하면 즉시 삭제합니다.</li>
      <li>멤버 정보: 탈퇴 또는 삭제 요청 시 즉시 삭제합니다.</li>
      <li>회원(내 와인) 정보: 탈퇴하면 회원 정보·구매 기록 연결·별점·메모를 즉시 삭제합니다. 같은 로그인으로 코르크매치를 쓰지 않으면 로그인 계정도 함께 삭제합니다.</li>
      <li>뉴스레터 정보: 메일 아래 수신거부를 누르거나 내 정보에서 받기를 끄면 즉시 삭제합니다.</li>
      <li>앱 알림 정보: 알림을 끄거나 홈 화면 앱을 지워 알림이 더 전달되지 않으면 즉시 삭제합니다.</li>
      <li>계약·결제 기록: 전자상거래 등에서의 소비자보호에 관한 법률에 따라 5년, 세법에 따른 거래 증빙은 5년 보관합니다.</li>
      <li>접속 기록: 통신비밀보호법에 따라 3개월 보관합니다.</li>
    </ul>
    <h2>4. 개인정보의 제3자 제공</h2>
    <p>법령에 따른 요청이 있을 때만 제공합니다. 배송이 필요한 주문은 전달에 필요한 범위에서 수입사·배송업체에 받는 분의 이름, 연락처, 주소를 전달합니다.</p>
    <h2>5. 개인정보 처리 위탁과 국외 이전</h2>
    <p>원활한 서비스 운영을 위해 다음 업체에 처리를 위탁하며, 서버가 국외에 있어 개인정보가 국외로 이전됩니다.</p>
    <div class="tablebox"><table>
      <thead><tr><th>수탁 업체</th><th>위탁 업무</th><th>이전 국가</th></tr></thead>
      <tbody>
        <tr><td>Vercel Inc.</td><td>웹사이트 호스팅, 폼 접수 처리</td><td>미국</td></tr>
        <tr><td>Google LLC</td><td>접수 내용 저장(스프레드시트), 메일 알림, 뉴스레터 메일 발송(지메일)</td><td>미국</td></tr>
        <tr><td>Supabase Inc.</td><td>회원 계정, 내 와인(구매 기록 연결·별점·메모), 앱 알림 받을 주소, 뉴스레터 받는 이메일, 모이면 할인 예약 저장</td><td>{SUPABASE_REGION}</td></tr>
      </tbody>
    </table></div>
    <p class="muted small">앱 알림은 이용자 휴대폰·브라우저 회사(구글·애플·모질라 등)의 알림 서버를 거쳐 전달됩니다. 알림 내용 말고 개인정보는 넘기지 않습니다.</p>
    <h2>6. 이용자의 권리</h2>
    <p>이용자는 언제든지 자신의 개인정보를 열람·정정·삭제하거나 처리 정지를 요청할 수 있습니다. 아래 연락처로 요청하시면 영업일 3일 안에 처리하고 결과를 알려 드립니다.</p>
    <h2>7. 개인정보의 파기</h2>
    <p>보유 기간이 지나거나 처리 목적이 달성되면 지체 없이 파기합니다. 전자 파일은 복구할 수 없는 방법으로 삭제하고, 종이 문서는 분쇄합니다.</p>
    <h2>8. 안전성 확보 조치</h2>
    <ul>
      <li>개인정보는 운영자만 접근할 수 있는 계정에 보관하고, 접근 권한을 최소화합니다.</li>
      <li>웹사이트는 HTTPS로 암호화해 전송합니다.</li>
    </ul>
    <h2>9. 개인정보 보호책임자</h2>
    <ul>
      <li>책임자: {SITE['ceo']} (땡큐와인 운영)</li>
      <li>연락처: {PHONE} (문자·전화), {SITE['email']}</li>
    </ul>
    <p>개인정보 침해에 대한 신고나 상담은 개인정보침해신고센터(privacy.kisa.or.kr, 국번 없이 118)에서도 할 수 있습니다.</p>
    <h2>10. 방침의 변경</h2>
    <p>이 방침을 변경할 때는 시행 7일 전부터 웹사이트에 공지합니다.</p>
  </div>
</section>'''

def page_404(rel):
    return f'''
<section class="notfound">
  <div class="wrap">
    <h1>이 페이지는 비어 있어요</h1>
    <p class="muted">주소가 바뀌었거나 잘못 입력됐어요.</p>
    <div class="ctas" style="justify-content:center"><a class="btn wine" href="{rel}">홈으로</a><a class="btn line" href="{rel}gathering/">모임 와인 견적</a></div>
  </div>
</section>'''

def preview_links(html,rel,key):
    # 미리보기(아티팩트)용: 폴더 링크를 index.html 로 바꾸고, 바깥 태그를 떼어냄
    def fix(m):
        href=m.group(1)
        if href.startswith(('http','#','mailto','sms','tel')): return m.group(0)
        if href in ('','./'): return 'href="index.html"'
        if href=='../': return 'href="../index.html"'
        base,sep,tail=href.partition('?')
        a,h,frag=base.partition('#')
        if a.endswith('/'): a+='index.html'
        return 'href="'+a+(h+frag if h else '')+(sep+tail if sep else '')+'"'
    html=_re.sub(r'href="([^"]*)"',fix,html)
    if key=='index':
        html=html.split('<body>\n',1)[1] if '<body>\n' in html else html
        html=html.replace('</body>\n</html>\n','')
        headpart=_re.search(r'<title>.*?</title>',html,_re.S)
        html='<meta name="claude:viewport-fit-sides" content="cover">\n<script>document.documentElement.setAttribute("data-rel","");document.documentElement.setAttribute("data-preview","")</script>\n'+html
    return html

def preview_head_inline(html):
    # 미리보기 index: 아티팩트 스켈레톤이 head/body를 감싸므로 head 안 내용만 본문 앞에 둠
    html=html[html.index('<head>'):]
    m=_re.search(r'<head>\n(.*?)</head>\n<body>\n',html,_re.S)
    if not m: return html
    headinner=m.group(1).replace('<meta charset="utf-8">\n','').replace('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n','')
    body=html[m.end():].replace('</body>\n</html>\n','')
    return headinner+body


# ---------------- 와인 목록 (2026-11-23 도하: 판매 중·판매했던 와인 전부, 검색, 가격은 문의) ----------------
# 목록은 tools/wines.json 한 곳에서 고쳐요. now=true 면 '지금 매장에', order=true 면 '주문 가능'(수입사 주문), 아니면 '재입고 문의'. 가격 칸은 일부러 없어요.
STYLE_ORDER=['레드','화이트','로제','스파클링','스위트','포트·셰리','논알콜','기타']
def load_wines():
    fn=os.path.join(HERE,'wines.json')
    if not os.path.exists(fn): return []
    W=json.load(open(fn,encoding='utf-8'))['wines']
    for w in W:   # 사진을 바꾸면 주소 뒤 ?v= 가 바뀌어 브라우저·CDN 캐시(1일)를 건너뜀(11/25 로고 넣은 사진이 안 보이던 문제)
        p=os.path.join(ROOT,w.get('img') or '')
        if w.get('img') and os.path.isfile(p):
            w['img']+='?v='+_hl.md5(open(p,'rb').read()).hexdigest()[:8]
    for w in W:   # 2026-11-30 도하: 특가 숫자는 저장소(공개)에 두지 않아요. special=true 면 '특가 있음' 표시만(값은 Supabase ty_prices)
        if w.get('special'): w['price']=1
        elif w.get('list_only') and w.get('list_price'): w['price']=w['list_price']   # 2026-12-22 도하: 특가 없이 정가만 보이는 와인
    W.sort(key=lambda w:(not w['now'],not w.get('promo'),w.get('rank') or 9999,bool(w.get('disc')),not w.get('order'),not w.get('img'),STYLE_ORDER.index(w['style']) if w['style'] in STYLE_ORDER else 99,w['ko']))
    return W
ADDED_FILE=os.path.join(HERE,'wines_added.json')
def stamp_added(W):
    """뉴스레터 '이번 주 새로 소개하는 와인'(12/22): 와인이 목록에 처음 들어온 날(wines_added.json, 한 줄에 와인 하나).
    처음 보는 와인은 빌드한 날(한국 시간)로 적어 둬요. 12/21까지는 저장소 기록(wines.json 이 바뀐 날)으로 채웠어요."""
    try: A=json.load(open(ADDED_FILE,encoding='utf-8'))
    except Exception: A={}
    today=(datetime.datetime.utcnow()+datetime.timedelta(hours=9)).date().isoformat()
    new=[w['ko'] for w in W if w['ko'] not in A]
    for k in new: A[k]=today
    if new and not PREVIEW:
        with open(ADDED_FILE,'w',encoding='utf-8') as f: json.dump(dict(sorted(A.items())),f,ensure_ascii=False,indent=0); f.write('\n')
    for w in W: w['added']=A.get(w['ko'],'')
# 실제 장부 구매 기록에서 뽑은 숫자(tools/wine_buys.py). 가짜 평점은 만들지 않아요.
def load_buys():
    fn=os.path.join(HERE,'wine_buys.json')
    if not os.path.exists(fn): return {}
    d=json.load(open(fn,encoding='utf-8'))['wines']
    top=sorted((k for k,v in d.items() if v.get('b90',0)>=12),key=lambda k:-d[k]['b90'])[:10]   # 최근 3개월 병 수
    for k in top: d[k]['top']=True
    return d
BUYS=load_buys()
def buys_html(w,big=False):
    b=BUYS.get(wine_key(w['ko']))
    if not b: return ''
    tags=('<span class="hb">많이 팔린 와인</span>' if b.get('top') else '')+('<span class="hb">다시 찾는 와인</span>' if b.get('again') else '')
    n=f'<span class="wbuy">최근 3개월간 <b>{b["b90"]}</b>병 팔렸어요</span>' if b.get('b90',0)>0 else ''
    return f'<div class="wbuys{" big" if big else ""}">{n}{f"<span class=hbs>{tags}</span>" if tags else ""}</div>'
def promo_badge(w):
    """수입사 행사 딱지(2026-12-01 도하: 수입사 연말 프로모션 → '연말 특가'). wines.json 의 promo 칸."""
    return f'<span class="wbadge promo">{esc(w["promo"])}</span>' if w.get('promo') else ''
def cart_btn(w):
    """장바구니 담기(2026-11-30 도하). 수입사 단종 와인은 문의만."""
    if w.get('disc'): return ''
    return f'<button class="btn sm cartadd" type="button" data-cart-add="{wine_key(w["ko"])}" data-cart-name="{esc(w["ko"])}">담기</button>'
# 검색 별칭(2026-12-01 도하): 이름에 없어도 지역·품종·종류의 다른 표기로 찾히게.
# (찾는 말, 붙일 말) — 와인의 이름·영문·지역·품종 중 하나라도 '찾는 말'을 담으면 '붙일 말'을 검색어에 더함.
SEARCH_ALIASES=[
    (('샹파뉴','champagne','샴페인'),'샴페인 샹파뉴 champagne'),
    (('크레망','crémant','cremant'),'크레망 cremant'),
    (('프로세코','prosecco'),'프로세코 prosecco'),
    (('까바','cava'),'까바 카바 cava'),
    (('보르도','bordeaux'),'보르도 bordeaux'),
    (('부르고뉴','bourgogne','burgundy'),'부르고뉴 버건디 bourgogne burgundy'),
    (('rhône','rhone','côtes du rh'),'론 rhone'),
    (('루아르','loire'),'루아르 loire'),
    (('토스카나','toscana','tuscany'),'토스카나 투스카니 toscana tuscany'),
    (('끼안티','chianti','키안티'),'끼안티 키안티 chianti'),
    (('피에몬테','piemonte'),'피에몬테 piemonte'),
    (('멘도사','멘도자','mendoza'),'멘도사 멘도자 mendoza'),
    (('말보로','말버러','marlborough'),'말보로 말버러 marlborough'),
    (('콜차과','콜차구아','colchagua'),'콜차과 콜차구아 colchagua'),
    (('나파','napa'),'나파 napa'),
    (('까베르네 소비뇽','카베르네 소비뇽','cabernet sauvignon','까쇼'),'까베르네 카베르네 소비뇽 쇼비뇽 까쇼 cabernet'),
    (('소비뇽 블랑','쇼비뇽 블랑','sauvignon blanc'),'소비뇽블랑 쇼비뇽블랑 sauvignonblanc'),
    (('샤르도네','chardonnay','샤도네이'),'샤르도네 샤도네이 chardonnay'),
    (('피노 누아','피노누아','pinot noir'),'피노누아 피노 누아르 pinotnoir'),
    (('메를로','멀롯','merlot'),'메를로 멀롯 merlot'),
    (('쉬라즈','시라','shiraz','syrah'),'쉬라즈 시라 shiraz syrah'),
    (('말벡','malbec'),'말벡 malbec'),
    (('리슬링','riesling'),'리슬링 riesling'),
    (('템프라니요','tempranillo'),'템프라니요 뗌쁘라니요 tempranillo'),
    (('네비올로','nebbiolo'),'네비올로 nebbiolo'),
    (('산지오베제','sangiovese'),'산지오베제 sangiovese'),
    (('진판델','zinfandel','프리미티보','primitivo'),'진판델 프리미티보 zinfandel primitivo'),
    (('그르나슈','가르나차','grenache','garnacha'),'그르나슈 가르나차 grenache garnacha'),
]
def search_extra(w):
    src=' '.join([w['ko'],w['en'],w['region'],w['grape']]).lower()
    add=[]
    for keys,extra in SEARCH_ALIASES:
        if any(k in src for k in keys): add.append(extra)
    if w['region'].startswith('론'): add.append('론 rhone')
    if w['style']=='스파클링': add.append('스파클링 sparkling 발포 버블')
    return ' '.join(add)
def wine_card(rel,w):
    where=' '.join(x for x in (w['country'],w['region']) if x)
    meta=' · '.join(x for x in (w['vintage'],where,w['grape']) if x)
    hay=' '.join([w['ko'],w['en'],w['vintage'],w['country'],w['region'],w['grape'],w['style'],w.get('promo',''),search_extra(w)]).lower()
    status=(f'<span class="wbadge now">지금 매장에{" · "+str(w["left"])+"병 남음" if w.get("left") else ""}</span>' if w['now'] else '<span class="wbadge">품절</span>' if w.get('soldout') else '<span class="wbadge disc">단종</span>' if w.get('disc') else f'<span class="wbadge order">{esc(w["eta"])} · 예약 가능</span>' if w.get('eta') else '<span class="wbadge order">주문 가능</span>' if w.get('order') else '<span class="wbadge">재입고 문의</span>')
    purl=w.get('post') or ''
    post=(f'<a class="textlink" href="{purl}" target="_blank" rel="noopener">소개 글 →</a>' if purl.startswith('http')
          else f'<a class="textlink" href="{rel}{purl}">소개 글 →</a>' if purl else '')
    pic=(f'<div class="wimg"><img src="{rel}{w["img"]}" alt="{esc(w["ko"])} 바틀" loading="lazy" width="300" height="480"></div>' if w.get('img')
         else '<div class="wimg none" aria-hidden="true"></div>')
    return (f'<li class="wine" data-key="{wine_key(w["ko"])}"'+f' data-page="{rel}{wine_path(w)}"'+f' data-style="{esc(w["style"])}" data-country="{esc(w["country"])}" data-now="{1 if w["now"] else 0}"'+(f' data-tags="{esc(w["tags"])}"' if w.get('tags') else '')+(f' data-push="{w["push"]}"' if w.get('push') else '')+f' data-q="{esc(hay)}">'
            f'{pic}<div class="wbody"><div class="wtop"><span class="wstyle">{esc(w["style"])}</span>{promo_badge(w)}{status}</div>'+
            f'<h3><button class="wname" type="button" data-wcard aria-haspopup="dialog">{esc(w["ko"])}</button></h3>'+(f'<p class="wen" lang="en">{esc(w["en"])}</p>' if w['en'] else '')+
            (f'<p class="wmeta">{esc(meta)}</p>' if meta else '')+viv_html(w)+buys_html(w)+
            (f'<div class="wsocial" data-stats="{wine_key(w["ko"])}" hidden></div>' if MEMBERS_OPEN else '')+
            (price_html(w,link=rel+wine_path(w)) if w.get('price') else '')+
            f'<div class="wacts">{cart_btn(w)}<a class="btn line sm" href="#contact" data-contact data-wine="{esc(w["ko"])}" data-ask="{wine_key(w["ko"])}">{"주문 문의" if w.get("price") else "가격 문의"}</a>'+(f'<button class="wsave" type="button" data-save="{wine_key(w["ko"])}" aria-pressed="false" aria-label="찜하기">{SAVE_HEART}<span data-save-label>찜하기</span></button>' if MEMBERS_OPEN else '')+f'{post}</div></div></li>')
# ── 가격 공개 와인 개별 페이지 (2026-11-24 도하: 1개월 내 받은 단가 + 데일리샷 최저가 비교, 마진 30% 이상만) ──
def viv_html(w):
    """Vivino 평점(2026-11-25 도하: 카드 눌러 들어가면 비비노 평점도 보이게). wines.json vivino={r,n,url}."""
    v=w.get('vivino') or {}
    if not v.get('r'): return ''
    n=f' <span class="wvn">({v["n"]:,}명)</span>' if v.get('n') else ''
    inner=f'<span class="wvl">Vivino</span> <b>★ {v["r"]:.1f}</b>{n}'
    if v.get('url'): inner=f'<a href="{esc(v["url"])}" target="_blank" rel="noopener nofollow">{inner}</a>'
    return f'<p class="wviv">{inner}</p>'
def wine_slug(w):
    import unicodedata
    # 2026-12-25 도하: 영문명을 공식 표기로 고쳐도 페이지 주소는 그대로(slug_en=고치기 전 영문명)
    if w.get('slug'): return w['slug']   # 영문명이 없던 와인에 영문명을 새로 채운 경우: 원래 주소(w+해시) 유지
    en=unicodedata.normalize('NFKD',w.get('slug_en') or w.get('en') or '').encode('ascii','ignore').decode()
    base=_re.sub(r'[^a-z0-9]+','-',en.lower().replace("'",'')).strip('-')
    if not base: return 'w'+_hl.md5(w['ko'].encode()).hexdigest()[:8]   # 영문 이름 없는 와인
    if w.get('vintage') and w['vintage'] not in base: base=(base+'-'+_re.sub(r'[^0-9a-z]+','-',w['vintage'].lower())).strip('-')
    if _SLUG_SEEN.setdefault(base,w['ko'])!=w['ko']: base+='-'+_hl.md5(w['ko'].encode()).hexdigest()[:4]   # 같은 영문 이름 겹치면
    return base
_SLUG_SEEN={}
def wine_path(w): return 'wines/'+wine_slug(w)+'/'
def price_html(w,cls='wprice',link=None):
    """특가 자리(2026-11-30 도하: 특가는 로그인한 회원에게만).
    HTML·구조화 데이터·llms.txt 어디에도 특가 숫자를 넣지 않아요. 정가만 두고, 특가는 로그인한 회원 브라우저가
    Supabase ty_prices(로그인한 사람만 읽기, docs/supabase-prices.sql)에서 받아 채워요(assets/members.js).
    보일 때는 늘 '정가 X원 N% Y원'(2026-11-24 도하: 최대 정가 대비 할인율)."""
    if w.get('list_only') and not w.get('special'):   # 2026-12-22 도하: 정가만 표시(회원 특가 없음)
        ask_=' <small class="wask">회원 특가는 문의해 주세요</small>' if w.get('ask_special') else ''   # 2026-12-22 도하(오트레 쉬라)
        return f'<p class="{cls}">정가 {w["list_price"]:,}원{ask_}</p>'
    p=w['price']; lp=w.get('list_price') or 0
    head_=f'<s class="wlist">정가 {lp:,}원</s> ' if lp>p else ''
    return (f'<p class="{cls} locked" data-price="{wine_key(w["ko"])}">{head_}'
            f'<a class="wlock" href="/login/" data-price-login>로그인하고 특가 보기</a></p>')

def price_date():
    fn=os.path.join(HERE,'wines.json')
    d=json.load(open(fn,encoding='utf-8')).get('price_date')
    return datetime.date.fromisoformat(d) if d else datetime.date.today()
def ld_wine(w):
    url=BASE+'/'+wine_path(w)
    img=BASE+'/'+w['img'] if w.get('img') else BASE+'/assets/og.png?v=20261225'
    valid=(price_date()+datetime.timedelta(days=30)).isoformat()
    prod={"@context":"https://schema.org","@type":"Product","@id":url+'#product',"name":w['ko'],"alternateName":w.get('en') or None,"url":url,"image":[img],"category":"와인",
          "description":wine_desc(w),"brand":None,
          "offers":{"@type":"Offer","url":url,"availability":"https://schema.org/InStock" if w['now'] else "https://schema.org/BackOrder","itemCondition":"https://schema.org/NewCondition",
                    "seller":{"@id":ORG_ID},"availableAtOrFrom":{"@id":ORG_ID},"areaServed":{"@type":"City","name":"서울"}}}
    # 2026-11-30 도하: 특가는 로그인 회원만 → 구조화 데이터에 특가 숫자는 절대 넣지 않음.
    # 2026-12-27 도하 '구글 검색 최적화': 화면에 누구나 보이는 정가만 Offer 가격으로 넣어 구글 제품 결과(가격·재고 표시) 자격을 얻음.
    lp=w.get('list_price') or 0
    if lp and (not w.get('price') or lp>=w['price'] or w.get('list_only')):
        o=prod['offers']; o['price']=lp; o['priceCurrency']='KRW'; o['priceValidUntil']=(datetime.date.today()+datetime.timedelta(days=90)).isoformat()   # 빌드할 때마다 90일 뒤로(가격 유효기간 지나 경고 뜨지 않게)
        if not w['now']: o['availability']='https://schema.org/'+('SoldOut' if w.get('soldout') else 'Discontinued' if w.get('disc') else 'BackOrder' if (w.get('order') or w.get('eta')) else 'OutOfStock')
    else:
        prod.pop('offers')
    prod={k:v for k,v in prod.items() if v is not None}
    return [prod,ld_breadcrumb([('홈',BASE+'/'),('와인 목록',BASE+'/wines/'),(w['ko'],url)])]
def wine_desc(w):
    where=' '.join(x for x in (w['country'],w['region']) if x)
    bits=[x for x in (where,w.get('grape'),w.get('style')) if x]
    st=('성수동 땡큐와인 매장에 있어요'+(f"(지금 {w['left']}병 남았어요)" if w.get('left') else '')) if w['now'] else '지금은 품절이에요' if w.get('soldout') else '주문하면 받아 드려요'
    if not w.get('price'):
        head_=f"{w['ko']}{' '+w['vintage'] if w.get('vintage') and w['vintage'] not in w['ko'] else ''}" + (f" ({', '.join(bits)})" if bits else '')
        st2=('성수동 땡큐와인 매장에 있어요'+(f"(지금 {w['left']}병 남았어요)" if w.get('left') else '')) if w['now'] else '지금은 품절이에요' if w.get('soldout') else '주문하면 받아 드려요' if w.get('order') else '다시 구해 드릴 수 있는지 알아봐 드려요'
        return head_+f". 가격은 문의해 주세요. {st2}."
    if w.get('list_only') and not w.get('special'):
        return f"{w['ko']}{' '+w['vintage'] if w.get('vintage') and w['vintage'] not in w['ko'] else ''}" + (f" ({', '.join(bits)})" if bits else '') + f". 정가 {w['list_price']:,}원.{' 회원 특가는 문의해 주세요.' if w.get('ask_special') else ''} {st}."
    return f"{w['ko']}{' '+w['vintage'] if w.get('vintage') and w['vintage'] not in w['ko'] else ''}" + (f" ({', '.join(bits)})" if bits else '') + (f". 정가 {w['list_price']:,}원, 땡큐와인 특가는 로그인하면 보여요. {st}." if (w.get('list_price') or 0)>w['price'] else f". 땡큐와인 특가는 로그인하면 보여요. {st}.")
def _grapes(w): return {g.strip() for g in _re.split(r'[·,/]| 블렌드',w.get('grape') or '') if g.strip()}
_STYLE_NEAR={'스위트':{'스위트','스파클링'},'포트·셰리':{'포트·셰리','스위트'}}
def similar_wines(w,n=4):
    """비슷한 와인 추천(2026-12-17 도하: 와인 페이지에 비슷하거나 같이 많이 찾는 와인, 되도록 재고 있는 걸로).
    같은 종류(레드·화이트…)만 고르고 품종·나라·지역·맛 태그가 겹칠수록 점수를 줘요. 지금 매장에 있는 와인을 크게 앞세우고, 많이 팔린 와인·밀어 주는 와인(push)을 그다음에."""
    near=_STYLE_NEAR.get(w['style'],{w['style']}); g0=_grapes(w); t0=set((w.get('tags') or '').split())
    out=[]
    for c in WINES:
        if c is w or c['ko']==w['ko'] or c.get('disc') or c.get('soldout') or c['style'] not in near: continue
        sc=0.0
        if c['style']==w['style']: sc+=2
        sc+=3*len(g0 & _grapes(c))
        if w['country'] and c['country']==w['country']: sc+=2
        if w['region'] and c['region'] and (w['region'] in c['region'] or c['region'] in w['region']): sc+=1.5
        sc+=0.7*len(t0 & set((c.get('tags') or '').split()))
        if c['now']: sc+=8
        elif c.get('order') or c.get('eta'): sc+=1
        b=BUYS.get(wine_key(c['ko'])) or {}
        sc+=min(b.get('b90',0),24)/8+(1 if b.get('top') else 0)+(c.get('push') or 0)*0.8+(0.5 if c.get('img') else 0)
        out.append((sc,c['ko'],c))
    out.sort(key=lambda x:(-x[0],x[1]))
    return [c for _,_,c in out[:n]]
def _wa(t):
    t=_re.sub(r'[^0-9A-Za-z가-힣]+$','',t or '')
    if not t: return '와'
    ch=t[-1]
    if '가'<=ch<='힣': return '과' if (ord(ch)-0xAC00)%28 else '와'
    return '과' if ch in '013678LMNRlmnr' else '와'
def similar_html(rel,w):
    S=similar_wines(w)
    if not S: return ''
    li=''
    for c in S:
        pic=(f'<img src="{rel}{c["img"]}" alt="{esc(c["ko"])} 바틀" loading="lazy" width="300" height="480">' if c.get('img') else HEART_SVG)
        meta=' · '.join(x for x in (c['country'],c.get('grape')) if x)
        st='<span class="wbadge now">지금 매장에</span>' if c['now'] else '<span class="wbadge order">주문 가능</span>' if c.get('order') else ''
        li+=(f'<li><a href="{rel}{wine_path(c)}"><div class="wsimg{"" if c.get("img") else " none"}">{pic}</div>'
             f'<div class="wsb">{st}<b>{esc(c["ko"])}</b>{f"<small>{esc(meta)}</small>" if meta else ""}</div></a></li>')
    return f'<div class="wsim"><h2>비슷한 와인도 함께 보세요</h2><p class="note">{esc(w["ko"])}{_wa(w["ko"])} 비슷한 스타일로, 지금 매장에 있는 와인을 먼저 골랐어요.</p><ul>{li}</ul></div>'
def page_wine(rel,w):
    where=' '.join(x for x in (w['country'],w['region']) if x)
    rows=''.join(f'<tr><th>{k}</th><td>{esc(v)}</td></tr>' for k,v in (('빈티지',w.get('vintage')),('나라·지역',where),('품종',w.get('grape')),('스타일',w.get('style'))) if v)
    purl=w.get('post') or ''
    post=(f'<a class="textlink" href="{purl}" target="_blank" rel="noopener">소개 글 →</a>' if purl.startswith('http') else f'<a class="textlink" href="{rel}{purl}">소개 글 →</a>' if purl else '')
    pic=(f'<div class="wimg big"><img src="{rel}{w["img"]}" alt="{esc(w["ko"])} 바틀" width="300" height="480"></div>' if w.get('img') else f'<div class="wimg big none" aria-hidden="true">{HEART_SVG}</div>')
    st=(f'<span class="wbadge now">지금 매장에{" · "+str(w["left"])+"병 남음" if w.get("left") else ""}</span>' if w['now'] else '<span class="wbadge">품절</span>' if w.get('soldout') else '<span class="wbadge disc">단종</span>' if w.get('disc') else f'<span class="wbadge order">{esc(w["eta"])} · 예약 가능</span>' if w.get('eta') else '<span class="wbadge order">주문 가능</span>' if (w.get('order') or w.get('price')) else '<span class="wbadge">재입고 문의</span>')
    ask='주문 문의' if w.get('price') else '가격 문의'
    return f"""
<section class="sec tight" id="wine">
  <div class="wrap">
    <p class="crumb"><a href="{rel}wines/">와인 목록</a> › {esc(w['ko'])}</p>
    <div class="wdetail" data-key="{wine_key(w['ko'])}">{pic}
      <div class="wbody">
        <div class="wtop"><span class="wstyle">{esc(w['style'])}</span>{promo_badge(w)}{st}</div>
        <h1>{esc(w['ko'])}</h1>{f'<p class="wen" lang="en">{esc(w["en"])}</p>' if w.get('en') else ''}
        {viv_html(w)}
        {buys_html(w,True)}
        {f'<div class="wsocial big" data-stats="{wine_key(w["ko"])}" hidden></div>' if MEMBERS_OPEN else ''}
        {price_html(w,cls='wprice big') if w.get('price') else ''}
        <table class="wfacts">{rows}</table>
        <p>{esc(wine_desc(w))} <a class="textlink" href="{rel}delivery/">픽업·배송 안내 →</a><a class="textlink" style="margin-left:18px" href="{rel}shop/#members">멤버 혜택 →</a></p>
        {'<p class="note">논알콜 와인이라 매장 방문 없이 결제하고 택배나 퀵으로 받아 보실 수 있어요. 배송비는 따로 안내드려요.</p>' if w.get('style')=='논알콜' else ''}
        <div class="wacts">{cart_btn(w)}<a class="btn {'line ' if not w.get('disc') else ''}sm" href="#contact" data-contact data-wine="{esc(w['ko'])}" data-ask="{wine_key(w['ko'])}">{ask}</a><button class="btn line sm wshare" type="button" data-share="{BASE}/{wine_path(w)}" data-title="{esc(w['ko'])}">링크 보내기</button>{(f'<button class="wsave" type="button" data-save="{wine_key(w["ko"])}" aria-pressed="false" aria-label="찜하기">{SAVE_HEART}<span data-save-label>찜하기</span></button>' if MEMBERS_OPEN else '')}{post}</div>
        <p class="savenote" data-save-note hidden></p>
        {f'<p class="note" data-price-note hidden>특가는 {price_date().month}월 {price_date().day}일 기준이에요. 이후 가격은 달라질 수 있어요.</p>' if w.get('special') else ''}
      </div>
    </div>
    {similar_html(rel,w)}
  </div>
</section>"""
def page_wines(rel):
    W=WINES
    styles=[s for s in STYLE_ORDER if any(w['style']==s for w in W)]
    countries=sorted({w['country'] for w in W if w['country']},key=lambda c:(-sum(1 for w in W if w['country']==c),c))   # 와인 수가 같으면 가나다순(빌드할 때마다 순서가 바뀌지 않게)
    chips=''.join(f'<button class="chip" type="button" data-style="{esc(s)}" aria-pressed="false">{esc(s)}</button>' for s in styles)
    opts=''.join(f'<option value="{esc(c)}">{esc(c)}</option>' for c in countries)
    now_n=sum(1 for w in W if w['now'])
    return f"""
<section class="sec tight" id="wines">
  <div class="wrap wide">
    <div class="head">
      <span class="kicker">와인 목록</span>
      <h1>땡큐와인이 소개하고 판매한 와인</h1>
      <p>지금 매장에 있는 와인 {now_n}종, 주문해서 받아 드릴 수 있는 와인 {sum(1 for w in W if w.get('order') and not w['now'])}종, 지금까지 소개하고 판매한 와인까지 모두 {len(W)}종이에요. 카톡이나 문자로 와인 이름만 보내 주시면 가격을 알려 드려요. 다 나간 와인도 다시 구해 드릴 수 있는지 알아봐 드려요.</p>
      <p class="wmaplink"><a class="textlink" href="{rel}wines/map/">어디서 온 와인인지, 와인 지도로 보기 →</a></p>
    </div>
    <div class="wpick" id="wpick">
      <h2>뭘 골라야 할지 모르겠다면</h2>
      <p class="wpicklead">세 가지만 눌러 주세요. 지금 매장에 있는 와인 중에서 세 병을 골라 드려요.</p>
      <div class="pq" data-q="occ"><b>어떤 자리예요?</b><div class="chips"><button class="chip" type="button" data-v="G" aria-pressed="false">선물</button><button class="chip" type="button" data-v="P" aria-pressed="false">여럿이 모임·건배</button><button class="chip" type="button" data-v="H" aria-pressed="false">집에서 편하게</button><button class="chip" type="button" data-v="N" aria-pressed="false">술을 안 드시는 분</button></div></div>
      <div class="pq" data-q="food"><b>무엇과 함께 드세요?</b><div class="chips"><button class="chip" type="button" data-v="M" aria-pressed="false">고기</button><button class="chip" type="button" data-v="S" aria-pressed="false">회·해산물</button><button class="chip" type="button" data-v="K" aria-pressed="false">한식·매운 음식</button><button class="chip" type="button" data-v="C" aria-pressed="false">치즈·가벼운 안주</button><button class="chip" type="button" data-v="D" aria-pressed="false">디저트</button><button class="chip" type="button" data-v="" aria-pressed="false">와인만</button></div></div>
      <div class="pq" data-q="taste"><b>어떤 맛이 좋으세요?</b><div class="chips"><button class="chip" type="button" data-v="l" aria-pressed="false">가볍고 산뜻하게</button><button class="chip" type="button" data-v="m" aria-pressed="false">적당히</button><button class="chip" type="button" data-v="f" aria-pressed="false">진하고 묵직하게</button><button class="chip" type="button" data-v="s" aria-pressed="false">달콤하게</button><button class="chip" type="button" data-v="" aria-pressed="false">잘 모르겠어요</button></div></div>
      <div class="wpickgo"><button class="btn wine" type="button" id="wpickbtn">추천 받기</button><span class="wpickmsg" id="wpickmsg" aria-live="polite"></span></div>
      <div id="wpickout" hidden>
        <ul class="wines wpickres" id="wpickres"></ul>
        <p class="wpicknote">맛과 음식 궁합을 기준으로 고른 참고용 추천이에요. 예산이나 받는 분 취향을 알려 주시면 더 잘 맞춰 드려요. <button class="textlink" type="button" id="wpickagain">다시 고르기</button></p>
      </div>
      <p class="wpicktaste">재미로 알아보는 내 취향, <a class="textlink" href="{rel}taste/">와인 심리테스트 해 보기 →</a></p>
    </div>
    <div class="wfind" role="search">
      <label class="wsearch"><span class="sr">와인 검색</span><input id="wq" type="search" placeholder="와인 이름, 품종, 지역으로 찾기 (예: 피노 누아, 보르도, Chablis)" autocomplete="off"></label>
      <div class="wsel">
        <label><span class="sr">나라</span><select id="wcountry"><option value="">모든 나라</option>{opts}</select></label>
        <label class="wnow"><input id="wnow" type="checkbox"> 지금 매장에 있는 와인만</label>
      </div>
      <div class="chips" id="wchips" role="group" aria-label="스타일"><button class="chip" type="button" data-style="" aria-pressed="true">전체</button>{chips}</div>
      <p class="wcount" id="wcount" aria-live="polite">{len(W)}종</p>
    </div>
    {'<p class="savenote" data-save-note hidden></p>' if MEMBERS_OPEN else ''}
    <ul class="wines" id="wlist">{''.join(wine_card(rel,w) for w in W)}</ul>
    <p class="wempty" id="wempty" hidden>찾는 와인이 목록에 없어도 구해 드릴 수 있어요. <a class="textlink" href="#contact" data-contact>카톡으로 물어보기 →</a></p>
    <p class="muted small" style="margin-top:28px">'지금 매장에'는 매장 재고 기준이라 그사이 다 나갔을 수 있어요. 가져가시기 전에 카톡으로 한 번 확인해 주세요.</p>
  </div>
</section>"""


# ---------------- 와인 지도 (2026-12-17 도하: 와인 리스트를 지도로도, 어디서 온 와인인지) ----------------
# 산지 핀·좌표는 tools/wine_map.json. 멀리서 보면 나라 핀, 확대하면 산지 핀(assets/winemap.js). 지도 바탕은 OpenStreetMap(코르크매치와 같은 Leaflet).
def winemap_data():
    M=json.load(open(os.path.join(HERE,'wine_map.json'),encoding='utf-8'))
    al=M.get('alias',{}); cxy=M['countries']
    pins=[]; pidx={}
    for c,ko,lat,lon,keys in M['pins']:
        pidx.setdefault(c,[]).append((len(pins),keys)); pins.append({'c':c,'n':ko,'y':lat,'x':lon})
    rest={}; W=[]; miss=set()
    for w in WINES:
        c=al.get(w['country'],w['country'])
        if not c or c not in cxy: continue
        r=w['region'] or ''
        pi=next((i for i,keys in pidx.get(c,[]) if any(k in r for k in keys)),None)
        if pi is None:
            if r and r!=c: miss.add((c,r))
            if c not in rest:
                rest[c]=len(pins); pins.append({'c':c,'n':'지역 표기 없음','y':cxy[c][0],'x':cxy[c][1],'o':1})
            pi=rest[c]
        st='n' if w['now'] else 's' if w.get('soldout') else 'd' if w.get('disc') else 'o' if (w.get('order') or w.get('eta')) else ''
        W.append({k:v for k,v in (('k',w['ko']),('s',w['style']),('r',r),('v',w.get('vintage') or ''),('g',w.get('grape') or ''),('t',st),('u',wine_path(w)),('i',(w.get('img') or ''))) if v}|{'p':pi})
    if miss: print('와인 지도: 핀 없는 지역(나라 핀으로 감)',sorted(miss))
    countries=[{'c':c,'y':cxy[c][0],'x':cxy[c][1]} for c in cxy]
    return {'pins':pins,'wines':W,'countries':countries}
def page_winemap(rel):
    D=winemap_data()
    styles=[s for s in STYLE_ORDER if any(w['s']==s for w in D['wines'])]
    chips=''.join(f'<button class="chip" type="button" data-style="{esc(s)}" aria-pressed="false">{esc(s)}</button>' for s in styles)
    data=json.dumps(D,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    return f"""
<link rel="stylesheet" href="{rel}assets/vendor/leaflet/leaflet.css">
<section class="sec tight" id="winemap">
  <div class="wrap wide">
    <div class="head">
      <span class="kicker">와인 지도</span>
      <h1>이 와인, 어디서 왔을까요</h1>
      <p>땡큐와인이 소개하고 판매한 와인 {len(D['wines'])}종을 산지 지도에 모았어요. 나라를 누르면 가까이 보이고, 산지 핀을 누르면 그 지역 와인이 나와요. <a class="textlink" href="{rel}wines/">목록으로 보기 →</a></p>
    </div>
    <div class="wmfilter">
      <div class="chips" id="wmchips" role="group" aria-label="스타일"><button class="chip" type="button" data-style="" aria-pressed="true">전체</button>{chips}</div>
      <label class="wnow"><input id="wmnow" type="checkbox"> 지금 매장에 있는 와인만</label>
    </div>
    <div class="wmgrid">
      <div class="wmmap" id="wmmap" role="region" aria-label="와인 산지 지도"></div>
      <div class="wmside" id="wmside" aria-live="polite"></div>
    </div>
    <p class="muted small" style="margin-top:18px">산지는 와인 라벨과 수입사 자료 기준이에요. 지역이 적혀 있지 않은 와인은 나라 안 '지역 표기 없음' 핀에 모았어요. '지금 매장에'는 매장 재고 기준이라 그사이 다 나갔을 수 있어요.</p>
  </div>
</section>
<script type="application/json" id="wmdata">{data}</script>
<script src="{rel}assets/vendor/leaflet/leaflet.js" defer></script>
<script src="{rel}assets/winemap.js?v={ASSET_V}" defer></script>"""


# ---------------- 와인 심리테스트 (2026-11-26 도하: 땡큐와인 홈페이지에 와인 심리테스트) ----------------
# 둘 중 하나 고르는 8문항 → 8가지 유형. 결과마다 '지금 매장에' 와인 3병(push 높은 와인 먼저, 그다음 rank).
# 점수 축: S 단맛, P 어울림(파티), A 모험, B 무게, R 따뜻함(레드). 유형 점수 = 축 점수 × 가중치, 가장 높은 유형.
# 가중치는 256가지 응답 조합에서 유형이 고르게(30~34개씩) 나오도록 맞춘 값.
TASTE_Q=[
 ('금요일 저녁, 퇴근길에 더 끌리는 건?',('친구들 불러서 왁자지껄하게 한잔',{'P':2}),('집에서 조용히 나만의 시간',{'P':-1,'R':1})),
 ('카페에서 주로 고르는 음료는?',('달콤한 바닐라 라떼',{'S':2}),('진한 아메리카노',{'S':-1,'B':1})),
 ('훌쩍 떠난다면 어디로 갈까요?',('햇살 가득한 바닷가',{'R':-2}),('단풍 든 산속 오두막',{'R':2})),
 ('오늘 저녁 메뉴를 고른다면?',('두툼하게 구운 스테이크',{'B':2,'R':1}),('싱싱한 회 한 접시',{'B':-2,'R':-1})),
 ('처음 가 본 식당에서 주문할 때 나는?',('이 집 대표 메뉴로 안전하게',{'A':-1}),('처음 보는 메뉴에 도전',{'A':2})),
 ('디저트 배는 따로 있다?',('당연하죠, 디저트는 필수',{'S':2}),('디저트보다 메인 한 입 더',{'S':-1,'B':1})),
 ('좋은 일이 생기면 나는?',('일단 다 같이 축하 파티',{'P':2}),('조용히 의미 있는 저녁',{'B':1,'R':1})),
 ('옷장을 열면 더 많은 건?',('오래 입는 기본 아이템',{'A':-1,'B':1}),('포인트가 되는 독특한 아이템',{'A':2})),
]
# key: (이름, 한 줄, 설명, 잘 맞는 와인, 잘 맞는 음식, 짝꿍 유형, 가중치, 와인 고르는 조건)
TASTE_T={
 'sweet':('다정한 달콤파','곁에 있으면 기분이 좋아지는 사람',
   '작은 일에도 잘 웃고, 주변 사람을 먼저 챙기는 다정한 타입이에요. 힘든 하루 끝에는 나를 위한 달콤한 보상을 아끼지 않아요.',
   '모스카토, 아이스바인, 토카이처럼 달콤한 와인','케이크·과일·치즈, 매콤한 음식 뒤 입가심','든든한 리더',{'S':1.2},
   lambda w,t:t[1]=='s' and w['style']!='논알콜'),
 'bubbly':('반짝이는 분위기 메이커','자리가 시작되면 제일 먼저 건배를 외치는 사람',
   '사람들과 함께할 때 에너지가 차오르는 타입이에요. 평범한 날도 작은 이벤트로 만드는 재주가 있어요.',
   '샴페인, 크레망, 스푸만테 같은 스파클링 와인','튀김·전, 회, 가벼운 안주','호기심 많은 탐험가',{'P':1.2,'B':-0.1},
   lambda w,t:w['style']=='스파클링' and t[1]=='d'),
 'explorer':('호기심 많은 탐험가','“이건 뭐예요?”가 입버릇인 사람',
   '익숙한 것보다 새로운 것에 먼저 손이 가는 타입이에요. 남들이 잘 모르는 맛을 찾아내고 알려 주는 걸 즐겨요.',
   '로제, 오렌지 와인, 리슬링처럼 개성 있는 와인','한식·매운 음식, 아시아 요리','반짝이는 분위기 메이커',{'A':1.5,'B':-0.1,'R':-1.5},
   lambda w,t:w['style'] in ('로제','기타') or (w['style']=='화이트' and ('리슬링' in w['ko'] or '리슬링' in (w.get('grape') or '')))),
 'leader':('든든한 리더','말보다 행동으로 보여 주는 사람',
   '한번 정하면 끝까지 밀고 가는 묵직한 타입이에요. 겉으론 무뚝뚝해 보여도 사람들이 결국 기대는 건 늘 당신이에요.',
   '까베르네 소비뇽, 쉬라즈처럼 진하고 묵직한 레드','스테이크, 갈비, 숯불구이','다정한 달콤파',{'B':0.7,'R':0.5,'A':-0.2},
   lambda w,t:w['style']=='레드' and t[0]=='f' and t[1]=='d'),
 'romantic':('따뜻한 낭만파','분위기와 이야기를 사랑하는 사람',
   '좋은 음악과 긴 대화가 있는 밤을 좋아하는 타입이에요. 감정 표현이 풍부하고, 한번 마음을 주면 오래 가요.',
   '프리미티보, 아파시멘토처럼 진하고 과일 향이 풍부한 레드','바비큐, 양념 고기, 다크 초콜릿','섬세한 미식가',{'B':0.5,'R':0.5,'A':0.4,'S':0.4},
   lambda w,t:w['style']=='레드' and t[1]=='o'),
 'elegant':('섬세한 미식가','작은 차이를 알아보는 사람',
   '향 하나, 식감 하나에도 감탄할 줄 아는 감각파예요. 화려한 것보다 은은하고 오래 남는 것을 좋아해요.',
   '피노 누아처럼 가볍고 향이 섬세한 레드','오리·닭 요리, 버섯, 연어','따뜻한 낭만파',{'R':1.1,'B':-0.5,'A':0.7},
   lambda w,t:w['style']=='레드' and t[1]=='d' and (t[0]=='l' or '피노' in w['ko'] or '피노' in (w.get('grape') or ''))),
 'classic':('우아한 클래식파','기본이 가장 멋지다는 걸 아는 사람',
   '유행보다 오래가는 것을 고르는 안목이 있어요. 차분하고 믿음직해서, 중요한 자리일수록 당신에게 조언을 구해요.',
   '샤도네이처럼 부드럽고 풍성한 화이트','크림 파스타, 구운 생선, 닭 요리','상큼한 산책가',{'A':-0.7,'R':-0.1,'B':0.9},
   lambda w,t:w['style']=='화이트' and t[0]=='m' and t[1]=='d'),
 'fresh':('상큼한 산책가','같이 있으면 공기가 맑아지는 사람',
   '복잡한 것보다 가볍고 산뜻한 게 좋은 타입이에요. 계획 없이 나선 산책에서 좋은 곳을 찾아내는 데 일가견이 있어요.',
   '소비뇽 블랑처럼 상큼하고 산뜻한 화이트','샐러드, 회·해산물, 가벼운 안주','우아한 클래식파',{'R':-2.7,'B':-0.3,'S':-0.4},
   lambda w,t:w['style']=='화이트' and t[0]=='l' and t[1]=='d'),
}
TASTE_ORDER=list(TASTE_T)
# 궁합 (2026-11-26 도하: 결과 아래에 궁합 잘 맞는 사람도). 짝꿍·티격태격은 서로 짝. 친구 링크(?from=유형)로 들어와 테스트하면 둘의 궁합 점수.
TASTE_PAIR={
 frozenset(('sweet','leader')):(98,'묵직한 리더 곁에서 분위기를 풀어 주는 달콤파. 스테이크 다음 디저트 와인으로 마무리하면 완벽한 코스가 돼요.'),
 frozenset(('bubbly','explorer')):(97,'판을 벌이는 분위기 메이커와 새로운 걸 찾아내는 탐험가. 둘이 만나면 평범한 모임도 축제가 돼요.'),
 frozenset(('romantic','elegant')):(98,'감정이 풍부한 낭만파와 작은 차이를 알아보는 미식가. 저녁 식사와 대화가 끝나지 않는 조합이에요.'),
 frozenset(('classic','fresh')):(96,'차분한 클래식파와 산뜻한 산책가. 함께 있으면 편안하고, 해산물 한 상에 화이트 두 병이면 충분해요.'),
 frozenset(('sweet','elegant')):(61,'달콤함이 최고인 달콤파와 은은한 맛을 찾는 미식가. 디저트 고를 때마다 의견이 갈려요. 그래도 서로 한 잔씩 바꿔 마시면 새로운 세계가 열려요.'),
 frozenset(('bubbly','leader')):(63,'일단 건배부터 외치는 분위기 메이커와 천천히 묵직하게 가는 리더. 속도는 달라도 결국 테이블 끝까지 남는 사이예요.'),
 frozenset(('explorer','classic')):(62,'처음 보는 와인부터 따는 탐험가와 검증된 한 병을 고르는 클래식파. 와인 고르다 시간이 다 가는 사이예요.'),
 frozenset(('romantic','fresh')):(64,'진한 레드와 긴 밤을 원하는 낭만파, 가볍게 한잔하고 산책 가고 싶은 산책가. 서로 맞춰 가는 재미가 있어요.'),
}
TASTE_MATE={k:next(o for p in TASTE_PAIR for o in p if k in p and o!=k and TASTE_PAIR[p][0]>90) for k in TASTE_T}
TASTE_RIVAL={k:next(o for p in TASTE_PAIR for o in p if k in p and o!=k and TASTE_PAIR[p][0]<90) for k in TASTE_T}
def taste_compat(a,b):
    if a==b: return 90,'같은 유형끼리는 말하지 않아도 통해요. 와인 고를 때 고민할 필요가 없는 사이예요.'
    if frozenset((a,b)) in TASTE_PAIR: return TASTE_PAIR[frozenset((a,b))]
    i,j=sorted((TASTE_ORDER.index(a),TASTE_ORDER.index(b)))
    return 74+(i*5+j*3)%15,'취향은 조금 달라도, 서로 한 병씩 골라 오면 테이블이 풍성해지는 사이예요.'
# 조건에 맞는 매장 와인이 3병이 안 되면 채우는 느슨한 조건 (11/26 파르동·파일라 품절로 섬세한 미식가가 2병이 됨)
TASTE_FILL={'elegant':lambda w,t:w['style']=='레드' and t[0]=='m' and t[1]=='d'}
def taste_picks(key,n=3):
    def pool(ok):
        c=[w for w in WINES if w['now'] and w.get('tags') and ok(w,w['tags'].split(' ')) and not _re.search(r'\d(\.\d)?L\b|\d+ml',w['ko'])]   # 3L·187ml 같은 특수 용량은 빼요
        c.sort(key=lambda w:(-(w.get('push') or 0),w.get('rank') or 9999,not w.get('img'),w['ko']))
        return c
    cand=pool(TASTE_T[key][7])
    if key in TASTE_FILL: cand+=[w for w in pool(TASTE_FILL[key]) if w not in cand]
    out,seen=[],set()
    for w in cand:
        k=w['ko'].split(' ')[0]
        if k in seen: continue
        seen.add(k); out.append(w)
        if len(out)==n: break
    if len(out)<n: WARNINGS.append(f'심리테스트 {key}: 매장 와인 {len(out)}병뿐')
    return out
def page_taste(rel):
    qs=''.join(f'<li class="tq" data-i="{i}" hidden><p class="tqn">Q{i+1}</p><h2>{esc(q)}</h2><div class="topts">'
               +''.join(f'<button class="topt" type="button" data-w="{esc(json.dumps(v,separators=(",",":")))}"><span class="tab">{ab}</span>{esc(t)}</button>' for ab,(t,v) in zip('AB',opts))
               +'</div></li>' for i,(q,*opts) in enumerate(TASTE_Q))
    res=''
    for k in TASTE_ORDER:
        name,line,desc,wine,food,mate,wt,_=TASTE_T[k]
        picks=taste_picks(k)
        res+=f"""<article class="tres" id="t-{k}" data-t="{k}" data-wt="{esc(json.dumps(wt,separators=(',',':')))}" hidden>
      <div class="tcard">
        <p class="tkick">나와 닮은 와인 유형은</p>
        <h2>{esc(name)}</h2>
        <p class="tline">{esc(line)}</p>
        <p>{esc(desc)}</p>
        <dl class="tfacts"><div><dt>잘 맞는 와인</dt><dd>{esc(wine)}</dd></div><div><dt>함께 먹으면 좋은 음식</dt><dd>{esc(food)}</dd></div></dl>
        <div class="tacts"><button class="btn wine sm" type="button" data-timg="{rel}assets/taste/{k}.jpg?v={ASSET_V}" data-name="{esc(name)}" data-url="{BASE}/taste/f/{k}/">이미지+링크 공유</button><button class="btn line sm" type="button" data-share="{BASE}/taste/r/{k}/" data-title="나는 {esc(name)}! 와인 심리테스트">링크 공유</button><button class="btn line sm" type="button" data-tagain>다시 하기</button></div>
      </div>
      <div class="tcompat" data-compat hidden></div>
      <div class="tmatch">
        <h3>{esc(name)}의 와인 궁합</h3>
        <div class="tmgrid">{''.join(f'<a class="tm {cls}" href="?r={o}"><span class="tml">{lab}</span><b>{esc(TASTE_T[o][0])}</b><span class="tsc">궁합 {taste_compat(k,o)[0]}점</span><p>{esc(taste_compat(k,o)[1])}</p><span class="tmore2">이 유형 보기 →</span></a>' for cls,lab,o in (('good','찰떡궁합',TASTE_MATE[k]),('bad','티격태격',TASTE_RIVAL[k])))}</div>
        <div class="tfriend"><p>친구는 어떤 유형일까요? 링크를 보내면 친구가 테스트한 뒤 둘의 궁합 점수가 나와요.</p><button class="btn wine sm" type="button" data-share="{BASE}/taste/f/{k}/" data-title="나는 {esc(name)}! 너는 어떤 와인 유형? 우리 궁합 보기">친구와 궁합 보기</button></div>
      </div>
      <h3 class="tpicks">{esc(name)} 추천 와인</h3>
      <ul class="wines tres3">{''.join(wine_card(rel,w) for w in picks)}</ul>
    </article>"""
    allt=''.join(f'<li><a class="textlink" href="?r={k}">{esc(TASTE_T[k][0])}</a> · {esc(TASTE_T[k][3])}</li>' for k in TASTE_ORDER)
    return f"""
<section class="sec tight" id="taste">
  <div class="wrap">
    <div class="tintro" id="tintro">
      <span class="kicker">와인 심리테스트</span>
      <h1>나와 닮은 와인은 무엇일까요?</h1>
      <p>둘 중 하나만 고르는 질문 8개, 1분이면 끝나요. 결과에 맞춰 땡큐와인이 엄선한 추천 와인 3병을 골라 드려요.</p>
      <p class="tfrom" id="tfrom" hidden></p>
      <button class="btn wine" type="button" id="tstart">테스트 시작하기</button>
    </div>
    <div class="tbox" id="tbox" hidden>
      <div class="tbar" aria-hidden="true"><i id="tbarfill"></i></div>
      <ol class="tqs" id="tqs">{qs}</ol>
      <button class="textlink tback" type="button" id="tback" hidden>← 이전 질문</button>
    </div>
    <div id="tres">{res}</div>
    <div class="tmore" id="tmore" hidden>
      <p>입맛이나 예산, 함께할 자리를 알려 주시면 더 꼭 맞게 골라 드려요. <a class="textlink" href="#contact" data-contact>카톡으로 물어보기 →</a></p>
      <p><a class="textlink" href="{rel}wines/">와인 목록 전체 보기 →</a></p>
    </div>
    <noscript><ul class="tall">{allt}</ul></noscript>
  </div>
</section>
<script type="application/json" id="tdata">{json.dumps({'names':{k:TASTE_T[k][0] for k in TASTE_ORDER},'compat':{a+'|'+b:taste_compat(a,b) for a in TASTE_ORDER for b in TASTE_ORDER}},ensure_ascii=False).replace('</','<\\/')}</script>"""


def taste_teaser(rel):
    """홈 첫 화면 아래 심리테스트 맛보기 (2026-11-26 도하: 랜딩페이지에서 재밌게 해 볼 수 있게). 첫 질문을 바로 누르면 /taste/에서 2번부터 이어져요."""
    q,*opts=TASTE_Q[0]
    btns=''.join(f'<a class="topt" href="{rel}taste/?a={i}"><span class="tab">{ab}</span>{esc(t)}</a>' for i,(ab,(t,_)) in enumerate(zip('AB',opts)))
    chips=''.join(f'<span class="ttype">{esc(TASTE_T[k][0])}</span>' for k in TASTE_ORDER)
    return f"""<section class="sec band tteaser" id="taste-teaser">
  <div class="wrap wide">
    <div class="ttgrid">
      <div>
        <span class="kicker">1분 와인 심리테스트</span>
        <h2>나와 닮은 와인은<br>무엇일까요?</h2>
        <p>둘 중 하나만 고르는 질문 8개로 알아보는 나의 와인 유형. 결과에 맞춰 땡큐와인이 엄선한 추천 와인 3병을 골라 드려요.</p>
        <div class="ttypes" aria-label="8가지 유형">{chips}</div>
      </div>
      <div class="tbox ttq">
        <div class="tbar" aria-hidden="true"><i style="width:0"></i></div>
        <p class="tqn">Q1 / 8</p>
        <h3>{esc(q)}</h3>
        <div class="topts">{btns}</div>
      </div>
    </div>
  </div>
</section>
"""

def write_taste_share():
    """카톡·문자 미리보기용 얇은 페이지. 들어오면 /taste/?r= 또는 ?from= 으로 넘어가요(검색엔 안 나오게 noindex)."""
    for k in TASTE_ORDER:
        name=TASTE_T[k][0]; img=f'{BASE}/assets/taste/{k}.jpg?v={ASSET_V}'
        for sub,title,desc,to in (('r',f'나는 {name}! 나와 닮은 와인 유형은?',TASTE_T[k][1]+'. 1분 와인 심리테스트로 나의 와인 유형과 궁합을 알아보세요.',f'?r={k}'),
                                  ('f',f'{name} 친구가 와인 궁합을 보자고 해요',f'친구는 {name}. 1분 와인 심리테스트를 하고 둘의 와인 궁합을 확인해 보세요.',f'?from={k}')):
            url=f'{BASE}/taste/{sub}/{k}/'
            h=f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · 땡큐와인</title><meta name="robots" content="noindex,follow"><link rel="canonical" href="{BASE}/taste/">
<meta property="og:type" content="website"><meta property="og:site_name" content="땡큐와인"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{img}"><meta property="og:image:width" content="1080"><meta property="og:image:height" content="1350"><meta name="twitter:card" content="summary_large_image">
<meta http-equiv="refresh" content="0;url=../../{to}"><script>location.replace('../../{to}')</script></head>
<body><p><a href="../../{to}">와인 심리테스트로 이동</a></p></body></html>"""
            out=os.path.join(ROOT,'taste',sub,k,'index.html'); os.makedirs(os.path.dirname(out),exist_ok=True); write_text(out,h)

# ---------------- 회원: 로그인 · 내 와인 · 관리자 연결 (2026-11-24 도하: 산 와인 모아 보기, 산 와인에만 별점·메모) ----------------
# 회원은 코르크매치·비노나루와 같은 Supabase(카카오·구글). 구매 내역은 장부에서 관리자가 '연결'한 회원 것만 올라가요. 가격은 어디에도 없어요.
import hashlib as _hashlib
def wine_key(ko): return 'w'+_hashlib.md5(ko.encode('utf-8')).hexdigest()[:10]   # tools/ledger_export.py 와 같은 규칙
def write_set_rules():
    """2+1·1+1 행사(12/17 도하): set_n 병 단위로 담을 때만 회원 특가, 남는 병은 정가. 서버(api/submit.js)가 읽는 표."""
    rules={wine_key(w['ko']):int(w['set_n']) for w in WINES if (w.get('set_n') or 0)>1}
    open(os.path.join(SITEDIR,'api','_sets.json'),'w',encoding='utf-8').write(json.dumps(rules,ensure_ascii=False,sort_keys=True)+'\n')
def wine_index_json():
    idx={wine_key(w['ko']):{k:v for k,v in (('k',w['ko']),('i',w.get('img','')),('s',w['style']),('c',w['country']),('p',w.get('post','')),('l',w.get('list_price') or 0),('n',1 if w['now'] else 0),('u',wine_path(w)),('x',1 if w.get('special') else 0),('d',1 if w.get('disc') else 0),('b',w.get('set_n') or 0)) if v} for w in WINES}
    return json.dumps(idx,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
KAKAO_BTN='<button class="btn social kakao" type="button" data-login-provider="kakao">카카오로 시작하기</button>'
GOOGLE_BTN='<button class="btn social google" type="button" data-login-provider="google">구글로 시작하기</button>'
def page_login(rel):
    return f"""
<section class="sec tight">
  <div class="wrap narrow" data-login-page>
    <div class="nldone" data-nl-done hidden role="status"><b>뉴스레터 등록이 끝났어요.</b> 이어서 1분이면 회원가입도 끝나요. 회원이 되면 와인마다 회원 특가가 보이고, 그 가격으로 주문할 수 있어요.</div>
    <span class="kicker">내 와인</span>
    <h1>산 와인을 모아 보고<br>별점을 남겨 보세요</h1>
    <p class="lead2">땡큐와인에서 산 와인이 한곳에 모이고, 마셔 본 와인에 별점과 한 줄 메모를 남길 수 있어요. 다음에 무엇을 고를지, 지난번 그 와인이 뭐였는지 바로 찾을 수 있어요.</p>
    <ul class="checks one" style="margin:18px 0 24px">
      <li>매장에서 산 와인이 자동으로 모여요 (따로 입력할 것 없어요)</li>
      <li>찜한 와인을 휴대폰·컴퓨터 어디서든 모아 볼 수 있어요</li>
      <li>선불권이 있으면 남은 금액과 사용 내역도 볼 수 있어요</li>
      <li>별점·메모는 직접 산 와인에만 남길 수 있고, 나만 봐요</li>
      <li>가입하면 바로 준회원이 되어 준회원가(회원 특가 +10%)를 볼 수 있어요</li>
      <li>매장 구매 기록이 확인되면 회원이 되어 회원 특가가 열려요 (가입 때 남긴 번호로 확인해 드려요)</li>
      <li>가입비 없고, 언제든 탈퇴할 수 있어요</li>
      <li>구매 내역이 있는 회원이 지인을 소개하면, 그분이 첫 구매를 할 때 5,000원을 선불권으로 드려요</li>
    </ul>
    <div class="consentbox">
      <label class="check all"><input type="checkbox" data-agree-all><span><b>모두 동의해요</b></span></label>
      <label class="check"><input type="checkbox" data-agree="age" required><span>[필수] 만 19세 이상이에요.</span></label>
      <label class="check"><input type="checkbox" data-agree="privacy" required><span>[필수] 개인정보 수집·이용에 동의해요. <a class="textlink" href="{rel}privacy/#member" target="_blank" rel="noopener">내용 보기</a></span></label>
      <label class="check"><input type="checkbox" data-agree="newsletter"><span>[선택] 땡큐와인 뉴스레터를 받을게요. 일주일에 한 번 새 와인·특가·행사 소식(광고성 정보)을 로그인한 계정 이메일로 보내 드려요. <a class="textlink" href="{rel}privacy/#newsletter" target="_blank" rel="noopener">내용 보기</a></span></label>
      <p class="muted small">수집: 이름, 이메일(카카오·구글 계정), 휴대폰 번호, 알게 된 경로·추천인(적은 경우), 매장 구매 기록(와인 이름·날짜), 선불권 내역(있는 경우), 별점·메모 · 목적: 산 와인 모아 보기와 기록 · 보유: 탈퇴할 때까지</p>
    </div>
    <div class="socials">{KAKAO_BTN}{GOOGLE_BTN}</div>
    <p class="muted small" data-login-hint>필수 항목에 동의하면 버튼이 눌려요.</p>
    <p class="muted small">로그인한 다음 휴대폰 번호와 알게 된 경로를 적으면 가입이 끝나요.</p>
    <p class="soon">회원 기능은 곧 열려요. 그동안 산 와인이 궁금하시면 카톡으로 물어봐 주세요.</p>
  </div>
</section>"""
def page_me(rel):
    return f"""
<section class="sec tight">
  <div class="wrap" data-me-page>
    <div data-me-out hidden>
      <span class="kicker">내 와인</span>
      <h1>로그인하면 산 와인이 모여요</h1>
      <p class="lead2">땡큐와인에서 산 와인을 한곳에서 보고, 마셔 본 와인에 별점과 한 줄 메모를 남겨 보세요.</p>
      <div class="ctas"><a class="btn wine" href="{rel}login/">로그인 · 가입</a><a class="btn line" href="{rel}wines/">와인 목록 보기</a></div>
    </div>
    <div data-me-in hidden>
      <p class="welcome" data-me-welcome hidden>가입을 마쳤어요. 반가워요!</p>
      <span class="kicker">내 와인</span>
      <h1 data-me-hello>내 와인</h1>
      <p class="muted small" data-me-sub></p>
      <div class="mewait" data-me-wait hidden>
        <b>지금은 준회원이에요</b>
        <p data-me-wait-msg></p>
      </div>
      <div class="prepaid" data-me-prepaid hidden>
        <div class="pphead"><span>선불권 잔액</span><b data-pp-bal></b></div>
        <details><summary>충전·사용 내역</summary><ul class="pplist" data-pp-list></ul></details>
        <p class="muted small">매장 장부 기준이에요. 다르게 보이면 카톡으로 알려 주세요.</p>
      </div>
      <div data-me-wines hidden>
        <div class="metabs"><p class="mesum" data-me-sum></p>
          <div class="chips" data-me-tabs role="group" aria-label="보기"><button class="chip" type="button" data-tab="all" aria-pressed="true">전체 <span></span></button><button class="chip" type="button" data-tab="todo" aria-pressed="false">별점 남길 와인 <span></span></button><button class="chip" type="button" data-tab="done" aria-pressed="false">별점 남긴 와인 <span></span></button></div>
        </div>
        <ul class="wines mywines" data-me-list></ul>
        <p class="muted small" style="margin-top:20px">별점과 메모는 나만 봐요. 같은 별을 한 번 더 누르면 지워져요. 목록에 없는 구매가 있으면 카톡으로 알려 주세요.</p>
      </div>
      <div class="mesaved" data-me-saved-box>
        <h2>찜한 와인</h2>
        <ul class="wines mywines" data-me-saved></ul>
      </div>
      <form class="formbox meform" data-me-form novalidate>
        <h2>내 정보</h2>
        <div class="consentbox" data-me-consent hidden>
          <label class="check"><input type="checkbox" name="age"><span>[필수] 만 19세 이상이에요.</span></label>
          <label class="check"><input type="checkbox" name="privacy"><span>[필수] 개인정보 수집·이용에 동의해요. <a class="textlink" href="{rel}privacy/#member" target="_blank" rel="noopener">내용 보기</a></span></label>
        </div>
        <p class="finishnote" data-me-finish-note hidden>휴대폰 번호와 땡큐와인을 알게 된 경로를 남겨 주시면 가입이 끝나요.</p>
        <div class="row"><label><span>이름 <em class="req">필수</em></span><input name="name" maxlength="50" autocomplete="name"></label>
          <label><span>휴대폰 번호 <em class="req">필수</em></span><input name="phone" type="tel" inputmode="tel" maxlength="20" placeholder="010-0000-0000" autocomplete="tel"></label></div>
        <p class="muted small">매장에서 구매할 때 쓰신 번호를 남겨 주세요. 이 번호로 구매 기록을 찾아 연결해 드려요.</p>
        <div class="row"><label><span>땡큐와인을 어떻게 알게 되셨나요? <em class="req">필수</em></span><select name="source">
            <option value="">골라 주세요</option><option>지인 소개</option><option>네이버 블로그</option><option>인스타그램</option><option>매장 방문</option><option>모임·행사</option><option>검색(네이버·구글)</option><option>기타</option></select></label>
          <label data-me-src-etc hidden>어디서 알게 되셨나요?<input name="source_etc" maxlength="30" placeholder="예: 와인 강의"></label></div>
        <div class="row"><label><span>추천인 이름 <span class="muted small">(선택)</span></span><input name="ref_name" maxlength="30" placeholder="예: 홍길동"></label>
          <label><span>추천인 휴대폰 뒷 4자리 <span class="muted small">(선택)</span></span><input name="ref_phone4" inputmode="numeric" maxlength="4" placeholder="1234"></label></div>
        <div class="nlpref" data-me-nl>
          <label class="check"><input type="checkbox" name="nl"><span><b>땡큐와인 뉴스레터 받기</b> (선택) · 일주일에 한 번 새 와인·특가·행사 소식(광고성 정보)을 메일로 받아요. <a class="textlink" href="{rel}privacy/#newsletter" target="_blank" rel="noopener">내용 보기</a></span></label>
          <label data-me-nl-email hidden><span>받을 이메일</span><input name="nl_email" type="email" inputmode="email" maxlength="200" autocomplete="email" placeholder="you@example.com"></label>
        </div>
        <p class="refevent">추천인 이벤트: 소개받은 분이 땡큐와인에서 첫 구매를 하면, 추천인께 5,000원을 선불권으로 넣어 드려요. 추천인은 땡큐와인 구매 내역이 있는 회원이어야 해요.</p>
        <div class="ctas" style="margin-top:12px"><button class="btn wine" type="submit">저장</button><span class="muted small" data-me-msg aria-live="polite"></span></div>
        <p class="meout"><button class="textlink" type="button" data-logout>로그아웃</button> · <button class="textlink" type="button" data-me-delete>회원 탈퇴</button></p>
      </form>
    </div>
  </div>
  <script type="application/json" id="wine-index">{wine_index_json()}</script>
</section>"""
def page_cart(rel):
    pol=PRIVACY_SNIPPET.format(items='이름, 휴대폰 번호, 주문할 와인·병 수, 받는 방법·결제 방법, 방문 희망 일시, 요청 내용',rel=rel)
    return f"""
<section class="sec tight" id="cart">
  <div class="wrap" data-cart-page>
    <span class="kicker">장바구니</span>
    <h1>담아 둔 와인</h1>
    <p class="lead2">주문 요청을 보내 주시면 재고와 가격을 확인해 카톡이나 문자로 연락드려요. 결제는 그다음에 계좌이체나 매장에서 하시면 돼요.</p>
    <div class="cartempty" data-cart-empty hidden>
      <p>아직 담은 와인이 없어요.</p>
      <div class="ctas"><a class="btn wine" href="{rel}wines/">와인 목록 보기</a><a class="btn line" href="{rel}taste/">와인 심리테스트</a></div>
    </div>
    <div class="cartgrid" data-cart-full hidden>
      <div>
        <ul class="cartlist" data-cart-list></ul>
        <div class="cartsum" data-cart-sum></div>
        <div class="cartjoin" data-cart-login hidden><b>회원으로 주문하면 회원 특가로 살 수 있어요</b><p>가입하면 바로 준회원가(회원 특가 +10%)가 보이고, 매장 구매 기록이 확인되면 회원 특가로 주문할 수 있어요. 이미 회원이면 로그인만 하세요.</p><div class="ctas"><a class="btn wine sm" href="{rel}login/?next=/cart/">회원가입·로그인하고 특가로 주문</a><a class="btn line sm" href="#f-order">비회원으로 주문하기</a></div></div>
      </div>
      <div class="formbox">
        <form id="f-order" data-cart-form novalidate="">
          <h2 class="formh">주문 요청</h2>
          <div class="row">
            <label>이름<input id="o-name" type="text" maxlength="40" required autocomplete="name"></label>
            <label>휴대폰 번호<input id="o-phone" type="tel" inputmode="tel" maxlength="20" placeholder="010-0000-0000" required autocomplete="tel"></label>
          </div>
          <fieldset class="opts"><legend>받는 방법</legend>
            <label class="check"><input type="radio" name="o-get" value="매장 픽업" checked><span><b>매장에서 받기</b> 성수동 매장으로 오셔서 가져가요.</span></label>
            <label class="check"><input type="radio" name="o-get" value="퀵 배송"><span><b>퀵으로 받기</b> 매장에서 결제하신 뒤 원하시는 곳으로 보내 드려요. 배송비는 따로 안내드려요.</span></label>
            <label class="check"><input type="radio" name="o-get" value="택배 배송"><span><b>택배로 받기</b> 매장에서 결제하신 뒤 택배로 보내 드려요. 택배비는 6,000원부터이고 지역·수량에 따라 달라요.</span></label>
            <p class="muted small">와인 퀵·택배는 매장 결제 후에만 돼요. <a href="{rel}delivery/">왜 그런가요? →</a></p>
          </fieldset>
          <fieldset class="opts"><legend>결제 방법</legend>
            <label class="check"><input type="radio" name="o-pay" value="미리 계좌이체" checked><span><b>미리 계좌이체</b> 확인 연락 때 계좌를 알려 드려요.</span></label>
            <label class="check"><input type="radio" name="o-pay" value="매장에서 결제"><span><b>매장에서 결제</b> 오셔서 카드나 현금으로 결제해요.</span></label>
          </fieldset>
          <label>방문 희망 날짜·시간<input id="o-when" type="text" maxlength="60" placeholder="예: 12월 5일 금요일 저녁 7시쯤"></label>
          <label>남기실 말<textarea id="o-note" maxlength="500" placeholder="예: 선물 포장 부탁드려요, 없는 와인은 비슷한 걸로 추천해 주세요"></textarea></label>
          <div class="cpnbox" data-coupon>
            <label for="o-coupon">쿠폰 코드 <span class="muted small">(받으신 분만)</span></label>
            <div class="cpnrow"><input id="o-coupon" type="text" maxlength="20" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="예: THANKYOU10"><button class="btn line sm" type="button" data-coupon-apply>적용</button></div>
            <p class="small" data-coupon-msg aria-live="polite" hidden></p>
          </div>
          <div class="hp" aria-hidden="true"><label>홈페이지<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
          <div class="consent">
            <label class="check"><input id="o-age" type="checkbox" required><span>[필수] 만 19세 이상이에요.</span></label>
            <label class="check"><input id="o-privacy" type="checkbox" required><span>[필수] 개인정보 수집·이용에 동의해요.</span></label>
            {pol}
          </div>
          <button class="btn wine" type="submit">주문 요청 보내기</button>
          <p class="muted small">아직 결제되지 않아요. 땡큐와인은 방문 전 예약이 꼭 필요해서, 확인 연락 때 오실 시간을 같이 정해요. 무료 배송은 없어요.</p>
        </form>
        <div class="done" hidden role="status" data-cart-done></div>
      </div>
    </div>
  </div>
  <script type="application/json" id="wine-index">{wine_index_json()}</script>
</section>"""
# ---------------- 모이면 할인: 예약 공동구매 (2026-12-04 도하, 12/5 '모이면 발주'에서 이름 바꿈) ----------------
# 수입사 할인은 6병·12병 이상 같은 수량 조건이 많음 → 예약을 먼저 받고 목표 병 수가 모이면 할인가로 발주해요. 결제는 받지 않아요(주문은 지금처럼 요청만).
# 모으는 와인(회차)과 예약은 Supabase 에 있어요(docs/supabase-groupbuy.sql). 회차는 관리자 화면(/admin/ 4번)에서 열고 닫아서,
# 이 화면의 와인 카드·병 수는 assets/together.js 가 그때그때 받아 그려요(다시 빌드할 필요 없음). 특가 숫자는 여기에도 없어요:
# 정가만 보이고, 승인된 회원 브라우저만 ty_prices 에서 특가를 받아 채워요(assets/members.js fillPrices).
def YK_FAQ(rel,closes):
    """여경협 특가 자주 묻는 질문(12/16 도하가 답을 정해 줌)."""
    c=esc(closes)
    return [
     ('카드로 결제할 수 있나요?','카드 결제는 매장에 오셔서 받아 가실 때만 돼요. 택배나 퀵으로 받으시면 계좌이체로 결제해 주세요. 주문을 접수하시면 확인 문자로 입금 계좌를 보내 드려요.'),
     ('세금계산서나 현금영수증을 받을 수 있나요?','네, 세금계산서나 현금영수증 중 필요하신 것으로 발행해 드려요. 주문서 남기실 말에 어느 쪽인지 적어 주시면 확인 문자로 필요한 정보를 여쭤볼게요.'),
     ('언제 받을 수 있나요?',f'주문은 {c}까지 모아서 발주한 뒤 순서대로 보내 드려요. 그 전에 받으셔야 하면 남기실 말에 받으실 날짜를 적어 주세요.'),
     ('여러 곳으로 나눠 보낼 수 있나요?','네, 나눠 보내 드릴 수 있어요. 다만 무료배송은 한 곳으로 받으실 때만 해당되고, 나눠 보내면 받는 곳마다 택배비가 더해져요.'),
     ('논알콜 칵테일도 6병에 들어가나요?','논알콜 칵테일은 따로 보내 드려서 와인 무료배송 병 수에는 들어가지 않아요. 대신 논알콜 칵테일은 한 병부터 무료배송이에요.'),
     ('와인을 섞어서 12병이어도 10% 할인되나요?','네, 와인(무알콜 와인 포함)을 섞어서 한 번에 12병 이상이면 와인 금액에서 10%를 더 할인해 드려요.'),
     (f'{c}이 지나서 주문해도 되나요?',f'특가와 무료배송은 {c}까지예요. 그 뒤에 주문하시면 할인이 끝나거나 무료배송 혜택이 적용되지 않을 수 있어요.'),
     ('선물 포장도 되나요?','네, 선물 포장은 별도 비용이에요. 남기실 말에 적어 주시면 확인 문자로 금액을 알려 드려요.'),
     ('퀵이나 제주도로도 보내 주시나요?','네, 보내 드려요. 무료배송은 택배 기준이라 퀵은 거리에 따라, 제주도·도서산간은 지역에 따라 추가 비용이 생길 수 있어요.'),
     ('매장에서 받아 갈 수 있나요?','네, 성수동 땡큐와인 매장(성덕정길 109 2층)에서 받아 가실 수 있어요. 오시기 전에 연락 주시면 준비해 둘게요. 매장에서는 카드 결제도 돼요.'),
     ('무알콜 와인은 알코올이 전혀 없나요?',f'무알콜·논알콜·비알콜이 어떻게 다른지, 어떻게 만드는지 블로그에 정리해 두었어요. <a href="{rel}posts/n224512403551/">논알콜 와인이란 글 보기 →</a> 디뱅 오리진 스파클링 이야기는 <a href="{rel}posts/n224478284928/">여기</a>에 있어요.'),
    ]
def page_yeokyung(rel):
    """여경협 송년회 와인 특가(12/16 도하): 특가 와인을 따로 보여 주고, 맨 아래 전체 와인 목록으로."""
    d=json.load(open(os.path.join(ROOT,'tools','yeokyung.json'),encoding='utf-8'))
    byko={w['ko']:w for w in WINES}
    secs=''; data={}
    for g in d['groups']:
        grp='mix' if g.get('goal')==3 else 'wine'
        cards=''
        for it in g['items']:
            w=byko[it['ko']]; lp=w.get('list_price') or 0
            data[wine_key(w['ko'])]={'n':w['ko'],'p':it['price'],'g':grp,'i':w.get('img','')}
            img=(f'<img src="{rel}{w["img"]}" alt="{esc(w["ko"])} 바틀" width="120" height="200" loading="lazy">' if w.get('img') else '')
            meta=' · '.join(x for x in (w.get('style'),w.get('country')) if x)
            old=f'<s>{lp:,}원</s> ' if lp>it['price'] else ''
            cards+=(f'<article class="ykc"><a class="ykimg" href="{rel}{wine_path(w)}">{img}</a><div class="ykb">'
                    f'<span class="ykm">{esc(meta)}</span><h3><a href="{rel}{wine_path(w)}">{esc(w["ko"])}</a></h3>'
                    +(f'<p>{esc(it["desc"])}</p>' if it.get('desc') else '')+
                    f'<div class="ykp"><span>{old}<b>{it["price"]:,}원</b></span>{cart_btn(w)}</div></div></article>')
        lead=f'<p class="muted">{esc(g["lead"])}</p>' if g.get('lead') else ''
        secs+=f'<h2 class="ykh">{esc(g["title"])}</h2>{lead}<div class="ykgrid">{cards}</div>'
    return f"""
<section class="sec tight" id="yeokyung">
  <div class="wrap">
    <div class="head">
      <span class="kicker">한국여성경제인협회 서울지회 · 2026 송년회</span>
      <h1>송년회에서 함께 마신<br>와인을 다시 만나 보세요</h1>
      <p>어디서 구할 수 있냐고 물어봐 주신 분들이 계셔서, 그날 마신 와인과 논알콜 칵테일을 특가로 준비했어요. 한 병부터 주문하실 수 있어요. 마음에 드는 와인을 담고 아래 주문서에 이름과 휴대폰 번호만 적어 보내 주시면, 확인 문자와 함께 입금 계좌를 안내해 드려요.</p>
      <p class="ykship"><b>무료배송</b> 와인(무알콜 와인 포함)은 한 번에 6병 이상 주문하시면 택배로 무료로 보내 드리고, 12병 이상이면 10%를 더 할인해 드려요. 무료배송은 한 곳으로 받으실 때만 해당돼요. 논알콜 칵테일은 따로 보내 드려서 와인 병 수에는 들어가지 않고, 한 병부터 무료배송이에요. 와인이 6병보다 적으면 택배비 6,000원이 더해져요. 퀵으로 받으시거나 제주도·도서산간 지역이면 추가 비용이 생길 수 있고, 선물 포장은 별도 비용이에요. 와인은 6병·12병 단위 박스에 담아 택배로 보내 드려요. 주문은 {esc(d['closes'])}까지 모아서 그 뒤에 한꺼번에 보내 드려요. 그 전에 받으셔야 하면 남기실 말에 받으실 날짜를 적어 주세요.</p>
    </div>
    <div class="ctas" style="margin-top:0"><a class="btn wine" href="#order">주문하기</a><a class="btn line" href="#contact" data-contact>카톡으로 주문하기</a></div>
    <div class="ykgal"><img src="{rel}assets/yeokyung/toast.webp" alt="송년회에서 와인으로 건배하는 모습" loading="lazy"><img src="{rel}assets/yeokyung/bellini.webp" alt="얼음에 담긴 소피 스프리츠 벨리니와 송년의 밤 초대장" loading="lazy"><img src="{rel}assets/yeokyung/charmois-sb.webp" alt="부 샤르무아 소비뇽 블랑-비오니에" loading="lazy"><img src="{rel}assets/yeokyung/charmois-pn.webp" alt="부 샤르무아 피노 누아" loading="lazy"><img src="{rel}assets/yeokyung/divin.webp" alt="디뱅 0.0 무알콜 스파클링" loading="lazy"><img src="{rel}assets/yeokyung/allkind.webp" alt="올카인드 논알콜 스피릿과 칵테일 믹스" loading="lazy"></div>
  </div>
</section>
<section class="sec">
  <div class="wrap wide">
    {secs}
    <p class="muted small ykn">특가는 {esc(d['closes'])}까지예요. 와인(무알콜 와인 포함)은 6병 이상 무료배송, 12병 이상이면 무료배송에 10% 추가 할인, 논알콜 칵테일은 와인 병 수에 들어가지 않고 한 병부터 무료배송이에요. 무료배송은 한 곳으로 택배로 받으실 때 기준이고, 그보다 적으면 택배비 6,000원이 더해져요. 퀵으로 받으시거나 제주도·도서산간 지역이면 추가 비용이 생길 수 있어요. 선물 포장은 별도 비용이에요. 매장에서 받아 가셔도 돼요. 가격은 부가세 포함이에요.</p>
    <div class="ykorder" id="order" data-yk-order>
      <h2 class="ykh">주문서</h2>
      <div class="ykogrid">
        <div>
          <div class="ykcart" data-yk-list><p class="muted">위에서 와인을 담아 주세요. 담은 와인이 여기에 보여요.</p></div>
          <div class="yksum" data-yk-sum hidden></div>
        </div>
        <div class="formbox">
          <form data-yk-form novalidate="">
            <div class="row">
              <label>이름<input id="y-name" type="text" maxlength="40" required autocomplete="name"></label>
              <label>휴대폰 번호<input id="y-phone" type="tel" inputmode="tel" maxlength="20" placeholder="010-0000-0000" required autocomplete="tel"></label>
            </div>
            <fieldset class="opts"><legend>받는 방법</legend>
              <label class="check"><input type="radio" name="y-get" value="택배" checked><span><b>택배</b> 6병 미만 와인은 택배비 6,000원이 더해져요. 제주도·도서산간은 추가 비용이 생길 수 있어요.</span></label>
              <label class="check"><input type="radio" name="y-get" value="퀵"><span><b>퀵</b> 무료배송은 택배 기준이라, 퀵은 거리에 따라 추가 비용이 생길 수 있어요.</span></label>
              <label class="check"><input type="radio" name="y-get" value="매장 픽업"><span><b>매장에서 받기</b> 성수동 매장으로 오셔서 가져가요.</span></label>
            </fieldset>
            <label data-yk-addr>받는 주소<input id="y-addr" type="text" maxlength="200" placeholder="예: 서울 강남구 테헤란로 123, 4층" autocomplete="street-address"></label>
            <label>남기실 말(선택)<textarea id="y-note" maxlength="500" placeholder="예: 12월 20일까지 받아야 해요, 선물 포장 부탁드려요"></textarea></label>
            <p class="muted small">주문은 {esc(d['closes'])}까지 모아서 한꺼번에 택배로 보내 드려요. 그 전에 받으셔야 하면 받으실 날짜를 남기실 말에 적어 주세요. 선물 포장은 별도 비용이라, 적어 주시면 확인 문자로 금액을 알려 드려요.</p>
            <div class="hp" aria-hidden="true"><label>홈페이지<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
            <div class="consent">
              <label class="check"><input id="y-ok" type="checkbox" required><span>[필수] 만 19세 이상이고, 주문 연락을 위한 개인정보 수집·이용에 동의해요.</span></label>
              {PRIVACY_SNIPPET.format(items='이름, 휴대폰 번호, 받는 주소, 주문할 와인·병 수, 요청 내용',rel=rel)}
            </div>
            <button class="btn wine" type="submit">주문 접수하기</button>
            <p class="muted small">접수하시면 확인 문자와 함께 입금 계좌를 보내 드려요. 주문은 {esc(d['closes'])}까지 모아서 발주한 뒤 순서대로 보내 드려요.</p>
          </form>
          <div class="done" hidden role="status" data-yk-done></div>
        </div>
      </div>
    </div>
    <div class="ctas ykall"><a class="btn line" href="{rel}wines/">땡큐와인 전체 와인 리스트 보기</a></div>
    <h2 class="ykh" id="faq">자주 묻는 질문</h2>
    {faq_html(YK_FAQ(rel,d['closes']))}
  </div>
</section>
<div class="gsbar ykbar" data-yk-bar hidden><span data-yk-bar-t></span><a class="btn wine sm" href="#order">주문서로</a></div>
<script type="application/json" id="yk-data">{json.dumps(data,ensure_ascii=False)}</script>
<script src="{rel}assets/yeokyung.js?v={ASSET_V}" defer></script>
"""

def page_together(rel):
    pol=f"""<details class="policy"><summary>내용 보기</summary>
            <p><b>수집 항목</b> 이름, 휴대폰 번호, 예약한 와인·병 수, 요청 내용<br><b>이용 목적</b> 예약 확인, 발주·입고·결제 안내 연락<br><b>보유 기간</b> 와인을 받으신 뒤 또는 발주하지 않기로 한 뒤 1년, 요청 시 즉시 삭제<br>동의하지 않을 수 있지만, 이 경우 예약할 수 없어요. <a class="textlink" href="{rel}privacy/#together" target="_blank" rel="noopener">개인정보처리방침</a></p>
          </details>"""
    return f"""
<section class="sec tight" id="together">
  <div class="wrap">
    <div class="head">
      <span class="kicker">모이면 할인</span>
      <h1>여럿이 예약하고,<br>모이면 할인받아요</h1>
      <p>좋은 할인은 6병, 12병처럼 정해진 병 수 이상을 주문해야 받을 수 있는 경우가 많아요. 한 분이 그만큼 다 사지 않아도 되게, 예약을 먼저 받고 목표 병 수가 모이면 할인가로 한 번에 발주해요. 예약할 때는 결제하지 않아요.</p>
      <p class="gbend"><b>모이면 할인은 12월 예약분까지만 받고 끝나요.</b> 이제는 한 번에 12병(와인에 따라 6병) 이상 사시면 병당 더 싸게 드리는 <b>12병 이상 특가</b>로 바꿨어요. 와인 페이지에서 1병 특가와 12병 이상 특가를 따로 볼 수 있어요. <a class="textlink" href="{rel}wines/">와인 목록 보기</a></p>
    </div>
    <div class="gblist" data-gb-list aria-live="polite"><p class="gbload muted">지금 모으는 와인을 불러오는 중이에요…</p></div>
    <noscript><p class="muted">이 화면은 자바스크립트가 켜져 있어야 보여요. 카톡이나 문자({PHONE})로 물어봐 주셔도 돼요.</p></noscript>
    <div class="gbempty" data-gb-empty hidden>
      <b>지금은 모으는 와인이 없어요</b>
      <p>새로 모으기 시작하면 앱 알림으로 알려 드려요. 모아 보고 싶은 와인이 있으면 카톡으로 말씀해 주세요.</p>
      <div class="ctas"><a class="btn wine" href="{rel}app/#alarm">앱 알림 켜기</a><a class="btn line" href="{rel}wines/">와인 목록 보기</a></div>
    </div>
    <div class="gbempty" data-gb-error hidden>
      <b>목록을 불러오지 못했어요</b>
      <p>인터넷 연결을 확인하고 다시 눌러 주세요. 계속 안 되면 카톡이나 문자({PHONE})로 알려 주세요.</p>
      <div class="ctas"><button class="btn line" type="button" data-gb-retry>다시 불러오기</button></div>
    </div>
    <p class="muted small gbfoot" data-gb-foot hidden>병 수는 예약이 들어오는 대로 바뀌어요. 화면에는 예약 병 수와 사람 수만 보이고, 누가 예약했는지는 보이지 않아요.</p>
  </div>
</section>

<section class="sec" id="how">
  <div class="wrap">
    <div class="head">
      <span class="kicker">진행 순서</span>
      <h2>예약부터 받으실 때까지</h2>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>예약해요</h3><p>이름과 휴대폰 번호, 병 수만 남기면 돼요. 예약할 때는 결제하지 않아요.</p></div>
      <div class="step"><span class="n">2</span><h3>모이면 할인가로 주문을 확정해요</h3><p>목표 병 수가 모이면 예약하신 분들께 카톡이나 문자로 확인 연락을 드리고, 할인가로 주문을 확정해요. 결제는 그때 계좌이체나 매장 결제로 안내해 드려요.</p></div>
      <div class="step"><span class="n">3</span><h3>매장에서 받아요</h3><p>와인이 들어오면 연락드려요. 방문 시간을 예약하고 성수동 매장에서 받아 가세요. 매장에서 결제하신 와인은 퀵으로도 보내 드려요. 배송비는 따로 안내드리고, 무료 배송은 없어요.</p></div>
    </div>
  </div>
</section>

<section class="sec" id="faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h2>많이 물어보시는 것</h2>
    </div>
    {faq_html(FAQ_TOGETHER)}
    <div class="ctas"><a class="btn line" href="#contact" data-contact>카톡으로 물어보기</a><a class="textlink" href="{rel}wines/">와인 목록 보기 →</a></div>
  </div>
</section>

<dialog class="cd gbdlg" id="gb-dlg" aria-labelledby="gb-dlg-t">
  <div class="cdhead"><span id="gb-dlg-t">예약하기</span><button class="cdclose" type="button" data-gb-close aria-label="닫기">×</button></div>
  <div class="cdbody">
    <div class="gbwine" data-gb-wine></div>
    <form data-gb-form novalidate="">
      <div class="row">
        <label>이름<input name="name" type="text" maxlength="40" required autocomplete="name"></label>
        <label>휴대폰 번호<input name="phone" type="tel" inputmode="tel" maxlength="20" placeholder="010-0000-0000" required autocomplete="tel"></label>
      </div>
      <p class="muted small" data-gb-phonenote hidden>번호를 바꾸려면 예약을 취소하고 다시 예약해 주세요.</p>
      <div class="gbqty"><b>병 수</b><div class="cqty"><button type="button" class="qb" data-gb-q="-1" aria-label="한 병 빼기">−</button><span aria-live="polite"><b data-gb-qty>1</b>병</span><button type="button" class="qb" data-gb-q="1" aria-label="한 병 더">+</button></div><span class="muted small" data-gb-qnote></span></div>
      <label>남기실 말 (선택)<textarea name="note" maxlength="300" placeholder="예: 선물용이에요, 연락은 문자로 주세요"></textarea></label>
      <div class="hp" aria-hidden="true"><label>홈페이지<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
      <div class="consent" data-gb-consent>
        <label class="check"><input name="age" type="checkbox" required><span>[필수] 만 19세 이상이에요.</span></label>
        <label class="check"><input name="privacy" type="checkbox" required><span>[필수] 개인정보 수집·이용에 동의해요.</span></label>
        {pol}
      </div>
      <p class="gbmsg" data-gb-msg role="alert" hidden></p>
      <button class="btn wine" type="submit" data-gb-submit>예약하기</button>
      <p class="muted small">아직 결제되지 않아요. 목표 병 수가 모이면 확인 연락을 드리고, 결제는 그때 안내해 드려요.</p>
    </form>
    <div class="done" hidden role="status" data-gb-done></div>
  </div>
</dialog>"""
def gb_admin_html():
    """관리자 화면(/admin/) 4번 '모이면 할인': 모을 와인 열기·닫기, 예약자 보기(assets/gb-admin.js). 관리자 계정일 때만 보여요."""
    return f"""<div class="formbox gbadmin" id="gb" data-gb-admin style="margin-top:40px" hidden>
        <h2>4. 모이면 할인 <span class="muted small" data-ga-count></span></h2>
        <p class="muted small">수입사 할인이 6병·12병 이상 같은 수량 조건일 때, 예약을 먼저 받고 목표 병 수가 모이면 발주해요. 여기서 와인을 열면 손님 화면(<a class="textlink" href="/together/" target="_blank" rel="noopener">/together/</a>)에 예약 칸이 생기고, 예약이 들어올 때마다 메일로 알려 드려요. 결제는 받지 않아요.</p>
        <details class="ganew" data-ga-new><summary>새로 모으기</summary>
          <div class="gaform">
            <label>와인 찾기<input type="search" data-ga-q placeholder="와인 이름으로 찾기 (예: 샤스 스플린)" autocomplete="off"></label>
            <ul class="gapick" data-ga-results hidden></ul>
            <div class="gapicked" data-ga-picked hidden></div>
            <div class="row"><label>목표 병 수<input type="number" data-ga-goal min="2" max="600" value="12" inputmode="numeric"></label>
              <label>예약 마감일 (비워 두면 마감 없음)<input type="date" data-ga-close></label></div>
            <label>한 줄 안내 (선택)<input data-ga-note maxlength="200" placeholder="예: 수입사 연말 할인, 12병이 모여야 받을 수 있어요"></label>
            <label>입고 안내 (선택)<input data-ga-eta maxlength="80" placeholder="예: 발주 후 일주일쯤"></label>
            <div class="ctas"><button class="btn wine sm" type="button" data-ga-create="open">손님 화면에 바로 열기</button><button class="btn line sm" type="button" data-ga-create="draft">준비만 해 두기</button></div>
            <p class="muted small">목록에 없는 와인은 비서실에 '홈피 와인 목록에 올려 줘'라고 한 뒤에 고를 수 있어요. 회원 특가도 그때 같이 넣어요.</p>
          </div>
        </details>
        <p class="small" data-ga-msg aria-live="polite"></p>
        <div data-ga-list></div>
        <p class="muted small">끝낸 지 1년이 지난 회차와 그 예약자 정보는 이 화면을 열 때 자동으로 지워요(개인정보 보유 기간).</p>
        <script type="application/json" id="gb-wine-index">{wine_index_json()}</script>
        <script src="../assets/gb-admin.js?v={ASSET_V}" defer></script>
      </div>"""
def coupon_admin_html():
    """관리자 화면(/admin/) 5번 '쿠폰'(12/23 도하): 쿠폰 사용 기록 보기·되돌리기·켜고 끄기(assets/coupon-admin.js). 관리자만 보여요."""
    return f"""<div class="formbox" id="coupon" data-cp-admin style="margin-top:40px" hidden>
        <h2>5. 쿠폰 <span class="muted small" data-cp-count></span></h2>
        <p class="muted small">장바구니 주문 요청에 쿠폰이 붙어 오면 여기에 쌓여요. 결제는 사이트에서 안 받으니까 확인 연락 때 최종 금액에서 빼 주세요. 주문이 취소되면 '되돌리기'를 누르면 그 번호로 다시 쓸 수 있어요.</p>
        <p class="small" data-cp-msg aria-live="polite"></p>
        <div data-cp-list></div>
        <script src="../assets/coupon-admin.js?v={ASSET_V}" defer></script>
      </div>"""
def page_admin(rel):
    return f"""
<section class="sec tight">
  <div class="wrap" data-admin-page>
    <span class="kicker">관리자</span>
    <h1>회원 연결 · 구매 내역 반영</h1>
    <div class="adminlogin" data-admin-login><span class="muted small" data-admin-who></span>{KAKAO_BTN}{GOOGLE_BTN}</div>
    <div data-admin-bar hidden>
      <div class="formbox">
        <h2>1. 장부 파일 열기</h2>
        <p class="muted small">비서실에 '땡큐와인 회원 장부 파일 만들어 줘'라고 하면 만들어 드려요. 파일은 이 브라우저 안에서만 읽고, 연결한 회원의 구매 줄(와인 이름·날짜·병 수)과 그 회원의 선불권 내역만 올라가요. 와인 가격은 올라가지 않아요.</p>
        <input type="file" accept=".json,application/json" data-admin-file>
        <p class="small" data-admin-file-msg></p>
        <div class="ctas"><button class="btn line sm" type="button" data-admin-sync>연결된 회원 구매 내역 새로 반영</button><button class="btn line sm" type="button" data-admin-reload>새로고침</button></div>
      </div>
      <p class="adminstat" data-admin-status aria-live="polite"></p>
      <h2>2. 검토할 회원 <span class="muted small" data-admin-count></span></h2>
      <p class="muted small">가입한 회원의 번호를 장부와 대조해 둬요. 손님에게 보일 와인 목록을 먼저 보고 '확인하고 연결'을 눌러야 손님 화면에 나타나요. 연결(또는 승인)된 회원만 땡큐와인 특가를 봐요. 구매 기록이 없어도 '구매 기록 없이 승인'을 누르면 바로 승인되고, 그날 이후 구매부터 쌓이며 첫 구매가 생기면 여기에 다시 떠요.</p>
      <div data-admin-pending></div>
      <h2 style="margin-top:32px">연결된 회원</h2>
      <div data-admin-linked></div>
      {push_admin_html()}
      {gb_admin_html()}
      {coupon_admin_html()}
      {nl_admin_html()}
    </div>
  </div>
</section>"""

# ---------------- 땡큐와인 앱(홈 화면에 추가) · 특가·신규 입고 알림 (2026-11-25 도하) ----------------
# 앱스토어 없이 사이트를 홈 화면에 설치(PWA)하고, 알림을 켠 손님에게 관리자 화면에서 소식을 보내요.
# 손님 화면: assets/app.js · 서비스 워커: sw.js · 보내기: api/push.js · 서버 표: docs/supabase-push.sql
MANIFEST={
 "id":"/","name":"땡큐와인","short_name":"땡큐와인","lang":"ko",
 "description":"성수동 와인 토탈 서비스 땡큐와인. 특가와 새로 들어온 와인 소식을 알림으로 받아요.",
 "start_url":"/?source=app","scope":"/","display":"standalone","orientation":"portrait",
 "background_color":"#ffffff","theme_color":"#ffffff",
 "icons":[{"src":"/assets/app/icon-192.png","sizes":"192x192","type":"image/png","purpose":"any"},
          {"src":"/assets/app/icon-512.png","sizes":"512x512","type":"image/png","purpose":"any"},
          {"src":"/assets/app/maskable-512.png","sizes":"512x512","type":"image/png","purpose":"maskable"}],
 "shortcuts":[{"name":"와인 목록","url":"/wines/?source=app","icons":[{"src":"/assets/app/icon-192.png","sizes":"192x192"}]},
              {"name":"내 와인","url":"/me/?source=app","icons":[{"src":"/assets/app/icon-192.png","sizes":"192x192"}]}],
}
APP_FAQ=[('돈이 드나요?', '아니요. 설치도 알림도 무료예요. 앱스토어를 거치지 않아서 휴대폰 용량도 거의 차지하지 않아요.'),
 ('어떤 정보가 저장되나요?', "휴대폰·브라우저가 만든 '알림 받을 주소'와 고른 소식 종류, 동의한 시각만 저장해요. 이름이나 번호는 받지 않아요."),
 ('알림이 너무 자주 오면요?', "좋은 소식이 있을 때만 보내요. 이 화면에서 소식 종류를 바꾸거나 '알림 끄기'를 누르면 바로 멈춰요. 휴대폰 설정에서 땡큐와인 알림을 꺼도 돼요."),
 ('아이폰인데 알림 켜기 버튼이 안 보여요', "아이폰은 Safari에서 '홈 화면에 추가'한 뒤, 홈 화면의 땡큐와인 앱을 열어야 알림을 켤 수 있어요. iOS 16.4 이상에서 돼요.")]
def page_app(rel):
    return f"""
<section class="sec tight">
  <div class="wrap narrow" data-app-page>
    <span class="kicker">땡큐와인 앱</span>
    <h1>홈 화면에 땡큐와인을 두고<br>특가·신규 입고 소식을 먼저 받아 보세요</h1>
    <p class="lead2">앱스토어에서 받을 필요 없이, 이 사이트를 휴대폰 홈 화면에 추가하면 앱처럼 열려요. 알림을 켜 두면 특가와 새로 들어온 와인 소식을 보내 드려요.</p>
    <ul class="checks one" style="margin:18px 0 8px">
      <li>무료예요. 로그인하지 않아도 돼요.</li>
      <li>특가, 신규 입고 중 받고 싶은 소식만 고를 수 있어요.</li>
      <li>밤 9시부터 아침 8시까지는 보내지 않아요.</li>
      <li>언제든 이 화면에서 알림을 끌 수 있어요.</li>
    </ul>

    <div class="formbox appstep" data-app-install>
      <h2><span class="stepno">1</span> 홈 화면에 추가하기</h2>
      <p class="appdone" data-app-installed hidden>이미 홈 화면의 땡큐와인 앱으로 보고 계세요.</p>
      <div data-app-inapp hidden>
        <p>카카오톡·인스타그램 같은 앱 안에서 열린 화면에서는 설치와 알림이 안 돼요. 기본 브라우저로 열어 주세요.</p>
        <div class="ctas"><a class="btn wine" href="#" data-app-open-external>기본 브라우저로 열기</a><button class="btn line" type="button" data-copy-text="https://thankyouwine.com/app/">주소 복사</button></div>
        <p class="muted small">버튼이 안 되면 오른쪽 위·아래의 ⋮ 또는 공유 버튼에서 'Safari로 열기'·'다른 브라우저로 열기'를 눌러 주세요.</p>
      </div>
      <div data-app-prompt hidden>
        <p>버튼 하나로 홈 화면에 추가돼요.</p>
        <div class="ctas"><button class="btn wine" type="button" data-app-install-btn>홈 화면에 추가</button></div>
      </div>
      <div class="apphow" data-app-how>
        <details data-how="ios"><summary>아이폰 (Safari)</summary>
          <ol><li>Safari로 이 화면을 열어요.</li><li>아래쪽 <b>공유 버튼</b>(네모에서 화살표가 위로 나온 모양)을 눌러요.</li><li><b>홈 화면에 추가</b>를 누르고 오른쪽 위 <b>추가</b>.</li><li>홈 화면에 생긴 <b>땡큐와인</b>을 열고 아래 2번에서 알림을 켜요.</li></ol>
          <p class="muted small">아이폰은 홈 화면에 추가한 땡큐와인 앱에서만 알림을 받을 수 있어요(iOS 16.4 이상).</p></details>
        <details data-how="android"><summary>갤럭시·안드로이드 (크롬·삼성 인터넷)</summary>
          <ol><li>크롬 오른쪽 위 <b>⋮</b> 또는 삼성 인터넷 아래쪽 <b>≡</b> 메뉴를 눌러요.</li><li><b>홈 화면에 추가</b>(또는 <b>앱 설치</b>)를 눌러요.</li><li>아래 2번에서 알림을 켜요. 안드로이드는 설치 전에도 알림을 받을 수 있어요.</li></ol></details>
        <details data-how="pc"><summary>컴퓨터 (크롬·엣지)</summary>
          <ol><li>주소창 오른쪽의 <b>설치</b> 아이콘(모니터에 화살표)을 눌러요.</li><li>아래 2번에서 알림을 켜요.</li></ol></details>
      </div>
    </div>

    <div class="formbox appstep" id="alarm" data-app-push>
      <h2><span class="stepno">2</span> 알림 켜기</h2>
      <p class="muted" data-push-unsupported hidden></p>
      <div data-push-form hidden>
        <p class="small" style="margin:0 0 8px">받고 싶은 소식을 골라 주세요.</p>
        <label class="check"><input type="checkbox" data-push-topic value="sale" checked><span><b>특가</b> · 특가 와인, 마지막 몇 병 같은 좋은 가격 소식</span></label>
        <label class="check"><input type="checkbox" data-push-topic value="new" checked><span><b>신규 입고</b> · 새로 들어온 와인 소식</span></label>
        <p class="muted small" data-push-consent>[선택] 버튼을 누르면 땡큐와인(한낮의밤)의 특가·신규 입고 소식(광고성 정보)을 앱 알림으로 받는 데 동의하는 거예요. 밤 9시~아침 8시엔 보내지 않고, 언제든 끌 수 있어요. <a class="textlink" href="{rel}privacy/#push">개인정보 처리 내용</a></p>
        <div class="ctas"><button class="btn wine" type="button" data-push-on>동의하고 알림 켜기</button><button class="btn line" type="button" data-push-save hidden>받을 소식 저장</button><button class="btn line" type="button" data-push-off hidden>알림 끄기</button></div>
        <p class="pushmsg" data-push-msg aria-live="polite"></p>
      </div>
    </div>

    <h2 style="margin-top:36px">자주 묻는 질문</h2>
    {faq_html(APP_FAQ)}
  </div>
</section>"""
def push_wines_json():
    rows=[]
    for w in sorted(WINES,key=lambda w:(0 if w.get('price') else 1)):
        u=('/'+wine_path(w)) if w.get('price') else '/wines/?w='+wine_key(w['ko'])
        rows.append({'k':w['ko'],'u':u,'i':('/'+w['img']) if w.get('img') else ''})
    return json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
def nl_data_json():
    """관리자 뉴스레터 '이번 주 소식 채우기'에 쓰는 재료(최근 30일 새 와인·특가 와인·새 글·행사). 가격은 넣지 않아요."""
    since=((datetime.datetime.utcnow()+datetime.timedelta(hours=9)).date()-datetime.timedelta(days=30)).isoformat()
    def row(w): return {k:v for k,v in (('k',w['ko']),('e',w.get('en','')),('s',w['style']),('c',w['country']),('r',w.get('region','')),('u','/'+wine_path(w)),('i',('/'+w['img']) if w.get('img') else ''),('a',w.get('added','')),('p',w.get('promo','')),('n',1 if w['now'] else 0),('x',1 if w.get('special') else 0),('o',1 if w.get('soldout') else 0)) if v}
    ws=[row(w) for w in WINES if (w.get('added','')>=since or w.get('promo')) and not w.get('disc')]
    ps=[{'t':p['title'],'u':'/'+p['path'],'d':p['date'],'l':short(p['summary'],120),'i':next(('/'+b['web'] for b in p['blocks'] if b.get('web')),'')} for p in POSTS if p['date']>=since]
    ev=[{'t':e['title'],'w':e['when'],'p':e['where'],'u':e['url']} for e in live_events()]
    return json.dumps({'wines':ws,'posts':ps,'events':ev},ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
def nl_admin_html():
    return f"""<div class="formbox nladmin" data-nl-admin id="newsletter-admin" style="margin-top:40px" hidden>
        <h2>6. 주간 뉴스레터 보내기 <span class="muted small" data-na-count></span></h2>
        <p class="muted small">일주일에 한 번(목요일 오전 권장) 보내요. '이번 주 소식 채우기'를 누르면 최근 7일 새 와인·특가 와인·새 글·행사로 본문이 채워져요. 와인 체크를 바꾸고 인사말을 고친 뒤, '내 메일로 먼저 받아 보기'로 확인하고 보내세요. 제목 앞 '(광고)', 끝에 보낸 곳·수신거부 링크·수신 동의 날짜가 자동으로 붙고, 밤 9시~아침 8시엔 손님에게 보낼 수 없어요. 가격은 넣지 않아요(회원 특가는 로그인해야 보여요).</p>
        <div class="ctas"><button class="btn line sm" type="button" data-na-fill>이번 주 소식 채우기</button><label class="small" style="display:inline-flex;gap:6px;align-items:center;white-space:nowrap">기간<select data-na-days style="width:auto"><option value="7" selected>최근 7일</option><option value="14">최근 14일</option><option value="30">최근 30일</option></select></label></div>
        <label>제목<input data-na-subject maxlength="80" placeholder="예: 이번 주 땡큐와인: 새로 들어온 와인 6종"></label>
        <label>인사말<textarea data-na-intro rows="4" maxlength="1200"></textarea></label>
        <div class="napick">
          <div><h3>새로 소개하는 와인 <span class="muted small" data-na-nnew></span></h3><ul data-na-new></ul></div>
          <div><h3>특가 와인 <span class="muted small" data-na-npromo></span></h3><ul data-na-promo></ul></div>
          <div><h3>새 글</h3><ul data-na-posts></ul></div>
          <div><h3>행사</h3><ul data-na-events></ul></div>
        </div>
        <label>맺음말<textarea data-na-outro rows="2" maxlength="600"></textarea></label>
        <p class="small" style="margin:14px 0 6px"><b>손님 메일에 이렇게 보여요</b></p>
        <iframe class="napreview" data-na-preview title="뉴스레터 미리보기"></iframe>
        <div class="ctas"><button class="btn line sm" type="button" data-na-test>내 메일로 먼저 받아 보기</button><button class="btn wine sm" type="button" data-na-send>구독자에게 보내기</button></div>
        <p class="small" data-na-msg aria-live="polite"></p>
        <h3 style="margin-top:22px">보낸 뉴스레터</h3>
        <ul class="pushlog" data-na-log></ul>
        <details style="margin-top:14px"><summary class="small">받는 사람 보기</summary><ul class="pushlog" data-na-subs></ul></details>
        <script type="application/json" id="nl-data">{nl_data_json()}</script>
        <script src="../assets/nl-admin.js?v={ASSET_V}" defer></script>
      </div>"""
def push_admin_html():
    return f"""<div class="formbox pushadmin" data-push-admin style="margin-top:40px">
        <h2>3. 앱 알림 보내기 <span class="muted small" data-pa-count></span></h2>
        <p class="muted small">'땡큐와인 앱'(<a class="textlink" href="/app/" target="_blank" rel="noopener">/app/</a>)에서 알림을 켠 손님에게 보내요. 광고성 소식이라 제목 앞에 '(광고)', 끝에 수신거부 안내가 자동으로 붙고, 밤 9시~아침 8시엔 손님에게 보낼 수 없어요. 먼저 '내 폰으로 먼저 받아 보기'로 확인하세요.</p>
        <div data-pa-setup hidden><p class="small">알림 서명 키가 아직 없어요. 처음 한 번만 누르면 만들어져요.</p><div class="ctas"><button class="btn wine sm" type="button" data-pa-genkey>알림 기능 처음 켜기</button></div></div>
        <div data-pa-form hidden>
          <div class="row"><label>소식 종류<select data-pa-topic><option value="sale">특가</option><option value="new">신규 입고</option></select></label>
            <label>와인 고르기 (선택)<select data-pa-wine><option value="">고르지 않음 · 와인 목록으로 연결</option></select></label></div>
          <label>제목 <span class="muted small" data-pa-tlen></span><input data-pa-title maxlength="40" placeholder="예: 모엣 샹동 임페리얼 3L 마지막 1병"></label>
          <label>내용 <span class="muted small" data-pa-blen></span><textarea data-pa-body maxlength="120" rows="3" placeholder="예: 연말 파티용 대용량, 이번 주까지만 이 가격이에요."></textarea></label>
          <label>누르면 열릴 주소<input data-pa-url value="/wines/"></label>
          <p class="small" style="margin:14px 0 6px"><b>손님 폰에 이렇게 보여요</b></p>
          <div class="pushpreview" data-pa-preview></div>
          <div class="ctas"><button class="btn line sm" type="button" data-pa-test>내 폰으로 먼저 받아 보기</button><button class="btn wine sm" type="button" data-pa-send>손님에게 보내기</button></div>
          <p class="small" data-pa-msg aria-live="polite"></p>
          <p class="muted small">'내 폰으로 먼저 받아 보기'는 관리자 계정으로 로그인한 상태에서 /app/ 에서 알림을 켠 기기와 지금 이 브라우저로만 가요.</p>
          <h3 style="margin-top:22px">보낸 알림</h3>
          <ul class="pushlog" data-pa-log></ul>
        </div>
        <script type="application/json" id="push-wines">{push_wines_json()}</script>
        <script src="../assets/push-admin.js?v={ASSET_V}" defer></script>
      </div>"""

# ---------------- 설·연말연초 선물세트 예약 (2026-12-11 도하) ----------------
# 구성·가격 원본은 tools/giftsets.json(수입사 설 세트 엑셀 27년설세트1126-최종에서 옮김).
# 12/11 도하: 외부에 보이는 가격은 권장 소비자가만, 실제 금액은 견적 문의. 공급가는 저장소에 두지 않아요(공개 저장소).
# 예약은 결제 없이 /api/submit kind 'giftset' → 도하에게 알림. 확인 연락 뒤 미리 계좌이체+매장 픽업, 또는 매장 결제(퀵은 매장 결제분만).
def load_giftsets():
    try: return json.load(open(os.path.join(HERE,'giftsets.json'),encoding='utf-8'))
    except OSError: return {'sets':[]}
GIFTSETS=load_giftsets()
FAQ_GIFTSET=[
 ('예약하면 바로 결제되나요?','아니요. 예약은 세트와 수량을 먼저 잡아 두는 거예요. 확인 연락을 드리면서 견적과 결제 방법을 안내해 드려요. 미리 계좌이체하고 매장에서 받아 가시거나, 매장에 오셔서 결제하고 받아 가시면 돼요.'),
 ('선물 케이스가 있나요?','대부분의 세트는 선물 케이스에 담아 드려요. 세트마다 케이스 포함 여부를 적어 두었어요. 택배로 보낼 때는 케이스를 한글 무늬 포장지로 한 번 더 싸서 상자에 담아 보내 드려요.'),
 ('퀵으로 받을 수 있나요?','매장에서 결제하신 세트는 원하시는 곳으로 퀵으로 보내 드려요. 배송비는 견적에 따라 함께 안내해 드리고, 수량이 많으면 받는 방법을 따로 상담해 드려요.'),
 ('택배로 보낼 수 있나요?','네. 결제를 확인한 뒤 택배로 보내 드려요. 택배비는 6,000원부터이고, 받으시는 지역과 수량(박스 수)에 따라 추가될 수 있어요. 거래처 여러 곳에 보내실 때는 받는 분 주소 목록을 함께 주시면 돼요.'),
 ('세금계산서가 되나요?','네. 회사 선물이면 예약할 때 세금계산서가 필요하다고 남겨 주세요. 계좌이체로 결제하시면 발행해 드려요.'),
 ('적힌 가격으로 사는 건가요?','세트마다 적힌 가격은 권장 소비자가예요. 세트와 수량을 남겨 주시면 견적을 따로 보내 드리고, 견적을 보고 정하셔도 돼요.'),
 ('수량이 모자랄 수도 있나요?','한정 수입 와인은 수량이 정해져 있어서 먼저 예약하신 순서대로 확인 연락을 드려요. 다 나가면 비슷한 가격대의 다른 세트를 추천해 드려요.'),
]
def _won(n): return f'{n:,}원'
def _wv(w): return f"{w['ko']} {w['vintage']}".strip()   # 빈티지 모르는 세트(12/14 소믈리에 컬렉션)는 이름만
def ld_giftset():
    items=[]
    for i,g in enumerate(GIFTSETS['sets']):
        prod={"@type":"Product","name":f"{g['tier']} · {g['title']}","image":BASE+f"/assets/giftsets/{g['id']}.webp",
              "description":' / '.join(_wv(w) for w in g['wines']),"brand":{"@type":"Brand","name":"땡큐와인"}}
        if g.get('retail'):
            prod["offers"]={"@type":"Offer","price":g['retail'],"priceCurrency":"KRW","availability":"https://schema.org/PreOrder","url":BASE+'/giftset/#'+g['id'],"seller":{"@id":ORG_ID}}
        items.append({"@type":"ListItem","position":i+1,"item":prod})
    return {"@context":"https://schema.org","@type":"ItemList","name":"땡큐와인 2027 설·연말연초 와인 선물세트","numberOfItems":len(items),"itemListElement":items}
def giftset_card(rel,g):
    n=len(g['wines'])
    wines=''.join(f"<li><b>{esc(_wv(w))}</b><span class='en'>{esc(w['en'])}</span><span>{esc(w['region'])} · {esc(w['grape'])}</span></li>" for w in g['wines'])
    story=''.join(f"<p>{esc(w['note'])}"+(f"<span class='sc'>{esc(w['scores'])}</span>" if w.get('scores') else '')+"</p>" for w in g['wines'])
    tags=['<span>선물 케이스 포함</span>' if g.get('case') else '<span class="no">케이스 없음</span>']
    if g.get('tools'): tags.append(f"<span>{esc(g['tools'])}</span>")
    if g.get('limited'): tags.append(f"<span>{esc(g['limited'])}</span>")
    price=(f"<div class='gsprice'><span>소비자가</span><b>{_won(g['retail'])}</b><a class='gsq' href='#rsv'>견적 문의</a></div>" if g.get('retail')
           else "<div class='gsprice'><span>소비자가</span><b>가격 문의</b><a class='gsq' href='#rsv'>견적 문의</a></div>")
    pick="<span class='gspick'>추천</span>" if g.get('pick') else ''
    alt=' · '.join(_wv(w) for w in g['wines'])
    return f'''<article class="gs" id="{g['id']}" data-gs="{g['id']}" data-group="{g['group']}" data-price="{g.get('retail') or 0}" data-name="{esc(g['tier']+' '+g['title'])}">
      <div class="gsimg"><img src="{rel}assets/giftsets/{g['id']}.webp" alt="{esc(alt)}" width="900" height="900" loading="lazy">{pick}</div>
      <div class="gsbody">
        <span class="gstier">{esc(g['tier'])} · {n}병 세트</span>
        <h3>{esc(g['title'])}</h3>
        <ul class="gswines">{wines}</ul>
        <details class="gsstory"><summary>와인 이야기</summary>{story}</details>
        <p class="gstags">{''.join(tags)}</p>
        <div class="gsfoot">{price}
          <div class="qty" role="group" aria-label="{esc(g['tier'])} 수량"><button type="button" data-d="-1" aria-label="하나 빼기">−</button><input type="number" inputmode="numeric" min="0" max="999" value="0" aria-label="세트 수"><button type="button" data-d="1" aria-label="하나 더하기">+</button></div>
        </div>
      </div>
    </article>'''
def page_giftset(rel):
    sets=GIFTSETS['sets']
    one=[g for g in sets if g['group']==1]; two=[g for g in sets if g['group']==2]
    pol=f"""<details class="policy"><summary>내용 보기</summary>
            <p><b>수집 항목</b> 이름(회사), 휴대폰 번호, 예약한 세트·수량, 받으실 날, 받는 방법, 세금계산서·쇼핑백 필요 여부, 요청 내용<br><b>이용 목적</b> 예약 확인, 결제·받는 방법 안내 연락<br><b>보유 기간</b> 선물세트를 받으신 뒤 또는 예약을 취소한 뒤 1년, 요청 시 즉시 삭제<br>동의하지 않을 수 있지만, 이 경우 예약할 수 없어요. <a class="textlink" href="{rel}privacy/#giftset" target="_blank" rel="noopener">개인정보처리방침</a></p>
          </details>"""
    return f'''
<section class="sec tight" id="giftset">
  <div class="wrap">
    <div class="head">
      <span class="kicker">2027 설 · 연말연초 선물세트</span>
      <h1>땡큐와인이 엄선한<br>와인 선물세트, 미리 예약하세요</h1>
      <p>1병 세트 {len(one)}종, 2병 세트 {len(two)}종. 대부분 선물 케이스에 담아 드려요. 적힌 가격은 권장 소비자가예요. 세트와 수량을 남겨 주시면 견적을 따로 보내 드려요. 예약할 때는 결제하지 않아요.</p>
    </div>
    <div class="ctas" style="margin-top:0"><a class="btn wine" href="#sets">세트 고르기</a><a class="btn line" href="#how">예약부터 받으실 때까지</a></div>
  </div>
</section>

<section class="sec" id="sets">
  <div class="wrap wide">
    <div class="chips" id="gs-chips" role="group" aria-label="세트 고르기">
      <button class="chip" type="button" data-f="" aria-pressed="true">전체 {len(sets)}</button>
      <button class="chip" type="button" data-f="g1" aria-pressed="false">1병 세트</button>
      <button class="chip" type="button" data-f="g2" aria-pressed="false">2병 세트</button>
      <button class="chip" type="button" data-f="p1" aria-pressed="false">소비자가 10만원 이하</button>
      <button class="chip" type="button" data-f="p2" aria-pressed="false">10~30만원</button>
      <button class="chip" type="button" data-f="p3" aria-pressed="false">30만원 이상</button>
    </div>
    <p class="muted small gsnote">가격은 1세트 권장 소비자가(부가세 포함)예요. 수량을 고른 뒤 아래에서 예약하시면 견적을 보내 드려요.</p>
    <div class="gsgrid">{''.join(giftset_card(rel,g) for g in sets)}</div>
    <div class="gscases">
      <figure class="gscase"><img src="{rel}assets/giftsets/case.webp" alt="검은색 와인 선물 케이스" width="595" height="500" loading="lazy"><figcaption>선물 케이스 예시예요. 세트에 따라 모양이 조금 달라요.</figcaption></figure>
      <figure class="gscase"><img src="{rel}assets/giftsets/wrap.webp" alt="한글 무늬 포장지로 싼 선물 케이스를 택배 상자에 담은 모습" width="368" height="500" loading="lazy"><figcaption>택배로 보낼 때는 한글 무늬 포장지로 싸서 상자에 담아 보내 드려요.</figcaption></figure>
    </div>
  </div>
</section>

<section class="sec" id="how">
  <div class="wrap">
    <div class="head">
      <span class="kicker">진행 순서</span>
      <h2>예약부터 받으실 때까지</h2>
    </div>
    <div class="steps">
      <div class="step"><span class="n">1</span><h3>세트와 수량을 예약해요</h3><p>이름과 휴대폰 번호, 받으실 날만 남기면 돼요. 예약할 때는 결제하지 않아요.</p></div>
      <div class="step"><span class="n">2</span><h3>견적과 확인 연락을 드려요</h3><p>수량을 확인하고 견적을 카톡이나 문자로 보내 드려요. 미리 계좌이체하시거나, 매장에 오셔서 결제하시면 돼요. 회사 선물이면 세금계산서를 발행해 드려요.</p></div>
      <div class="step"><span class="n">3</span><h3>매장 픽업 또는 택배</h3><p>방문 시간을 예약하고 성수동 매장에서 받아 가시거나, 택배로 받으세요. 택배비는 6,000원부터이고 받으시는 지역과 수량에 따라 달라요. 매장에서 결제하신 세트는 퀵으로도 보내 드려요.</p></div>
    </div>
  </div>
</section>

<section class="sec" id="rsv">
  <div class="wrap">
    <div class="head">
      <span class="kicker">선물세트 예약</span>
      <h2>예약하고 견적 받기</h2>
      <p>영업일 하루 안에 견적과 함께 연락드려요.</p>
    </div>
    <div class="formbox">
      <div class="gssum" data-gs-sum><p class="muted">위에서 세트 수량을 골라 주세요.</p></div>
      <form id="f-giftset" novalidate="">
        <div class="row">
          <label>이름(회사)<input id="gs-name" type="text" maxlength="60" placeholder="예: 홍길동 또는 OO주식회사 홍길동" required autocomplete="name"></label>
          <label>휴대폰 번호<input id="gs-phone" type="tel" inputmode="tel" maxlength="20" placeholder="010-0000-0000" required autocomplete="tel"></label>
        </div>
        <div class="row">
          <label>받으실 날<input id="gs-date" type="text" maxlength="60" placeholder="예: 1월 둘째 주, 설 연휴 전"></label>
          <label>받는 방법<select id="gs-how">
            <option>미리 계좌이체하고 매장에서 픽업</option>
            <option>매장에 와서 결제하고 픽업</option>
            <option>택배로 받기(6,000원부터, 지역·수량에 따라 달라요)</option>
            <option>매장에서 결제하고 퀵으로 받기</option>
            <option>수량이 많아 상담이 필요해요</option>
          </select></label>
        </div>
        <div class="row">
          <label>세금계산서<select id="gs-tax"><option>필요 없어요</option><option>필요해요</option></select></label>
          <label>쇼핑백<select id="gs-bag"><option>필요해요</option><option>필요 없어요</option></select></label>
        </div>
        <label>남기실 말<textarea id="gs-note" maxlength="1000" placeholder="예: 거래처 20곳에 택배로 보낼 거예요"></textarea></label>
        <div class="hp" aria-hidden="true"><label>홈페이지<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
        <div class="consent">
          <label class="check"><input id="gs-privacy" type="checkbox" required><span>[필수] 개인정보 수집·이용에 동의해요.</span></label>
          {pol}
        </div>
        <button class="btn wine" type="submit">예약하고 견적 받기</button>
      </form>
      <div class="done" hidden role="status"></div>
    </div>
    <p class="formalt">폼이 번거로우시면 카톡으로 세트 이름과 수량만 보내 주셔도 돼요. <a class="textlink" href="#contact" data-contact>문의하기</a></p>
  </div>
</section>

<section class="sec" id="faq">
  <div class="wrap">
    <div class="head">
      <span class="kicker">자주 묻는 질문</span>
      <h2>많이 물어보시는 것</h2>
    </div>
    {faq_html(FAQ_GIFTSET)}
    <div class="ctas"><a class="btn line" href="#contact" data-contact>카톡으로 물어보기</a><a class="textlink" href="{rel}gift/">기업 선물 맞춤 상담 →</a></div>
  </div>
</section>
<div class="gsbar" data-gs-bar hidden><span data-gs-bar-t></span><a class="btn wine sm" href="#rsv">견적 받기</a></div>
<script src="{rel}assets/giftset.js?v={ASSET_V}" defer></script>'''

BUILDERS={'newsletter':page_newsletter,'yeokyung':page_yeokyung,'ebook':page_ebook,'giftset':page_giftset,'together':page_together,'cart':page_cart,'app':page_app,'login':page_login,'me':page_me,'admin':page_admin,'index':page_index,'wines':page_wines,'winemap':page_winemap,'taste':page_taste,'gathering':page_gathering,'gift':page_gift,'shop':page_shop,'delivery':page_delivery,'about':page_about,'blog':page_blog,'faq':page_faq,'occasions':page_occasions,'privacy':page_privacy,'404':page_404}

PREVIEW=False
AI_BOTS=['GPTBot','OAI-SearchBot','ChatGPT-User','ClaudeBot','Claude-SearchBot','Claude-User','anthropic-ai','Google-Extended','Googlebot','Bingbot','PerplexityBot','Perplexity-User','Yeti','Applebot','Applebot-Extended','DuckAssistBot','meta-externalagent','Amazonbot','CCBot']
def write_text(path,text):
    text=text.replace('http://www.instagram.com','https://www.instagram.com')
    os.makedirs(os.path.dirname(path),exist_ok=True)
    with open(path,'w',encoding='utf-8') as f: f.write(text)
def indexnow_key():
    fn=os.path.join(HERE,'indexnow_key.txt')
    if not os.path.exists(fn):
        import secrets; write_text(fn,secrets.token_hex(16))
    return open(fn,encoding='utf-8').read().strip()
def rfc822(iso):
    return datetime.datetime.strptime(iso,'%Y-%m-%d').replace(hour=9).strftime('%a, %d %b %Y %H:%M:%S +0900')

def write_extras():
    pages=[(BASE+'/'+p['path'],p.get('date') or TODAY.isoformat()) for k,p in PAGES.items() if p['path']!='404.html' and k not in NOINDEX_PAGES]   # date: 나중에 생긴 화면은 만든 날
    posts=[(BASE+'/'+p['path'],p['date']) for p in POSTS]
    posts+=[(BASE+'/'+wine_path(w),price_date().isoformat()) for w in WINES]
    # 2026-12-27: 와인 병 사진을 이미지 사이트맵으로 알려 구글 이미지 검색에도 걸리게
    wimg={BASE+'/'+wine_path(w):(BASE+'/'+w['img'],w['ko']) for w in WINES if w.get('img')}
    def _u(u,d):
        im=wimg.get(u)
        x=f'<image:image><image:loc>{esc(im[0])}</image:loc></image:image>' if im else ''
        return f'  <url><loc>{u}</loc><lastmod>{d}</lastmod>{x}</url>\n'
    sm='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'+''.join(_u(u,d) for u,d in pages+posts)+'</urlset>\n'
    write_text(os.path.join(ROOT,'sitemap.xml'),sm)
    NO='Disallow: /api/\nDisallow: /tools/\nDisallow: /docs/\nDisallow: /login/\nDisallow: /me/\nDisallow: /admin/\n'
    rb='# 땡큐와인 — 검색엔진과 AI 어시스턴트 크롤러 모두 환영해요. 가격이 확실한 와인은 와인 페이지에 적고, 나머지는 카카오톡으로 1:1 안내해요.\n\nUser-agent: *\nAllow: /\n'+NO+'\n'
    rb+=''.join(f'User-agent: {b}\nAllow: /\n'+NO+'\n' for b in AI_BOTS)
    rb+=f'Sitemap: {BASE}/sitemap.xml\n'
    write_text(os.path.join(ROOT,'robots.txt'),rb)
    key=indexnow_key(); write_text(os.path.join(ROOT,key+'.txt'),key)
    # llms.txt (llmstxt.org 형식)
    L=['# 땡큐와인 (Thank You Wine)','',
       '> 서울 성수동의 와인 토탈 서비스. 와인 컨설턴트 이도하가 모임·행사 와인과 기업·명절 선물 와인을 인원과 예산에 맞춰 골라 드리고, 와인잔 대여·와인 강의·시음회까지 해 드려요. 와인은 성수동 매장에서 구매하거나 미리 주문할 수 있고, 가격이 확실한 와인은 와인 목록에 적고, 나머지는 카카오톡으로 1:1 안내해요.','',
       '## 기본 정보','',f"- 주소: {SITE['address']}",f"- 연락: {PHONE} (문자·전화·카카오톡 친구 추가), {SITE['email']}",
       f"- 네이버 블로그: {SITE['blog']}",f"- 인스타그램: {SITE['insta']}",
       '- 운영: 상호 한낮의밤, 대표 이도하(와인 컨설턴트).',
       '- 멤버: 10만원 상당의 멤버십 혜택(정가 10만원, 현재 초대제로 운영). 누적 구매 금액에 따른 혜택이 있고, 입고 소식·시음회·모임 안내를 카카오톡으로 먼저 받아요.']+[f"- 다가오는 행사: {e['title']} · {e['when']} · {e['where']} · {e['who']} · 안내와 신청: {e['url']}" for e in live_events()]+['',
       '## 주요 페이지','']
    for k,p in PAGES.items():
        if p['path'] in ('404.html','privacy/') or k in NOINDEX_PAGES: continue
        L.append(f"- [{p['title'].split(' · ')[0]}]({BASE}/{p['path']}): {p['desc']}")
    L+=['','## 블로그 글 (와인 소개·와인 이야기·모임·선물)','']
    for p in POSTS: L.append(f"- [{p['title']}]({BASE}/{p['path']}): {p['summary']}")
    L+=['','## 자주 묻는 질문','']
    for q,a in FAQ_ALL: L.append(f'- {q} {a}')
    L+=['','## 모임·행사 와인 질문','']+[f'- {q} {a}' for q,a in FAQ_GATHERING]
    L+=['','## 기업·명절 선물 와인 질문','']+[f'- {q} {a}' for q,a in FAQ_GIFT]
    L+=['','## Optional','',f'- [전체 본문(llms-full.txt)]({BASE}/llms-full.txt)',f'- [RSS]({BASE}/feed.xml)',f'- [사이트맵]({BASE}/sitemap.xml)','']
    write_text(os.path.join(ROOT,'llms.txt'),'\n'.join(L))
    F=['# 땡큐와인 전체 본문','',L[2],'',f"주소 {SITE['address']} · 연락 {PHONE} · {SITE['email']} · 블로그 {SITE['blog']} · 인스타그램 {SITE['insta']}",'',
       '## 하는 일','',
       '- 모임·행사 와인: 송년회, 동호회 정모, 회사 모임, 비즈니스 모임. 인원과 예산에 맞춰 스파클링·화이트·레드를 짜고, 와인잔 대여와 행사장 배송·수거까지 준비. 1인 1병과 2인 1병, 잔 포함과 잔 미포함으로 견적을 나란히 비교.',
       '- 기업·명절 선물: 거래처 명절 선물, 임직원 선물, 감사 인사 한 병. 보르도 5대 샤토부터 데일리 와인까지 예산에 맞춰 고르고 세금계산서 발행.',
       '- 오늘 마실 한 병: 성수동 매장에서 어떤 자리인지, 무엇과 드실지 듣고 골라 드림. 매장 픽업.',
       '- 12병 이상 특가: 회원 가격에 1병 특가와 12병 이상(와인에 따라 6병 이상) 특가를 따로 보여 줌. 한 번에 그 병 수 이상 사면 병당 더 낮은 값.',
       '- 멤버 시음회·모임을 매장에서 진행.',
       '- 신규 오픈 매장 와인리스트 컨설팅(유료): 와인샵·와인바·식당을 여는 사장님께 매장에 맞는 와인리스트를 구성. '+CONSULT_LINE+'. 안내: '+BASE+'/about/#consulting','',
       '## 병 수 가이드','','한 병(750ml)은 5~6잔. 식사 중심이면 2~3명에 1병, 식사와 대화가 길면 2명에 1병, 와인이 주인공인 모임이면 1명에 1병.','',
       '## 가격','','가격이 확실한 와인은 와인 목록(/wines/)과 와인별 페이지에 원화 가격을 적음. 나머지는 카카오톡 1:1로 안내하고, 예산을 알려 주면 그 안에서 제안(데일리 / 모임·선물용 호텔 납품 와인 / 샴페인·부르고뉴·나파밸리 / 보르도 5대 샤토·빈티지 샴페인).','',
       '## 상황별 와인 고르기','']
    for o in OCCASIONS: F+=['### '+o['q'],'',o['a'],'']+[f'- {k}: {v}' for k,v in o['rows']]+['- 가격: 카카오톡 1:1 안내','']
    F+=['## 자주 묻는 질문','']
    for q,a in FAQ_ALL: F+=['### '+q,'',a,'']
    for q,a in FAQ_GATHERING+FAQ_GIFT+FAQ_TOGETHER: F+=['### '+q,'',a,'']
    for p in POSTS:
        F+=['','---','',f"# {p['title']}",'',f"- 주소: {BASE}/{p['path']}",f"- 날짜: {p['date']} · 분류: {p['category']} · 글쓴이: 이도하(와인 컨설턴트)",]+([f"- 네이버 원문: {p['naver']}"] if p['naver'] else [])+([f"- 구매처: 서울 성수동 땡큐와인 매장(성덕정길 109 2층) 구매·카톡 주문, 가격은 카톡 1:1 안내"] if buyable(p) else [])+['',f"**한 줄 요약:** {p['summary']}",'',blocks_markdown(p),'']
    write_text(os.path.join(ROOT,'llms-full.txt'),'\n'.join(F))
    items=''.join(f'  <item>\n    <title>{esc(p["title"])}</title>\n    <link>{BASE}/{p["path"]}</link>\n    <guid isPermaLink="true">{BASE}/{p["path"]}</guid>\n    <pubDate>{rfc822(p["date"])}</pubDate>\n    <category>{esc(p["category"])}</category>\n    <description>{esc(p["summary"])}</description>\n  </item>\n' for p in POSTS)
    feed=f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n  <title>땡큐와인 블로그</title>\n  <link>{BASE}/blog/</link>\n  <atom:link href="{BASE}/feed.xml" rel="self" type="application/rss+xml"/>\n  <description>성수동 와인 토탈 서비스 땡큐와인의 와인 소개와 와인 이야기</description>\n  <language>ko-kr</language>\n{items}</channel>\n</rss>\n'
    write_text(os.path.join(ROOT,'feed.xml'),feed)

def build(preview=False):
    global PREVIEW, ROOT, POSTS
    PREVIEW=preview; ROOT=SITEDIR
    POSTS=load_posts()
    global WINES; WINES=load_wines(); stamp_added(WINES)
    prepare_images(POSTS)
    write_posts_json(POSTS)
    if preview:
        ROOT=os.path.join(HERE,'preview')
        os.makedirs(ROOT,exist_ok=True)
        for d in ('assets','data'):
            dst=os.path.join(ROOT,d)
            if os.path.isdir(dst): shutil.rmtree(dst)
            shutil.copytree(os.path.join(SITEDIR,d),dst)
    def emit(out,html,key):
        if PREVIEW:
            if key=='index':
                html=preview_head_inline(html)
                html='<meta name="claude:viewport-fit-sides" content="cover">\n<script>document.documentElement.setAttribute("data-rel","");document.documentElement.setAttribute("data-preview","")</script>\n'+html
            html=_re.sub(r'href="([^"]*)"',lambda m:_fixhref(m.group(1)),html)
        os.makedirs(os.path.dirname(out),exist_ok=True)
        write_text(out,html)
    for key,p in PAGES.items():
        if p['path']=='404.html': out=os.path.join(ROOT,'404.html'); rel=''
        else: out=os.path.join(ROOT,p['path'],'index.html'); rel=rel_for(p['path'])
        cur=key if key!='index' else 'home'
        ld=ld_blog() if key=='blog' else (ld_occasions() if key=='occasions' else (None if key in NOINDEX_PAGES else ld_page(key)))
        html=head(key,rel,ld=ld,og=PAGE_OG.get(key))+header(rel,cur)+'<main>'+BUILDERS[key](rel)+'</main>\n'+footer(rel,gb=key in GB_PAGES)
        emit(out,html,key)
    for p in POSTS:
        rel='../../'; out=os.path.join(ROOT,p['path'],'index.html')
        body=page_post(rel,p)
        page=dict(path=p['path'],title=f"{p['main']} · 땡큐와인",desc=short(p['summary'],150))
        img=next((BASE+'/'+b['web'] for b in p['blocks'] if b.get('web')),None)
        html=head('post',rel,page=page,ld=ld_post(p,p.get('_faq')),og=dict(type='article',image=img,published=p['date'],modified=p['date'],section=p['category'],tags=p['tags']))+header(rel,'blog')+'<main>'+body+'</main>\n'+footer(rel)
        emit(out,html,'post')
    _ko_n=collections.Counter(w['ko'] for w in WINES)   # 같은 이름 다른 빈티지는 제목에 빈티지까지(12/25, 검색 제목 겹침 방지)
    for w in WINES:
        path=wine_path(w); rel=rel_for(path); out=os.path.join(ROOT,path,'index.html')
        nm=w['ko']+(' '+w['vintage'] if _ko_n[w['ko']]>1 and w.get('vintage') and w['vintage'] not in w['ko'] else '')
        page=dict(path=path,title=(f"{nm} 특가 · 성수 땡큐와인" if w.get('special') else f"{nm} · 성수 땡큐와인"),desc=short(wine_desc(w),150))
        html=head('wine',rel,page=page,ld=ld_wine(w),og=dict(image=(BASE+'/'+w['img']) if w.get('img') else None))+header(rel,'wines')+'<main>'+page_wine(rel,w)+'</main>\n'+footer(rel,gb=True)
        emit(out,html,'wine')
    write_taste_share()
    print(f'pages {len(PAGES)} + posts {len(POSTS)} → {os.path.relpath(ROOT,SITEDIR) or "(루트)"}/')
    with open(os.path.join(ROOT,'favicon.svg'),'w',encoding='utf-8') as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-16 4 182 182"><rect x="-16" y="4" width="182" height="182" rx="40" fill="#fff"/>'+HEART_PATHS+'</svg>')
    write_text(os.path.join(ROOT,'manifest.webmanifest'),json.dumps(MANIFEST,ensure_ascii=False,indent=1)+'\n')
    with open(os.path.join(ROOT,GOOGLE_VERIFY_FILE),'w',encoding='utf-8') as f: f.write('google-site-verification: '+GOOGLE_VERIFY_FILE)
    if not PREVIEW: write_extras()
    for w in WARNINGS: print('!!',w)

def _fixhref(href):
    if href.startswith(('http','#','mailto','sms','tel')): return f'href="{href}"'
    if href in ('','./'): return 'href="index.html"'
    if href=='../': return 'href="../index.html"'
    base,sep,tail=href.partition('?')
    a,h,frag=base.partition('#')
    if a.endswith('/'): a+='index.html'
    return 'href="'+a+(h+frag if h else '')+(sep+tail if sep else '')+'"'

if __name__=='__main__':
    import sys
    build(preview='--preview' in sys.argv)
    if '--preview' not in sys.argv: write_set_rules()
