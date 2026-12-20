#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
토탈스쿨(totalschool.biz) · 토탈케어(totalschool.co.kr) 양쪽 홈페이지 전용
타깃 맞춤형 최신 뉴스 자동 수집·선별·피드 생성기 (stdlib 전용, 외부 패키지 불필요)

- 인증홈(cert_news.json): 학교 행정실장·주무관 타깃 4개 분야 × 최신 10건 (최대 40건)
  * school   -> 안전인증 (교육시설안전인증·안전성평가·BF인증)
  * public   -> 행정·예산 (학교회계 예산편성·교육청 시설지침·행정실 실무)
  * safety   -> 학교안전 (통학로·출입관리·비상벨·화재·재난대응)
  * calendar -> 시설·공사 (방학 시설공사·석면 해체·내진보강·정기안전점검)
- 케어홈(care_news.json): 학교·공공기관·경로당·복지관·군부대 시설담당자 타깃 8개 분야 (최대 55건, 법령 5건 고정)
  * school   -> 학교·교육시설
  * public   -> 공공시설
  * welfare  -> 경로당·복지시설
  * military -> 군부대
  * hvac     -> 냉난방기
  * air      -> 공기질·위생
  * calendar -> 계절점검
  * law      -> 법령·기준 (핵심 5건 영구 고정)
