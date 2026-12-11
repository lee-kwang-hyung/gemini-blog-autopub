# gemini-blog-autopub 승인·수익화·고수익화 마스터 스캐폴딩 (2026-12-11)

## 1. 적용 시점 구분 (절대 혼동 금지)
- **지금 바로 적용 가능 (Phase 1 승인·색인 가속용):**
  1. `patches/autopub_cron_patch.yml` → 12/14(월) 크론 재지연 시 `.github/workflows/autopub.yml` 반영
  2. `src/topic_cluster_guard.py` → `수하물 7편·항공권 6편` 같은 유사 주제 과밀 발행 자동 차단
  3. `src/visual_flow_card.py` → 블로거 본문에 0원 HTML/CSS 3~4단계 확인 순서 카드 삽입 (체류시간·색인 강화)
- **애드센스 승인 메일 수신 후에만 ON (Phase 2~3 수익화·고수익화):**
  4. `config/cpa_campaigns.json` (`global_hold: true` 기본 잠금)
  5. `src/monetization_engine.py` (`mode == "APPROVED"` AND `cpa_enabled == true` 이중 잠금 + 20% 상한 + `rel="sponsored noopener noreferrer"` + 공정위 표준 문구 + 금지어 차단)

## 2. 승인 후 30일 고수익화 실행 순서
1. 애드센스 승인 확인 → `config/blogs.json`에서 `떠나볼 가이드` `mode: "APPROVED"` 전환 + 애드센스 자동광고/본문광고 ON
2. Search Console 클릭 상위 5~10개 글 추출 → `config/cpa_campaigns.json`에서 트립닷컴·eSIM·여행자보험 캠페인 `active: true` 및 `global_hold: false` 전환
3. 30일간 클릭률(CTR)·유효 DB 승인률(보수 기준 표시 단가 × 0.5)·애드센스 RPM 변동 실측
4. RPM 안정화 후 Phase 3 도미노 확장: 1순위 `아빠의 사무실 해결 노트`(본업=자사 견적 폼, 인접=정수기·CCTV·기업인터넷 CPA) → 2순위 `아빠의 차고노트`(타이어·보험·장기렌트 CPA)
