import re
from typing import Any, Dict, List
from bs4 import BeautifulSoup

BANNED_AI_CLICHES = [
    r"에\s*대해\s*알아보겠습니다",
    r"결론적으로",
    r"요약하자면",
    r"지금까지.{0,25}살펴보았습니다",
    r"오늘은.{0,25}알아보",
    r"도움이\s*되셨다면",
    r"마치며\b",
    r"이번\s*포스팅에서는",
    r"정리해\s*보겠습니다",
]

TITLE_CLICHE_PATTERNS = [
    r"완벽\s*대처\s*가이드",
    r"완벽\s*가이드",
    r"완벽\s*정리",
    r"폭탄\s*피하는\s*법",
    r"요금\s*폭탄",
    r"주차비\s*폭탄",
    r"로밍\s*폭탄",
    r"꿀팁",
    r"총정리$",
]

TRUSTED_SOURCE_DOMAINS = (
    ".go.kr", ".or.kr", ".gov", ".gov.jp", ".go.jp", ".europa.eu",
    "airport.kr", "customs.go.kr", "mofa.go.kr", "0404.go.kr", "kdca.go.kr",
    "koreanair.com", "flyasiana.com", "airbusan.com", "jejuair.net",
    "jinair.com", "twayair.com", "eastarjet.com", "airseoul.com",
    "visitjapan.digital.go.jp", "eurail.com", "grab.com", "iata.org",
)

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U0001FA70-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\u200d\ufe0f"
    "]+",
    flags=re.UNICODE,
)

EXPIRED_MONTH_TITLE_RE = re.compile(r"202[0-6]년\s*(?:[1-9]|1[0-2])월")
OFF_TOPIC_TITLE_RE = re.compile(r"(캠핑장|데크\s*팩|젖은\s*텐트|경복궁|가을\s*국내여행|어린이박물관|당일치기)")
BLOG_HOST = "genesislkh21.blogspot.com"


