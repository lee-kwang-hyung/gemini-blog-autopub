"""Blogger '떠나볼 가이드' 색인 회복용 일괄 정리 스크립트 (GitHub Actions 수동 실행).

실행 내용:
1. 이미지 0장·출처 부재·비핵심(캠핑/고궁) 초기 글 10편을 삭제 없이 Draft(초안)로 안전 전환.
2. 해외여행·항공·숙소 핵심 글 6편의 도입 2문단 바로 아래에 1280x720 대표이미지(<img>)를
   자동 삽입(이미 <img>가 있으면 건너뜀)하고, 6번 글 제목에서 시효성 '9월'을 제거(URL 유지).
"""

import json
import os
import re
import time
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

CDN_BASE = "https://cdn.jsdelivr.net/gh/lee-kwang-hyung/gemini-blog-autopub@main/assets/covers"

# 1. 즉시 초안 전환(비공개) 대상 10편 (URL 경로 기준 정확 매칭)
REVERT_10_PATHS = [
    "/2026/09/2026_01857088652.html",  # 🍁 2026년 가을 국내여행
    "/2026/09/2026_01938735963.html",  # 일본 돈키호테 할인쿠폰 2026 최신
    "/2026/09/blog-post_25.html",      # 요즘 나고야가 뜨는 이유
    "/2026/09/blog-post_24.html",      # 👨‍👩‍👧 아이와 함께하는 일본 여행
    "/2026/09/2026.html",              # 2026 일본 여행 경비 지원받는 방법
    "/2026/10/blog-post_374.html",     # 캠핑장 입실·퇴실 시간
    "/2026/10/blog-post_21.html",      # 캠핑장 전기 사용
    "/2026/10/blog-post_09.html",      # 캠핑장 데크 팩
    "/2026/10/blog-post_257.html",     # 젖은 텐트
    "/2026/10/blog-post_07.html",      # 경복궁 화요일
]

# 2. 대표이미지 삽입 + 유지 대상 6편
COVER_6_SPECS = {
    "/2026/10/blog-post_25.html": {
        "file": "blogger-1-passport-lost.jpg",
        "alt": "해외여행 중 여권 분실 시 공항 안내데스크에서 여권 사본과 탑승권을 확인하는 모습",
        "new_title": None,
    },
    "/2026/10/100ml.html": {
        "file": "blogger-2-domestic-liquid.jpg",
        "alt": "항공 여행 전 기내반입용 소분 용기와 투명 지퍼백을 기내용 캐리어 옆에 정리한 모습",
        "new_title": None,
    },
    "/2026/10/blog-post_06.html": {
        "file": "blogger-3-airbusan-stroller.jpg",
        "alt": "공항 탑승구 창가 앞 기내용 캐리어와 함께 놓인 휴대용 접이식 유모차",
        "new_title": None,
    },
    "/2026/10/blog-post_781.html": {
        "file": "blogger-4-hotel-twinroom.jpg",
        "alt": "두 개의 침대가 배치된 밝은 현대식 호텔 트윈룸 객실 내부",
        "new_title": None,
    },
    "/2026/10/6.html": {
        "file": "blogger-5-passport-expiry.jpg",
        "alt": "책상 위 여권 커버와 탁상 달력, 출국 일정 체크리스트",
        "new_title": None,
    },
    "/2026/09/2026-9.html": {
        "file": "blogger-6-china-arrival-card.jpg",
        "alt": "비행기 기내 테이블 위에 놓인 입국신고서 용지와 볼펜, 여권",
        "new_title": "2026년 최신 중국 입국신고서 작성방법",
    },
}


def log(msg: str) -> None:
    print(msg, flush=True)


def env_bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None or val == "":
        return default
    return val.strip().lower() in ("1", "true", "yes", "y")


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


def insert_after_second_p(html_str: str, img_block: str) -> str:
    matches = list(re.finditer(r"</p>", html_str, re.I))
    if len(matches) >= 2:
        pos = matches[1].end()
        return html_str[:pos] + "\n" + img_block + "\n" + html_str[pos:]
    if len(matches) == 1:
        pos = matches[0].end()
        return html_str[:pos] + "\n" + img_block + "\n" + html_str[pos:]
    return img_block + "\n" + html_str


def match_path(url: str, path_suffix: str) -> bool:
    return (url or "").rstrip("/").endswith(path_suffix.rstrip("/"))


def main() -> None:
    dry_run = env_bool("DRY_RUN", False)
    do_revert = env_bool("REVERT_10_DRAFTS", True)
    do_covers = env_bool("INJECT_6_COVERS", True)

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
    log(f"[Cleanup] 공개 글 {len(live_posts)}편 조회 완료 (dry_run={dry_run})")

    reverted = 0
    patched = 0

    if do_revert:
        log("\n=== [1단계] 이미지 0장·비핵심 10편 초안 전환 ===")
        for post in live_posts:
            url = post.get("url", "")
            if any(match_path(url, p) for p in REVERT_10_PATHS):
                log(f"  - 초안 전환 대상: {post.get('title')} ({url})")
                if not dry_run:
                    service.posts().revert(blogId=blog_id, postId=post["id"]).execute()
                    time.sleep(0.8)
                reverted += 1

    if do_covers:
        log("\n=== [2단계] 핵심 6편 대표이미지 삽입 및 제목 정리 ===")
        for post in live_posts:
            url = post.get("url", "")
            matched_spec = next(
                (spec for suffix, spec in COVER_6_SPECS.items() if match_path(url, suffix)),
                None,
            )
            if not matched_spec:
                continue

            content = post.get("content") or ""
            title = (post.get("title") or "").strip()
            body_patch = {}

            if re.search(r"<img\b", content, re.I):
                log(f"  - [이미지 스킵(이미 존재)] {title}")
            else:
                img_url = f"{CDN_BASE}/{matched_spec['file']}"
                img_block = (
                    '<figure style="margin:22px 0; text-align:center;">\n'
                    f'  <img src="{img_url}" alt="{matched_spec["alt"]}" '
                    'style="width:100%; max-width:100%; height:auto; border-radius:10px; display:block; margin:0 auto;" '
                    'loading="eager" />\n'
                    "</figure>"
                )
                body_patch["content"] = insert_after_second_p(content, img_block)

            if matched_spec["new_title"] and title != matched_spec["new_title"]:
                body_patch["title"] = matched_spec["new_title"]

            if not body_patch:
                log(f"  - [변경 없음] {title}")
                continue

            log(f"  - 패치 대상: {title} -> fields={list(body_patch.keys())}")
            if not dry_run:
                service.posts().patch(
                    blogId=blog_id,
                    postId=post["id"],
                    body=body_patch,
                ).execute()
                time.sleep(0.8)
            patched += 1

    log(f"\n[완료] 초안 전환={reverted}편, 이미지/제목 패치={patched}편 (dry_run={dry_run})")


if __name__ == "__main__":
    main()
