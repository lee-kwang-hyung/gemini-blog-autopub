import datetime
from zoneinfo import ZoneInfo
from html import escape
import json
import os
import random
import re
import socket
import time
import markdown
import requests
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from qa_and_sanitizer import run_triple_qa

socket.setdefaulttimeout(60)

# (주제 설명, 핵심 키워드, 카테고리 라벨, Unsplash 영문 검색어) — 24개 중복 방지 풀
TOPICS = [
    ("인천공항 액체류 반입 규정 및 기내 수하물 통과 기준", "인천공항 액체류 반입", "공항규정", "airport security luggage"),
    ("해외여행 보조배터리 기내 반입 용량 계산법 및 주의사항", "보조배터리 기내 반입", "여행준비", "power bank airplane travel"),
    ("국제선 수하물 분실 시 공항에서 바로 처리하는 보상 절차", "수하물 분실 보상", "항공권", "airport baggage claim"),
    ("일본 입국 심사 비짓재팬웹 등록 절차와 필수 준비물", "비짓재팬웹 등록", "해외여행", "japan airport travel"),
    ("항공권 이름 철자 오류 발견 시 항공사별 변경 기준 정리", "항공권 이름 변경", "항공권", "flight ticket passport"),
    ("인천공항 출국장 혼잡도 미리 확인하고 대기 시간 줄이는 방법", "인천공항 출국장 혼잡도", "공항규정", "airport departure terminal"),
    ("해외여행 상비약·처방약 기내 반입 기준과 영문 처방전 준비법", "해외여행 처방약 반입", "여행준비", "travel medicine passport"),
    ("국제선 위탁수하물 초과 요금 줄이는 사전 구매·무게 배분 기준", "위탁수하물 초과 요금", "항공권", "suitcase airport check in"),
    ("해외공항 환승 시 최소 연결 시간(MCT)과 수하물 자동 연결 확인법", "해외공항 환승 수하물", "항공권", "airport transit flight board"),
    ("여권 유효기간 6개월 미만일 때 입국 거절되는 국가와 긴급 여권 발급 절차", "여권 유효기간 6개월", "여행준비", "passport airport gate"),
    ("해외여행 멀티어댑터·변압기 차이점과 국가별 전압 확인 기준", "해외여행 멀티어댑터", "여행준비", "travel power adapter hotel"),
    ("국제선 항공편 지연·결항 시 항공사 보상 기준과 현지 대응 순서", "항공편 지연 보상", "항공권", "airport flight delay"),
    ("해외 결제 카드 수수료 줄이는 현지 통화 결제(DCC 차단) 설정법", "해외 결제 DCC 차단", "해외여행", "credit card travel cafe"),
    ("인천공항 장기주차장 예약 방법과 터미널별 셔틀버스 이동 시간 정리", "인천공항 장기주차장 예약", "공항규정", "airport parking terminal"),
    ("해외여행 로밍·eSIM·유심 장단점 비교와 듀얼심 데이터 설정법", "해외여행 eSIM 설정", "여행준비", "smartphone map travel"),
    ("기내 반입 금지 품목 중 자주 헷갈리는 화장품·전자기기·식품 정리", "기내 반입 금지 품목", "공항규정", "carry on bag airplane"),
    ("해외 렌터카 픽업 전 국제운전면허증·신용카드 보증금 필수 확인 사항", "해외 렌터카 보증금", "해외여행", "rental car road trip"),
    ("항공권 왕복 중 가는 편 노쇼(No-Show) 시 돌아오는 편 자동 취소 규정", "항공권 노쇼 취소", "항공권", "airplane window wing"),
    ("해외여행자보험 휴대품 파손·도난 청구 시 현지에서 챙겨야 할 서류", "해외여행자보험 청구 서류", "여행준비", "travel insurance luggage"),
    ("면세점 구매 한도와 한국 입국 시 자진신고 감면 혜택 계산 기준", "면세점 자진신고 감면", "공항규정", "duty free airport shop"),
    ("유럽 솅겐 협정 90일 체류 계산법과 입국 심사 준비 서류 정리", "솅겐 협정 90일", "해외여행", "europe train station travel"),
    ("저비용항공사(LCC) 기내 수하물 크기·무게 규정과 추가 요금 피하는 법", "LCC 기내 수하물 규정", "항공권", "cabin luggage airplane"),
    ("해외호텔 체크인 시 디포짓(보증금) 결제 취소 기간과 체크카드 주의사항", "해외호텔 디포짓 취소", "해외여행", "hotel lobby check in"),
    ("동남아 우기 여행 시 항공편 변동 대비와 방수·전기 안전 체크리스트", "동남아 우기 여행 준비", "해외여행", "tropical rain travel"),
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


def build_prompt(topic: str, keyword: str, mode: str, trip_id: str) -> str:
    affiliate_rule = (
        "절대 쿠팡 파트너스, 트립닷컴, 광고 고지 문구, 외부 제휴 링크, HTML 주석(<!-- -->)을 포함하지 마세요."
        if mode != "APPROVED"
        else f"글 하단에 트립닷컴 제휴 안내(Alliance ID: {trip_id})를 자연스럽게 1줄 포함할 수 있습니다."
    )
    return f"""당신은 여행 정보 블로그 '떠나볼 가이드'의 실무 에디터입니다.
아래 주제와 핵심 키워드로 독자가 출발 전 바로 써먹을 수 있는 실전 가이드 글을 작성하세요.

주제: {topic}
핵심 키워드: {keyword}

[1. 엄격한 출력 포맷 — 파싱용]
- 설명, 인사말, 마크다운 코드펜스(```json) 없이 오직 유효한 JSON 객체 1개만 출력하세요.
- JSON 키는 반드시 아래 4개로 고정합니다:
  1) "title": 문자열 (핵심 키워드 "{keyword}"를 정확히 1회 자연스럽게 포함한 실용형 제목)
  2) "content_markdown": 문자열 (마크다운 본문)
  3) "meta_description": 문자열 (검색 스니펫용 110~150자 핵심 요약)
  4) "tags": 문자열 배열 (관련 태그 3~5개)

[2. SEO 및 애드센스 저품질 필터링 회피 규칙]
- 아래 전형적인 AI 상투어를 절대 사용하지 마세요:
  "~에 대해 알아보겠습니다", "알아보겠습니다", "결론적으로", "요약하자면", "지금까지", "살펴보았습니다", "살펴보겠습니다"
- 첫 문단은 인사말이나 배경 설명을 빼고, 독자가 공항·현지에서 실제로 겪는 구체적인 문제 상황이나 핵심 규정·수치로 바로 시작하세요.
- 핵심 키워드 "{keyword}"는 title에 1회, content_markdown 전체에 문맥상 자연스럽게 3~5회 포함하세요(기계적 반복 금지).
- 40자 단문 제한을 두지 말고, 소제목(##, ###), 마크다운 비교/규정 표(| 항목 | 기준 |), 불릿 리스트(-)를 활용해 모바일 가독성과 정보 밀도를 높이세요.
- content_markdown은 순수 텍스트 기준 공백 포함 최소 1,600자 이상으로 구체적인 수치, 예외 규정, 하단 '출발 전 체크리스트'를 포함해 작성하세요.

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
        '<table style="width:100%;border-collapse:collapse;margin:16px 0;font-size:15px;">',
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


def fetch_unsplash_image_html(query: str, alt_text: str) -> str:
    """Unsplash API에서 고해상도(가로 1200px 이상) 실사 사진만 선별하고,
    정책 필수 출처 링크를 한국어·연회색(11px)·우측 정렬로 깔끔하게 삽입.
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
            params={
                "query": query,
                "per_page": 10,
                "orientation": "landscape",
                "content_filter": "high",
                "order_by": "relevant",
            },
            timeout=15,
        )
        if res.status_code != 200:
            log(f"[Unsplash] 조회 실패(HTTP {res.status_code}) -> 이미지 생략")
            return ""
        results = res.json().get("results", [])
        qualified = [
            p
            for p in results
            if (p.get("width", 0) >= 1200 and p.get("width", 0) > p.get("height", 0))
            and p.get("urls", {}).get("regular")
        ]
        pool = qualified[:3]
        if not pool:
            return ""
        chosen = random.choice(pool)
        img_url = chosen.get("urls", {}).get("regular", "")
        user = chosen.get("user", {})
        author_name = user.get("name", "Unsplash")
        author_link = user.get("links", {}).get("html", "https://unsplash.com")
        if not img_url:
            return ""
        utm = "?utm_source=travel_guide_blog&utm_medium=referral"
        return (
            '<figure style="margin:0 0 20px 0;">'
            f'<img src="{escape(img_url, quote=True)}" alt="{escape(alt_text, quote=True)}" loading="lazy" '
            'style="width:100%;height:auto;border-radius:8px;object-fit:cover;">'
            '<figcaption style="font-size:11px;color:#888888;text-align:right;margin-top:4px;line-height:1.4;">'
            f'사진: <a href="{escape(author_link + utm, quote=True)}" target="_blank" rel="noopener noreferrer" '
            f'style="color:#888888;text-decoration:none;">{escape(author_name)}</a> / '
            f'<a href="https://unsplash.com{utm}" target="_blank" rel="noopener noreferrer" '
            'style="color:#888888;text-decoration:none;">Unsplash</a>'
            "</figcaption></figure>\n"
        )
    except Exception as err:
        log(f"[Unsplash] 이미지 조회 예외 -> 생략: {err}")
        return ""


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


