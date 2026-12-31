"""Blogger '떠나볼 가이드' 조기 결함 탐지 및 자동 수정(Self-Healing) 엔진.

주요 기능:
1. Blogger API v3로 모든 LIVE 글을 전수 스캔해 8대 색인·품질 결함 진단
   - 이미지 0장 / 깨진 이미지 URL(HTTP 4xx/5xx)
   - REVIEW 모드 제휴 문구·링크·HTML 주석 잔존
   - 내부 링크 0개 / 외부 공식 출처 0개
   - 제목 이모지·시효성 월 표기(예: 2026년 9월)
   - 1,500자 미만 얇은 본문 / 비핵심 주제(캠핑·고궁 등)
2. 안전하게 자동 수정 가능한 결함은 퍼머링크 URL을 유지한 채 Blogger API posts.patch로 자동 복구
   - REVIEW 제휴/주석 즉시 세정
   - 이미지 누락·깨짐 시 Unsplash API(또는 기본 안전 커버)로 도입 2문단 아래 자동 삽입
   - 내부 링크 0개 시 키워드 유사 LIVE 글 2편 자동 연결
   - 제목 이모지·시효성 월 자동 정리
   - 얇은 본문(1,500자 미만) 시 GEMINI_API_KEY로 기존 글 보존 + 체크리스트/FAQ 보강
3. 자동 수정이 무의미한 심각한 저품질(이미지 0 + 외부출처 0 + 비핵심) 글은 옵션에 따라 안전하게 초안(Draft) 격리
4. 실행 결과를 outputs/health/latest_heal_report.md 및 .json으로 저장
"""
from __future__ import annotations

import datetime
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from qa_and_sanitizer import (
    audit_post_quality,
    clean_title_text,
    sanitize_review_mode,
    strip_html,
)

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
DEFAULT_BLOG_ID = "2592561701693494703"
DEFAULT_BLOG_HOST = "genesislkh21.blogspot.com"
FALLBACK_COVER_URL = (
    "https://cdn.jsdelivr.net/gh/lee-kwang-hyung/gemini-blog-autopub@main/"
    "assets/covers/blogger-5-passport-expiry.jpg"
)


def log(msg: str) -> None:
    print(msg, flush=True)


def env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or v == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "y")


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


def load_blog_config() -> Tuple[str, str, str]:
    cfg_path = Path("config/blogs.json")
    if cfg_path.exists():
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        for b in data.get("blogs", []):
            if b.get("id") == "travel_guide":
                blog_id = str(b.get("blog_id", DEFAULT_BLOG_ID))
                mode = str(b.get("mode", "REVIEW"))
                url = str(b.get("url", f"https://{DEFAULT_BLOG_HOST}"))
                host = re.sub(r"^https?://", "", url).strip("/")
                return blog_id, mode, host
    return DEFAULT_BLOG_ID, "REVIEW", DEFAULT_BLOG_HOST


def get_blogger_service():
    creds_info = json.loads(os.environ["BLOGGER_CREDENTIALS_JSON"])
    creds = Credentials.from_authorized_user_info(
        creds_info, scopes=["https://www.googleapis.com/auth/blogger"]
    )
    return build("blogger", "v3", credentials=creds, cache_discovery=False)


def fetch_all_live_posts(service, blog_id: str) -> List[Dict[str, Any]]:
    posts: List[Dict[str, Any]] = []
    token = None
    while True:
        res = (
            service.posts()
            .list(
                blogId=blog_id,
                status="LIVE",
                view="ADMIN",
                maxResults=50,
                pageToken=token,
            )
            .execute()
        )
        posts.extend(res.get("items", []))
        token = res.get("nextPageToken")
        if not token:
            break
    return posts


