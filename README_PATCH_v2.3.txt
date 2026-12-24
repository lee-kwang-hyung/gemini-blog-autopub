# gemini-blog-autopub v2.3 색인 품질 패치 (2026-12-24)

## 변경 요약 (2파일 최소 패치)
1. `src/main.py`
   - 제목 생성 프롬프트에서 반복 상투어(`완벽 가이드`, `완벽 대처 가이드`, `완벽 정리`, `총정리`, `폭탄`, `꿀팁`, 이모지) 금지
   - 생성된 제목을 `clean_title_text()`로 자동 정제
   - 공식 1차 출처 마크다운 링크(공항·관세청·외교부·항공사 등) 최소 2개 이상 본문 삽입 의무화
   - 시드 토픽의 `폭탄` 문구를 `요금 초과`로 정리

2. `src/qa_and_sanitizer.py`
   - `TITLE_CLICHE_PATTERNS`에 `요금 폭탄`, `주차비 폭탄`, `로밍 폭탄`, `꿀팁` 추가
   - `clean_title_text()`에서 상투어 자동 정리
   - `run_triple_qa()`에 4차(제목 상투어 차단)·5차(외부 공식 출처 최소 2개 검증, `MIN_EXTERNAL_SOURCES` 환경변수로 조정 가능) 게이트 추가

## GitHub 적용 방법 (1분)
1. 이 ZIP의 `src/main.py`, `src/qa_and_sanitizer.py` 2개 파일을 `lee-kwang-hyung/gemini-blog-autopub` 저장소의 `src/` 폴더에 업로드(덮어쓰기) 후 Commit합니다.
2. 기존 `autopub.yml`이나 GitHub Secrets는 수정할 필요가 없습니다.
