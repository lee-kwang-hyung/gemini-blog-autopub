"""1회 실행용 기존 공개 글 일괄 보강 스크립트 (떠나볼 가이드 승인·색인 회복 패치).

실행 내용:
1. 구버전 3중 중복 글(/2026/10/blog-post_23.html) 1편을 삭제 없이 Draft(초안)로 안전 격리.
2. 내부 링크가 0개인 기존 공개(LIVE) 글 전체의 하단에 '함께 확인하면 좋은 여행 가이드'
   내부 링크 3개 박스를 posts().patch()로 일괄 추가(원문·날짜·URL·라벨 유지, 중복 실행 안전).
"""

import html as html_lib
import json
import os
import random
import re
import time
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

REVERT_PATHS = [
    "/2026/10/blog-post_23.html",
]
INTERNAL_LINK_MARKER = "함께 확인하면 좋은 여행 가이드"
BLOG_DOMAIN = "genesislkh21.blogspot.com"


def log(msg: str) -> None:
    print(msg, flush=True)


def get_blogger_service():
    creds_info = json.loads(os.environ["BLOGGER_CREDENTIALS_JSON"])
    creds = Credentials.from_authorized_user_info(
        creds_info, scopes=["https://www.googleapis.com/auth/blogger"]
    )
    return build("blogger", "v3", credentials=creds, cache_discovery=False)


def fetch_all_live_posts(service, blog_id: str) -> list[dict]:
    posts = []
    token = None
    while True:
        res = service.posts().list(
            blogId=blog_id,
            status="LIVE",
            view="ADMIN",
            maxResults=100,
            pageToken=token,
            fields="nextPageToken,items(id,title,url,content)",
        ).execute()
        posts.extend(res.get("items", []))
        token = res.get("nextPageToken")
        if not token:
            break
    return posts


def build_internal_links_box(pool: list[dict], current_id: str, count: int = 3) -> str:
    # 11~12월 최신 고CPC 글을 우선 추천
    preferred = [
        p
        for p in pool
        if p.get("id") != current_id
        and p.get("url")
        and ("/2026/12/" in p["url"] or "/2026/11/" in p["url"])
    ]
    candidates = preferred if len(preferred) >= count else [
        p for p in pool if p.get("id") != current_id and p.get("url")
    ]
    if not candidates:
        return ""
    picked = random.sample(candidates, min(count, len(candidates)))
    lis = "".join(
        f'<li style="margin:6px 0;"><a href="{html_lib.escape(p["url"])}" '
        'style="color:#1d4ed8;text-decoration:none;font-weight:500;">'
        f'{html_lib.escape((p.get("title") or "").strip())}</a></li>'
        for p in picked
    )
    return (
        '\n<div style="margin-top:24px;padding:16px 18px;background:#f8fafc;'
        'border:1px solid #e2e8f0;border-radius:10px;">'
        f'<p style="margin:0 0 10px 0;font-size:15px;font-weight:700;color:#0f172a;">{INTERNAL_LINK_MARKER}</p>'
        f'<ul style="margin:0;padding-left:18px;line-height:1.6;">{lis}</ul>'
        "</div>"
    )


def main() -> None:
    with open("config/blogs.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    target_blog = next(
        (b for b in cfg.get("blogs", []) if b.get("platform") == "blogger" and b.get("enabled")),
        None,
    )
    if not target_blog:
        raise RuntimeError("활성 Blogger 설정을 찾지 못했습니다.")

    blog_id = target_blog["blog_id"]
    service = get_blogger_service()
    live_posts = fetch_all_live_posts(service, blog_id)
    log(f"[Backfill] 전체 공개 글 {len(live_posts)}편 조회 완료")

    # 1. 구버전 중복 글 안전 초안 격리
    reverted_ids = set()
    for p in live_posts:
        url = p.get("url", "")
        if any(path in url for path in REVERT_PATHS):
            service.posts().revert(blogId=blog_id, postId=p["id"]).execute()
            reverted_ids.add(p["id"])
            log(f"[REVERT -> DRAFT] {p.get('title')} | {url}")
            time.sleep(1.2)

    active_pool = [p for p in live_posts if p.get("id") not in reverted_ids]

    # 2. 내부 링크 0개인 공개 글에 일괄 삽입
    patched = 0
    skipped = 0
    for p in active_pool:
        content = p.get("content") or ""
        if INTERNAL_LINK_MARKER in content or BLOG_DOMAIN in content:
            skipped += 1
            continue

        box = build_internal_links_box(active_pool, p["id"], count=3)
        if not box:
            continue

        service.posts().patch(
            blogId=blog_id,
            postId=p["id"],
            body={"content": content + box},
        ).execute()
        patched += 1
        log(f"[PATCHED #{patched}] {p.get('title')} | {p.get('url')}")
        time.sleep(1.2)

    log(f"[DONE] 초안 격리 {len(reverted_ids)}편 / 내부 링크 보강 {patched}편 / 이미 보유(스킵) {skipped}편")


if __name__ == "__main__":
    main()