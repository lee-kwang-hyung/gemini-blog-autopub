"""
SEO JSON-LD 구조화 데이터 자동 생성기 (BlogPosting + FAQPage).
- 0원 비용으로 구글봇의 엔티티·발행일·FAQ 인식을 강화해 색인률과 검색 CTR을 끌어올립니다.
- 애드센스 정책 위반 요소(제휴·숨김 텍스트 등) 0%.
"""
from __future__ import annotations

import json
import re
from typing import List, Tuple


def extract_faq_pairs(md_or_html: str) -> List[Tuple[str, str]]:
    """본문에서 Q./A. 또는 Q1./답변 형태의 FAQ 쌍을 최대 5개 추출합니다."""
    text = re.sub(r"<br\s*/?>", "\n", md_or_html or "", flags=re.IGNORECASE)
    text = re.sub(r"</p>|</li>|</h[1-6]>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    pairs: List[Tuple[str, str]] = []
    i = 0
    while i < len(lines) and len(pairs) < 5:
        m = re.match(r"^(?:Q\d*\.|Q:|질문\s*\d*[:.])\s*(.+)$", lines[i], re.IGNORECASE)
        if m:
            q = m.group(1).strip()
            a_parts = []
            j = i + 1
            while j < len(lines):
                if re.match(r"^(?:Q\d*\.|Q:|질문\s*\d*[:.]|##)", lines[j], re.IGNORECASE):
                    break
                cleaned_a = re.sub(r"^(?:A\d*\.|A:|답변[:.])\s*", "", lines[j], flags=re.IGNORECASE).strip()
                if cleaned_a:
                    a_parts.append(cleaned_a)
                if len(" ".join(a_parts)) >= 180:
                    break
                j += 1
            if q and a_parts:
                pairs.append((q, " ".join(a_parts)[:400]))
                i = j
                continue
        i += 1
    return pairs


def build_json_ld_script(
    title: str,
    description: str,
    date_iso: str,
    blog_name: str = "떠나볼 가이드",
    blog_url: str = "https://genesislkh21.blogspot.com",
    image_url: str = "",
    body_text: str = "",
) -> str:
    """BlogPosting + (FAQ 존재 시) FAQPage JSON-LD <script> 블록 반환."""
    graph = [
        {
            "@type": "BlogPosting",
            "headline": (title or "")[:110],
            "description": (description or "")[:160],
            "datePublished": date_iso,
            "dateModified": date_iso,
            "inLanguage": "ko-KR",
            "author": {"@type": "Organization", "name": blog_name, "url": blog_url},
            "publisher": {"@type": "Organization", "name": blog_name, "url": blog_url},
            **({"image": [image_url]} if image_url else {}),
        }
    ]
    faqs = extract_faq_pairs(body_text)
    if faqs:
        graph.append(
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a},
                    }
                    for q, a in faqs
                ],
            }
        )

    payload = {"@context": "https://schema.org", "@graph": graph}
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\/")
    return f'<script type="application/ld+json">{safe_json}</script>\n'
