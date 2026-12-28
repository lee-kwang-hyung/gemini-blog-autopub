import datetime
import hashlib
import html as html_lib
import json
import os
import random
import re
import socket
import time
from pathlib import Path
import markdown
import requests
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from qa_and_sanitizer import run_triple_qa, clean_title_text
from priority_controller import PriorityController
from topic_cluster_guard import filter_saturated_candidates, count_topic_clusters
from monetization_engine import load_cpa_config, build_cpa_footer_box, check_banned_cpa_phrases
from visual_flow_card import render_step_flow_card
from revenue_backfill_planner import plan_backfill
from seo_schema_builder import build_json_ld_script

socket.setdefaulttimeout(60)
KST = datetime.timezone(datetime.timedelta(hours=9))

# [최우선 순위 큐 — 1순위 수익 + 2순위 애드센스 승인 통과용 고CPC 머니 키워드]
# pick_priority_unused_topic()이 위에서부터 순서대로(1순위 -> 2순위 -> ...) 과밀 클러스터를 피해 미발행 주제를 선택합니다.
# 형식: (주제 설명, 핵심 키워드, 카테고리 라벨, Unsplash 2~3단어 에디토리얼 검색어)
TOPICS = [
    # === [최우선 TOP 5: 현재 떠나볼 가이드에 없는 최고 단가·승인 핵심 글] ===
    ("해외여행자보험 휴대품 손해·질병 의료비 보장 한도 비교 및 가입 전 체크 기준", "해외여행자보험 비교", "여행준비", "travel insurance passport"),
    ("해외 결제 카드 수수료 아끼는 현지 통화 결제(DCC 차단)와 브랜드 수수료 비교", "해외 결제 DCC 차단", "해외여행", "europe cafe coffee"),
    ("해외 렌터카 완전자차·슈퍼커버 보험 차이와 면책금(Excess) 청구 피하는 기준", "해외 렌터카 완전자차 보험", "해외여행", "scenic road trip"),
    ("항공권 취소 수수료 아끼는 24시간 무료 취소 규정과 항공사별 환불 위약금 비교", "항공권 취소 수수료", "항공권", "passport boarding pass"),
    ("도쿄 여행 첫 방문 숙소 위치 비교: 신주쿠·시부야·우에노 교통비와 공항 접근성", "도쿄 숙소 위치 비교", "해외여행", "tokyo street travel"),

    # === [6~18순위: 고CPC 금융·보험·항공·숙소·통신 머니 클러스터] ===
    ("해외여행 환전 우대율·트래블카드 ATM 출금 수수료 절약 기준 총비교", "해외여행 환전 수수료", "해외여행", "foreign currency travel"),
    ("인천공항 라운지 무료 이용 신용카드 실적 조건과 제1·2터미널 라운지 위치 비교", "인천공항 라운지 무료 카드", "공항규정", "airport lounge interior"),
    ("오사카 여행 숙소 선택 기준: 난바·우메다·신사이바시 공항 리무진과 숙박비 비교", "오사카 숙소 위치 비교", "해외여행", "osaka city night"),
    ("해외여행자보험 휴대품 파손·도난 청구 시 현지에서 챙겨야 할 필수 서류와 보상 한도", "해외여행자보험 청구 서류", "여행준비", "travel camera luggage"),
    ("해외호텔 체크인 디포짓(보증금) 결제 취소 기간과 체크카드·신용카드 수수료 차이", "해외호텔 디포짓 취소", "해외여행", "luxury hotel lobby"),
    ("해외 렌터카 픽업 전 국제운전면허증·신용카드 보증금 한도 필수 확인 사항", "해외 렌터카 보증금", "해외여행", "car steering wheel road"),
    ("국제선 항공편 지연·결항 시 항공사 현금 보상 기준과 숙박·식사 바우처 청구 순서", "항공편 지연 보상 기준", "항공권", "airplane wing clouds"),
    ("항공권 왕복 중 가는 편 노쇼(No-Show) 시 돌아오는 편 자동 취소 규정과 위약금", "항공권 노쇼 위약금", "항공권", "commercial airplane takeoff"),
    ("국제선 위탁수하물 초과 요금 줄이는 사전 구매 할인율과 항공사별 무게 기준 비교", "위탁수하물 초과 요금", "항공권", "suitcase airport lounge"),
    ("저비용항공사(LCC) 기내 수하물 크기·무게 규정과 공항 현장 추가 요금 비교", "LCC 기내 수하물 규정", "항공권", "airplane window view"),
    ("해외여행 로밍·eSIM·유심 요금제 비교와 듀얼심 데이터 로밍 요금 초과 막는 설정법", "해외여행 eSIM 요금 비교", "여행준비", "city street map"),
    ("해외호텔 무료 취소 마감 시한·현지 결제 vs 선결제 환율 손실 비교 기준", "해외호텔 선결제 환율", "해외여행", "modern hotel room"),
    ("면세점 구매 한도 800달러 초과 시 관세 계산법과 자진신고 30% 감면 기준", "면세점 자진신고 감면", "공항규정", "airport shopping terminal"),

    # === [19~24순위: 공항·입국 실용 유입 보강] ===
    ("인천공항 장기주차장 예약 방법과 제1·2터미널 일일 주차 요금·할인 대상 비교", "인천공항 장기주차장 요금", "공항규정", "airport architecture"),
    ("항공권 이름 철자 오류 발견 시 항공사별 무료 정정 범위와 변경 수수료 기준", "항공권 이름 변경 수수료", "항공권", "airport check in counter"),
    ("인천공항 액체류 반입 규정 100ml 지퍼백 통과 기준과 면세점 구매 액체 예외", "인천공항 액체류 반입", "공항규정", "airport terminal window"),
    ("해외여행 보조배터리 기내 반입 용량(Wh) 계산법과 항공사 승인 필요 기준", "보조배터리 기내 반입", "여행준비", "airplane cabin seat"),
    ("국제선 수하물 분실·파손 시 공항 도착장 신고 절차와 항공사 배상 한도", "수하물 분실 보상", "항공권", "airport luggage carousel"),
    ("일본 입국 심사 비짓재팬웹 등록 절차와 QR코드 오류 시 현장 대응 방법", "비짓재팬웹 등록", "해외여행", "japan airport terminal"),

    # === [25~36순위: 12월 추가 고CPC 금융·보험·숙소·항공 머니 키워드] ===
    ("해외여행자보험 카드사 무료 부가서비스 vs 유료 단독 가입 보장 한도 비교", "카드사 여행자보험 비교", "여행준비", "credit card passport"),
    ("해외 ATM 현지 통화 인출 시 DCC 수수료와 인출 한도 초과 오류 대처법", "해외 ATM 출금 수수료", "해외여행", "atm cash travel"),
    ("항공권 오픈조(다구간) 발권 시 편도 2장보다 저렴해지는 조건과 수수료 기준", "다구간 항공권 발권", "항공권", "airport departure board"),
    ("인천공항 제1·2터미널 항공사 배정표와 터미널 오도착 시 무료 셔틀 이동 시간", "인천공항 터미널 이동", "공항규정", "airport shuttle bus"),
    ("해외여행 중 신용카드 분실·도난 시 즉시 정지 절차와 부정사용 보상 신청 기준", "해외 카드 분실 대처", "해외여행", "wallet passport desk"),
    ("일본 호텔 숙박세·온천 입욕세 현장 결제 금액과 체크인 전 확인 기준", "일본 호텔 숙박세", "해외여행", "japanese hotel room"),
    ("유럽 기차패스(유레일) vs 구간권 사전 예매 가격 비교와 좌석 지정 수수료", "유레일패스 구간권 비교", "해외여행", "europe train platform"),
    ("해외 렌터카 주유 방식(풀투풀) 정산 기준과 반납 시 추가 청구 막는 증빙법", "해외 렌터카 풀투풀", "해외여행", "gas station road trip"),
    ("국제선 마일리지 항공권 유류할증료·세금 계산법과 성수기 공제 차감 비교", "마일리지 항공권 세금", "항공권", "airplane business seat"),
    ("동남아 그랩(Grab) 카드 등록 오류 해결법과 현지 현금 결제 수수료 차이", "동남아 그랩 카드 등록", "해외여행", "southeast asia street"),
    ("해외여행 면세품 택스리펀(Tax Refund) 공항 환급 절차와 카드 환급 누락 대응", "해외 택스리펀 환급", "해외여행", "airport tax refund"),
    ("겨울 해외여행 항공편 기상 결항 시 여행자보험 항공기 지연 특약 청구 기준", "항공기 지연 보험 청구", "여행준비", "winter airport runway"),
    # === [37~54순위: 2027년 1월 신규 확장 — 비과밀 클러스터(교통패스·입국·결제·세관·통신·운전)] ===
    ("일본 교통카드 스이카·파스모·이코카 애플페이 충전 오류 해결법과 잔액 환불 수수료 비교", "일본 교통카드 충전 환불", "해외여행", "tokyo train station"),
    ("도쿄 나리타공항에서 신주쿠·도쿄역 이동: 나리타 익스프레스·스카이라이너·저가버스 요금 비교", "나리타공항 시내 이동", "공항규정", "japan express train"),
    ("오사카 간사이공항에서 난바·우메다 이동: 라피트·하루카·리무진버스 요금과 소요 시간 비교", "간사이공항 시내 이동", "공항규정", "osaka train platform"),
    ("일본 신칸센 특대수하물 사전 좌석 예약 기준(160~250cm)과 미예약 시 1,000엔 현장 수수료", "신칸센 특대수하물 예약", "해외여행", "shinkansen bullet train"),
    ("방콕 수완나품 공항에서 시내 이동: 공항철도·그랩·공식 택시 심야 요금과 바가지 방지 기준", "방콕 공항 시내 이동", "해외여행", "bangkok city night"),
    ("베트남 다낭·나트랑 공항 패스트트랙 이용 조건과 입국 심사 대기 시간 단축 체크리스트", "베트남 공항 패스트트랙", "공항규정", "vietnam airport terminal"),
    ("유럽 쉥겐 지역 90일 무비자 체류일 계산법과 180일 롤링 기준 초과 시 입국 불이익", "쉥겐 90일 체류 계산", "해외여행", "european city street"),
    ("미국 ESTA 전자여행허가 공식 사이트 구별법과 대행 수수료 사기·거절 시 재신청 주의사항", "미국 ESTA 공식 신청", "여행준비", "usa airport arrival"),
    ("호주 ETA 전자비자 모바일 앱 신청 오류 해결법과 승인 소요 시간 확인 순서", "호주 ETA 비자 신청", "여행준비", "sydney harbor travel"),
    ("해외 카드 이중결제·가승인 취소 기간과 미환급 시 카드사 이의제기(차지백) 신청 절차", "해외 카드 이중결제 환불", "해외여행", "credit card terminal"),
    ("해외 현지 식당·택시 팁(Tip) 문화 국가별 적정 비율과 영수증 서비스 차지 중복 확인법", "해외 팁 문화 서비스차지", "해외여행", "restaurant bill table"),
    ("해외여행 비상 상비약 반입 금지 성분(일본·미국·호주)과 영문 처방전·진단서 준비 기준", "해외 상비약 반입 금지", "여행준비", "travel medicine pouch"),
    ("국제운전면허증 발급 준비물·유효기간 1년 기준과 제네바 협약 사용 가능 국가 확인법", "국제운전면허증 발급 기준", "여행준비", "highway road trip"),
    ("인천공항 셀프 백드랍(자동 위탁) 이용 가능 항공사와 마감 시간·대기 줄 단축 체크인 순서", "인천공항 셀프 백드랍", "공항규정", "airport checkin kiosk"),
    ("대만 타오위안 공항에서 타이베이 시내 이동: 공항철도·버스 요금과 이지카드 환불 기준", "타오위안공항 시내 이동", "해외여행", "taipei city street"),
    ("싱가포르 SG 입국카드(SG Arrival Card) 무료 공식 작성 시점과 창이공항 자동입국 조건", "싱가포르 입국카드 작성", "해외여행", "singapore airport interior"),
    ("해외 명품·쇼핑 부가세 환급(글로벌블루·플래닛) 현금 수령 vs 카드 환급 실수령액 비교", "글로벌블루 부가세 환급", "해외여행", "luxury shopping street"),
    ("해외여행 현지 데이터 먹통 시 APN·데이터 로밍·네트워크 수동 선택 4단계 복구 순서", "해외 데이터 먹통 복구", "여행준비", "smartphone map travel"),
]

