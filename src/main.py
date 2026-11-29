import datetime
import json
import os
import random
import re
import socket
import time
import requests
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from qa_and_sanitizer import run_triple_qa

socket.setdefaulttimeout(60)

# '떠나볼 가이드' 전용 실용 여행·공항 주제 풀 (중복 발행 방지용 24개)
TOPICS = [
    ("인천공항 액체류 반입 규정 및 기내 수하물 통과 기준", "공항규정", "airport security luggage"),
    ("해외여행 보조배터리 기내 반입 용량 계산법 및 주의사항", "여행준비", "power bank airplane travel"),
    ("국제선 수하물 분실 시 공항에서 바로 처리하는 보상 절차", "항공권", "airport baggage claim"),
    ("일본 입국 심사 비짓재팬웹 등록 절차와 필수 준비물", "해외여행", "japan airport travel"),
    ("항공권 이름 철자 오류 발견 시 항공사별 변경 기준 정리", "항공권", "flight ticket passport"),
    ("인천공항 출국장 혼잡도 미리 확인하고 대기 시간 줄이는 방법", "공항규정", "airport departure terminal"),
    ("해외여행 상비약·처방약 기내 반입 기준과 영문 처방전 준비법", "여행준비", "travel medicine passport"),
    ("국제선 위탁수하물 초과 요금 줄이는 사전 구매·무게 배분 기준", "항공권", "suitcase airport check in"),
    ("해외공항 환승 시 최소 연결 시간(MCT)과 수하물 자동 연결 확인법", "항공권", "airport transit flight board"),
    ("여권 유효기간 6개월 미만일 때 입국 거절되는 국가와 긴급 여권 발급 절차", "여행준비", "passport airport gate"),
    ("해외여행 멀티어댑터·변압기 차이점과 국가별 전압 확인 기준", "여행준비", "travel power adapter hotel"),
    ("국제선 항공편 지연·결항 시 항공사 보상 기준과 현지 대응 순서", "항공권", "airport flight delay"),
    ("해외 결제 카드 수수료 줄이는 현지 통화 결제(DCC 차단) 설정법", "해외여행", "credit card travel cafe"),
    ("인천공항 장기주차장 예약 방법과 터미널별 셔틀버스 이동 시간 정리", "공항규정", "airport parking terminal"),
    ("해외여행 로밍·eSIM·유심 장단점 비교와 듀얼심 데이터 설정법", "여행준비", "smartphone map travel"),
    ("기내 반입 금지 품목 중 자주 헷갈리는 화장품·전자기기·식품 정리", "공항규정", "carry on bag airplane"),
    ("해외 렌터카 픽업 전 국제운전면허증·신용카드 보증금 필수 확인 사항", "해외여행", "rental car road trip"),
    ("항공권 왕복 중 가는 편 노쇼(No-Show) 시 돌아오는 편 자동 취소 규정", "항공권", "airplane window wing"),
    ("해외여행자보험 휴대품 파손·도난 청구 시 현지에서 챙겨야 할 서류", "여행준비", "travel insurance luggage"),
    ("면세점 구매 한도와 한국 입국 시 자진신고 감면 혜택 계산 기준", "공항규정", "duty free airport shop"),
    ("유럽 솅겐 협정 90일 체류 계산법과 입국 심사 준비 서류 정리", "해외여행", "europe train station travel"),
    ("저비용항공사(LCC) 기내 수하물 크기·무게 규정과 추가 요금 피하는 법", "항공권", "cabin luggage airplane"),
    ("해외호텔 체크인 시 디포짓(보증금) 결제 취소 기간과 체크카드 주의사항", "해외여행", "hotel lobby check in"),
    ("동남아 우기 여행 시 항공편 변동 대비와 방수·전기 안전 체크리스트", "해외여행", "tropical rain travel"),
]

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


