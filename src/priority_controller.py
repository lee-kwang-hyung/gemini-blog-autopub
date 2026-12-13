"""
PriorityController: '1순위 수익 > 2순위 승인 후 광고 부착 > 3순위 발행' 강제 게이트키퍼.
- 승인 전(adsense_approved=False): 제휴·CPA 링크 0% 강제, 색인 저조 시 주간 발행 상한·클러스터 중복 차단.
- 승인 후(adsense_approved=True): 수익화 엔진(애드센스·트립닷컴·상위 20% CPA) 자동 활성화.
- 네이버: 승인 전후 모두 외부 CPA·쿠팡 직링크 영구 차단(저품질 방어) + GitHub 중복 생성 기본 차단.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class GateDecision:
    allow_publish: bool
    action: str
    enable_monetization: bool
    reason: str


DEFAULT_POLICY: Dict[str, Any] = {
    "blogger": {
        "adsense_approved": False,
        "indexed_pages_current": 4,
        "min_indexed_to_scale_publishing": 10,
        "pre_approval_weekly_cap": 3,
        "cluster_overlap_guard": True,
        "max_posts_per_cluster": 3,
        "post_approval_monetization": {
            "cpa_enabled": True,
            "cpa_ratio_cap": 0.20,
            "rel_attribute": "sponsored noopener noreferrer",
            "ftc_disclosure": "이 포스팅은 제휴 마케팅 활동의 일환으로, 링크를 통한 상담 신청 시 일정액의 수수료를 제공받습니다.",
        },
    },
    "naver": {
        "adpost_approved": False,
        "force_disable_coupang_and_cpa": True,
        "github_naver_draft_enabled": False,
    },
}


class PriorityController:
    def __init__(self, policy_path: str = "config/priority_policy.json") -> None:
        self.policy_path = Path(policy_path)
        if self.policy_path.exists():
            self.policy: Dict[str, Any] = json.loads(self.policy_path.read_text(encoding="utf-8"))
        else:
            self.policy = json.loads(json.dumps(DEFAULT_POLICY))

    @property
    def blogger_policy(self) -> Dict[str, Any]:
        return self.policy.get("blogger", {})

    @property
    def naver_policy(self) -> Dict[str, Any]:
        return self.policy.get("naver", {})

    def decide_blogger_action(
        self,
        blog_cfg: Dict[str, Any],
        existing_titles: List[str],
        candidate_topic: str,
        candidate_keyword: str,
        posts_this_week: int = 0,
    ) -> GateDecision:
        if not blog_cfg.get("enabled") or blog_cfg.get("mode") == "FROZEN":
            return GateDecision(False, "SKIP_FROZEN", False, "보조 블로그 동결 상태(1·2순위 집중)")

        bp = self.blogger_policy
        approved = bool(bp.get("adsense_approved", False)) and blog_cfg.get("mode") == "APPROVED"
        indexed = int(bp.get("indexed_pages_current", 0))
        min_idx = int(bp.get("min_indexed_to_scale_publishing", 10))
        weekly_cap = int(bp.get("pre_approval_weekly_cap", 3))

        # 2순위(승인·색인) 방어: 미승인 + 색인 부족 시 주간 발행 상한 강제
        if not approved and indexed < min_idx and posts_this_week >= weekly_cap:
            return GateDecision(
                False,
                "HOLD_LOW_INDEX",
                False,
                f"미승인·색인 {indexed}개(<{min_idx}) 상태에서 주간 상한({weekly_cap}편) 도달 → 발행 보류",
            )

        # 주제 클러스터 중복 방어 (범용 여행 수식어 제외, 실질 주제 토큰 기준 판정)
        if bp.get("cluster_overlap_guard", True):
            generic_words = {"해외", "해외여행", "여행", "국제선", "일본", "유럽", "동남아", "겨울", "인천공항", "비교", "기준", "방법", "정리"}
            cluster_tokens = [
                t for t in re.split(r"\s+", candidate_keyword.strip())
                if len(t) >= 2 and t not in generic_words
            ]
            if cluster_tokens:
                head = cluster_tokens[0]
                hits = sum(1 for t in existing_titles if head.lower() in (t or "").lower())
                max_cluster = int(bp.get("max_posts_per_cluster", 3))
                if hits >= max_cluster:
                    return GateDecision(
                        False,
                        "SKIP_CLUSTER_OVERLAP",
                        False,
                        f"클러스터 키워드 '{head}' 기존 {hits}편(상한 {max_cluster}편) 초과 → 카니발라이제이션 차단",
                    )

        if approved:
            return GateDecision(
                True,
                "PUBLISH_WITH_MONETIZATION",
                True,
                "애드센스 승인 완료 → 1순위 수익화 모드(광고+제휴+상위 20% CPA) 발행 허용",
            )

        return GateDecision(
            True,
            "PUBLISH_FOR_APPROVAL",
            False,
            "애드센스 심사 대기 → 2순위 승인 전용(제휴·CPA 0%, 고CPC 정보글) 발행 허용",
        )

    def can_inject_cpa(self, total_posts: int, cpa_posts: int) -> bool:
        bp = self.blogger_policy
        if not bp.get("adsense_approved", False):
            return False
        m = bp.get("post_approval_monetization", {})
        if not m.get("cpa_enabled", False):
            return False
        cap = float(m.get("cpa_ratio_cap", 0.20))
        next_ratio = (cpa_posts + 1) / max(1, total_posts + 1)
        return next_ratio <= cap

    def build_safe_cpa_box(self, label: str, url: str) -> str:
        m = self.blogger_policy.get("post_approval_monetization", {})
        rel = m.get("rel_attribute", "sponsored noopener noreferrer")
        ftc = m.get(
            "ftc_disclosure",
            "이 포스팅은 제휴 마케팅 활동의 일환으로, 링크를 통한 상담 신청 시 일정액의 수수료를 제공받습니다.",
        )
        return (
            '<div style="margin:24px 0;padding:16px;border:1px solid #cbd5e1;border-radius:10px;background:#f8fafc;">'
            f'<p style="margin:0 0 8px;font-size:13px;color:#475569;">{ftc}</p>'
            f'<a href="{url}" target="_blank" rel="{rel}" style="font-weight:700;color:#1d4ed8;text-decoration:underline;">'
            f'{label}</a></div>'
        )

    def should_run_github_naver_draft(self) -> bool:
        return bool(self.naver_policy.get("github_naver_draft_enabled", False))

    def enforce_naver_zero_affiliate(self) -> bool:
        """네이버는 승인 전후 모두 외부 CPA/쿠팡 직링크를 영구 차단(True 반환 시 차단)."""
        return bool(self.naver_policy.get("force_disable_coupang_and_cpa", True))