def check_broken_images(img_urls: List[str], session: requests.Session) -> List[str]:
    broken: List[str] = []
    for u in img_urls[:3]:
        if not u.startswith("http"):
            continue
        try:
            r = session.head(u, timeout=8, allow_redirects=True)
            if r.status_code >= 400:
                r2 = session.get(u, timeout=8, stream=True)
                if r2.status_code >= 400:
                    broken.append(u)
        except Exception:
            broken.append(u)
    return broken


def fetch_unsplash_image(title: str, session: requests.Session) -> Optional[str]:
    access_key = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
    if not access_key:
        return None
    # 한글 제목에서 핵심 여행 영문 키워드 매핑
    kw_map = [
        ("여권", "passport airport travel"),
        ("공항", "airport terminal departure"),
        ("항공", "airplane boarding airport"),
        ("수하물", "luggage suitcase airport"),
        ("호텔", "modern hotel room interior"),
        ("숙소", "hotel bedroom travel"),
        ("렌터카", "rental car road trip"),
        ("환전", "travel currency credit card"),
        ("카드", "credit card travel payment"),
        ("보험", "travel documents passport"),
        ("기차", "europe train station travel"),
        ("입국", "airplane window passport"),
        ("유모차", "family airport travel"),
    ]
    query = "international travel airport guide"
    for ko, en in kw_map:
        if ko in title:
            query = en
            break
    try:
        r = session.get(
            "https://api.unsplash.com/search/photos",
            params={"query": query, "per_page": 3, "orientation": "landscape"},
            headers={"Authorization": f"Client-ID {access_key}"},
            timeout=10,
        )
        if r.status_code == 200:
            results = r.json().get("results", [])
            if results:
                return results[0]["urls"]["regular"]
    except Exception as ex:
        log(f"[WARN] Unsplash 조회 실패: {ex}")
    return None


def insert_hero_image(html: str, img_url: str, alt_text: str) -> str:
    safe_alt = re.sub(r'["<>]', "", alt_text).strip()[:120]
    figure = (
        '\n<figure class="auto-healed-cover" style="margin:22px 0; text-align:center;">\n'
        f'  <img src="{img_url}" alt="{safe_alt}" '
        'style="width:100%; max-width:100%; height:auto; border-radius:10px; display:block; margin:0 auto;" '
        'loading="eager" />\n'
        "</figure>\n"
    )
    matches = list(re.finditer(r"</p>", html, re.I))
    if len(matches) >= 2:
        pos = matches[1].end()
        return html[:pos] + figure + html[pos:]
    if len(matches) == 1:
        pos = matches[0].end()
        return html[:pos] + figure + html[pos:]
    return figure + html


def build_related_links_box(current_post: Dict[str, Any], all_posts: List[Dict[str, Any]]) -> str:
    cur_id = current_post.get("id")
    cur_tokens = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", current_post.get("title", "")))
    scored: List[Tuple[int, Dict[str, Any]]] = []
    for p in all_posts:
        if p.get("id") == cur_id:
            continue
        p_tokens = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", p.get("title", "")))
        overlap = len(cur_tokens & p_tokens)
        scored.append((overlap, p))
    scored.sort(key=lambda x: x[0], reverse=True)
    picks = [p for _, p in scored[:2]]
    if not picks:
        return ""
    items_html = "".join(
        f'<li style="margin-bottom:6px;"><a href="{p.get("url")}" '
        f'style="color:#1d4ed8; text-decoration:underline;">{p.get("title")}</a></li>'
        for p in picks
    )
    return (
        '\n<section class="auto-healed-related" '
        'style="margin:28px 0 12px 0; padding:16px 18px; background:#f8fafc; '
        'border:1px solid #e2e8f0; border-radius:10px;">'
        '<h3 style="margin:0 0 10px 0; font-size:17px; color:#0f172a;">함께 확인하면 좋은 여행 준비 가이드</h3>'
        f'<ul style="margin:0; padding-left:20px; line-height:1.75;">{items_html}</ul>'
        "</section>\n"
    )