def fetch_unsplash_image_html(query: str, alt_text: str) -> str:
    """Unsplash API(무료 50회/시간, 핫링크 공식 허용)로 대표 이미지 1장과 출처 캡션을 생성.
    UNSPLASH_ACCESS_KEY가 설정되지 않았으면 빈 문자열을 반환해 텍스트·HTML 표 중심 본문으로 안전하게 진행.
    """
    access_key = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    if not access_key:
        log("[Unsplash] UNSPLASH_ACCESS_KEY 미설정 -> 이미지 없이 HTML 표·체크리스트 중심으로 진행")
        return ""
    try:
        res = requests.get(
            "https://api.unsplash.com/search/photos",
            headers={
                "Authorization": f"Client-ID {access_key}",
                "Accept-Version": "v1",
            },
            params={"query": query, "per_page": 5, "orientation": "landscape"},
            timeout=15,
        )
        if res.status_code != 200:
            log(f"[Unsplash] 조회 실패(HTTP {res.status_code}) -> 이미지 생략")
            return ""
        results = res.json().get("results", [])
        if not results:
            return ""
        chosen = random.choice(results)
        img_url = chosen.get("urls", {}).get("regular", "")
        user = chosen.get("user", {})
        author_name = user.get("name", "Unsplash")
        author_link = user.get("links", {}).get("html", "https://unsplash.com")
        if not img_url:
            return ""
        utm = "?utm_source=travel_guide_blog&utm_medium=referral"
        return (
            '<figure style="margin:0 0 20px 0;">'
            f'<img src="{img_url}" alt="{alt_text}" style="width:100%;height:auto;border-radius:8px;">'
            '<figcaption style="font-size:12px;color:#666;margin-top:6px;">'
            f'Photo by <a href="{author_link}{utm}" target="_blank" rel="noopener noreferrer">{author_name}</a> '
            f'on <a href="https://unsplash.com{utm}" target="_blank" rel="noopener noreferrer">Unsplash</a>'
            "</figcaption></figure>\n"
        )
    except Exception as err:
        log(f"[Unsplash] 이미지 조회 예외 -> 생략: {err}")
        return ""


def generate_article(topic: str, mode: str, trip_id: str) -> str:
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=genai_types.HttpOptions(timeout=API_TIMEOUT_MS),
    )
    affiliate_rule = (
        "절대 쿠팡 파트너스, 트립닷컴, 광고 고지 문구, 외부 제휴 링크, HTML 주석(<!-- -->)을 포함하지 마세요."
        if mode != "APPROVED"
        else f"글 하단에 트립닷컴 제휴 안내(Alliance ID: {trip_id})를 자연스럽게 1줄 포함할 수 있습니다."
    )
    prompt = f"""
당신은 '떠나볼 가이드'의 실용 여행 정보 에디터입니다.
주제: {topic}

작성 규칙:
1. 순수 텍스트 기준 공백 포함 1,600자 이상으로 구체적인 수치, 예외 규정, 실제 공항·현지 대응 순서를 포함해 작성하세요.
2. HTML 본문(<p>, <h2>, <h3>, <ul>, <li>, <table>, <thead>, <tbody>, <tr>, <th>, <td>, <div>)만 출력하고 ```html 코드펜스는 쓰지 마세요.
3. 사진이 없어도 한눈에 읽히도록 반드시 아래 두 요소를 본문에 포함하세요:
   - 핵심 기준을 정리한 깔끔한 HTML 요약표(<table>, border-collapse:collapse, 헤더 배경 #f4f6f8, 셀 padding:8px, 테두리 1px solid #ddd)
   - 글 하단의 '출발 전 최종 체크리스트' 박스(<div style="background:#f8fafc;border:1px solid #dbe4ee;border-radius:8px;padding:16px;margin-top:20px;"> 안에 <ul> 체크 항목 4~5개)
4. {affiliate_rule}
"""
    last_err = None
    for model_name in MODEL_CANDIDATES:
        for attempt in range(1, RETRIES_PER_MODEL + 1):
            try:
                log(f"[Gemini] 모델 호출 시작: {model_name} (시도 {attempt}/{RETRIES_PER_MODEL})")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                html = (response.text or "").strip()
                html = re.sub(r"^```html\s*|```$", "", html, flags=re.IGNORECASE).strip()
                if html:
                    log(f"[Gemini] 생성 완료: {model_name} (길이 {len(html)}자)")
                    return html
                raise RuntimeError(f"Empty response from {model_name}")
            except (genai_errors.ServerError, genai_errors.APIError, Exception) as err:
                last_err = err
                log(f"[Gemini] {model_name} 실패 ({attempt}/{RETRIES_PER_MODEL}): {err}")
                if attempt < RETRIES_PER_MODEL:
                    time.sleep(RETRY_DELAY_SECONDS)
    raise RuntimeError(f"모든 Gemini 모델 호출 실패: {last_err}")