# 일일 다중 발행 시 Blogger 예약 게시 시각 슬롯 (1편째는 날짜 시드 기반 07:48~09:23 KST 랜덤화)
PUBLISH_TIME_SLOTS_KST = [(8, 10), (18, 0), (12, 0), (15, 0), (20, 0)]
PUBLISH_HOUR_SLOTS_KST = [hour for hour, _ in PUBLISH_TIME_SLOTS_KST]
FIXED_3_LABELS = ["해외여행", "공항·항공", "여행준비"]
TITLE_BANNED_CLICHES = ("완벽 대처 가이드", "완벽 가이드", "완벽 정리", "총정리", "폭탄", "꿀팁")
BODY_BANNED_CLICHES = ("에 대해 알아보겠습니다", "알아보겠습니다", "살펴보겠습니다", "살펴보았습니다", "결론적으로", "요약하자면")


def get_daily_slot_kst(slot_index: int, now_kst: datetime.datetime | None = None) -> tuple[int, int]:
    """날짜 시드 기반 결정적 랜덤 시각 반환. 1편째(slot 0)는 07:48~09:23 KST 사이 자연 분산."""
    now_kst = now_kst or datetime.datetime.now(KST)
    idx = slot_index % len(PUBLISH_TIME_SLOTS_KST)
    if idx == 0:
        seed = hashlib.sha256(f"{now_kst.strftime('%Y-%m-%d')}:slot0".encode("utf-8")).hexdigest()
        offset_min = int(seed[:8], 16) % 96  # 0..95 -> 07:48 ~ 09:23 KST
        total_min = 7 * 60 + 48 + offset_min
        return total_min // 60, total_min % 60
    base_h, base_m = PUBLISH_TIME_SLOTS_KST[idx]
    seed = hashlib.sha256(f"{now_kst.strftime('%Y-%m-%d')}:slot{idx}".encode("utf-8")).hexdigest()
    jitter = (int(seed[:8], 16) % 35) + 3
    total_min = base_h * 60 + base_m + jitter
    return (total_min // 60) % 24, total_min % 60


def normalize_fixed_labels(title: str, raw_labels: list[str] | None = None, allowed: list[str] | None = None) -> list[str]:
    """라벨을 3개 고정 풀(해외여행, 공항·항공, 여행준비) 중 1~2개로 일관 매핑."""
    pool = allowed if allowed else FIXED_3_LABELS
    joined = f"{title} {' '.join(raw_labels or [])}".lower()
    air_kw = ("공항", "항공", "인천공항", "수하물", "기내", "위탁", "터미널", "보안검색", "스마트패스", "체크인", "환승", "결항", "지연", "노쇼", "lcc", "유모차", "라운지", "주차장")
    prep_kw = ("여권", "비자", "입국", "신고서", "비짓재팬", "esim", "로밍", "환전", "트래블", "atm", "dcc", "카드", "결제", "보조배터리", "처방약", "의약품", "번역", "보험", "렌터카", "면세", "관세", "유레일", "준비")
    picked = []
    if any(k in joined for k in air_kw) and "공항·항공" in pool:
        picked.append("공항·항공")
    if any(k in joined for k in prep_kw) and "여행준비" in pool:
        picked.append("여행준비")
    if "해외여행" in pool and (not picked or len(picked) < 2):
        picked.insert(0, "해외여행")
    return list(dict.fromkeys(picked))[:2] or [pool[0]]


def enforce_article_guardrails(article: dict) -> dict:
    """제목 금지 상투어·이모지, 본문 AI 상투어, 1차 공식 출처 링크(2개 이상) 하드 검증."""
    title_clean = re.sub(r"[\U00010000-\U0010ffff]", "", article["title"]).strip()
    body_clean = article["content_markdown"].strip()

    hit_title = [w for w in TITLE_BANNED_CLICHES if w in title_clean]
    if hit_title:
        raise ValueError(f"Banned title cliché detected: {hit_title}")

    hit_body = [w for w in BODY_BANNED_CLICHES if w in body_clean]
    if hit_body:
        raise ValueError(f"Banned AI cliché detected in body: {hit_body}")

    ext_links = [
        u for u in re.findall(r"\]\((https?://[^)\s]+)\)", body_clean)
        if not re.search(r"blogspot\.com|trip\.com|coupang\.com|klook\.com|agoda\.com", u, re.I)
    ]
    if len(set(ext_links)) < 2:
        raise ValueError(f"Official 1st-party external links < 2 (found {len(set(ext_links))})")

    article["title"] = title_clean
    article["content_markdown"] = body_clean
    return article

MODEL_CANDIDATES = [
    os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
]
MODEL_CANDIDATES = list(dict.fromkeys(MODEL_CANDIDATES))
RETRIES_PER_MODEL = 2
RETRY_DELAY_SECONDS = 5
API_TIMEOUT_MS = 60_000


def log(msg: str) -> None:
    print(msg, flush=True)


def normalize_title(text: str) -> str:
    return re.sub(r"\s+", "", (text or "").strip().lower())


def compute_scheduled_iso_kst(slot_index: int) -> str:
    """오늘 KST 기준 랜덤 분산 예약 시각(1편째 07:48~09:23)이 미래라면 ISO 문자열 반환, 이미 지났으면 ''."""
    now_kst = datetime.datetime.now(KST)
    hour, minute = get_daily_slot_kst(slot_index, now_kst)
    target = now_kst.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target > now_kst + datetime.timedelta(minutes=2):
        return target.isoformat()
    return ""


def build_prompt(topic: str, keyword: str, mode: str, trip_id: str) -> str:
    affiliate_rule = (
        "절대 쿠팡 파트너스, 트립닷컴, 광고 고지 문구, 외부 제휴 링크, HTML 주석(<!-- -->)을 포함하지 마세요."
        if mode != "APPROVED"
        else (
            f"글 하단에 트립닷컴 제휴 안내(Alliance ID: {trip_id})를 자연스럽게 1줄 포함할 수 있습니다. "
            "단, 과도한 광고 문구 도배와 허위 과장 문구('무료 지급', '무조건 승인', '100% 보장')는 금지합니다."
        )
    )
    return f"""당신은 수익형 실용 여행 정보 블로그 '떠나볼 가이드'의 시니어 SEO 에디터입니다.
목표는 검색 유입 클릭률(CTR), 체류시간, 고단가 광고 문맥 일치도를 극대화하는 실전 가이드를 작성하는 것입니다.
구글 검색(SEO)과 애드센스 심사를 통과하는 객관적이고 정보 밀도 높은 실용 가이드 어조로 작성하세요.

주제: {topic}
핵심 키워드: {keyword}

[1. 엄격한 출력 포맷 — 파싱용]
- 설명, 인사말, 마크다운 코드펜스(```json) 없이 오직 유효한 JSON 객체 1개만 출력하세요.
- JSON 키는 반드시 아래 4개로 고정합니다:
  1) "title": 문자열 (핵심 키워드 "{keyword}"를 정확히 1회 포함. 구체적 상황·수치·기준 중심으로 작성하고, 아래 반복 상투어 절대 금지: "완벽 가이드", "완벽 대처 가이드", "완벽 정리", "총정리", "폭탄", "꿀팁", 이모지)
  2) "content_markdown": 문자열 (마크다운 본문)
  3) "meta_description": 문자열 (검색 스니펫용 110~150자 핵심 요약 — 구체적 수치·혜택·주의점 포함)
  4) "tags": 문자열 배열 (띄어쓰기·특수문자·# 없는 깔끔한 검색 태그 5~7개, 예: ["해외여행자보험", "여행자보험비교", "해외여행준비"])

[2. SEO·수익형 체류시간 극대화 및 애드센스 저품질 회피 규칙]
- 아래 전형적인 AI 상투어를 절대 사용하지 마세요:
  "~에 대해 알아보겠습니다", "알아보겠습니다", "결론적으로", "요약하자면", "지금까지", "살펴보았습니다", "살펴보겠습니다"
- 첫 문단은 인사말이나 배경 설명을 빼고, 독자가 실제로 겪는 금전적 손실·수수료·입국 거절·예약 실수 상황이나 핵심 수치로 바로 시작하세요.
- 핵심 키워드 "{keyword}"는 title에 1회, content_markdown 전체에 문맥상 자연스럽게 3~5회 포함하세요(기계적 반복 금지).
- 40자 단문 제한을 두지 말고, 아래 구조를 반드시 포함해 모바일 가독성과 체류시간을 극대화하세요:
  1) 소제목(##, ###) 3~4개 이상으로 섹션 명확히 분리 (광고 자동 배치 여백 확보)
  2) 비용·수수료·보장 한도·조건을 한눈에 비교하는 마크다운 표(| 구분 | 기준/비용 | 주의사항 |) 최소 1개
  3) 글 하단에 실전 '출발 전 체크리스트' 불릿(-) 4~5개 + 독자가 실제로 가장 많이 헷갈리는 '자주 묻는 질문(FAQ)' 2~3개
  4) 공신력 있는 공식 1차 출처 외부 링크(예: 인천국제공항 airport.kr, 관세청 customs.go.kr, 외교부 0404.go.kr, 항공사·철도·결제사 공식 고객센터 등 실제 존재하는 공식 URL만 사용)를 본문 또는 하단 참고 자료에 마크다운 링크([기관명 안내](https://...)) 형태로 최소 2개 이상 반드시 포함하세요.
- content_markdown은 순수 텍스트 기준 공백 포함 최소 1,700자 이상으로 구체적인 금액·비율·예외 조건·실제 대응 절차를 담아 작성하세요.

[3. 정책 및 안전장치]
- {affiliate_rule}
"""


def parse_article_json(raw_text: str) -> dict:
    cleaned = (raw_text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    data = json.loads(cleaned)
    required = ("title", "content_markdown", "meta_description", "tags")
    for key in required:
        if key not in data:
            raise ValueError(f"JSON 필수 키 누락: {key}")
    if not isinstance(data["tags"], list):
        data["tags"] = [str(data["tags"])]
    return {
        "title": clean_title_text(str(data["title"]).strip()),
        "content_markdown": str(data["content_markdown"]).strip(),
        "meta_description": str(data["meta_description"]).strip(),
        "tags": [str(t).strip() for t in data["tags"] if str(t).strip()],
    }


def extract_steps_for_flow_card(md_text: str) -> list[tuple[str, str]]:
    """본문 마크다운의 ## 소제목과 첫 요약 문장을 추출해 0원 시각 흐름 카드용 3~4단계 생성."""
    steps: list[tuple[str, str]] = []
    sections = re.split(r"(?m)^##\s+", md_text or "")
    for sec in sections[1:]:
        lines = [ln.strip() for ln in sec.splitlines() if ln.strip()]
        if not lines:
            continue
        heading = re.sub(r"[#*_`]", "", lines[0]).strip()
        if any(skip in heading for skip in ("자주 묻는 질문", "FAQ", "체크리스트")):
            continue
        desc = ""
        for ln in lines[1:]:
            if ln.startswith(("|", "#", "```")):
                continue
            cleaned = re.sub(r"^[-*]\s+", "", ln)
            cleaned = re.sub(r"[*_`]", "", cleaned).strip()
            if len(cleaned) >= 12:
                desc = cleaned[:95] + ("…" if len(cleaned) > 95 else "")
                break
        if heading and desc:
            steps.append((heading[:48], desc))
        if len(steps) >= 4:
            break
    return steps if len(steps) >= 3 else []


def markdown_to_styled_html(md_text: str) -> str:
    html = markdown.markdown(
        md_text or "",
        extensions=["tables", "fenced_code", "nl2br"],
    )
    html = html.replace(
        "<table>",
        '<table style="width:100%;border-collapse:collapse;margin:18px 0;font-size:15px;">',
    )
    html = html.replace(
        "<th>",
        '<th style="background:#f4f6f8;border:1px solid #d9e2ec;padding:10px;text-align:left;">',
    )
    html = html.replace(
        "<td>",
        '<td style="border:1px solid #d9e2ec;padding:10px;vertical-align:top;">',
    )
    return html.strip()


def build_unsplash_hd_url(photo: dict) -> str:
    """Unsplash 공식 동적 리사이즈(urls.raw)로 16:9·1600px·화질90·JPG/WebP URL 생성."""
    raw_url = photo.get("urls", {}).get("raw", "")
    if raw_url:
        sep = "&" if "?" in raw_url else "?"
        return f"{raw_url}{sep}w=1600&h=900&fit=crop&q=90&auto=format"
    return photo.get("urls", {}).get("regular", "")


def fetch_unsplash_image(query: str, alt_text: str) -> tuple[str, str]:
    """Unsplash API에서 원본 가로 2000px+, 비율 1.3~2.0, 좋아요 상위 3장 실사만 선별."""
    access_key = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    if not access_key:
        log("[Unsplash] UNSPLASH_ACCESS_KEY 미설정 -> 이미지 없이 HTML 표·흐름카드 중심으로 진행")
        return "", ""
    headers = {
        "Authorization": f"Client-ID {access_key}",
        "Accept-Version": "v1",
    }
    try:
        res = requests.get(
            "https://api.unsplash.com/search/photos",
            headers=headers,
            params={
                "query": query,
                "per_page": 20,
                "orientation": "landscape",
                "content_filter": "high",
                "order_by": "relevant",
            },
            timeout=15,
        )
        if res.status_code != 200:
            log(f"[Unsplash] 조회 실패(HTTP {res.status_code}) -> 이미지 생략")
            return "", ""
        results = res.json().get("results", [])
        qualified = []
        for p in results:
            w = p.get("width", 0)
            h = p.get("height", 0)
            if w >= 2000 and h > 0 and 1.3 <= (w / h) <= 2.0 and (p.get("urls", {}).get("raw") or p.get("urls", {}).get("regular")):
                qualified.append(p)

        qualified.sort(key=lambda x: x.get("likes", 0), reverse=True)
        pool = qualified[:3] if qualified else results[:3]
        if not pool:
            return "", ""
        chosen = random.choice(pool)
        img_url = build_unsplash_hd_url(chosen)
        if not img_url:
            return "", ""

        dl_loc = chosen.get("links", {}).get("download_location", "")
        if dl_loc:
            try:
                requests.get(dl_loc, headers=headers, timeout=10)
            except Exception:
                pass

        user = chosen.get("user", {})
        author_name = user.get("name", "Unsplash")
        author_link = user.get("links", {}).get("html", "https://unsplash.com")
        utm = "?utm_source=travel_guide_blog&utm_medium=referral"
        log(
            f"[Unsplash] 고화질 실사 선별 완료: {author_name} "
            f"({chosen.get('width')}x{chosen.get('height')}, likes={chosen.get('likes', 0)})"
        )
        figure_html = (
            '<figure style="margin:0 0 20px 0;">'
            f'<img src="{img_url}" alt="{html_lib.escape(alt_text)}" loading="lazy" '
            'style="width:100%;height:auto;aspect-ratio:16/9;border-radius:8px;object-fit:cover;display:block;">'
            '<figcaption style="font-size:11px;color:#888888;text-align:right;margin-top:4px;line-height:1.4;">'
            f'사진: <a href="{author_link}{utm}" target="_blank" rel="noopener noreferrer" '
            f'style="color:#888888;text-decoration:none;">{html_lib.escape(author_name)}</a> / '
            f'<a href="https://unsplash.com{utm}" target="_blank" rel="noopener noreferrer" '
            'style="color:#888888;text-decoration:none;">Unsplash</a>'
            "</figcaption></figure>\n"
        )
        return figure_html, img_url
    except Exception as err:
        log(f"[Unsplash] 이미지 조회 예외 -> 생략: {err}")
        return "", ""


def generate_article_json(topic: str, keyword: str, mode: str, trip_id: str) -> dict:
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=genai_types.HttpOptions(timeout=API_TIMEOUT_MS),
    )
    prompt = build_prompt(topic, keyword, mode, trip_id)
    last_err = None

    for model_name in MODEL_CANDIDATES:
        for attempt in range(1, RETRIES_PER_MODEL + 1):
            try:
                log(f"[Gemini] JSON 생성 호출: {model_name} (시도 {attempt}/{RETRIES_PER_MODEL})")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        response_mime_type="application/json",
                    ),
                )
                parsed = enforce_article_guardrails(parse_article_json(response.text or ""))
                log(
                    f"[Gemini] JSON 파싱 완료: {model_name} | "
                    f"title={parsed['title']} | md_len={len(parsed['content_markdown'])}"
                )
                return parsed
            except (genai_errors.ServerError, genai_errors.APIError, Exception) as err:
                last_err = err
                log(f"[Gemini] {model_name} 실패 ({attempt}/{RETRIES_PER_MODEL}): {err}")
                if attempt < RETRIES_PER_MODEL:
                    time.sleep(RETRY_DELAY_SECONDS)
    raise RuntimeError(f"모든 Gemini 모델 JSON 생성 실패: {last_err}")


