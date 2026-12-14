"""
주제 클러스터 허브 페이지 생성기 (Orphan Page 해소용).
- 떠나볼 가이드 공개 피드 전체 글을 고CPC 4대 클러스터로 자동 분류해
  /p/sitemap.html에 바로 붙여넣을 수 있는 HTML 허브 페이지를 생성합니다.
- 모든 글의 클릭 깊이(Click Depth)를 2로 줄여 구글봇 색인 회수를 가속합니다.
"""
from __future__ import annotations

import html
import json
from collections import OrderedDict
from pathlib import Path
from typing import Dict, List
import requests

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"

CLUSTERS = OrderedDict([
    ("보험·결제·환전·면세 (고CPC 금융)", ["보험", "환전", "카드", "결제", "DCC", "면세", "관세", "택스리펀", "ATM"]),
    ("항공권·수하물·지연 보상", ["항공", "수하물", "결항", "지연", "노쇼", "위약금", "마일리지", "탑승", "보조배터리", "액체"]),
    ("숙소·호텔·렌터카·통신", ["호텔", "숙소", "렌터카", "eSIM", "로밍", "유심", "유레일", "그랩", "디포짓"]),
    ("공항·출입국·여행 실전 가이드", []),
])


def classify_post(title: str) -> str:
    low = (title or "").lower()
    for cname, kws in CLUSTERS.items():
        if kws and any(k.lower() in low for k in kws):
            return cname
    return "공항·출입국·여행 실전 가이드"


def fetch_all_live_posts(feed_url: str = "https://genesislkh21.blogspot.com/feeds/posts/default?alt=json&max-results=150") -> List[Dict[str, str]]:
    r = requests.get(feed_url, headers={"User-Agent": UA}, timeout=20)
    r.raise_for_status()
    entries = r.json().get("feed", {}).get("entry", [])
    posts = []
    for e in entries:
        link = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
        if link:
            posts.append({
                "title": e["title"]["$t"].strip(),
                "url": link.strip(),
                "published": e["published"]["$t"][:10],
            })
    return posts


def render_hub_html(posts: List[Dict[str, str]]) -> str:
    grouped: Dict[str, List[Dict[str, str]]] = {k: [] for k in CLUSTERS}
    for p in posts:
        grouped[classify_post(p["title"])].append(p)

    sections = []
    for cname, items in grouped.items():
        if not items:
            continue
        lis = "".join(
            f'<li style="margin:7px 0;line-height:1.6;">'
            f'<a href="{html.escape(p["url"])}" style="color:#1d4ed8;text-decoration:none;font-weight:500;">'
            f'{html.escape(p["title"])}</a> '
            f'<span style="font-size:12px;color:#64748b;">({p["published"]})</span></li>'
            for p in items
        )
        sections.append(
            f'<section style="margin:22px 0;padding:18px 20px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">'
            f'<h2 style="margin:0 0 12px;font-size:18px;color:#0f172a;border-left:4px solid #2563eb;padding-left:10px;">'
            f'{html.escape(cname)} ({len(items)}편)</h2>'
            f'<ul style="margin:0;padding-left:20px;">{lis}</ul></section>'
        )

    return (
        '<div class="travel-hub-sitemap" style="max-width:860px;margin:0 auto;font-family:sans-serif;color:#1e293b;">'
        f'<p style="font-size:15px;line-height:1.7;margin-bottom:18px;">'
        f'<strong>떠나볼 가이드 전체 주제별 목차(총 {len(posts)}편)</strong>입니다. '
        f'해외여행 전 필요한 보험·결제·항공권·수하물·숙소·공항 규정을 주제별로 바로 찾을 수 있습니다.</p>'
        + "\n".join(sections)
        + "</div>\n"
    )


if __name__ == "__main__":
    posts = fetch_all_live_posts()
    hub_html = render_hub_html(posts)
    out = Path("outputs/sitemap_hub.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(hub_html, encoding="utf-8")
    print(f"Generated hub HTML for {len(posts)} live posts -> {out}")