def expand_thin_content_with_gemini(title: str, html: str) -> Optional[str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = (
            "당신은 해외여행·공항·항공 실무 정보 편집자입니다.\n"
            "아래 기존 블로그 글의 핵심 내용과 링크·HTML 구조를 절대 훼손하지 말고, "
            "본문 맨 아래에 붙일 보강 섹션 HTML만 작성하세요.\n"
            "조건:\n"
            "1. 소제목(<h2>) 1개: '출발 전 실전 체크리스트 및 자주 묻는 질문'\n"
            "2. 체크리스트 <ul><li> 4개 (구체적 확인 순서·예외 조건 중심)\n"
            "3. FAQ 2개 (Q/A 형식, 과장·AI 상투어 금지, 제휴/광고 문구 절대 금지)\n"
            "4. 순수 한국어 텍스트 550~750자 분량, HTML 코드블록(```) 없이 순수 HTML 태그만 출력\n\n"
            f"글 제목: {title}\n"
            f"기존 요약: {strip_html(html)[:900]}"
        )
        res = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        addition = (res.text or "").strip()
        addition = re.sub(r"^```html\s*|\s*```$", "", addition, flags=re.I).strip()
        if len(strip_html(addition)) >= 300 and "<h2" in addition.lower():
            return html + "\n" + addition
    except Exception as ex:
        log(f"[WARN] Gemini 얇은 글 보강 실패: {ex}")
    return None



def normalize_post_url(u: str) -> str:
    return (u or "").split("#")[0].split("?")[0].rstrip("/").lower()


def find_broken_internal_links(html: str, blog_host: str, live_urls: set) -> List[str]:
    if not html or not blog_host:
        return []
    host_l = blog_host.lower()
    broken: List[str] = []
    for m in re.finditer(r'href=["\'](https?://[^"\']+)["\']', html, re.I):
        raw = m.group(1)
        norm = normalize_post_url(raw)
        if host_l not in norm:
            continue
        # 홈페이지, 고정페이지(/p/), 검색/라벨(/search) 제외
        path = norm.split(host_l, 1)[-1]
        if path in ("", "/") or path.startswith("/p/") or path.startswith("/search"):
            continue
        if norm not in live_urls and raw not in broken:
            broken.append(raw)
    return broken


def repair_broken_internal_links(html: str, broken_urls: List[str]) -> Tuple[str, int]:
    """죽은 내부링크(404)를 <li> 항목이면 항목 제거, 본문 인라인이면 <a> 태그만 해제해 텍스트 보존."""
    if not broken_urls:
        return html, 0
    soup = BeautifulSoup(html, "html.parser")
    broken_norm = {normalize_post_url(u) for u in broken_urls}
    removed = 0
    for a in list(soup.find_all("a", href=True)):
        if normalize_post_url(a.get("href", "")) in broken_norm:
            parent_li = a.find_parent("li")
            if parent_li is not None and len(parent_li.get_text(" ", strip=True)) <= len(a.get_text(" ", strip=True)) + 25:
                parent_li.decompose()
            else:
                a.unwrap()
            removed += 1
    return str(soup), removed

def main() -> None:
    dry_run = env_bool("DRY_RUN", False)
    auto_fix = env_bool("AUTO_FIX", True)
    auto_quarantine = env_bool("AUTO_QUARANTINE", False)
    max_fixes = env_int("MAX_FIXES_PER_RUN", 15)

    blog_id, mode, blog_host = load_blog_config()
    log(
        f"[START] Blogger Auto-Healer | blog_id={blog_id} mode={mode} "
        f"dry_run={dry_run} auto_fix={auto_fix} auto_quarantine={auto_quarantine} max_fixes={max_fixes}"
    )

    service = get_blogger_service()
    session = requests.Session()
    session.headers.update({"User-Agent": UA})

    posts = fetch_all_live_posts(service, blog_id)
    live_urls = {normalize_post_url(x.get("url", "")) for x in posts if x.get("url")}
    log(f"[SCAN] LIVE 글 {len(posts)}편 전수 진단 시작 (live_urls={len(live_urls)})")

    report_items: List[Dict[str, Any]] = []
    fixed_count = 0
    quarantined_count = 0

    for p in posts:
        pid = p["id"]
        title = p.get("title", "").strip()
        url = p.get("url", "")
        html = p.get("content", "")

        audit = audit_post_quality(title=title, html=html, mode=mode, min_chars=1500, blog_host=blog_host)
        broken_imgs = check_broken_images(audit["img_urls"], session)
        if broken_imgs:
            audit["defects"].append(f"BROKEN_IMAGE:{len(broken_imgs)}")
            audit["score"] = max(0, audit["score"] - 25)

        broken_int_links = find_broken_internal_links(html, blog_host, live_urls)
        if broken_int_links:
            audit["defects"].append(f"BROKEN_INTERNAL_LINK:{len(broken_int_links)}")
            audit["score"] = max(0, audit["score"] - 20)

        actions: List[str] = []
        new_html = html
        new_title = title
        changed = False

        # 심각한 비핵심·출처 0·이미지 0 글 자동 격리 판정
        is_severe_quarantine = (
            "OFF_TOPIC_CANDIDATE" in audit["defects"]
            and "NO_IMAGE" in audit["defects"]
            and "NO_EXTERNAL_SOURCE" in audit["defects"]
        )

        if is_severe_quarantine and auto_quarantine and fixed_count < max_fixes:
            if dry_run:
                actions.append("DRY_RUN:REVERT_TO_DRAFT")
            else:
                service.posts().revert(blogId=blog_id, postId=pid).execute()
                actions.append("REVERTED_TO_DRAFT")
                quarantined_count += 1
                fixed_count += 1
                time.sleep(1.0)
        elif auto_fix and audit["defects"] and fixed_count < max_fixes:
            # 1) REVIEW 제휴/주석 누출 즉시 세정
            if "REVIEW_AFFILIATE_LEAK" in audit["defects"]:
                cleaned = sanitize_review_mode(new_html)
                if cleaned != new_html:
                    new_html = cleaned
                    changed = True
                    actions.append("FIX:SANITIZE_REVIEW_LEAK")

            # 2) 이미지 0장 또는 깨진 이미지 자동 복구
            if "NO_IMAGE" in audit["defects"] or broken_imgs:
                img_url = fetch_unsplash_image(title, session) or FALLBACK_COVER_URL
                if broken_imgs:
                    for b_url in broken_imgs:
                        new_html = new_html.replace(b_url, img_url)
                    changed = True
                    actions.append("FIX:REPLACED_BROKEN_IMAGE")
                else:
                    new_html = insert_hero_image(new_html, img_url, title)
                    changed = True
                    actions.append("FIX:INSERTED_HERO_IMAGE")

            # 2-1) 깨진 내부링크(404) 자동 제거 및 관련글 보강
            if broken_int_links:
                repaired_html, removed_cnt = repair_broken_internal_links(new_html, broken_int_links)
                if removed_cnt > 0 and repaired_html != new_html:
                    new_html = repaired_html
                    changed = True
                    actions.append(f"FIX:REMOVED_BROKEN_INTERNAL_LINKS:{removed_cnt}")
                    # 제거 후 내부링크가 0개가 되면 살아있는 관련글 박스 자동 추가
                    re_audit = audit_post_quality(title=new_title, html=new_html, mode=mode, min_chars=1500, blog_host=blog_host)
                    if re_audit["internal_link_count"] == 0 and "auto-healed-related" not in new_html:
                        box = build_related_links_box(p, posts)
                        if box:
                            new_html = new_html + box
                            actions.append("FIX:REPLACED_WITH_LIVE_INTERNAL_LINKS")

            # 3) 내부 링크 0개 자동 보강
            if "NO_INTERNAL_LINK" in audit["defects"] and "auto-healed-related" not in new_html:
                box = build_related_links_box(p, posts)
                if box:
                    new_html = new_html + box
                    changed = True
                    actions.append("FIX:ADDED_INTERNAL_LINKS")

            # 4) 제목 이모지·시효성 월 정리 (URL 변경 없음)
            if "TITLE_EMOJI_OR_EXPIRED_MONTH" in audit["defects"] or "TITLE_CLICHE" in audit["defects"]:
                cleaned_t = clean_title_text(title)
                if cleaned_t and cleaned_t != title:
                    new_title = cleaned_t
                    changed = True
                    actions.append(f"FIX:CLEANED_TITLE->{cleaned_t}")

            # 5) 얇은 글(1,500자 미만) Gemini 보강
            if any(d.startswith("THIN_CONTENT:") for d in audit["defects"]):
                expanded = expand_thin_content_with_gemini(new_title, new_html)
                if expanded:
                    new_html = expanded
                    changed = True
                    actions.append("FIX:EXPANDED_THIN_CONTENT")

            if changed:
                if dry_run:
                    actions = [f"DRY_RUN:{a}" for a in actions]
                else:
                    body_payload: Dict[str, Any] = {"content": new_html}
                    if new_title != title:
                        body_payload["title"] = new_title
                    service.posts().patch(blogId=blog_id, postId=pid, body=body_payload).execute()
                    fixed_count += 1
                    time.sleep(1.2)

        if audit["defects"] or actions:
            report_items.append(
                {
                    "title": title,
                    "url": url,
                    "score": audit["score"],
                    "chars": audit["chars"],
                    "imgs": audit["img_count"],
                    "int_links": audit["internal_link_count"],
                    "ext_links": audit["external_link_count"],
                    "defects": audit["defects"],
                    "actions": actions,
                }
            )

    avg_score = (
        round(sum(x["score"] for x in report_items) / len(report_items), 1)
        if report_items
        else 100.0
    )
    all_scores_avg = round(
        (
            sum(x["score"] for x in report_items)
            + (len(posts) - len(report_items)) * 100
        )
        / max(1, len(posts)),
        1,
    )

    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out_dir = Path("outputs/health")
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = {
        "checked_at": now_str,
        "total_live_posts": len(posts),
        "posts_with_defects": len(report_items),
        "site_avg_health_score": all_scores_avg,
        "fixed_count": fixed_count,
        "quarantined_count": quarantined_count,
        "dry_run": dry_run,
        "items": report_items,
    }
    (out_dir / "latest_heal_report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    md_lines = [
        f"# 떠나볼 가이드 자동 품질 진단 및 수정 리포트 ({now_str})",
        "",
        f"- 전체 LIVE 글: **{len(posts)}편**",
        f"- 결함 탐지 글: **{len(report_items)}편**",
        f"- 사이트 평균 건강 점수: **{all_scores_avg} / 100**",
        f"- 이번 실행 자동 수정: **{fixed_count}편** (초안 격리: {quarantined_count}편, dry_run={dry_run})",
        "",
        "| 점수 | 글자수 | 이미지 | 결함 코드 | 자동 조치 | 제목 |",
        "|---:|---:|---:|---|---|---|",
    ]
    for it in sorted(report_items, key=lambda x: x["score"]):
        md_lines.append(
            f"| {it['score']} | {it['chars']} | {it['imgs']} | "
            f"{', '.join(it['defects'])} | {', '.join(it['actions']) or '-'} | "
            f"[{it['title']}]({it['url']}) |"
        )
    (out_dir / "latest_heal_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    log(
        f"[DONE] 총 {len(posts)}편 스캔 | 결함 {len(report_items)}편 | "
        f"평균 점수 {all_scores_avg} | 수정 {fixed_count}편"
    )


if __name__ == "__main__":
    main()