def get_blogger_service():
    creds_info = json.loads(os.environ["BLOGGER_CREDENTIALS_JSON"])
    creds = Credentials.from_authorized_user_info(
        creds_info, scopes=["https://www.googleapis.com/auth/blogger"]
    )
    return build("blogger", "v3", credentials=creds, cache_discovery=False)


def get_existing_blogger_state(service, blog_id: str):
    """전체 인벤토리 조회 + 주간 발행 편수(posts_this_week) + 수익화 백필용 live_records 수집."""
    titles, today_ids, occupied_hours = set(), set(), set()
    week_ids = set()
    live_posts: list[tuple[str, str]] = []
    live_records: list[dict[str, str]] = []
    raw_existing_titles: list[str] = []

    today = datetime.datetime.now(KST).date()
    week_start = today - datetime.timedelta(days=today.weekday())

    for status in ("LIVE", "SCHEDULED", "DRAFT"):
        token = None
        while True:
            res = service.posts().list(
                blogId=blog_id,
                status=status,
                view="ADMIN",
                maxResults=100,
                pageToken=token,
                fields="nextPageToken,items(id,title,url,published,updated)",
            ).execute()
            for item in res.get("items", []):
                raw_title = (item.get("title") or "").strip()
                if status in ("LIVE", "SCHEDULED") and raw_title:
                    raw_existing_titles.append(raw_title)
                titles.add(normalize_title(raw_title))
                stamp = item.get("published") or (item.get("updated") if status == "DRAFT" else None)
                if not stamp or not item.get("id"):
                    raise ValueError("Blogger inventory missing post ID or date")
                local = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(KST)
                if status == "LIVE" and raw_title and item.get("url"):
                    live_posts.append((raw_title, item["url"]))
                    live_records.append({
                        "title": raw_title,
                        "url": item["url"],
                        "published": local.date().isoformat(),
                    })
                if status in ("LIVE", "SCHEDULED") and local.date() == today:
                    today_ids.add(item["id"])
                    occupied_hours.add(local.hour)
                if status in ("LIVE", "SCHEDULED") and local.date() >= week_start:
                    week_ids.add(item["id"])
            token = res.get("nextPageToken")
            if not token:
                break
    return titles, len(today_ids), occupied_hours, live_posts, raw_existing_titles, len(week_ids), live_records


