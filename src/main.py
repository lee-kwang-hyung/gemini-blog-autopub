import datetime
import hashlib
import hmac
import html as html_lib
import json
import os
import random
import re
import socket
import time
import urllib.parse
import markdown
import requests
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from qa_and_sanitizer import run_triple_qa

socket.setdefaulttimeout(60)
KST = datetime.timezone(datetime.timedelta(hours=9))

# [최우선 순위 큐 — 수익 1순위 + 애드센스 승인 통과용 고CPC 머니 키워드]
# pick_unused_topic()이 위에서부터 순서대로(1순위 -> 2순위 -> ...) 아직 미발행된 주제를 선택합니다.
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
    ("해외여행 로밍·eSIM·유심 요금제 비교와 듀얼심 데이터 로밍 폭탄 막는 설정법", "해외여행 eSIM 요금 비교", "여행준비", "city street map"),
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
]

# [네이버 전용 주제 풀 — 블로거(여행)와 100% 분리, 작성자 실무(OA/PC/네트워크/기관납품) + 두 아들 아빠 생활·금융]
# 형식: (주제 설명, 핵심 키워드, 추천 카테고리, 파일명 슬러그, Unsplash 2~3단어 검색어)
NAVER_TOPICS = [
    ("사무실 복합기 스캔 투 폴더(SMB) 공유 폴더 전송 오류 점검 순서와 Windows 설정 기준", "복합기 스캔 공유폴더", "OA·사무기기 실무", "copier-smb-scan-fix", "office printer desk"),
    ("Windows 11 네트워크 프린터 연결 오류(0x0000011b·0x00000709) 원인별 확인 순서", "네트워크 프린터 오류", "OA·사무기기 실무", "win11-printer-error", "computer office workspace"),
    ("학교·관공서 복합기 렌탈·납품 견적서 검토 시 월 기본매수·초과단가 비교 기준", "복합기 렌탈 견적 비교", "OA·사무기기 실무", "copier-rental-quote", "modern office copier"),
    ("사무실 프린터 인쇄 대기열 멈춤·스풀러(Spooler) 오류 3분 점검 순서", "프린터 스풀러 오류", "OA·사무기기 실무", "printer-spooler-fix", "office desk monitor"),
    ("복합기 토너·드럼 교체 주기 계산법과 정품·재생 소모품 유지비 비교", "복합기 토너 유지비", "OA·사무기기 실무", "toner-drum-cost", "office stationery desk"),
    ("기관·학교 용역·설치 납품 완료 후 검수조서·세금계산서 필수 서류 체크리스트", "기관 납품 검수 서류", "OA·사무기기 실무", "public-delivery-docs", "business document folder"),
    ("Windows 공유 폴더 액세스 거부 오류 해결: 자격 증명·암호 보호 공유 확인 순서", "윈도우 공유폴더 오류", "PC·네트워크 팁", "windows-shared-folder", "laptop network cable"),
    ("사무실 Wi-Fi는 되는데 유선 랜(이더넷)만 끊길 때 공유기·IP 충돌 확인 순서", "유선 랜 끊김 해결", "PC·네트워크 팁", "office-lan-fix", "network router cables"),
    ("복합기 흑백·컬러 출력 단가 차이와 사무실 기본 설정으로 인쇄비 줄이는 방법", "사무실 인쇄비 절감", "OA·사무기기 실무", "office-print-savings", "office paperwork desk"),
    ("노후 사무용 PC 업그레이드 판단 기준: SSD·RAM 증설 vs 신규 교체 비용 비교", "사무용 PC 업그레이드", "PC·네트워크 팁", "office-pc-upgrade", "desktop computer desk"),
    ("겨울철 가정용 보일러 외출 모드 vs 2~3도 낮추기 난방비 차이 확인 기준", "보일러 난방비 절약", "생활·절약 정보", "boiler-heating-cost", "cozy warm livingroom"),
    ("4인 가족 겨울 전기요금 누진제 구간 계산법과 전열기기 소비전력 비교표", "전기요금 누진제 계산", "생활·절약 정보", "electricity-tier-calc", "home electric meter"),
    ("연말정산 신용카드·체크카드 25% 공제 문턱 계산법과 맞벌이 몰아주기 기준", "연말정산 카드 공제", "생활금융·절약", "yearend-card-deduction", "calculator tax form"),
    ("초등·중등 자녀 교육비 연말정산 세액공제 항목과 학원비 공제 제외 기준 정리", "교육비 세액공제 기준", "생활금융·절약", "education-tax-credit", "student study desk"),
    ("겨울철 자동차 타이어 공기압 경고등(TPMS) 점등 시 적정 공기압 확인 순서", "타이어 공기압 경고등", "자동차·생활관리", "car-tpms-winter", "car wheel winter"),
    ("결로로 젖은 아파트 창틀 곰팡이 재발 막는 환기 시간과 실리콘 관리 순서", "아파트 창틀 결로", "생활·절약 정보", "window-condensation", "apartment window winter"),
    ("자동차세 1월 연납 할인율과 위택스 신청 기간·카드 무이자 납부 확인 기준", "자동차세 연납 할인", "생활금융·절약", "car-tax-prepay", "car keys notebook"),
    ("가정용 정수기·공기청정기 렌탈 vs 일시불 구매 3년 총비용 비교 기준", "렌탈 일시불 총비용", "생활금융·절약", "rental-vs-buy-cost", "modern kitchen home"),
    ("수원·화성 주말 가족 나들이 실내 공간 선택 시 주차·예약·비용 확인 체크리스트", "주말 실내 나들이 체크", "생활·절약 정보", "weekend-indoor-check", "museum gallery interior"),
    ("스마트폰 요금제 알뜰폰(MVNO) 이동 전 결합할인·위약금 손익분기점 계산법", "알뜰폰 결합할인 비교", "생활금융·절약", "mvno-plan-compare", "smartphone desk coffee"),
]

