"""애드센스 승인(APPROVED) 이후에만 동작하는 이중 잠금 수익화 CTA 엔진.

규칙:
- REVIEW / FROZEN 모드 또는 global_hold=True 또는 cpa_enabled=False 이면 100% 빈 문자열 반환.
- 전체 발행 글 대비 CPA 비율 20% 이하(최근 5편 중 최대 1편) 강제.
- 본문 하단(85~100%)에만 최대 1~2개 건조한 박스 형태로 배치.
- 모든 외부 제휴 링크에 rel="sponsored noopener noreferrer" 및 공정위 표준 문구 강제.
- 금지 문구("무료 지급", "무조건 승인", "현금 100% 지급" 등) 검출 시 발행 차단.
"""
import html
import json
import os
from typing import Any, Dict, List, Tuple


def load_cpa_config(path: str = "config/cpa_campaigns.json") -> Dict[str, Any]:
    if not os.path.exists(path):
        return {"global_hold": True, "campaigns": []}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def check_banned_cpa_phrases(body_html: str, cfg: Dict[str, Any]) -> List[str]:
    text = body_html or ""
    return [p for p in cfg.get("banned_phrases", []) if p in text]


def can_inject_cpa(
    blog_cfg: Dict[str, Any],
    cpa_cfg: Dict[str, Any],
    recent_posts_with_cpa: int,
    recent_window: int = 5,
) -> Tuple[bool, str]:
    if blog_cfg.get("platform") == "naver":
        return False, "NAVER_EXTERNAL_CPA_FORBIDDEN"
    if blog_cfg.get("mode") != "APPROVED":
        return False, "NOT_APPROVED_MODE"
    if cpa_cfg.get("global_hold", True):
        return False, "GLOBAL_HOLD_ACTIVE"
    if not blog_cfg.get("cpa_enabled", False):
        return False, "BLOG_CPA_DISABLED"
    max_ratio = float(cpa_cfg.get("max_cpa_ratio", 0.2))
    if recent_window > 0 and (recent_posts_with_cpa / recent_window) >= max_ratio:
        return False, "CPA_20PCT_CAP_REACHED"
    return True, "OK"


def build_cpa_footer_box(
    blog_key: str,
    title: str,
    blog_cfg: Dict[str, Any],
    cpa_cfg: Dict[str, Any],
    recent_posts_with_cpa: int = 0,
) -> str:
    allowed, _reason = can_inject_cpa(blog_cfg, cpa_cfg, recent_posts_with_cpa)
    if not allowed:
        return ""

    low_title = (title or "").lower()
    matched = []
    for camp in cpa_cfg.get("campaigns", []):
        if camp.get("blog_key") != blog_key or not camp.get("active", False):
            continue
        url = (camp.get("url") or "").strip()
        if not url.startswith("http") or "REPLACE_" in url:
            continue
        if any(kw.lower() in low_title for kw in camp.get("keywords", [])):
            matched.append(camp)

    max_links = int(cpa_cfg.get("max_links_per_post", 2))
    matched = matched[:max_links]
    if not matched:
        return ""

    disclosure = html.escape(
        cpa_cfg.get(
            "default_disclosure",
            "이 포스팅은 제휴 마케팅 활동의 일환으로, 링크를 통한 상담 신청 시 일정액의 수수료를 제공받습니다.",
        )
    )
    items_html = []
    for c in matched:
        is_own = c.get("payout_type") == "OWN_B2B_LEAD"
        rel_attr = "noopener noreferrer" if is_own else "sponsored noopener noreferrer"
        items_html.append(
            f'<li style="margin:6px 0;">'
            f'<strong>{html.escape(c["cta_title"])}</strong> — '
            f'<a href="{html.escape(c["url"])}" target="_blank" rel="{rel_attr}" '
            f'style="color:#1d4ed8; text-decoration:underline;">{html.escape(c["cta_text"])}</a>'
            f"</li>"
        )

    return (
        '\n<div class="monetization-cta-box" style="margin:28px 0 18px; padding:16px 18px; '
        'background:#f8fafc; border:1px solid #cbd5e1; border-radius:10px;">'
        '<p style="margin:0 0 8px; font-size:13px; color:#475569;">'
        f"{disclosure}</p>"
        f'<ul style="margin:0; padding-left:18px; font-size:14.5px; color:#0f172a;">{"".join(items_html)}</ul>'
        "</div>\n"
    )