"""
import difflib
import email.utils
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (compatible; TotalSchoolNewsBot/1.0)"}
GNEWS_RSS = "https://news.google.com/rss/search?q={query}&hl=ko&gl=KR&ceid=KR:ko"

# 학생 행사·입시·인사·주가·민간분쟁·정보보안 등 비관련 기사 차단 키워드
EXCLUDE_WORDS = (
    "김장", "오케스트라", "음악회", "합창", "연주회", "전시회", "축제", "체육대회",
    "스포츠클럽", "스케이트", "체험학습", "수학여행", "동아리", "장학금", "장학생",
    "수능", "대입", "입시", "내신", "학폭", "학교폭력", "교권", "성비위", "음주운전",
    "인사발령", "승진", "임명", "부고", "별세", "취임", "이임", "사퇴", "구속", "살인",
    "주가", "코스피", "코스닥", "상장", "배당", "분양", "아파트", "전세", "매매",
    "프로야구", "축구대표", "축구단", "올림픽", "월드컵", "연예", "드라마", "예능", "가수",
    "맛집", "여행지", "할인전", "이벤트 당첨", "경품", "주식", "코인", "비트코인",
    "정보유출", "개인정보", "해킹", "랜섬웨어", "세입자", "집주인", "임대인", "임차인",
    "브리핑 모음", "단신", "오늘의 주요", "농촌관광", "횡령", "비리", "징계", "노조", "파업",
    "결혼", "출산", "반려동물", "카페", "호텔", "리조트", "골프", "K리그", "K4리그",
)

CERT_QUERIES = [
    # school -> 안전인증
    ("school", "교육시설안전인증", "안전인증"),
    ("school", "교육시설 안전성평가", "안전인증"),
    ("school", "학교 BF 인증", "안전인증"),
    ("school", "교육시설안전원 인증 점검", "안전인증"),
    # public -> 행정·예산
    ("public", "학교회계 예산편성 지침", "행정·예산"),
    ("public", "교육청 학교 시설 예산", "행정·예산"),
    ("public", "학교 행정실 시설관리", "행정·예산"),
    ("public", "학교시설 환경개선 교육청", "행정·예산"),
    # safety -> 학교안전
    ("safety", "학교 통학로 안전점검", "학교안전"),
    ("safety", "학교 외부인 출입관리 안전", "학교안전"),
    ("safety", "학교 소방점검 화재예방", "학교안전"),
    ("safety", "교육청 겨울철 학교 안전점검", "학교안전"),
    # calendar -> 시설·공사
    ("calendar", "겨울방학 학교 석면 공사", "시설·공사"),
    ("calendar", "학교 내진보강", "시설·공사"),
    ("calendar", "학교 정기안전점검 보수", "시설·공사"),
    ("calendar", "학교 노후 시설 개선공사", "시설·공사"),
]

CARE_QUERIES = [
    # school -> 학교·교육시설
    ("school", "학교 급식실 위생", "학교·교육시설"),
    ("school", "학교 시설 보수 방학", "학교·교육시설"),
    ("school", "학교 옥상 방수 누수", "학교·교육시설"),
    ("school", "학교 체육관 정비 청소", "학교·교육시설"),
    # public -> 공공시설
    ("public", "공공시설 안전점검 동절기", "공공시설"),
    ("public", "공공기관 시설 유지관리", "공공시설"),
    ("public", "다중이용시설 안전점검 화재", "공공시설"),
    # welfare -> 경로당·복지시설
    ("welfare", "경로당 난방비 안전점검", "경로당·복지시설"),
    ("welfare", "경로당 환경개선 기능보강", "경로당·복지시설"),
    ("welfare", "사회복지시설 동절기 안전점검", "경로당·복지시설"),
    # military -> 군부대
    ("military", "병영생활관 개선", "군부대"),
    ("military", "군부대 시설 안전점검", "군부대"),
    ("military", "군 급식 조리실 환경개선", "군부대"),
    # hvac -> 냉난방기
    ("hvac", "학교 냉난방기", "냉난방기"),
    ("hvac", "에어컨 청소 공공시설", "냉난방기"),
    ("hvac", "경로당 난방기 점검", "냉난방기"),
    ("hvac", "보일러 안전점검 겨울", "냉난방기"),
    # air -> 공기질·위생
    ("air", "학교 실내공기질", "공기질·위생"),
    ("air", "다중이용시설 실내공기질", "공기질·위생"),
    ("air", "학교 저수조 수질검사", "공기질·위생"),
    ("air", "학교 방역 소독", "공기질·위생"),
    # calendar -> 계절점검
    ("calendar", "공공시설 동파 예방", "계절점검"),
    ("calendar", "겨울철 제설 취약시설 점검", "계절점검"),
    ("calendar", "한파 시설 안전점검", "계절점검"),
]

# 분야별 제목 필수 연관 키워드 (최소 1개 이상 포함돼야 통과)
MUST_KEYWORDS = {
    "cert:school": ("인증", "안전성평가", "교육시설", "BF", "학교", "유치원", "대학"),
    "cert:public": ("학교", "교육청", "교육지원청", "교육부", "예산", "회계", "행정", "교육시설"),
    "cert:safety": ("학교", "학생", "통학", "유치원", "교육청", "출입", "소방", "화재", "안전", "비상벨"),
    "cert:calendar": ("학교", "교육", "석면", "내진", "공사", "점검", "보수", "시설"),
    "care:school": ("학교", "급식", "교실", "체육관", "방학", "교육청", "유치원"),
    "care:public": ("공공", "시설", "청사", "다중이용", "안전점검", "유지관리", "기관"),
    "care:welfare": ("경로당", "복지", "노인", "어르신", "요양", "사회복지"),
    "care:military": ("군", "병영", "장병", "부대", "국방", "관사", "취사"),
    "care:hvac": ("냉난방", "에어컨", "난방", "보일러", "온풍기", "실외기", "공조", "필터"),
    "care:air": ("공기질", "미세먼지", "환기", "수질", "저수조", "방역", "소독", "위생"),
    "care:calendar": ("동파", "한파", "대설", "제설", "결빙", "겨울", "동절기", "해빙기", "점검"),
}

CERT_CHECKPOINTS = {
    "school": (
        "교육시설안전인증 대상·유효기간(5년/10년) 및 재인증 일정을 미리 확인하세요.",
        "자체평가서·도면·법정 점검기록 등 사전 제출 서류를 영역별(A·B·C)로 정리해 두면 보완 기간을 줄일 수 있습니다.",
        "공사·증축·리모델링 예정 시 교육시설 안전성평가 대상 여부를 착공 전 반드시 검토하세요.",
    ),
    "public": (
        "새 학년도 학교회계 예산 편성 시 법정 점검·소규모 시설 보수·안전용품 예산을 우선 반영하세요.",
        "여성기업 1인 수의계약(5천만 원 이하) 및 나라장터·학교장터(S2B) 집행 기준을 사전에 확인하면 행정 절차가 빨라집니다.",
        "교육지원청 시범사업·시설개선 지원 공문을 확인해 자체 예산 부담을 줄일 수 있는 항목을 챙기세요.",
    ),
    "safety": (
        "교문~교사동 보차분리, 어린이보호구역 통학로, CCTV 사각지대 및 저장용량(30일 이상)을 점검하세요.",
        "외부인 출입관리 체계, 화장실 안심 비상벨 작동 상태, 소방·피난유도등 시인성을 정기적으로 기록하세요.",
        "대설·한파·폭우 등 계절 재난 전 비상연락망과 취약 구간(출입구·계단·경사로) 안전조치를 선제 점검하세요.",
    ),
    "calendar": (
        "방학 중 석면 해체·내진보강·노후 전기/소방 공사는 학사 일정과 모니터단·감리 절차를 미리 맞춰야 합니다.",
        "정기안전점검 결과 C~E등급 또는 균열·누수·처짐 지적사항은 보수 전·후 사진대장으로 남겨두세요.",
        "시공 완료 후 준공 서류와 시험성적서·검사 합격증을 보관해야 향후 인증 및 감사 지적을 예방할 수 있습니다.",
    ),
}

CARE_CHECKPOINTS = {
    "school": (
        "방학 전후 급식실 후드·덕트·그리스트랩, 배수로·그레이팅, 옥상 방수·우수관을 묶어서 일괄 정비하면 효율적입니다.",
        "교실·체육관·화장실 등 다중 이용 공간은 학사 일정에 맞춰 방학 집중 시공으로 계획하세요.",
        "작업 전·후 사진과 완료 확인서를 정리해 두면 행정실 감사 및 시설 이력 관리에 바로 활용할 수 있습니다.",
    ),
    "public": (
        "건축물 정기안전점검과 소방·승강기·전기 법정 검사 주기를 연간 점검표로 통합 관리하세요.",
        "누수·결로·바닥 파손·난간 흔들림 등 민원 다발 구간은 계절 전환 전 선제 보수하는 것이 비용을 줄입니다.",
        "다수 시설을 관리하는 기관은 순회 점검 및 연간 유지보수 모델로 발주 부담을 낮출 수 있습니다.",
    ),
    "welfare": (
        "경로당·복지관 난방비 및 기능보강 지원사업 공고 시기에 맞춰 시설 보수·난방기 점검 항목을 신청하세요.",
        "어르신·취약계층 이용 시설은 출입구·계단 미끄럼 방지, 손잡이 난간, 난방기 화재·일산화탄소 점검이 최우선입니다.",
        "정기 방역소독, 실내공기질, 화장실·급수 위생 점검 기록을 월별·분기별로 관리하세요.",
    ),
    "military": (
        "병영생활관·간부숙소·복지회관은 동절기 배관 동파 방지, 보일러·전기 안전점검, 냉난방기 세척을 함께 점검하세요.",
        "병영식당·취사장은 후드·덕트 유증기 제거 및 가스배관 충격방지·환기 설비 관리가 화재 예방의 핵심입니다.",
        "노후 시설 보수 및 위생 관리는 부대 일정에 맞춰 단계별 작업 계획으로 진행하면 운영 차질을 최소화할 수 있습니다.",
    ),
    "hvac": (
        "천장형 시스템 에어컨은 필터 청소만으로 내부 곰팡이·드레인 오염이 제거되지 않아 주기적 분해 세척이 필요합니다.",
        "난방기·보일러·온풍기 가동 전 전용 콘센트, 전선 피복, 배기 연도, 실외기 주변 적치물을 반드시 확인하세요.",
        "학기 시작 전과 냉·난방 전환기에 맞춰 일괄 점검하면 고장률과 전기요금을 동시에 줄일 수 있습니다.",
    ),
    "air": (
        "다중이용시설·학교는 상·하반기 실내공기질 측정과 공기순환기 필터 청소·교체 기록을 법정 기준으로 보관하세요.",
        "저수조·옥상 물탱크 청소(반기 1회), 먹는물 수질검사, 법정 방역소독 일정을 캘린더로 놓치지 않게 관리하세요.",
        "결로·곰팡이가 잦은 교실·지하 공간은 환기·단열 보강과 위생 세척을 병행해야 재발을 막을 수 있습니다.",
    ),
    "calendar": (
        "한파 전 화장실·필로티·옥외 노출 배관 보온재와 열선 작동 여부를 점검해 동파 사고를 예방하세요.",
        "강설·결빙에 대비해 출입구·경사로·통학로 제설 자재 비치와 미끄럼 방지 패드 상태를 미리 확인하세요.",
        "계절별 취약 항목을 점검 캘린더 기준으로 체크하고 이상 구간은 사전 보수 예산을 배정하세요.",
    ),
}

CARE_PINNED_LAWS = [
    {
        "id": "pin-law-1", "category": "law", "kind": "법령·기준", "pinned": True,
        "title": "교육시설 등의 안전 및 유지관리 등에 관한 법률(교육시설법)",
        "summary": "학교·유치원·대학 등 교육시설의 정기안전점검, 안전성평가, 교육시설안전인증의 법적 근거입니다.",
        "body": "교육시설의 안전 및 유지관리 기준과 정기안전점검, 교육시설안전인증 제도의 기본 근거를 확인할 수 있습니다.\n\n[시설 담당자 실무 확인 포인트]\n• 연 2회 이상 정기안전점검 실시 및 결과 기록 보관\n• 인증 대상 시설의 취득·재인증 기한 및 세부 심사기준 사전 확인\n• 교내·인접 공사 시 안전성평가 대상 여부 검토",
        "source": "국가법령정보센터", "source_url": "https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=259603", "published_at": "2026-01-01",
    },
    {
        "id": "pin-law-2", "category": "law", "kind": "법령·기준", "pinned": True,
        "title": "학교보건법 (환경위생·공기질·방역소독·먹는물 관리)",
        "summary": "학교 교사 내 환경위생 유지, 실내공기질 점검, 먹는물 수질검사, 정기 방역소독의 법적 기준입니다.",
        "body": "학생과 교직원의 건강 보호를 위한 교내 환경위생·공기질·급수·소독 관리 기준을 확인할 수 있습니다.\n\n[시설 담당자 실무 확인 포인트]\n• 상·하반기 실내공기질 위생점검 및 공기정화설비 필터 관리 기록 보관\n• 법정 정기 방역소독 및 먹는물 수질검사 주기 준수\n• 급식실·화장실·저수조 위생 점검 대장 상시 비치",
        "source": "국가법령정보센터", "source_url": "https://www.law.go.kr/%EB%B2%95%EB%A0%B9/%ED%95%99%EA%B5%90%EB%B3%B4%EA%B1%B4%EB%B2%95/%EC%A0%9C8%EC%A1%B0", "published_at": "2026-01-01",
    },
    {
        "id": "pin-law-3", "category": "law", "kind": "법령·기준", "pinned": True,
        "title": "실내공기질 관리법 (다중이용시설·복지시설·공공기관)",
        "summary": "다중이용시설·복지관·도서관·공공청사의 실내공기질 유지기준과 환기·측정 의무 규정입니다.",
        "body": "다중이용시설의 미세먼지·이산화탄소·폼알데하이드·라돈 등 실내공기질 유지 및 권고 기준을 확인할 수 있습니다.\n\n[시설 담당자 실무 확인 포인트]\n• 시설 규모별 자가측정 주기(6개월~1년) 준수 및 결과 보고\n• 환기설비·냉난방기 필터 정기 세척으로 유해물질·악취 예방\n• 민감계층(어린이·노인) 이용 시설은 강화 기준 적용 여부 확인",
        "source": "국가법령정보센터", "source_url": "https://www.law.go.kr/lsInfoP.do?ancYnChk=0&lsId=000161", "published_at": "2026-01-01",
    },
    {
        "id": "pin-law-4", "category": "law", "kind": "법령·기준", "pinned": True,
        "title": "시설물의 안전 및 유지관리에 관한 특별법(시설물안전법)",
        "summary": "공공·교육·복지 시설물의 정기안전점검, 정밀안전점검, 안전등급 관리 및 보수 의무 규정입니다.",
        "body": "제1·2·3종 시설물의 정기안전점검 및 안전등급(A~E) 관리, 중대한 결함 발생 시 보수·보강 절차를 규정합니다.\n\n[시설 담당자 실무 확인 포인트]\n• 옹벽·석축·노후 건축물의 정기안전점검 주기 및 안전등급 확인\n• D·E등급 또는 주요 구조부 균열·누수 발견 시 즉시 보수 계획 수립\n• 점검 결과보고서 및 보수 이력 사진대장 체계적 보관",
        "source": "국가법령정보센터", "source_url": "https://www.law.go.kr/LSW/lsInfoP.do?ancNo=21411&ancYd=20260227&efYd=20260828&lsiSeq=283765", "published_at": "2026-01-01",
    },
    {
        "id": "pin-law-5", "category": "law", "kind": "법령·기준", "pinned": True,
        "title": "사회복지사업법 시행령 (경로당·복지시설 정기안전점검)",
        "summary": "경로당·노인복지관·사회복지시설의 정기 및 수시 안전점검 실시 기준과 안전관리 의무 규정입니다.",
        "body": "사회복지시설의 화재·전기·가스·시설물 안전점검 실시 주기와 안전관리 체계 기준을 확인할 수 있습니다.\n\n[시설 담당자 실무 확인 포인트]\n• 동절기·하절기 전환 전 난방기·냉방기·누전차단기 집중 점검\n• 출입구·계단 미끄럼 방지, 안전난간·손잡이 등 낙상 예방 조치\n• 지자체 기능보강·안전점검 지원사업 일정 확인",
        "source": "국가법령정보센터", "source_url": "https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=04&joNo=0018&lsiSeq=283185&urlMode=lsScJoRltInfoR", "published_at": "2026-01-01",
    },
]


def now_kst() -> datetime:
    return datetime.now(KST)


def clean_text(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def split_title_and_source(raw_title: str, feed_source: str = "") -> tuple[str, str]:
    t = clean_text(raw_title)
    src = clean_text(feed_source)
    m = re.match(r"^(.*)\s+-\s+([^-]{2,30})$", t)
    if m:
        t = m.group(1).strip()
        if not src:
            src = m.group(2).strip()
    return t, (src or "언론·기관 보도")


def norm_key(title: str) -> str:
    return re.sub(r"[^가-힣a-z0-9]+", "", (title or "").lower())


def is_excluded(title: str, summary: str) -> bool:
    blob = f"{title} {summary}"
    return any(w in blob for w in EXCLUDE_WORDS)


def fetch_gnews(query: str, max_items: int = 12, days: int = 60) -> list[dict]:
    time.sleep(0.6)
    url = GNEWS_RSS.format(query=urllib.parse.quote(query))
    cutoff = now_kst().date() - timedelta(days=days)
    out = []
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=20) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        for item in root.findall("./channel/item")[:max_items]:
            raw_title = item.findtext("title") or ""
            link = (item.findtext("link") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            desc = clean_text(item.findtext("description") or "")
            src_el = item.find("source")
            src_txt = src_el.text if src_el is not None and src_el.text else ""
            title, source = split_title_and_source(raw_title, src_txt)
            if not title or not link or len(title) < 10:
                continue
            pub_date = ""
            if pub_raw:
                try:
                    d = email.utils.parsedate_to_datetime(pub_raw).astimezone(KST).date()
                    if d < cutoff:
                        continue
                    pub_date = d.strftime("%Y-%m-%d")
                except Exception:
                    pub_date = now_kst().strftime("%Y-%m-%d")
            if is_excluded(title, desc):
                continue
            # Google News description often repeats title + source; clean it cleanly
            desc_clean = desc.replace(title, "").replace(source, "").strip(" -·|")
            out.append({
                "title": title,
                "source": source,
                "source_url": link,
                "published_at": pub_date or now_kst().strftime("%Y-%m-%d"),
                "raw_desc": desc_clean[:180],
            })
    except Exception as e:
        print(f"  [경고] 쿼리 실패({query}): {e}", file=sys.stderr)
    return out


def make_article(prefix: str, cat: str, kind: str, raw: dict, checkpoints: tuple[str, ...]) -> dict:
    aid = f"{prefix}-{cat}-{hashlib.md5((raw['title'] + raw['published_at']).encode('utf-8')).hexdigest()[:10]}"
    title = raw["title"]
    src = raw["source"]
    pdate = raw["published_at"]
    extra = raw.get("raw_desc", "")
    if extra and len(extra) >= 24:
        summary = f"{extra} ({src})"
    else:
        summary = f"{src}에서 발표한 '{title}' 관련 주요 동향과 시설 담당자 실무 확인 사항을 정리했습니다."
    cp_lines = "\n".join(f"• {c}" for c in checkpoints)
    body = (
        f"{summary}\n\n"
        f"[담당자 실무 확인 포인트]\n{cp_lines}\n\n"
        f"※ 세부 기준과 공식 일정은 아래 원문 링크({src}, {pdate})에서 확인하시기 바랍니다."
    )
    return {
        "id": aid,
        "category": cat,
        "title": title,
        "summary": summary[:160],
        "body": body,
        "source": src,
        "source_url": raw["source_url"],
        "published_at": pdate,
        "kind": kind,
        "auto": True,
    }


TITLE_STOP = {"학교", "교육", "시설", "안전", "점검", "관리", "겨울철", "동절기", "강화", "추진", "실시", "대비", "예방", "개선", "지원", "교육청"}


def is_similar_event(title: str, existing_titles: list[str]) -> bool:
    nk = norm_key(title)
    toks = {w for w in re.findall(r"[가-힣]{2,}", title) if w not in TITLE_STOP}
    for et in existing_titles:
        ek = norm_key(et)
        if not ek:
            continue
        if nk == ek or difflib.SequenceMatcher(None, nk, ek).ratio() >= 0.48:
            return True
        etoks = {w for w in re.findall(r"[가-힣]{2,}", et) if w not in TITLE_STOP}
        if toks and etoks and len(toks & etoks) >= 3:
            return True
        # 같은 고유 지명/학교명 + 같은 핵심 주제가 겹치는 동일 보도자료 차단 (2개 핵심어 이상 일치 + 유사도 0.30+)
        if toks and etoks and len(toks & etoks) >= 2 and difflib.SequenceMatcher(None, nk, ek).ratio() >= 0.30:
            return True
    return False


def collect_feed(
    prefix: str,
    queries: list[tuple[str, str, str]],
    checkpoints_map: dict[str, tuple[str, ...]],
    per_cat_limit: int,
    existing_path: Path | None = None,
    pinned: list[dict] | None = None,
) -> dict:
    # Load previous auto articles so rolling history stays smooth if a query temporarily returns few items
    prev_articles: list[dict] = []
    if existing_path and existing_path.is_file():
        try:
            prev_articles = json.loads(existing_path.read_text(encoding="utf-8")).get("articles", [])
        except Exception:
            prev_articles = []

    kept_titles: list[str] = []
    by_cat: dict[str, list[dict]] = {}

    def _pass_must(cat: str, title: str) -> bool:
        req = MUST_KEYWORDS.get(f"{prefix}:{cat}")
        return (not req) or any(w in title for w in req)

    # 1) Fetch fresh articles from Google News RSS
    for cat, q, kind in queries:
        rows = fetch_gnews(q, max_items=12, days=120)
        for r in rows:
            if not _pass_must(cat, r["title"]):
                continue
            if is_similar_event(r["title"], kept_titles):
                continue
            kept_titles.append(r["title"])
            art = make_article(prefix, cat, kind, r, checkpoints_map.get(cat, ()))
            by_cat.setdefault(cat, []).append(art)

    # 2) Merge previous auto articles (for continuity) without duplicates
    for pa in prev_articles:
        if pa.get("pinned"):
            continue
        t = pa.get("title", "")
        cat = pa.get("category", "school")
        if is_excluded(t, pa.get("summary", "")) or not _pass_must(cat, t):
            continue
        if is_similar_event(t, kept_titles):
            continue
        kept_titles.append(t)
        by_cat.setdefault(cat, []).append(pa)

    # 3) Keep top N newest per category
    final_articles: list[dict] = []
    counts = {}
    for cat in sorted(by_cat.keys()):
        arr = sorted(by_cat[cat], key=lambda x: (x.get("published_at", ""), x.get("id", "")), reverse=True)
        kept = arr[:per_cat_limit]
        counts[cat] = len(kept)
        final_articles.extend(kept)

    # Sort all dynamic articles newest-first
    final_articles.sort(key=lambda x: (x.get("published_at", ""), x.get("id", "")), reverse=True)

    # Append pinned articles at the end (always preserved in their category filter!)
    if pinned:
        for pa in pinned:
            final_articles.append(pa)
            counts[pa["category"]] = counts.get(pa["category"], 0) + 1

    return {
        "site": prefix,
        "updated_at": now_kst().strftime("%Y-%m-%d %H:%M KST"),
        "version": int(now_kst().strftime("%Y%m%d")),
        "total": len(final_articles),
        "counts": counts,
        "articles": final_articles,
    }


def _load_json_file(path: Path, default):
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def apply_featured(feed: dict, designation: dict | None, prev_feed: dict | None) -> dict:
    """대표뉴스 지정 규격 적용.
    - featured_news.json 에 article_id(또는 title)가 있으면 해당 기사를 대표뉴스로 지정
    - 지정이 없거나 찾지 못하면 기존 대표뉴스(feed.featured_article_id)를 유지
    - 기존 대표뉴스도 없으면 최신 1건을 자동 대표로 지정
    """
    articles: list[dict] = feed.setdefault("articles", [])
    prev_feed = prev_feed or {}
    designation = designation or {}
    prev_articles = prev_feed.get("articles", []) or []
    prev_featured_id = prev_feed.get("featured_article_id") or ""
    d_id = (designation.get("article_id") or "").strip()
    d_title = (designation.get("title") or "").strip()

    def _find(pool: list[dict], target_id: str, target_title: str):
        if target_id:
            for a in pool:
                if a.get("id") == target_id:
                    return a
        if target_title:
            nk = norm_key(target_title)
            for a in pool:
                if norm_key(a.get("title", "")) == nk:
                    return a
        return None

    def _append_preserved(a: dict):
        a = dict(a)
        articles.append(a)
        feed["total"] = len(articles)
        cat = a.get("category")
        if cat:
            feed.setdefault("counts", {})[cat] = feed.get("counts", {}).get(cat, 0) + 1
        return a

    chosen = None
    source = "auto"
    err = None
    if d_id or d_title:
        chosen = _find(articles, d_id, d_title)
        if chosen is not None:
            source = "manual"
        else:
            prev_hit = _find(prev_articles, d_id, d_title)
            if prev_hit is not None:
                chosen = _append_preserved(prev_hit)
                source = "manual"
            else:
                err = "지정한 대표뉴스를 현재·이전 피드에서 찾지 못해 기존 대표뉴스를 유지했습니다."

    if chosen is None and prev_featured_id:
        hit = _find(articles, prev_featured_id, "")
        if hit is not None:
            chosen = hit
            source = "preserved"
        else:
            prev_hit = _find(prev_articles, prev_featured_id, "")
            if prev_hit is not None:
                chosen = _append_preserved(prev_hit)
                source = "preserved"

    if chosen is None:
        chosen = articles[0] if articles else None
        source = "auto"

    for a in articles:
        a.pop("featured", None)
    if chosen is not None:
        chosen["featured"] = True
        feed["featured_article_id"] = chosen.get("id")
        feed["featured"] = {
            "article_id": chosen.get("id"),
            "title": chosen.get("title"),
            "category": chosen.get("category"),
            "source": source,  # manual | preserved | auto
            "designated_at": designation.get("designated_at", ""),
            "designated_by": designation.get("designated_by", ""),
            "designation_error": err,
            "updated_at": feed.get("updated_at"),
        }
    else:
        feed["featured_article_id"] = None
        feed["featured"] = None
    return feed


def _atomic_write_text(path: Path, text: str):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def update_feed_status(out_dir: Path, *, status: str, error: str | None = None,
                       feeds: dict | None = None):
    sp = out_dir / "status.json"
    prev = _load_json_file(sp, {})
    ts = now_kst().isoformat(timespec="seconds")
    data = {
        "schema_version": "1.0",
        "status": status,
        "last_attempt_at": ts,
        "last_success_at": ts if status == "success" else prev.get("last_success_at"),
        "last_error": error,
        "feeds": feeds if feeds is not None else prev.get("feeds", {}),
    }
    _atomic_write_text(sp, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "data" / "homepage_news_feed"
    out_dir.mkdir(parents=True, exist_ok=True)

    cert_path = out_dir / "cert_news.json"
    care_path = out_dir / "care_news.json"
    featured_cfg = _load_json_file(out_dir / "featured_news.json", {})
    prev_cert = _load_json_file(cert_path, {})
    prev_care = _load_json_file(care_path, {})

    try:
        print("[1/2] 인증홈(totalschool.biz) 타깃 뉴스 수집 중...")
        cert_feed = collect_feed("cert", CERT_QUERIES, CERT_CHECKPOINTS, per_cat_limit=10, existing_path=cert_path)
        cert_feed = apply_featured(cert_feed, featured_cfg.get("cert"), prev_cert)
        print(f"  -> 완료: 총 {cert_feed['total']}건 | 분류별: {cert_feed['counts']} | 대표={cert_feed['featured_article_id']}")

        print("[2/2] 케어홈(totalschool.co.kr) 타깃 뉴스 수집 중...")
        care_feed = collect_feed("care", CARE_QUERIES, CARE_CHECKPOINTS, per_cat_limit=7, existing_path=care_path, pinned=CARE_PINNED_LAWS)
        care_feed = apply_featured(care_feed, featured_cfg.get("care"), prev_care)
        print(f"  -> 완료: 총 {care_feed['total']}건 | 분류별: {care_feed['counts']} | 대표={care_feed['featured_article_id']}")

        _atomic_write_text(cert_path, json.dumps(cert_feed, ensure_ascii=False, indent=2) + "\n")
        _atomic_write_text(care_path, json.dumps(care_feed, ensure_ascii=False, indent=2) + "\n")
        update_feed_status(out_dir, status="success", error=None, feeds={
            "cert": {
                "updated_at": cert_feed.get("updated_at"), "total": cert_feed.get("total"),
                "counts": cert_feed.get("counts"), "featured_article_id": cert_feed.get("featured_article_id"),
                "featured": cert_feed.get("featured"),
            },
            "care": {
                "updated_at": care_feed.get("updated_at"), "total": care_feed.get("total"),
                "counts": care_feed.get("counts"), "featured_article_id": care_feed.get("featured_article_id"),
                "featured": care_feed.get("featured"),
            },
        })
    except Exception as exc:  # noqa: BLE001
        update_feed_status(out_dir, status="failed", error=f"{type(exc).__name__}: {exc}")
        print(f"[error] 홈페이지 뉴스 피드 갱신 실패: {exc}", file=sys.stderr)
        raise

    print("\n=== 인증홈 최신 6건 미리보기 ===")
    for a in cert_feed["articles"][:6]:
        print(f"  [{a['published_at']}][{a['kind']}] {a['title']} ({a['source']})")

    print("\n=== 케어홈 최신 6건 미리보기 ===")
    for a in care_feed["articles"][:6]:
        print(f"  [{a['published_at']}][{a['kind']}] {a['title']} ({a['source']})")


if __name__ == "__main__":
    main()
