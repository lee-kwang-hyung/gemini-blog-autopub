"""
RevenueBackfillPlanner: 애드센스 승인 직후 '새 글 발행'보다 수익 기대값이 5~10배 높은
기존 공개 글 중 고CPC·고전환 상위 20% 글을 자동 선별해 수익화 백필 큐를 생성합니다.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"

HIGH_YIELD_RULES = [
    ("여행자보험", 100, "해외여행자보험 CPA + 애드센스"),
    ("렌터카", 95, "해외 렌터카 제휴·보험 CPA + 애드센스"),
    ("호텔", 90, "트립닷컴 숙박 제휴 + 애드센스"),
    ("숙소", 90, "트립닷컴 숙박 제휴 + 애드센스"),
    ("eSIM", 88, "해외 eSIM 제휴 + 애드센스"),
    ("로밍", 85, "해외 eSIM 제휴 + 애드센스"),
    ("환전", 82, "트래블카드·환전 고CPC 애드센스"),
    ("카드", 82, "해외결제 카드 고CPC 애드센스"),
    ("항공권", 80, "트립닷컴 항공 제휴 + 애드센스"),
    ("면세", 75, "관세·환급 정보 고CPC 애드센스"),
]


def score_post(title: str) -> Dict[str, Any]:
    best_score = 40
    best_channel = "애드센스 단독"
    low = (title or "").lower()
    for kw, score, channel in HIGH_YIELD_RULES:
        if kw.lower() in low and score > best_score:
            best_score = score
            best_channel = channel
    return {"score": best_score, "monetization_channel": best_channel}


def plan_backfill(posts: List[Dict[str, str]], cpa_ratio_cap: float = 0.20) -> Dict[str, Any]:
    scored = []
    for p in posts:
        meta = score_post(p.get("title", ""))
        scored.append({**p, **meta})
    scored.sort(key=lambda x: (-x["score"], x.get("published", "")))
    max_cpa_posts = max(1, int(len(scored) * cpa_ratio_cap)) if scored else 0
    return {
        "total_posts": len(scored),
        "cpa_ratio_cap": cpa_ratio_cap,
        "max_cpa_posts": max_cpa_posts,
        "priority_backfill_targets": scored[:max_cpa_posts],
    }


def fetch_blogger_posts(
    feed_url: str = "https://genesislkh21.blogspot.com/feeds/posts/default?alt=json&max-results=100",
) -> List[Dict[str, str]]:
    req = urllib.request.Request(feed_url, headers={"User-Agent": UA})
    data = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
    out = []
    for e in data.get("feed", {}).get("entry", []):
        link = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
        out.append({
            "title": e["title"]["$t"],
            "url": link,
            "published": e["published"]["$t"][:10],
        })
    return out


if __name__ == "__main__":
    posts = fetch_blogger_posts()
    plan = plan_backfill(posts, cpa_ratio_cap=0.20)
    out_path = Path("outputs/monetization_backfill_queue.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(plan['priority_backfill_targets'])}/{plan['total_posts']} targets -> {out_path}")