def get_blogger_service():
    creds_info = json.loads(os.environ["BLOGGER_CREDENTIALS_JSON"])
    creds = Credentials.from_authorized_user_info(
        creds_info, scopes=["https://www.googleapis.com/auth/blogger"]
    )
    return build("blogger", "v3", credentials=creds, cache_discovery=False)


def get_existing_blogger_titles(service, blog_id: str) -> set[str]:
    """공개(live) 및 초안(draft) 게시물 제목을 조회해 중복 발행을 차단."""
    titles = set()
    for status in ("live", "draft"):
        try:
            req = service.posts().list(
                blogId=blog_id,
                status=status,
                maxResults=100,
                fields="items(title)",
            )
            res = req.execute()
            for item in res.get("items", []):
                titles.add(normalize_title(item.get("title", "")))
        except Exception as err:
            log(f"[Blogger] 기존 {status} 제목 조회 경고: {err}")
    log(f"[Blogger] 중복 체크용 기존 제목 {len(titles)}건 확인")
    return titles


def pick_unused_topic(existing_titles: set[str]):
    available = [t for t in TOPICS if normalize_title(t[0]) not in existing_titles]
    if not available:
        return None
    return random.choice(available)


def publish_blogger(service, blog: dict, title: str, html: str, label: str, is_draft: bool):
    log(f"[Blogger] 발행 요청 시작: {blog['name']} (draft={is_draft})")
    body = {
        "kind": "blogger#post",
        "blog": {"id": blog["blog_id"]},
        "title": title,
        "content": html,
        "labels": [label] if label in blog.get("allowed_labels", []) else ["해외여행"],
    }
    res = service.posts().insert(blogId=blog["blog_id"], body=body, isDraft=is_draft).execute()
    log(f"[Blogger] 발행 완료 | draft={is_draft} | url={res.get('url', 'DRAFT')}")


def save_naver_draft(output_dir: str, title: str, html: str, figure_html: str):
    os.makedirs(output_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(output_dir, f"naver_post_{ts}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"<h1>{title}</h1>\n{figure_html}{html}")
    log(f"[Naver] 10초 복붙용 HTML 저장 완료: {path}")


def run():
    log("[START] Gemini Blog Autopub 파이프라인 시작")
    with open("config/blogs.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    trip_id = cfg.get("trip_alliance_id", "10882341")
    blogger_service = None

    for blog in cfg.get("blogs", []):
        if not blog.get("enabled") or blog.get("mode") == "FROZEN":
            log(f"[SKIP] {blog['name']} (동결 상태)")
            continue

        if blog["platform"] == "blogger":
            if blogger_service is None:
                blogger_service = get_blogger_service()
            existing_titles = get_existing_blogger_titles(blogger_service, blog["blog_id"])
            picked = pick_unused_topic(existing_titles)
            if picked is None:
                log(f"[SKIP] {blog['name']}: TOPICS 24개가 모두 이미 발행되었습니다. 새 주제를 추가해 주세요.")
                continue
            topic, label, img_query = picked
        else:
            topic, label, img_query = random.choice(TOPICS)

        log(f"[TOPIC] {blog['name']} -> {topic}")
        raw_html = generate_article(topic, blog["mode"], trip_id)
        figure_html = fetch_unsplash_image_html(img_query, topic)

        if blog["platform"] == "blogger":
            combined_html = figure_html + raw_html
            qa = run_triple_qa(topic, combined_html, blog["mode"], blog.get("min_chars", 1300))
            log(f"[QA] {blog['name']} -> {qa['reason']}")
            publish_blogger(blogger_service, blog, topic, qa["html"], label, qa["draft"])
        elif blog["platform"] == "naver_draft":
            qa = run_triple_qa(topic, raw_html, "REVIEW", blog.get("min_chars", 1200))
            save_naver_draft(blog.get("output_dir", "outputs/naver"), topic, qa["html"], figure_html)

    log("[DONE] 파이프라인 정상 종료")


if __name__ == "__main__":
    run()