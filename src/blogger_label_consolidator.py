"""Blogger '떠나볼 가이드' 기존 글 라벨 34개 -> 3개 고정 일괄 통합 스크립트 (교체본).

수정 사항 (2026-12-28):
1. get_blogger_service(): main.py와 동일하게 scopes=["https://www.googleapis.com/auth/blogger"] 명시.
2. list_posts(): Blogger API v3 규격에 맞춰 status를 대문자 단건("LIVE", "SCHEDULED", "DRAFT")으로
   순회하고 view="ADMIN"을 명시 (누락 시 400/403 오류 발생).
3. patch 호출 시 일시 오류(429/5xx) 재시도 및 patch 거부 시 get -> update 폴백 추가.

고정 라벨 3개:
- 해외여행 (대표 축)
- 공항·항공 (공항·인천공항·항공권·수하물·기내반입·체크인·환승·결항 등)
- 여행준비 (여권·비자·입국신고서·eSIM·환전·트래블카드·보험·렌터카·면세점 등)
"""

import json
import os
import time
from collections import Counter
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

FIXED_3_LABELS = ["해외여행", "공항·항공", "여행준비"]

AIR_KEYWORDS = (
    "공항", "항공", "인천공항", "수하물", "기내", "위탁", "터미널",
    "보안검색", "스마트패스", "체크인", "환승", "결항", "지연", "노쇼",
    "lcc", "유모차", "라운지", "주차장", "에어부산",
)
PREP_KEYWORDS = (
    "여권", "비자", "입국", "신고서", "비짓재팬", "esim", "로밍",
    "환전", "트래블", "atm", "dcc", "카드", "결제", "보조배터리",
    "처방약", "의약품", "번역", "보험", "렌터카", "면세", "관세",
    "유레일", "준비", "유효기간",
)


def map_to_3_labels(title: str, old_labels: list[str] | None = None) -> list[str]:
    joined = f"{title} {' '.join(old_labels or [])}".lower()
    picked = []
    if any(k in joined for k in AIR_KEYWORDS):
        picked.append("공항·항공")
    if any(k in joined for k in PREP_KEYWORDS):
        picked.append("여행준비")
    if not picked or len(picked) < 2:
        picked.insert(0, "해외여행")
    return list(dict.fromkeys(picked))[:2]


def get_blogger_service():
    raw = os.environ["BLOGGER_CREDENTIALS_JSON"]
    creds = Credentials.from_authorized_user_info(
        json.loads(raw),
        scopes=["https://www.googleapis.com/auth/blogger"],
    )
    return build("blogger", "v3", credentials=creds, cache_discovery=False)


def load_blog_id() -> str:
    with open("config/blogs.json", encoding="utf-8") as f:
        cfg = json.load(f)
    for b in cfg.get("blogs", []):
        if b.get("id") == "travel_guide":
            return b["blog_id"]
    raise RuntimeError("travel_guide blog_id not found in config/blogs.json")


def list_posts(service, blog_id: str, include_drafts: bool) -> list[dict]:
    statuses = ["LIVE", "SCHEDULED"] + (["DRAFT"] if include_drafts else [])
    results = []
    seen_ids = set()
    for status in statuses:
        page_token = None
        while True:
            resp = service.posts().list(
                blogId=blog_id,
                status=status,
                view="ADMIN",
                fetchBodies=False,
                maxResults=100,
                pageToken=page_token,
                fields="nextPageToken,items(id,title,url,labels)",
            ).execute()
            for item in resp.get("items", []):
                pid = item.get("id")
                if pid and pid not in seen_ids:
                    seen_ids.add(pid)
                    results.append(item)
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
    return results


def update_post_labels(service, blog_id: str, post_id: str, new_labels: list[str]) -> None:
    last_err = None
    for attempt in range(3):
        try:
            service.posts().patch(
                blogId=blog_id,
                postId=post_id,
                body={"labels": new_labels},
            ).execute()
            return
        except HttpError as err:
            last_err = err
            status_code = getattr(err.resp, "status", None)
            if status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            # patch가 거부되면 전체 본문을 읽어 update로 안전 폴백
            full_post = service.posts().get(
                blogId=blog_id,
                postId=post_id,
                view="ADMIN",
            ).execute()
            full_post["labels"] = new_labels
            service.posts().update(
                blogId=blog_id,
                postId=post_id,
                body={
                    "kind": "blogger#post",
                    "id": post_id,
                    "blog": {"id": blog_id},
                    "title": full_post.get("title", ""),
                    "content": full_post.get("content", ""),
                    "labels": new_labels,
                },
            ).execute()
            return
    if last_err:
        raise last_err


def main():
    dry_run = os.getenv("DRY_RUN", "false").strip().lower() == "true"
    include_drafts = os.getenv("INCLUDE_DRAFTS", "false").strip().lower() == "true"

    blog_id = load_blog_id()
    service = get_blogger_service()
    posts = list_posts(service, blog_id, include_drafts=include_drafts)
    print(f"Loaded {len(posts)} posts (dry_run={dry_run}, include_drafts={include_drafts})", flush=True)

    before_counter = Counter()
    after_counter = Counter()
    updated = 0
    skipped = 0

    for p in posts:
        pid = p["id"]
        title = (p.get("title") or "").strip()
        old_labels = sorted(p.get("labels", []) or [])
        for lb in old_labels:
            before_counter[lb] += 1

        new_labels = map_to_3_labels(title, old_labels)
        for lb in new_labels:
            after_counter[lb] += 1

        if sorted(new_labels) == old_labels:
            skipped += 1
            continue

        print(f"  [UPDATE] {title[:42]} | {old_labels} -> {new_labels}", flush=True)
        if not dry_run:
            update_post_labels(service, blog_id, pid, new_labels)
            time.sleep(0.5)
        updated += 1

    print(f"\nSummary: updated={updated}, unchanged={skipped}", flush=True)
    print(f"Unique labels before: {len(before_counter)} -> after: {len(after_counter)}", flush=True)
    print("After distribution:", dict(after_counter), flush=True)


if __name__ == "__main__":
    main()