def strip_html(html: str) -> str:
    text = BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def clean_title_text(title: str) -> str:
    """제목 앞뒤 이모지 제거, 시효성 월 표기 및 반복 상투어 정리."""
    t = EMOJI_RE.sub("", title or "").strip()
    t = re.sub(r"(202[0-9])년\s*(?:[1-9]|1[0-2])월\s*(?:최신\s*)?", r"\1년 최신 ", t)
    t = re.sub(r"\s*(?:완벽\s*대처\s*가이드|완벽\s*가이드|완벽\s*정리|폭탄\s*피하는\s*법|총정리)\s*$", "", t)
    t = re.sub(r"(요금|주차비|로밍)\s*폭탄", r"\1 초과", t)
    t = re.sub(r"\s*꿀팁", " 체크리스트", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return t


def sanitize_review_mode(html: str) -> str:
    """REVIEW 모드에서는 HTML 주석 중첩 없이 쿠팡·트립닷컴 제휴 문구와 링크를 완전 삭제."""
    cleaned = html or ""
    cleaned = re.sub(r"<!--[\s\S]*?-->", "", cleaned)
    cleaned = cleaned.replace("<!--", "").replace("-->", "")
    cleaned = re.sub(
        r"<[^>]+>[^<]*(?:쿠팡\s*파트너스|트립닷컴|10882341)[^<]*</[^>]+>",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r'<a[^>]*href="[^"]*(?:coupang\.com|link\.coupang\.com|trip\.com|10882341)[^"]*"[^>]*>[\s\S]*?</a>',
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"(?:쿠팡\s*파트너스|트립닷컴|10882341)", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def audit_post_quality(
    title: str,
    html: str,
    mode: str = "REVIEW",
    min_chars: int = 1500,
    blog_host: str = BLOG_HOST,
) -> Dict[str, Any]:
    """8대 색인·품질 결함을 정량 진단해 0~100점 점수와 결함 코드 목록을 반환."""
    soup = BeautifulSoup(html or "", "html.parser")
    plain = strip_html(html)
    imgs = [img.get("src", "").strip() for img in soup.find_all("img") if img.get("src")]
    links = [a.get("href", "").strip() for a in soup.find_all("a") if a.get("href")]

    internal_links = [u for u in links if blog_host in u]
    external_links = [
        u for u in links
        if u.startswith("http") and blog_host not in u
        and not re.search(r"coupang\.com|trip\.com|agoda\.com|klook\.com", u, re.I)
    ]

    defects: List[str] = []
    score = 100

    # 1. 이미지 부재
    if len(imgs) == 0:
        defects.append("NO_IMAGE")
        score -= 25

    # 2. 분량 부족
    if len(plain) < min_chars:
        defects.append(f"THIN_CONTENT:{len(plain)}")
        score -= 20

    # 3. 내부 링크 부재
    if len(internal_links) == 0:
        defects.append("NO_INTERNAL_LINK")
        score -= 10

    # 4. 외부 1차 출처 링크 부재
    if len(external_links) == 0:
        defects.append("NO_EXTERNAL_SOURCE")
        score -= 15

    # 5. REVIEW 모드 제휴/주석 누출
    if mode == "REVIEW" and re.search(
        r"(쿠팡\s*파트너스|트립닷컴|coupang\.com|trip\.com|10882341|<!--|-->)",
        html or "",
        re.IGNORECASE,
    ):
        defects.append("REVIEW_AFFILIATE_LEAK")
        score -= 25

    # 6. 제목 이모지 또는 시효성 월 표기
    if EMOJI_RE.search(title or "") or EXPIRED_MONTH_TITLE_RE.search(title or ""):
        defects.append("TITLE_EMOJI_OR_EXPIRED_MONTH")
        score -= 10

    # 7. AI 상투어 또는 반복 제목 패턴
    if any(re.search(p, plain) for p in BANNED_AI_CLICHES):
        defects.append("AI_CLICHE_IN_BODY")
        score -= 10
    if any(re.search(p, title or "") for p in TITLE_CLICHE_PATTERNS):
        defects.append("TITLE_CLICHE_PATTERN")
        score -= 5

    # 8. 비핵심 주제(캠핑·국내 나들이 등)
    if OFF_TOPIC_TITLE_RE.search(title or ""):
        defects.append("OFF_TOPIC_CANDIDATE")
        score -= 15

    score = max(0, score)
    return {
        "score": score,
        "chars": len(plain),
        "img_count": len(imgs),
        "img_urls": imgs,
        "internal_link_count": len(internal_links),
        "external_link_count": len(external_links),
        "defects": defects,
    }


def run_triple_qa(
    title: str,
    html: str,
    mode: str,
    min_chars: int = 1300,
    keyword: str = "",
) -> dict:
    """1차 제휴/주석 정제 -> 2차 본문 길이 검사 -> 3차 제목-본문 정합성 및 AI 상투어·키워드 밀도 검사."""
    final_html = sanitize_review_mode(html) if mode == "REVIEW" else (html or "").strip()
    plain = strip_html(final_html)

    has_forbidden = bool(
        re.search(
            r"(쿠팡\s*파트너스|트립닷컴|coupang\.com|trip\.com|10882341|<!--|-->)",
            final_html,
            re.IGNORECASE,
        )
    )
    if mode == "REVIEW" and has_forbidden:
        return {"ok": False, "reason": "REVIEW_FORBIDDEN_TOKEN", "html": final_html, "draft": True}

    if len(plain) < min_chars:
        return {"ok": False, "reason": f"THIN_CONTENT_{len(plain)}", "html": final_html, "draft": True}

    for pat in BANNED_AI_CLICHES:
        if re.search(pat, plain):
            return {"ok": False, "reason": f"AI_CLICHE_DETECTED:{pat}", "html": final_html, "draft": True}

    keywords = [
        w
        for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", title or "")
        if w not in {"가이드", "방법", "정리", "총정리"}
    ]
    matched = sum(1 for kw in keywords[:5] if kw.lower() in plain.lower())
    if keywords and matched == 0:
        return {"ok": False, "reason": "TITLE_BODY_MISMATCH", "html": final_html, "draft": True}

    if keyword:
        norm_kw = re.sub(r"\s+", "", keyword.lower())
        norm_title = re.sub(r"\s+", "", (title or "").lower())
        norm_plain = re.sub(r"\s+", "", plain.lower())
        kw_count = norm_plain.count(norm_kw)
        max_allowed = max(8, len(plain) // 350)
        if norm_kw not in norm_title or kw_count < 2 or kw_count > max_allowed:
            return {
                "ok": False,
                "reason": f"KEYWORD_DENSITY_OUT_OF_RANGE(count={kw_count},max={max_allowed})",
                "html": final_html,
                "draft": True,
            }

    audit = audit_post_quality(title=title, html=final_html, mode=mode, min_chars=min_chars)

    # 4차: 반복 제목 상투어·이모지·시효성 월 차단 (구글 대량 자동화 시그널 방지)
    title_cliche_hits = [p for p in TITLE_CLICHE_PATTERNS if re.search(p, title or "")]
    if title_cliche_hits:
        return {
            "ok": False,
            "reason": f"TITLE_CLICHE_DETECTED:{title_cliche_hits[0]}",
            "html": final_html,
            "draft": True,
            "audit": audit,
        }

    # 5차: 공식 1차 출처 외부 링크 최소 2개 의무화 (환경변수로 최소 개수 조정 가능)
    import os as _os
    min_ext_sources = int(_os.getenv("MIN_EXTERNAL_SOURCES", "2"))
    if audit["external_link_count"] < min_ext_sources:
        return {
            "ok": False,
            "reason": f"INSUFFICIENT_EXTERNAL_SOURCES({audit['external_link_count']}<{min_ext_sources})",
            "html": final_html,
            "draft": True,
            "audit": audit,
        }

    return {"ok": True, "reason": "PASS", "html": final_html, "draft": False, "audit": audit}
