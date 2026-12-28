[떠나볼 가이드 우선순위 3가지 일괄 패치 패키지 - 2026-12-28]

포함 파일 (lee-kwang-hyung/gemini-blog-autopub 저장소 루트에 그대로 덮어쓰기):
1. config/blogs.json
   - 허용 라벨 3개 고정: ["해외여행", "공항·항공", "여행준비"]
2. src/main.py
   - 예약 발행 시각 랜덤화: 08:10 고정 -> 날짜 시드 기반 07:48~09:23 KST 자동 분산
   - 하드 품질 가드레일: 제목 금지 상투어(완벽 가이드/총정리/폭탄/꿀팁/이모지), 본문 AI 상투어, 공식 1차 출처 링크 2개 미만 시 자동 재시도
   - 신규 글 라벨 3개 고정 풀 중 최대 2개로 자동 매핑
3. src/blogger_label_consolidator.py + .github/workflows/blogger-label-consolidator.yml
   - 기존 공개 글 45편의 34개 중복/빈 라벨을 3개 고정 라벨로 API 일괄 통합

적용 순서:
1) 압축 해제 후 lee-kwang-hyung/gemini-blog-autopub 저장소 루트에 덮어쓰고 커밋·푸시
2) GitHub Actions 탭 -> 'Blogger Label Consolidator (34 -> 3)' -> Run workflow 클릭
   (먼저 미리보기하려면 dry_run 체크 후 실행)
3) (선택, 10초) Blogger 관리자 -> 설정 -> 기본 -> 설명(Subtitle)에 아래 1줄 붙여넣기:
   해외여행·공항 규정·항공권·환전·여행자보험 실전 정보를 공식 출처 기준으로 정리하는 여행 가이드