def get_existing_blogger_inventory(service, blog_id: str):
    tz = ZoneInfo("Asia/Seoul")
    today = datetime.datetime.now(tz).date()
    titles, today_ids, tokens = set(), set(), set()
    token = None
    while True:
        res = service.posts().list(
            blogId=blog_id, status=["LIVE", "DRAFT", "SCHEDULED"], view="ADMIN",
            fetchBodies=False, maxResults=100, pageToken=token,
            fields="nextPageToken,items(id,title,status,published)",
        ).execute(num_retries=0)
        for p in res.get("items", []):
            titles.add(normalize_title(p["title"]))
            if p["status"] in ("LIVE", "SCHEDULED"):
                stamp = datetime.datetime.fromisoformat(p["published"].replace("Z", "+00:00"))
                if stamp.tzinfo is None:
                    raise ValueError("Publication timezone unavailable")
                if stamp.astimezone(tz).date() == today:
                    today_ids.add(p["id"])
        token = res.get("nextPageToken")
        if not token:
            return titles, len(today_ids)
        if token in tokens:
            raise ValueError("Repeated Blogger page token")
        tokens.add(token)


def pick_unused_topic(existing_titles: set[str]):
    available = [
        t
        for t in TOPICS
        if normalize_title(t[0]) not in existing_titles
        and not any(normalize_title(t[1]) in et for et in existing_titles)
    ]
    if not available:
        return None
    return random.choice(available)


