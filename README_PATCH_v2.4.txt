=== gemini-blog-autopub v2.4 패치 (2026-12-24) ===

[수정 내역]
1. src/blogger_auto_healer.py
   - 깨진 내부링크(404, 초안 전환·삭제된 글 참조) 자동 탐지(BROKEN_INTERNAL_LINK) 및 자동 제거/살아있는 관련글 교체 추가
   - 제목 상투어(TITLE_CLICHE: 총정리·완벽 가이드·꿀팁·폭탄 피하는 법 등) 자동 정리 연동 (퍼머링크 URL 유지)
   - 1회 실행 최대 자동 수정 상한 5편 -> 15편 상향
2. .github/workflows/blogger-auto-healer.yml
   - max_fixes_per_run 기본값 5 -> 15 상향
3. config/priority_policy.json
   - 2026-12-24 Search Console 실측(indexed_pages_current: 0) 및 2027-01-03 도메인 전환 컷오프 명시

[적용 방법]
1. 이 압축 파일의 4개 파일을 lee-kwang-hyung/gemini-blog-autopub 저장소 루트에 덮어쓰기(커밋·푸시)합니다.
2. GitHub Actions 탭 -> 'Blogger Auto-Healer (Early Detection & Auto-Fix)' -> 'Run workflow'를 1회 실행합니다.
   (현재 라이브 12개 글의 깨진 내부링크 13건과 상투어 제목 8편이 자동 정리됩니다.)