# 일일 다중 발행 시 Blogger 예약 게시 시각 슬롯 (KST 기준: 1편째 09:00, 2편째 18:00, 3편째 12:00, 4편째 15:00)
PUBLISH_HOUR_SLOTS_KST = [9, 18, 12, 15, 20]

# 네이버 전용 쿠팡 API 매핑 (물품 구매 의도가 명확한 주제에만 최대 2개 연결 — 블로거에는 절대 사용 금지)
NAVER_COUPANG_PRODUCT_MAP = {
    "보조배터리 기내 반입": "기내반입 보조배터리 10000mah",
    "인천공항 액체류 반입": "기내반입 화장품 소분용기 100ml",
    "위탁수하물 초과 요금": "여행용 캐리어 저울 디지털",
    "LCC 기내 수하물 규정": "기내용 캐리어 20인치 경량",
    "수하물 분실 보상": "여행용 네임택 캐리어 벨트",
    "해외여행자보험 청구 서류": "여권 케이스 방수 파우치",
    "해외여행 eSIM 요금 비교": "해외여행 멀티어댑터 고속충전",
}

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


def clean_naver_tags(tags: list[str], fallback_keyword: str = "") -> list[str]:
    """네이버 발행창·해시태그 인식 오류 방지: 공백·#·특수문자를 제거한 깔끔한 단일어 태그 5~8개 생성."""
    cleaned = []
    seen = set()
    raw_list = list(tags or [])
    if fallback_keyword:
        raw_list.insert(0, fallback_keyword)
    for item in raw_list:
        token = re.sub(r"[^가-힣A-Za-z0-9]", "", str(item or ""))
        if 2 <= len(token) <= 18 and token.lower() not in seen:
            seen.add(token.lower())
            cleaned.append(token)
        if len(cleaned) >= 8:
            break
    return cleaned


def compute_scheduled_iso_kst(slot_index: int) -> str:
    """오늘 KST 기준 지정 시각(예: 09:00, 18:00)이 미래라면 예약 게시 ISO 문자열 반환, 이미 지났으면 예약 불가('')."""
    now_kst = datetime.datetime.now(KST)
    hour = PUBLISH_HOUR_SLOTS_KST[slot_index % len(PUBLISH_HOUR_SLOTS_KST)]
    target = now_kst.replace(hour=hour, minute=0, second=0, microsecond=0)
    if target > now_kst + datetime.timedelta(minutes=2):
        return target.isoformat()
    return ""