def build_internal_links_html(live_posts: list[tuple[str, str]], current_title: str, count: int = 3) -> str:
    """색인 회복 및 고립 페이지(Orphan) 해소용 관련 내부 링크 박스 자동 생성."""
    norm_cur = normalize_title(current_title)
    candidates = [(t, u) for t, u in live_posts if normalize_title(t) != norm_cur and ("/2026/12/" in u or "/2026/11/" in u)]
    if len(candidates) < count:
        candidates = [(t, u) for t, u in live_posts if normalize_title(t) != norm_cur]
    if not candidates:
        return ""
    picked = random.sample(candidates, min(count, len(candidates)))
    items_html = "".join(
        f'<li style="margin:6px 0;"><a href="{html_lib.escape(u)}" style="color:#1d4ed8;text-decoration:none;font-weight:500;">{html_lib.escape(t)}</a></li>'
        for t, u in picked
    )
    return (
        '<div style="margin-top:24px;padding:16px 18px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">'
        '<p style="margin:0 0 10px 0;font-size:15px;font-weight:700;color:#0f172a;">함께 확인하면 좋은 여행 가이드</p>'
        f'<ul style="margin:0;padding-left:18px;line-height:1.6;">{items_html}</ul>'
        "</div>"
    )


def pick_priority_unused_topic(
    controller: PriorityController,
    blog_cfg: dict,
    existing_titles: set[str],
    raw_existing_titles: list[str],
    used_keywords: set[str],
    posts_this_week: int = 0,
):
    """1순위 수익·2순위 승인 게이트 + 과밀 클러스터 방어를 통과한 최상위 미발행 주제 선택."""
    max_cluster = int(controller.blogger_policy.get("max_posts_per_cluster", 3))
    filtered_pool = filter_saturated_candidates(TOPICS, raw_existing_titles, max_per_cluster=max_cluster)
    candidate_pool = filtered_pool if filtered_pool else TOPICS

    for t in candidate_pool:
        topic, keyword = t[0], t[1]
        if keyword in used_keywords:
            continue
        if normalize_title(topic) in existing_titles:
            continue
        if any(normalize_title(keyword) in et for et in existing_titles):
            continue

        decision = controller.decide_blogger_action(
            blog_cfg=blog_cfg,
            existing_titles=raw_existing_titles,
            candidate_topic=topic,
            candidate_keyword=keyword,
            posts_this_week=posts_this_week,
        )
        if decision.action in ("HOLD_LOW_INDEX", "SKIP_FROZEN"):
            return None, decision
        if not decision.allow_publish:
            log(f"[PRIORITY-SKIP] {keyword}: {decision.reason}")
            continue
        return t, decision

    return None, None


