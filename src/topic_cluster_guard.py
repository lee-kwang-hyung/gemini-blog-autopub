"""동일 키워드 군 과밀 발행 방지(색인 저하 방어) 스캐폴딩 모듈."""
from collections import Counter
from typing import Dict, List, Tuple

DEFAULT_CLUSTERS = [
    "수하물", "항공권", "호텔", "여권", "렌터카", "eSIM", "로밍",
    "환전", "결항", "지연", "라운지", "면세점", "보험", "보조배터리",
]


def count_topic_clusters(live_titles: List[str], clusters: List[str] = None) -> Dict[str, int]:
    """공개 글 제목 목록에서 핵심 키워드 군별 누적 편수를 계산합니다."""
    target_clusters = clusters or DEFAULT_CLUSTERS
    counts: Dict[str, int] = Counter()
    for title in live_titles:
        low = (title or "").lower()
        for kw in target_clusters:
            if kw.lower() in low:
                counts[kw] += 1
    return dict(counts)


def filter_saturated_candidates(
    candidates: List[Tuple[str, ...]],
    live_titles: List[str],
    max_per_cluster: int = 3,
) -> List[Tuple[str, ...]]:
    """이미 max_per_cluster편 이상 쌓인 과밀 주제군을 후순위로 미루거나 제외합니다."""
    counts = count_topic_clusters(live_titles)
    fresh: List[Tuple[str, ...]] = []
    for item in candidates:
        title_or_topic = (item[0] if item else "").lower()
        saturated = any(
            kw.lower() in title_or_topic and cnt >= max_per_cluster
            for kw, cnt in counts.items()
        )
        if not saturated:
            fresh.append(item)
    return fresh
