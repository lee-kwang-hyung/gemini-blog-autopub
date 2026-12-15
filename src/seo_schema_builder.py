"""
SEO JSON-LD 구조화 데이터 자동 생성기 v2.2 (BlogPosting 단일 스키마).
- 2026년 5~6월 Google FAQ 리치 결과(FAQPage) 공식 지원 종료·문서 삭제를 반영해
  불필요한 FAQPage 블록을 제거하고 BlogPosting 엔티티·발행일·수정일·이미지 신호만 간결하게 출력합니다.
- 애드센스 정책 위반 요소(제휴·숨김 텍스트 등) 0%.
"""
from __future__ import annotations

import json


def build_json_ld_script(
    title: str,
    description: str,
    date_iso: str,
    blog_name: str = "떠나볼 가이드",
    blog_url: str = "https://genesislkh21.blogspot.com",
    image_url: str = "",
    body_text: str = "",
) -> str:
    """BlogPosting 단일 JSON-LD <script> 블록 반환 (하위 호환을 위해 body_text 인자 유지)."""
    _ = body_text
    payload = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": (title or "")[:110],
        "description": (description or "")[:160],
        "datePublished": date_iso,
        "dateModified": date_iso,
        "inLanguage": "ko-KR",
        "mainEntityOfPage": {"@type": "WebPage", "@id": blog_url},
        "author": {"@type": "Organization", "name": blog_name, "url": blog_url},
        "publisher": {"@type": "Organization", "name": blog_name, "url": blog_url},
        **({"image": [image_url]} if image_url else {}),
    }
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\/")
    return f'<script type="application/ld+json">{safe_json}</script>\n'