def reservation_time_matches(response_time: str, requested_time: str) -> bool:
    try:
        resp_dt = datetime.datetime.fromisoformat(response_time.replace("Z", "+00:00"))
        req_dt = datetime.datetime.fromisoformat(requested_time.replace("Z", "+00:00"))
        if resp_dt.utcoffset() is None or req_dt.utcoffset() is None:
            return False
        resp_dt = resp_dt.astimezone(datetime.timezone.utc)
        req_dt = req_dt.astimezone(datetime.timezone.utc)
        return abs((resp_dt - req_dt).total_seconds()) <= 120
    except (AttributeError, ValueError):
        return False


def manual_morning_live(slot_index, now_kst, occupied_hours, qa_ok, event_name):
    slot_hour, slot_minute = get_daily_slot_kst(0, now_kst)
    return (
        event_name == "workflow_dispatch"
        and slot_index == 0
        and qa_ok
        and slot_hour not in occupied_hours
        and now_kst >= now_kst.replace(hour=slot_hour, minute=slot_minute, second=0, microsecond=0)
    )


def publish_blogger(
    service,
    blog: dict,
    article: dict,
    html: str,
    default_label: str,
    is_draft: bool,
    scheduled_iso: str = "",
    immediate_live: bool = False,
):
    allowed = blog.get("allowed_labels", FIXED_3_LABELS)
    raw_candidates = [default_label] + list(article.get("tags", []))
    labels = normalize_fixed_labels(article["title"], raw_candidates, allowed=allowed)

    body = {
        "kind": "blogger#post",
        "blog": {"id": blog["blog_id"]},
        "title": article["title"],
        "content": html,
        "labels": labels[:2],
    }
    if immediate_live:
        if is_draft or scheduled_iso:
            raise ValueError("Immediate LIVE requires QA pass and no reservation time")
        posts = service.posts()
        created = posts.insert(blogId=blog["blog_id"], body=body, isDraft=False).execute()
        post_id = created["id"]
        observed = posts.get(blogId=blog["blog_id"], postId=post_id, view="ADMIN").execute()
        if observed.get("status", "").upper() != "LIVE":
            raise RuntimeError(f"Blogger LIVE unverified; preserve same id={post_id}, status={observed.get('status')}")
        log(f"[Blogger] LIVE verified | id={post_id}")
        return
    if not is_draft:
        if not scheduled_iso or datetime.datetime.fromisoformat(scheduled_iso) <= datetime.datetime.now(KST):
            log("[Blogger] No future slot; no write")
            return
    posts = service.posts()
    created = posts.insert(blogId=blog["blog_id"], body=body, isDraft=True).execute()
    post_id = created["id"]
    log(f"[Blogger] Draft saved | id={post_id}")
    if is_draft:
        return
    if datetime.datetime.fromisoformat(scheduled_iso) <= datetime.datetime.now(KST):
        raise RuntimeError(f"Blogger slot elapsed after draft save; recover same id={post_id}")
    try:
        posts.publish(blogId=blog["blog_id"], postId=post_id, publishDate=scheduled_iso).execute()
    except Exception:
        log(f"[Blogger] Publish response unknown; verify existing id={post_id} without retry")
        observed = posts.get(blogId=blog["blog_id"], postId=post_id, view="ADMIN").execute()
    else:
        observed = posts.get(blogId=blog["blog_id"], postId=post_id, view="ADMIN").execute()
    actual = observed.get("published", "")
    if observed.get("status", "").upper() != "SCHEDULED" or not reservation_time_matches(actual, scheduled_iso):
        raise RuntimeError(f"Blogger scheduling unverified; preserve same id={post_id}, status={observed.get('status')}")
    log(f"[Blogger] SCHEDULED verified | id={post_id} | time={scheduled_iso}")