def _coupang_hmac_header(method: str, path: str, query: str, access_key: str, secret_key: str) -> str:
    datetime_gmt = time.strftime("%y%m%d", time.gmtime()) + "T" + time.strftime("%H%M%S", time.gmtime()) + "Z"
    message = datetime_gmt + method + path + query
    signature = hmac.new(
        secret_key.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={datetime_gmt}, signature={signature}"


def fetch_naver_coupang_html(topic_keyword: str, limit: int = 2) -> str:
    """네이버 전용 쿠팡 파트너스 API 상품 카드(최대 2개, 최하단 배치 + 공정위 대가성 고지 포함)."""
    if os.getenv("NAVER_ENABLE_COUPANG", "false").strip().lower() != "true":
        log("[Naver-Coupang] NAVER_ENABLE_COUPANG=false (애드포스트 심사 기간 비활성화)")
        return ""
    search_kw = NAVER_COUPANG_PRODUCT_MAP.get(topic_keyword, "")
    if not search_kw:
        log(f"[Naver-Coupang] 비구매형 주제({topic_keyword}) -> 저품질 방지를 위해 쿠팡 카드 생략")
        return ""

    access_key = os.getenv("COUPANG_ACCESS_KEY", "").strip()
    secret_key = os.getenv("COUPANG_SECRET_KEY", "").strip()
    if not access_key or not secret_key:
        log("[Naver-Coupang] COUPANG_ACCESS_KEY/SECRET_KEY 미설정 -> 생략")
        return ""

    path = "/v2/providers/affiliate_open_api/apis/openapi/products/search"
    query = urllib.parse.urlencode({"keyword": search_kw, "limit": limit})
    url = f"https://api-gateway.coupang.com{path}?{query}"
    auth = _coupang_hmac_header("GET", path, query, access_key, secret_key)

    try:
        res = requests.get(
            url,
            headers={"Authorization": auth, "Content-Type": "application/json;charset=UTF-8"},
            timeout=15,
        )
        if res.status_code != 200:
            log(f"[Naver-Coupang] API 오류(HTTP {res.status_code}) -> 생략")
            return ""
        products = res.json().get("data", {}).get("productData", [])[:limit]
        if not products:
            return ""

        cards = []
        for p in products:
            name = html_lib.escape(str(p.get("productName", "")))
            price = int(p.get("productPrice", 0) or 0)
            link = html_lib.escape(str(p.get("productUrl", "")))
            img = html_lib.escape(str(p.get("productImage", "")))
            if not name or not link:
                continue
            cards.append(
                '<div style="display:flex;gap:12px;align-items:center;padding:12px;border:1px solid #e5e7eb;'
                'border-radius:8px;margin-bottom:10px;background:#fff;">'
                f'<img src="{img}" alt="{name}" style="width:76px;height:76px;object-fit:cover;border-radius:6px;flex-shrink:0;">'
                '<div style="flex:1;min-width:0;">'
                f'<div style="font-size:14px;font-weight:600;color:#111;margin-bottom:4px;">{name}</div>'
                f'<div style="font-size:14px;font-weight:700;color:#b91c1c;margin-bottom:6px;">{price:,}원</div>'
                f'<a href="{link}" target="_blank" rel="sponsored nofollow noopener noreferrer" '
                'style="display:inline-block;padding:6px 12px;background:#2563eb;color:#fff;font-size:12px;'
                'font-weight:600;border-radius:5px;text-decoration:none;">쿠팡에서 상세 확인하기 ↗</a>'
                "</div></div>"
            )
        if not cards:
            return ""
        log(f"[Naver-Coupang] 구매형 주제({topic_keyword}) 상품 카드 {len(cards)}건 생성 완료")
        return (
            '<div style="margin-top:24px;padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">'
            '<p style="margin:0 0 12px 0;font-size:12px;color:#64748b;">'
            "※ 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
            "</p>"
            + "".join(cards)
            + "</div>"
        )
    except Exception as err:
        log(f"[Naver-Coupang] 조회 예외 -> 생략: {err}")
        return ""


def build_prompt(topic: str, keyword: str, mode: str, trip_id: str, platform: str = "blogger", category: str = "") -> str:
    if platform == "naver_draft":
        return f"""당신은 네이버 블로그 실전 정보 글 작성자입니다.

[작성자 프로필]
- 두 아들을 키우는 45세 아빠이며 수원·화성 생활권에 익숙합니다.
- (주)신중앙씨앤씨에서 사무기기(OA) 납품·설치·렌탈·A/S 관련 실무를 다루며, 복합기·프린터·Windows PC·공유 폴더·네트워크 연결 문제와 학교·관공서·기관 납품 견적·설치·용역 서류 맥락을 이해합니다.
- 업무 글에는 현장에서 독자가 실제로 확인할 수 있는 증상, 확인 순서, 비용·시간 판단 기준을 담고, 생활 글에는 아이 둘을 키우는 부모가 시간과 비용을 따져 결정하는 관점을 자연스럽게 반영합니다.
- 매 글마다 직장이나 가족을 억지로 소개하지 마세요.
- 절대 제공되지 않은 방문 경험, 제품 구매, 고객 사례, 가족 일화를 지어내지 마세요.

주제: {topic}
핵심 키워드: {keyword}
추천 카테고리: {category or "생활·실무 정보"}

[1. 엄격한 출력 포맷 — 파싱용]
- 설명, 인사말, 마크다운 코드펜스(```json) 없이 오직 유효한 JSON 객체 1개만 출력하세요.
- JSON 키는 반드시 아래 4개로 고정합니다:
  1) "title": 문자열 (과장·낚시 없이 핵심 키워드 "{keyword}"를 자연스럽게 1회 포함한 차분한 실용 제목)
  2) "content_markdown": 문자열 (마크다운 본문)
  3) "meta_description": 문자열 (110~150자 핵심 요약)
  4) "tags": 문자열 배열 (띄어쓰기·특수문자·# 없는 깔끔한 네이버 발행창용 태그 정확히 7개)

[2. 집필·검수 기준]
- 차분한 문체로 쓰고 실용성은 냉정하게 판단하세요.
- 확인되지 않은 검색량·성과 수치, 과장 제목, AI 상투어("~에 대해 알아보겠습니다", "알아보겠습니다", "결론적으로", "요약하자면", "지금까지", "살펴보았습니다")를 절대 쓰지 마세요.
- 첫 문단에는 독자가 겪는 구체적 상황과 바로 확인할 행동을 담으세요.
- 순수 텍스트 기준 공백 포함 1,700자 이상으로 작성하고, 스마트폰에서 읽기 쉽게 문단을 짧게 나누세요.
- 반드시 포함할 구성:
  1) 소제목(##, ###) 3~4개
  2) 조건·비용·증상별 비교표(| 구분 | 확인 기준 | 판단·조치 |) 1개 이상
  3) 실전 체크리스트 불릿(-) 4~5개
  4) 자주 묻는 질문(FAQ) 2~3개
- 애드포스트 승인 준비 기간이므로 제휴·광고 링크, 쿠팡 파트너스, 트립닷컴, 광고 문구, HTML 주석(<!-- -->)을 절대 포함하지 마세요.
"""

    affiliate_rule = (
        "절대 쿠팡 파트너스, 트립닷컴, 광고 고지 문구, 외부 제휴 링크, HTML 주석(<!-- -->)을 포함하지 마세요."
        if mode != "APPROVED"
        else (
            f"글 하단에 트립닷컴 제휴 안내(Alliance ID: {trip_id})를 자연스럽게 1줄 포함할 수 있습니다. "
            "단, 과도한 광고 문구 도배는 금지합니다."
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
  1) "title": 문자열 (핵심 키워드 "{keyword}"를 정확히 1회 포함하고, 독자가 손실을 피하거나 비용·기준을 비교하려고 클릭하고 싶게 만드는 구체적 제목)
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
        "title": str(data["title"]).strip(),
        "content_markdown": str(data["content_markdown"]).strip(),
        "meta_description": str(data["meta_description"]).strip(),
        "tags": [str(t).strip() for t in data["tags"] if str(t).strip()],
    }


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
        log("[Unsplash] UNSPLASH_ACCESS_KEY 미설정 -> 이미지 없이 HTML 표·체크리스트 중심으로 진행")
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


def generate_article_json(topic: str, keyword: str, mode: str, trip_id: str, platform: str = "blogger", category: str = "") -> dict:
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=genai_types.HttpOptions(timeout=API_TIMEOUT_MS),
    )
    prompt = build_prompt(topic, keyword, mode, trip_id, platform=platform, category=category)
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
                parsed = parse_article_json(response.text or "")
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
    """Read the full admin inventory before any write; also collect LIVE (title, url) for internal linking."""
    titles, today_ids, occupied_hours, live_posts = set(), set(), set(), []
    today = datetime.datetime.now(KST).date()
    for status in ("LIVE", "SCHEDULED", "DRAFT"):
        token = None
        while True:
            res = service.posts().list(
                blogId=blog_id, status=status, view="ADMIN", maxResults=100,
                pageToken=token, fields="nextPageToken,items(id,title,url,published,updated)",
            ).execute()
            for item in res.get("items", []):
                raw_title = (item.get("title") or "").strip()
                titles.add(normalize_title(raw_title))
                if status == "LIVE" and raw_title and item.get("url"):
                    live_posts.append((raw_title, item["url"]))
                stamp = item.get("published") or (item.get("updated") if status == "DRAFT" else None)
                if not stamp or not item.get("id"):
                    raise ValueError("Blogger inventory missing post ID or date")
                local = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(KST)
                if local.date() == today:
                    today_ids.add(item["id"])
                    if status != "DRAFT":
                        occupied_hours.add(local.hour)
            token = res.get("nextPageToken")
            if not token:
                break
    return titles, len(today_ids), occupied_hours, live_posts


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


