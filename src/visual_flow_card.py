"""블로거 무인 발행용 0원 HTML/CSS 3~4단계 시각 흐름 카드 렌더러."""
import html
from typing import List, Tuple


def render_step_flow_card(heading: str, steps: List[Tuple[str, str]]) -> str:
    """Unsplash 실사 외 추가 비용 0원으로 모바일 체류시간을 높이는 단계 카드를 생성합니다."""
    if not steps:
        return ""
    palette = ["#2563eb", "#0d9488", "#d97706", "#dc2626"]
    cards = []
    for idx, (step_title, step_desc) in enumerate(steps[:4], 1):
        color = palette[(idx - 1) % len(palette)]
        cards.append(
            '<div style="display:flex; gap:10px; align-items:flex-start; background:#ffffff; '
            'border:1px solid #e2e8f0; border-radius:8px; padding:10px 12px; margin:8px 0;">'
            f'<span style="flex:0 0 auto; background:{color}; color:#ffffff; font-weight:700; '
            f'font-size:12px; padding:3px 8px; border-radius:6px;">STEP {idx}</span>'
            '<div style="font-size:14px; line-height:1.55; color:#1e293b;">'
            f'<strong>{html.escape(step_title)}</strong><br>'
            f'<span style="color:#475569;">{html.escape(step_desc)}</span>'
            "</div></div>"
        )
    return (
        '\n<div class="step-flow-box" style="margin:22px 0; padding:16px; '
        'background:#f8fafc; border-left:4px solid #0f172a; border-radius:10px;">'
        f'<div style="font-size:16px; font-weight:700; color:#0f172a; margin-bottom:10px;">{html.escape(heading)}</div>'
        + "".join(cards)
        + "</div>\n"
    )
