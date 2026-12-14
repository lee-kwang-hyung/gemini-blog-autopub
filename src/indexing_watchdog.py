"""
색인·크롤링 건전성 워치독 (12/20 .com 전환 컷오프 판정 보조).
- sitemap.xml 등록 URL 수 vs 실제 공개 피드 수 정합성,
  ads.txt·신뢰 페이지 4종 HTTP 200 여부, 12/20 컷오프 판정 결과를 JSON으로 출력합니다.
"""
from __future__ import annotations

import datetime
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict
import requests

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
BLOG_ROOT = "https://genesislkh21.blogspot.com"


def run_health_check(indexed_count: int = 4, cutoff_date: str = "2026-12-20") -> Dict[str, Any]:
    s = requests.Session()
    s.headers.update({"User-Agent": UA})

    feed = s.get(f"{BLOG_ROOT}/feeds/posts/default?alt=json&max-results=150", timeout=15).json()
    live_count = int(feed.get("feed", {}).get("openSearch$totalResults", {}).get("$t", 0))

    sm_xml = s.get(f"{BLOG_ROOT}/sitemap.xml", timeout=15).text
    sm_root = ET.fromstring(sm_xml)
    sitemap_urls = len(sm_root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc"))

    endpoints = {}
    for p in ["/ads.txt", "/robots.txt", "/p/about.html", "/p/blog-page.html", "/p/contact.html", "/p/sitemap.html"]:
        try:
            endpoints[p] = s.get(BLOG_ROOT + p, timeout=10).status_code
        except Exception as ex:
            endpoints[p] = f"ERR:{ex}"

    today = datetime.date.today().isoformat()
    need_custom_domain = (today >= cutoff_date) and (indexed_count < 10)
    return {
        "checked_date": today,
        "cutoff_date": cutoff_date,
        "live_posts": live_count,
        "sitemap_urls": sitemap_urls,
        "indexed_pages_reported": indexed_count,
        "endpoints": endpoints,
        "decision": "SWITCH_TO_CUSTOM_COM_DOMAIN" if need_custom_domain else "WAIT_AND_INDEX_BOOST",
    }


if __name__ == "__main__":
    rep = run_health_check()
    out = Path("outputs/indexing_health_report.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=2))