def refresh_backfill_queue(live_records: list[dict[str, str]], cpa_ratio_cap: float = 0.20) -> None:
    """기존 공개 글 중 승인 직후 최우선 수익화할 상위 20% 백필 큐를 최신화."""
    try:
        plan = plan_backfill(live_records, cpa_ratio_cap=cpa_ratio_cap)
        out_path = Path("outputs/monetization_backfill_queue.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        top3 = ", ".join(p["title"][:28] for p in plan["priority_backfill_targets"][:3])
        log(
            f"[REVENUE-BACKFILL] 상위 {len(plan['priority_backfill_targets'])}/{plan['total_posts']}편 큐 갱신 완료 "
            f"(TOP 3: {top3})"
        )
    except Exception as err:
        log(f"[REVENUE-BACKFILL] 큐 갱신 생략(비치명): {err}")


def run():
    log("[START] Gemini Blog Autopub v2.1 — 1순위 수익 > 2순위 승인·광고(JSON-LD) > 3순위 발행 파이프라인 시작")
    with open("config/blogs.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    controller = PriorityController("config/priority_policy.json")
    cpa_cfg = load_cpa_config("config/cpa_campaigns.json")
    trip_id = cfg.get("trip_alliance_id", "10882341")
    blogger_service = None
    used_keywords_in_run: set[str] = set()

    for blog in cfg.get("blogs", []):
        if not blog.get("enabled") or blog.get("mode") in ("FROZEN", "DELEGATED_TO_GEMINI"):
            log(f"[SKIP] {blog['name']} (상태={blog.get('mode')}, enabled={blog.get('enabled')})")
            continue

        if blog["platform"] == "naver_draft":
            if not controller.should_run_github_naver_draft():
                log(f"[PRIORITY-SKIP] {blog['name']}: Gemini 08:50 직배송 전담(GitHub 중복 생성 차단)")
                continue
            log(f"[SKIP] {blog['name']}: 네이버 외부 제휴 0% 잠금 및 Gemini 직배송 일원화 정책 적용")
            continue

        if blog["platform"] == "blogger":
            daily_count = max(0, int(blog.get("daily_limit", 1)))
            if blog.get("mode") == "REVIEW":
                daily_count = min(daily_count, 1)

            if blogger_service is None:
                blogger_service = get_blogger_service()

            (
                existing_titles,
                today_count,
                occupied_hours,
                live_posts,
                raw_existing_titles,
                posts_this_week,
                live_records,
            ) = get_existing_blogger_state(blogger_service, blog["blog_id"])

            # 1순위 수익화 준비: 기존 공개 글 상위 20% 백필 큐 최신화
            cpa_cap = float(
                controller.blogger_policy.get("post_approval_monetization", {}).get("cpa_ratio_cap", 0.20)
            )
            refresh_backfill_queue(live_records, cpa_ratio_cap=cpa_cap)

            cluster_stats = count_topic_clusters(raw_existing_titles)
            log(
                f"[Blogger] 금주 발행={posts_this_week}편 | 금일={today_count}편 | "
                f"과밀 클러스터 상위={sorted(cluster_stats.items(), key=lambda x: -x[1])[:5]}"
            )

            daily_count = max(0, daily_count - today_count)
            for idx in range(daily_count):
                picked, decision = pick_priority_unused_topic(
                    controller=controller,
                    blog_cfg=blog,
                    existing_titles=existing_titles,
                    raw_existing_titles=raw_existing_titles,
                    used_keywords=used_keywords_in_run,
                    posts_this_week=posts_this_week,
                )
                if picked is None:
                    reason = decision.reason if decision else f"TOPICS {len(TOPICS)}개가 모두 발행되었거나 과밀 필터링됨"
                    log(f"[PRIORITY-GATE] {blog['name']} 발행 중단 -> {reason}")
                    break

                topic, keyword, label, img_query = picked
                used_keywords_in_run.add(keyword)
                existing_titles.add(normalize_title(topic))
                raw_existing_titles.append(topic)

                effective_mode = "APPROVED" if decision.enable_monetization else "REVIEW"
                log(
                    f"[TOPIC {idx + 1}/{daily_count}] {blog['name']} -> {topic} "
                    f"(키워드={keyword}, 모드={effective_mode}, 판정={decision.action})"
                )

                article = generate_article_json(topic, keyword, effective_mode, trip_id)
                if normalize_title(article["title"]) in existing_titles:
                    log("[Blogger] Duplicate generated title; no write")
                    continue
                existing_titles.add(normalize_title(article["title"]))
                raw_existing_titles.append(article["title"])

                body_html = markdown_to_styled_html(article["content_markdown"])
                figure_html, img_url = fetch_unsplash_image(img_query, article["title"])
                flow_steps = extract_steps_for_flow_card(article["content_markdown"])
                flow_card_html = render_step_flow_card("핵심 확인 순서 한눈에 보기", flow_steps) if flow_steps else ""
                internal_links_html = build_internal_links_html(live_posts, article["title"], count=3)

                # 1순위 수익화 엔진: 승인 완료(enable_monetization=True) 시에만 20% 상한 + FTC 고지 + rel="sponsored" 부착
                cpa_html = ""
                if decision.enable_monetization:
                    cpa_html = build_cpa_footer_box(
                        blog_key=blog["id"],
                        title=article["title"],
                        blog_cfg=blog,
                        cpa_cfg=cpa_cfg,
                        recent_posts_with_cpa=0,
                    )

                combined_html = figure_html + flow_card_html + body_html + internal_links_html + cpa_html

                qa = run_triple_qa(
                    article["title"],
                    combined_html,
                    effective_mode,
                    min_chars=max(1300, int(blog.get("min_chars", 1300))),
                    keyword=keyword,
                )
                if decision.enable_monetization:
                    banned_hits = check_banned_cpa_phrases(qa["html"], cpa_cfg)
                    if banned_hits:
                        qa = {
                            "ok": False,
                            "reason": f"BANNED_CPA_PHRASE:{','.join(banned_hits)}",
                            "html": qa["html"],
                            "draft": True,
                        }
                # 2026-04 Google 스팸 정책(뒤로가기 하이재킹) 차단 가드
                hijack_patterns = (
                    "history.pushstate",
                    "history.replacestate",
                    "window.onpopstate",
                    "location.replace(",
                )
                html_lower = (qa.get("html") or "").lower()
                hijack_hits = [pat for pat in hijack_patterns if pat in html_lower]
                if hijack_hits:
                    qa = {
                        "ok": False,
                        "reason": f"BACK_BUTTON_HIJACKING_PATTERN:{','.join(hijack_hits)}",
                        "html": qa["html"],
                        "draft": True,
                    }

                slot_index = today_count + idx
                scheduled_iso = (
                    compute_scheduled_iso_kst(slot_index)
                    if qa["ok"] and get_daily_slot_kst(slot_index)[0] not in occupied_hours
                    else ""
                )
                json_ld_html = build_json_ld_script(
                    title=article["title"],
                    description=article.get("meta_description", ""),
                    date_iso=scheduled_iso or datetime.datetime.now(KST).isoformat(),
                    blog_name=blog.get("name", "떠나볼 가이드"),
                    blog_url=blog.get("url", "https://genesislkh21.blogspot.com"),
                    image_url=img_url,
                    body_text=article["content_markdown"],
                )
                final_post_html = json_ld_html + qa["html"]
                log(
                    f"[QA] {blog['name']} -> {qa['reason']} "
                    f"(flow_card={'Y' if flow_card_html else 'N'}, json_ld=Y, cpa={'Y' if cpa_html else 'N'})"
                )
                immediate_live = not scheduled_iso and manual_morning_live(
                    slot_index,
                    datetime.datetime.now(KST),
                    occupied_hours,
                    qa["ok"],
                    os.getenv("GITHUB_EVENT_NAME"),
                )
                publish_blogger(
                    blogger_service,
                    blog,
                    article,
                    final_post_html,
                    label,
                    not qa["ok"],
                    scheduled_iso=scheduled_iso,
                    immediate_live=immediate_live,
                )
                posts_this_week += 1

    log("[DONE] Gemini Blog Autopub v2 파이프라인 정상 종료")


if __name__ == "__main__":
    run()