def pick_priority_unused_topic(existing_titles: set[str], used_keywords: set[str]):
    """최우선 순위(TOPICS 위에서 아래 순서)로 아직 발행되지 않은 주제를 선택."""
    for t in TOPICS:
        topic, keyword = t[0], t[1]
        if keyword in used_keywords:
            continue
        if normalize_title(topic) in existing_titles:
            continue
        if any(normalize_title(keyword) in et for et in existing_titles):
            continue
        return t
    return None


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
    return (
        event_name == "workflow_dispatch" and slot_index == 0 and qa_ok
        and 9 not in occupied_hours
        and now_kst >= now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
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
    allowed = blog.get("allowed_labels", [])
    labels = [default_label] if default_label in allowed else ["해외여행"]
    for tag in article.get("tags", []):
        if tag in allowed and tag not in labels:
            labels.append(tag)

    body = {
        "kind": "blogger#post",
        "blog": {"id": blog["blog_id"]},
        "title": article["title"],
        "content": html,
        "labels": labels[:4],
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
    # Blogger documents publishDate on posts.publish, not on posts.insert.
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


def has_today_naver_draft(output_dir: str) -> str:
    """당일 완성된 네이버 원고(naver-*-YYYYMMDD.html 또는 naver_post_YYYYMMDD_*.html)가 이미 있으면 경로 반환."""
    if not os.path.isdir(output_dir):
        return ""
    today = datetime.datetime.now(KST).strftime("%Y%m%d")
    for name in sorted(os.listdir(output_dir)):
        if name.endswith(f"-{today}.html") or name.startswith(f"naver_post_{today}_"):
            return os.path.join(output_dir, name)
    return ""


def pick_unused_naver_topic(output_dir: str):
    """outputs/naver/ 파일명 슬러그를 확인해 아직 생성하지 않은 네이버 전용 주제를 우선 선택."""
    existing_names = os.listdir(output_dir) if os.path.isdir(output_dir) else []
    for item in NAVER_TOPICS:
        slug = item[3]
        if not any(slug in fname for fname in existing_names):
            return item
    return random.choice(NAVER_TOPICS)


def save_naver_draft(
    output_dir: str,
    article: dict,
    body_html: str,
    figure_html: str,
    img_url: str = "",
    keyword: str = "",
    category: str = "생활·실무 정보",
    slug: str = "post",
    coupang_html: str = "",
):
    """네이버 블로그 납품 규격: UTF-8 단일 HTML (naver-주제-YYYYMMDD.html), 7버튼 상단 툴바,
    게시용 본문만 분리(#naver-body), 클립보드 차단 시 영역 자동 선택 폴백, 추천 카테고리 및 7개 쉼표 태그.
    """
    os.makedirs(output_dir, exist_ok=True)
    today = datetime.datetime.now(KST).strftime("%Y%m%d")
    safe_slug = re.sub(r"[^a-zA-Z0-9가-힣_-]", "-", slug).strip("-") or "post"
    path = os.path.join(output_dir, f"naver-{safe_slug}-{today}.html")

    safe_title = html_lib.escape(article["title"])
    safe_meta = html_lib.escape(article.get("meta_description", ""))
    safe_category = html_lib.escape(category or "생활·실무 정보")

    clean_tags = clean_naver_tags(article.get("tags", []), fallback_keyword=keyword)[:7]
    comma_tags = ",".join(clean_tags)
    safe_comma_tags = html_lib.escape(comma_tags)
    safe_img_url = html_lib.escape(img_url)
    open_img_btn = (
        f'<a class="btn-img" href="{safe_img_url}" target="_blank" rel="noopener noreferrer">대표 사진 원본 열기</a>'
        if img_url
        else '<button class="btn-img" onclick="showToast(\'대표 사진 URL이 없습니다.\')">대표 사진 원본 열기</button>'
    )
    coupang_section = f'<div id="naver-coupang" style="margin-top:20px;">{coupang_html}</div>' if coupang_html else ""

    page_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>[네이버 납품] {safe_title}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Malgun Gothic", sans-serif; margin: 0; background: #f6f8fa; color: #222; }}
  .toolbar {{ position: sticky; top: 0; z-index: 100; background: #111827; color: #fff; padding: 12px 16px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .toolbar button, .toolbar a, .toolbar label {{ border: none; border-radius: 6px; padding: 8px 12px; font-size: 13px; font-weight: 600; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; }}
  .btn-title {{ background: #2563eb; color: #fff; }}
  .btn-rich {{ background: #03c75a; color: #fff; }}
  .btn-plain {{ background: #059669; color: #fff; }}
  .btn-tags {{ background: #7c3aed; color: #fff; }}
  .btn-img {{ background: #0891b2; color: #fff; }}
  .btn-upload {{ background: #4b5563; color: #fff; }}
  .btn-naver {{ background: #f59e0b; color: #111; margin-left: auto; }}
  #toast {{ font-size: 13px; color: #a7f3d0; width: 100%; margin-top: 4px; }}
  .wrap {{ max-width: 780px; margin: 24px auto; background: #fff; padding: 28px; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.06); line-height: 1.8; }}
  .guide-panel {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 16px; margin-bottom: 20px; font-size: 14px; }}
  .guide-panel div {{ margin-bottom: 6px; }}
  .guide-panel code {{ background: #fff; border: 1px solid #cbd5e1; padding: 2px 6px; border-radius: 4px; color: #5b21b6; font-weight: 600; }}
  .title-preview {{ font-size: 24px; font-weight: 700; margin: 0 0 18px 0; padding-bottom: 12px; border-bottom: 2px solid #e2e8f0; }}
  #naver-body img {{ max-width: 100%; height: auto; border-radius: 8px; }}
</style>
</head>
<body>
<div class="toolbar">
  <button class="btn-title" onclick="copyPlainById('naver-title', '제목')">제목 복사</button>
  <button class="btn-rich" onclick="copyRichById('naver-body', '본문(사진·표)')">본문(사진·표) 복사</button>
  <button class="btn-plain" onclick="copyPlainById('naver-body', '본문 텍스트')">본문 텍스트 복사</button>
  <button class="btn-tags" onclick="copyPlainById('naver-tags-comma', '발행창용 태그')">발행창용 태그 복사</button>
  {open_img_btn}
  <label class="btn-upload">사진 불러오기<input type="file" accept="image/*" style="display:none" onchange="loadLocalPhoto(event)"></label>
  <a class="btn-naver" href="https://blog.naver.com/GoBlogWrite.naver" target="_blank" rel="noopener noreferrer">네이버 글쓰기 열기 ↗</a>
  <div id="toast"></div>
</div>
<div class="wrap">
  <div class="guide-panel">
    <div><strong>추천 카테고리:</strong> {safe_category}</div>
    <div><strong>검색 요약:</strong> {safe_meta}</div>
    <div><strong>발행창용 태그 7개(# 없이 쉼표 구분):</strong> <code id="naver-tags-comma">{safe_comma_tags}</code></div>
  </div>
  <h1 class="title-preview" id="naver-title">{safe_title}</h1>
  <!-- 복사용 본문 영역: 게시할 본문과 사진만 포함(제목·버튼·카테고리 안내 제외) -->
  <div id="naver-body">
    <div id="naver-cover-slot">{figure_html}</div>
    {body_html}
  </div>
  {coupang_section}
</div>
<script>
function showToast(msg) {{
  var el = document.getElementById('toast');
  el.textContent = msg;
  setTimeout(function() {{ if (el.textContent === msg) el.textContent = ''; }}, 3500);
}}
function selectNode(node) {{
  var range = document.createRange();
  range.selectNodeContents(node);
  var sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
}}
function copyPlainById(id, label) {{
  var node = document.getElementById(id);
  var text = node.innerText.trim();
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(text).then(function() {{
      showToast(label + ' 복사 완료! 네이버 에디터에 붙여넣기(Ctrl+V)하세요.');
    }}).catch(function() {{
      selectNode(node);
      showToast('클립보드 권한이 제한되어 ' + label + ' 영역을 선택했습니다. Ctrl+C로 복사하세요.');
    }});
  }} else {{
    selectNode(node);
    showToast('클립보드 권한이 제한되어 ' + label + ' 영역을 선택했습니다. Ctrl+C로 복사하세요.');
  }}
}}
function copyRichById(id, label) {{
  var node = document.getElementById(id);
  selectNode(node);
  try {{
    var ok = document.execCommand('copy');
    if (ok) {{
      window.getSelection().removeAllRanges();
      showToast(label + ' 복사 완료! 사진이 안 따라오면 [대표 사진 원본 열기] 또는 [사진 불러오기]로 첨부하세요.');
      return;
    }}
  }} catch (e) {{}}
  showToast('자동 복사가 제한되어 ' + label + ' 영역을 선택했습니다. Ctrl+C로 복사하세요.');
}}
function loadLocalPhoto(evt) {{
  var file = evt.target.files && evt.target.files[0];
  if (!file) return;
  var reader = new FileReader();
  reader.onload = function(e) {{
    var slot = document.getElementById('naver-cover-slot');
    slot.innerHTML = '<figure style="margin:0 0 20px 0;"><img src="' + e.target.result + '" alt="대표 사진" style="width:100%;height:auto;border-radius:8px;display:block;"></figure>';
    showToast('로컬 대표 사진을 본문 상단에 불러왔습니다.');
  }};
  reader.readAsDataURL(file);
}}
</script>
</body>
</html>
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(page_html)
    log(
        f"[Naver] 7버튼 납품 HTML 저장 완료: {path} "
        f"(카테고리={category}, 태그 {len(clean_tags)}개={comma_tags}, 대표사진={'Y' if img_url else 'N'})"
    )


def run():
    log("[START] Gemini Blog Autopub 매일 09:00 KST 예약 게시 파이프라인 시작")
    with open("config/blogs.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    trip_id = cfg.get("trip_alliance_id", "10882341")
    blogger_service = None
    used_keywords_in_run = set()

    for blog in cfg.get("blogs", []):
        if not blog.get("enabled") or blog.get("mode") == "FROZEN":
            log(f"[SKIP] {blog['name']} (동결 상태)")
            continue

        # REVIEW 모드 블로거는 안전 상한(일 최대 2편) 유지, config/blogs.json의 daily_limit 반영
        daily_count = max(0, int(blog.get("daily_limit", 1)))
        if blog["platform"] == "blogger" and blog.get("mode") == "REVIEW":
            daily_count = min(daily_count, 1)

        if blog["platform"] == "blogger":
            if blogger_service is None:
                blogger_service = get_blogger_service()
            existing_titles, today_count, occupied_hours, live_posts = get_existing_blogger_state(blogger_service, blog["blog_id"])
            daily_count = max(0, daily_count - today_count)
            log(f"[Blogger] Today: {today_count} existing; {daily_count} remaining")

            for idx in range(daily_count):
                picked = pick_priority_unused_topic(existing_titles, used_keywords_in_run)
                if picked is None:
                    log(f"[SKIP] {blog['name']}: TOPICS 24개가 모두 발행되었습니다. 고CPC 주제를 추가해 주세요.")
                    break
                topic, keyword, label, img_query = picked
                used_keywords_in_run.add(keyword)
                existing_titles.add(normalize_title(topic))

                log(f"[TOPIC {idx + 1}/{daily_count}] {blog['name']} -> {topic} (키워드: {keyword})")
                article = generate_article_json(topic, keyword, blog["mode"], trip_id, platform="blogger")
                if normalize_title(article["title"]) in existing_titles:
                    log("[Blogger] Duplicate generated title; no write")
                    continue
                existing_titles.add(normalize_title(article["title"]))
                body_html = markdown_to_styled_html(article["content_markdown"])
                figure_html, _ = fetch_unsplash_image(img_query, article["title"])
                internal_links_html = build_internal_links_html(live_posts, article["title"], count=3)
                combined_html = figure_html + body_html + internal_links_html

                qa = run_triple_qa(
                    article["title"],
                    combined_html,
                    blog["mode"],
                    min_chars=max(1300, int(blog.get("min_chars", 1300))) if blog["mode"] == "REVIEW" else blog.get("min_chars", 1300),
                    keyword=keyword,
                )
                log(f"[QA] {blog['name']} -> {qa['reason']}")
                slot_index = today_count + idx
                scheduled_iso = (
                    compute_scheduled_iso_kst(slot_index)
                    if qa["ok"] and PUBLISH_HOUR_SLOTS_KST[slot_index % len(PUBLISH_HOUR_SLOTS_KST)] not in occupied_hours
                    else ""
                )
                immediate_live = not scheduled_iso and manual_morning_live(
                    slot_index, datetime.datetime.now(KST), occupied_hours,
                    qa["ok"], os.getenv("GITHUB_EVENT_NAME"),
                )
                publish_blogger(
                    blogger_service,
                    blog,
                    article,
                    qa["html"],
                    label,
                    not qa["ok"],
                    scheduled_iso=scheduled_iso,
                    immediate_live=immediate_live,
                )

        elif blog["platform"] == "naver_draft":
            output_dir = blog.get("output_dir", "outputs/naver")
            existing_today = has_today_naver_draft(output_dir)
            if existing_today:
                log(f"[Naver] 당일 완성 원고 재사용(중복 생성 생략): {existing_today}")
                continue

            topic, keyword, category, slug, img_query = pick_unused_naver_topic(output_dir)
            log(f"[TOPIC 1/1] {blog['name']} -> {topic} (키워드: {keyword}, 카테고리: {category})")
            article = generate_article_json(
                topic, keyword, "REVIEW", trip_id, platform="naver_draft", category=category
            )
            body_html = markdown_to_styled_html(article["content_markdown"])
            figure_html, img_url = fetch_unsplash_image(img_query, article["title"])
            qa = run_triple_qa(
                article["title"],
                body_html,
                "REVIEW",
                min_chars=max(1700, int(blog.get("min_chars", 1700))),
                keyword=keyword,
            )
            coupang_html = fetch_naver_coupang_html(keyword, limit=2)
            save_naver_draft(
                output_dir,
                article,
                qa["html"],
                figure_html,
                img_url=img_url,
                keyword=keyword,
                category=category,
                slug=slug,
                coupang_html=coupang_html,
            )

    log("[DONE] 매일 09:00 KST 파이프라인 정상 종료")


if __name__ == "__main__":
    run()