def publish_blogger(service, blog: dict, article: dict, html: str, default_label: str, is_draft: bool):
    allowed = blog.get("allowed_labels", [])
    labels = [default_label] if default_label in allowed else ["해외여행"]
    for tag in article.get("tags", []):
        if tag in allowed and tag not in labels:
            labels.append(tag)

    log(f"[Blogger] 발행 요청 시작: {blog['name']} (draft={is_draft}, labels={labels})")
    body = {
        "kind": "blogger#post",
        "blog": {"id": blog["blog_id"]},
        "title": article["title"],
        "content": html,
        "labels": labels[:4],
    }
    res = service.posts().insert(blogId=blog["blog_id"], body=body, isDraft=is_draft).execute()
    log(f"[Blogger] 발행 완료 | draft={is_draft} | url={res.get('url', 'DRAFT')}")


def save_naver_draft(output_dir: str, article: dict, html: str, figure_html: str):
    os.makedirs(output_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(output_dir, f"naver_post_{ts}.html")
    tags_line = " ".join(f"#{t.lstrip('#')}" for t in article.get("tags", []))
    meta = article.get("meta_description", "")
    with open(path, "w", encoding="utf-8") as f:
        f.write(
            f"<h1>{article['title']}</h1>\n"
            f"<p><strong>요약:</strong> {meta}</p>\n"
            f"{figure_html}{html}\n"
            f"<p>{tags_line}</p>\n"
        )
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
            if (str(blog["blog_id"]), blog["mode"]) != ("2592561701693494703", "REVIEW"):
                continue
            try:
                if blogger_service is None:
                    blogger_service = get_blogger_service()
                existing_titles, today_count = get_existing_blogger_inventory(blogger_service, blog["blog_id"])
                if today_count >= min(2, int(blog.get("daily_limit", 2))):
                    log("[SKIP] Blogger KST daily limit")
                    continue
            except Exception:
                log("[SKIP] Blogger inventory unverified; no write")
                continue
            picked = pick_unused_topic(existing_titles)
            if picked is None:
                log(f"[SKIP] {blog['name']}: TOPICS 24개가 모두 이미 발행되었습니다. 새 주제를 추가해 주세요.")
                continue
            topic, keyword, label, img_query = picked
        else:
            topic, keyword, label, img_query = random.choice(TOPICS)

        log(f"[TOPIC] {blog['name']} -> {topic} (키워드: {keyword})")
        article = generate_article_json(topic, keyword, blog["mode"], trip_id)
        body_html = markdown_to_styled_html(article["content_markdown"])
        figure_html = fetch_unsplash_image_html(img_query, article["title"])

        if blog["platform"] == "blogger":
            combined_html = figure_html + body_html
            qa = run_triple_qa(
                article["title"],
                combined_html,
                blog["mode"],
                min_chars=blog.get("min_chars", 1300),
                keyword=keyword,
            )
            log(f"[QA] {blog['name']} -> {qa['reason']}")
            publish_blogger(blogger_service, blog, article, qa["html"], label, qa["draft"])
        elif blog["platform"] == "naver_draft":
            qa = run_triple_qa(
                article["title"],
                body_html,
                "REVIEW",
                min_chars=blog.get("min_chars", 1200),
                keyword=keyword,
            )
            save_naver_draft(blog.get("output_dir", "outputs/naver"), article, qa["html"], figure_html)

    log("[DONE] 파이프라인 정상 종료")


if __name__ == "__main__":
    run()