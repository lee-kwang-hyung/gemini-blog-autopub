# 떠나볼 가이드 조기 결함 탐지 및 자동 수정(Auto-Healer) 패키지

## 포함 파일
1. `src/qa_and_sanitizer.py` — 발행 전 사전 차단 + 8대 품질 결함 정량 진단(`audit_post_quality`)
2. `src/blogger_auto_healer.py` — LIVE 글 전수 스캔, 자동 수정(`posts.patch`), 선택적 초안 격리(`posts.revert`), 리포트 생성
3. `.github/workflows/blogger-auto-healer.yml` — 매주 월·목 오전 06:30 KST 자동 실행 + 수동 실행(`workflow_dispatch`)

## 설치 및 실행 (1분)
1. 이 압축 파일을 `lee-kwang-hyung/gemini-blog-autopub` 저장소 루트에 덮어쓰기 후 푸시합니다.
2. GitHub 저장소 `Actions` 탭 → **Blogger Auto-Healer (Early Detection & Auto-Fix)** → `Run workflow` 클릭.
   - 처음 1회는 `dry_run: true`로 전체 결함 리포트(`outputs/health/latest_heal_report.md`)를 확인한 뒤, `dry_run: false`로 실행하세요.
   - 추가 시크릿 설정은 필요 없습니다(기존 `BLOGGER_CREDENTIALS_JSON`, `GEMINI_API_KEY`, `UNSPLASH_ACCESS_KEY` 그대로 사용).
