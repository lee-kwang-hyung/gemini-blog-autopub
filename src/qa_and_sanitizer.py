import re
from bs4 import BeautifulSoup

BANNED_AI_CLICHES = [
    r"에\s*대해\s*알아보겠습니다",
    r"결론적으로",
    r"요약하자면",
    r"지금까지.{0,25}살펴보았습니다",
]


def strip_html(html: str) -> str:
    text = BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def sanitize_review_mode(html: str) -> str:
    """REVIEW 모드에서는 HTML 주석 중첩 없이 쿠팡·트립닷컴 제휴 문구와 링크를 완전 삭제"""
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


def run_triple_qa(
    title: str,
    html: str,
    mode: str,
    min_chars: int = 1300,
    keyword: str = "",
) -> dict:
    """1차 제휴/주석 정제 -> 2차 본문 길이 검사 -> 3차 제목-본문 정합성 및 AI 상투어·키워드 밀도 검사"""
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
        # 띄어쓰기 차이를 허용하고, 3,500~5,000자 장문에서는 길이에 비례해 자연스러운 상한 허용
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

    return {"ok": True, "reason": "PASSED", "html": final_html, "draft": False}