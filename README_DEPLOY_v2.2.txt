[gemini-blog-autopub v2.2 교체 파일 적용 방법 (1분 완료)]
1. 이 압축 파일의 압축을 풉니다. (src/main.py, src/seo_schema_builder.py 2개 파일)
2. GitHub(lee-kwang-hyung/gemini-blog-autopub) 저장소의 `src` 폴더로 이동합니다.
3. 우측 상단 `Add file` -> `Upload files`를 클릭하고, `main.py`와 `seo_schema_builder.py` 2개 파일을 드래그합니다.
4. 하단 `Commit changes` 버튼을 누르면 바로 덮어쓰기 반영됩니다.

[포함된 변경 사항]
- src/main.py: 블로거 1번 슬롯 예약 발행 시각 08:10 KST 변경 + 2026-04 뒤로가기 하이재킹 QA 차단 가드 추가
- src/seo_schema_builder.py: 2026년 5~6월 폐기된 FAQPage 제거, BlogPosting 단일 스키마 슬림화
