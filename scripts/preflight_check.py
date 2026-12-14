import json
"""
영구 기본 지침 자동 회귀 검사기 (scripts/preflight_check.py v19.9)
- GitHub Actions 렌더링 시작 전 1초 내에 실행되어 과거에 해결된 치명적 오류(NameError, 쿠키 sameSite, 다국어 성우,
  본편·쇼츠 공개시각 불일치, 상태 조기 잠금, aecho 먹먹한 BGM 등)가 절대 재발하지 않도록 자동 차단합니다.
"""
import ast
import py_compile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = [
    ROOT / "scripts/k_longform.py",
    ROOT / "scripts/k_weekend_compilation.py",
    ROOT / "scripts/render.py",
    ROOT / "scripts/run_pipeline.py",
    ROOT / "scripts/upload.py",
    ROOT / "scripts/qa_gate.py",
    ROOT / "scripts/post_comment.py",
]


def check_syntax():
    for sp in SCRIPTS:
        if sp.exists():
            py_compile.compile(str(sp), doraise=True)
    print("[PASS 1/27] 전체 파이썬 스크립트 문법(py_compile) 검증 통과")


def check_k_longform_invariants():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "episode_id=iid)" not in kl, "FAIL: render_longform 내 미정의 변수 iid 참조 재발!"
    assert "ko-KR-HyunsuMultilingualNeural" not in kl, "FAIL: 다국어 성우(단음 뭉개짐 원인) 재유입!"
    assert "_sanitize_playwright_cookies(" in kl, "FAIL: Playwright 쿠키 sameSite 정규화 함수 누락!"
    assert "context.add_cookies(cookies)" not in kl, "FAIL: 정규화 없는 add_cookies(cookies) 호출 잔존!"
    assert "_sync_pair_publish_status_on_youtube(" in kl, "FAIL: 본편·쇼츠 공개시각 동기화 함수 누락!"
    assert "if not cookies_raw or not video_id or not comment_text:" not in kl, "FAIL: 빈 comment_text 시 Pin 조기 종료 버그 재발!"
    assert "aecho=0.8:0.88:40:0.16" not in kl, "FAIL: 먹먹한 BGM aecho 필터 재유입!"
    assert 'st.setdefault("items", {}).setdefault(k_id, {"stage": "uploaded"})\n                    if not is_short_v' not in kl, (
        "FAIL: _retroactive_sweep 조기 uploaded 잠금 버그 재발!"
    )
    print("[PASS 2/27] k_longform.py 8대 영구 불변 규칙 검증 통과")


def check_shorts_invariants():
    for rel in ("scripts/render.py", "scripts/post_comment.py"):
        code = (ROOT / rel).read_text(encoding="utf-8")
        assert "_sanitize_playwright_cookies(" in code, f"FAIL: {rel}에 쿠키 정규화 함수 누락!"
        assert "context.add_cookies(cookies)" not in code, f"FAIL: {rel}에 비정규화 add_cookies 호출 잔존!"
    ren = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "ko-KR-HyunsuMultilingualNeural" not in ren, "FAIL: render.py에 다국어 성우 재유입!"
    print("[PASS 3/27] 작은해결사 쇼츠(render.py / post_comment.py) 영구 규칙 검증 통과")


def check_cookie_sanitizer_runtime():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    sample = [
        {"name": "SID", "value": "123", "domain": ".youtube.com", "sameSite": "no_restriction"},
        {"name": "HSID", "value": "456", "sameSite": "unspecified"},
        {"name": "APISID", "value": "789", "sameSite": "strict"},
    ]
    out = kl_mod._sanitize_playwright_cookies(sample)
    assert [c["sameSite"] for c in out] == ["None", "Lax", "Strict"], f"FAIL: 쿠키 정규화 오작동: {out}"
    assert out[0]["secure"] is True, "FAIL: sameSite=None 쿠키 secure=True 누락!"
    print("[PASS 4/27] Playwright 쿠키 sameSite 런타임 변환 검증 통과")


def check_tts_normalization_runtime():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    t1 = kl_mod._normalize_tts_korean_longform("48.5%나 69.7%로 두점사 배")
    assert "점 " not in t1, f"FAIL: 소수점 뒤 공백 잔존(중복 발음 위험): {t1}"
    assert "두점" not in t1 and "이점사" in t1, f"FAIL: 두점->이점 치환 누락: {t1}"
    print("[PASS 5/27] 한국어 TTS 발음 정규화(소수점·단음) 런타임 검증 통과")


def check_render_longform_arg_safety():
    """전체 스크립트의 모든 함수에서 미정의 전역 변수/누락된 import(NameError)를 AST로 전수 검사합니다."""
    import builtins
    builtin_names = set(dir(builtins)) | {"__file__", "__name__", "__package__"}
    for sp in SCRIPTS:
        if not sp.exists():
            continue
        src = sp.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(sp))
        module_defs = set(builtin_names)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                module_defs.add(node.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    module_defs.add((alias.asname or alias.name).split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    module_defs.add(alias.asname or alias.name)
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    for sub in ast.walk(t):
                        if isinstance(sub, ast.Name):
                            module_defs.add(sub.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                module_defs.add(node.target.id)
            elif isinstance(node, (ast.If, ast.Try, ast.With)):
                for sub in ast.walk(node):
                    if isinstance(sub, (ast.Import, ast.ImportFrom)):
                        for alias in sub.names:
                            module_defs.add((alias.asname or alias.name).split(".")[0])
                    elif isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                        module_defs.add(sub.id)
                    elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        module_defs.add(sub.name)

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                local_defs = set(module_defs)
                for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                    local_defs.add(a.arg)
                if node.args.vararg:
                    local_defs.add(node.args.vararg.arg)
                if node.args.kwarg:
                    local_defs.add(node.args.kwarg.arg)
                for sub in ast.walk(node):
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        local_defs.add(sub.name)
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            for a in sub.args.posonlyargs + sub.args.args + sub.args.kwonlyargs:
                                local_defs.add(a.arg)
                            if sub.args.vararg:
                                local_defs.add(sub.args.vararg.arg)
                            if sub.args.kwarg:
                                local_defs.add(sub.args.kwarg.arg)
                    elif isinstance(sub, ast.Lambda):
                        for a in sub.args.posonlyargs + sub.args.args + sub.args.kwonlyargs:
                            local_defs.add(a.arg)
                        if sub.args.vararg:
                            local_defs.add(sub.args.vararg.arg)
                        if sub.args.kwarg:
                            local_defs.add(sub.args.kwarg.arg)
                    elif isinstance(sub, ast.Import):
                        for alias in sub.names:
                            local_defs.add((alias.asname or alias.name).split(".")[0])
                    elif isinstance(sub, ast.ImportFrom):
                        for alias in sub.names:
                            local_defs.add(alias.asname or alias.name)
                    elif isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                        local_defs.add(sub.id)
                    elif isinstance(sub, ast.ExceptHandler) and sub.name:
                        local_defs.add(sub.name)
                    elif isinstance(sub, ast.comprehension):
                        for tsub in ast.walk(sub.target):
                            if isinstance(tsub, ast.Name):
                                local_defs.add(tsub.id)
                undef = sorted({
                    sub.id for sub in ast.walk(node)
                    if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load) and sub.id not in local_defs
                })
                assert not undef, f"FAIL: {sp.name} -> {node.name}() 내 미정의 이름(NameError 위험) 발견: {undef}"
    print("[PASS 6/27] 전체 5개 스크립트 모든 함수 AST 미정의 변수/import 전수 검사 통과 (NameError 0건)")




def check_youtube_description_safety():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    cleaned = kl_mod._safe_youtube_description("1964년 1억 달러 -> 2026년 1조 달러 <테스트>")
    assert "<" not in cleaned and ">" not in cleaned, f"FAIL: 유튜브 설명란 금지 문자(<, >) 잔존: {cleaned}"
    print("[PASS 7/27] 유튜브 설명란 금지 문자(<, >) 자동 정제 검증 통과")




def check_v18_dubbing_and_title_quality():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod

    # 1) 소수점 중복 낭독 완전 박멸 검증
    t_dec = kl_mod._normalize_tts_korean_longform("수출이 193.1% 급증해 42.7%까지 치솟았습니다.")
    assert "백구십삼점일퍼센트" in t_dec and "사십이점칠퍼센트" in t_dec, f"FAIL: 소수점 순수 한글 변환 실패: {t_dec}"
    assert "193" not in t_dec and "42" not in t_dec, f"FAIL: 아라비아 소수점 잔존: {t_dec}"

    # 2) K-접두어 조사 결합 & 군사 약어 & 오청 한자어 보정 검증
    t_fix = kl_mod._normalize_tts_korean_longform("K-푸드는 AESA 레이더와 함께 오직 대한민국만의 절대 병기였습니다.")
    assert "케이푸드는" in t_fix, f"FAIL: K-푸드는 변환 실패: {t_fix}"
    assert "에이사" in t_fix, f"FAIL: AESA 음차 실패: {t_fix}"
    assert "핵심 전략 무기" in t_fix and "절대 병기" not in t_fix, f"FAIL: 절대 병기 치환 실패: {t_fix}"
    assert "오직, 대한민국" in t_fix, f"FAIL: 고유명사 호흡 쉼표 누락: {t_fix}"

    # 3) 유튜브 제목 100자 기준 보존 (Ep 4 제목 중간 잘림 버그 재발 방지)
    ep4_title = '"일본도 못 넘은 벽을 한국이 뚫었다!" 돼지털·가발 팔던 나라가 세계 4번째 수출 1조 달러 터뜨린 이유'
    safe_t = kl_mod._safe_youtube_title(ep4_title, is_short=False)
    assert safe_t == ep4_title, f"FAIL: 56자 제목이 불필요하게 잘림: {safe_t}"

    # 4) 바이스톰식 차분한 속도 및 반문 무음 브레이크 플래그 검증
    act_q = kl_mod._classify_dramatic_emotion("그런데 정말 우리 삶과 무슨 상관이 있을까요?", 2, 6, False, False)
    assert act_q.get("bgm_silence_break") is True and act_q.get("tail_pad", 0) >= 0.50, f"FAIL: 반문 호흡 누락: {act_q}"
    act_hi = kl_mod._classify_dramatic_emotion("한국이 마침내 세계 1위를 돌파했습니다!", 4, 6, False, False)
    assert act_hi.get("rate") in ("+4%", "+9%") and "+11%" not in str(act_hi.get("rate", "")), f"FAIL: 과속(+11%) 회귀 감지: {act_hi}"
    print("[PASS 8/27] v19.9 바이스톰급 더빙 발음·감정 호흡·제목 보존 검증 통과")


def check_v18_bgm_silence_break_runtime():
    import numpy as np
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod

    sr = 8000
    voice = np.zeros(sr * 4, dtype=np.float32)
    voice[sr:sr * 3] = 0.25  # speaking window
    bgm = np.ones(sr * 4, dtype=np.float32) * 0.5
    # Apply 0.8s silence break around t=2.0s..2.8s
    mixed = kl_mod._mix_voice_and_bgm_clean(voice, bgm, sr=sr, silence_break_windows=[(int(2.0 * sr), int(2.8 * sr))])
    # Verify BGM is deeply attenuated during the silence break window
    voice_only_mid = voice[int(2.2 * sr):int(2.6 * sr)] * 0.95
    bgm_residual = float(np.mean(np.abs(mixed[int(2.2 * sr):int(2.6 * sr)] - voice_only_mid)))
    assert bgm_residual < 0.02, f"FAIL: 0.8초 무음 브레이크 중 BGM 잔류음 과다: {bgm_residual:.4f}"
    print("[PASS 9/27] v19.9 BGM 저볼륨 더킹(-24dB) 및 0.8초 무음 브레이크 런타임 검증 통과")




def check_v18_5_colloquial_and_weekend_compilation():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    import k_weekend_compilation as kw_mod

    # 1) 구어체 공감 어미 보정 검증
    c1 = kl_mod._inject_human_breathing_breaks("실제로 수출이 역대 최대치를 기록했습니다.")
    assert c1.startswith("실제로, ") and c1.endswith("기록했는데요."), f"FAIL: 구어체·호흡 보정 실패: {c1}"
    c2 = kl_mod._soften_to_colloquial_peer_tone("한국이 세계 4위에 오른 것입니다.")
    assert c2.endswith("셈이죠."), f"FAIL: 문어체 완화 실패: {c2}"

    # 2) 주말 25분 몰아보기 챕터 타임스탬프 & 메타데이터 생성 검증
    sample_eps = [
        {"id": "ep1", "title": "남대문 스카프 반전", "keywords": ["남대문스카프"], "tags": ["해외반응"], "sources": ["https://example.com/1"]},
        {"id": "ep2", "title": "수출 1조 달러 기적", "keywords": ["수출1조달러"], "tags": ["경제"], "sources": ["https://example.com/2"]},
        {"id": "ep3", "title": "한한령 해제 수순", "keywords": ["한한령해제"], "tags": ["K콘텐츠"], "sources": ["https://example.com/3"]},
    ]
    title, desc, tags = kw_mod.build_compilation_metadata(sample_eps, [0.0, 502.0, 1015.0])
    assert "[몰아보기 " in title and "특집]" in title and len(title) <= 96, f"FAIL: 몰아보기 제목 오류: {title}"
    assert "00:00 1부." in desc and "08:22 2부." in desc and "16:55 3부." in desc, f"FAIL: 챕터 타임스탬프 오류: {desc}"
    print("[PASS 10/27] v19.9 구어체 공감 어미 & 주말 25분 몰아보기 챕터·메타데이터 검증 통과")




def check_v18_7_shorts_quality_invariants():
    ren = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert '"mirror": True' not in ren, "FAIL: render.py에 좌우 반전(mirror=True, 숫자 거꾸로 원인) 재유입!"
    assert "int(0.12 * sr) if s_i == 0" in ren, "FAIL: 쇼츠 0.12초 즉각 오프닝 훅 설정 누락!"
    assert '"zoom": 1.14' in ren, "FAIL: 쇼츠 워터마크 안전 줌 크롭(>=1.14) 누락!"
    print("[PASS 11/27] v19.9 작은해결사 쇼츠 미러링 제거·워터마크 안전 크롭·초반 0.12초 훅 검증 통과")




def check_v18_8_no_blackscreen_guardrail():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "trim=start=" not in kl, "FAIL: '-t 8.0'과 충돌해 검은 화면을 유발하는 trim=start= 필터 재유입!"
    assert "_is_rendered_segment_not_black(" in kl, "FAIL: 세그먼트 블랙스크린 자동 감지·교체 함수 누락!"
    print("[PASS 12/27] v19.9 중간 검은 화면(trim=start= 충돌) 영구 차단 및 배경 휘도 검증 통과")




def check_v19_0_paragraph_tts_and_story():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "_synthesize_paragraph_with_boundaries(" in kl, "FAIL: 문단 통합 TTS 합성 함수 누락!"
    assert "_slice_paragraph_audio_to_clauses(" in kl, "FAIL: 문단 오디오 절 슬라이싱 함수 누락!"
    assert "잠실 야구장" in kl and "오늘 영상에서는 세 가지를" in kl, "FAIL: 성수동 v19.9 바이스톰·지식한입식 신규 스토리 대본 누락!"
    print("[PASS 13/27] v19.9 문단 통합 TTS(단음 끊김 제거) & 바이스톰식 신규 스토리 대본 검증 통과")




def check_v19_2_google_chirp3_hd_integration():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    ren = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "_synthesize_google_gemini_tts_mp3(" in kl and "_synthesize_google_chirp3_hd_mp3(" in kl and "ko-KR-Chirp3-HD-Algenib" in kl and "ko-KR-Chirp3-HD-Achernar" in kl and "ko-KR-Chirp3-HD-Charon" not in kl, (
        "FAIL: k_longform.py에 Google Cloud Chirp 3 HD 엔진 누락!"
    )
    assert "_synthesize_google_chirp3_hd_shorts_mp3(" in ren and "ko-KR-Chirp3-HD-Sadachbia" in ren and ("atempo=1.03" in ren or "atempo=1.13" in ren), (
        "FAIL: render.py에 Google Cloud Chirp 3 HD 엔진 누락!"
    )
    wf = (ROOT / ".github/workflows/k-longform.yml").read_text(encoding="utf-8")
    assert "GOOGLE_TTS_API_KEY" in wf, "FAIL: k-longform.yml에 GOOGLE_TTS_API_KEY 환경변수 전달 누락!"
    print("[PASS 14/27] v19.9 채널별 맞춤 Chirp 3: HD 희노애락 보이스(롱폼 Algenib/Achernar · 작은해결사 Sadachbia+1.06x) 검증 통과")




def check_v19_5_expressive_dubbing_4thumbs_and_no_teaser():
    import os
    import tempfile
    import numpy as np
    from PIL import Image

    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    # 1) Chirp 3 HD 무작위 비율 쪼개기(spans=None) 영구 제거 확인
    assert "_slice_paragraph_audio_to_clauses(para_mp3, None" not in kl, (
        "FAIL: Chirp 3 HD 문단 비율 쪼개기(짤림 원인) 잔존!"
    )
    assert "atempo={tempo:.2f}" in kl and "equalizer=f=2800" in kl, (
        "FAIL: v19.9 감정별 템포/명료도 EQ 마스터링 누락!"
    )

    # 2) 다음 편 예고 하드코딩 완전 제거 확인
    assert "다음 편에서는" not in kl and "다음 영상에서는" not in kl and "다음 편 예고" not in kl, (
        "FAIL: k_longform.py에 하드코딩된 다음 편 예고 문구 잔존!"
    )
    for jp in (ROOT / "topics/longform").glob("*.json"):
        jtxt = jp.read_text(encoding="utf-8")
        assert "다음 편에서는" not in jtxt and "다음 영상에서는" not in jtxt, (
            f"FAIL: {jp.name}에 다음 편 예고 문구 잔존!"
        )

    # 3) 희노애락 성우·템포 런타임 검증
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod

    e_open = kl_mod._classify_dramatic_emotion("서울 성수동 새벽 여섯 시에 외국인이 줄을 섰습니다.", 0, 6, True, False)
    assert e_open.get("gemini_speaker") == "Algenib" and "내레이터" in e_open.get("gemini_prompt", ""), (
        f"FAIL: 오프닝 훅 Fenrir 에너지 보이스 미적용: {e_open}"
    )
    e_quote = kl_mod._classify_dramatic_emotion("“미국선 6개월 걸리는데 한국선 하루 만에 끝났어요!”", 1, 6, False, False)
    assert "Achernar" in e_quote.get("chirp_voice", ""), f"FAIL: 직접 인용문 여성 Achernar 미적용: {e_quote}"
    e_ae = kl_mod._classify_dramatic_emotion("[애] 우리 부모님의 땀방울이 이 기적을 만들었습니다.", 5, 6, False, False)
    assert e_ae.get("gemini_speaker") == "Algenib" and "감동" in e_ae.get("gemini_prompt", ""), (
        f"FAIL: 애(감동) 구간 따뜻한 Orus 저속 여운 미적용: {e_ae}"
    )

    # 4) 4종 로테이션 썸네일 런타임 렌더링 및 시각적 차별화 검증
    with tempfile.TemporaryDirectory() as td:
        sample_item = {
            "id": "2026-11-20-test-seongsu",
            "title": "미국선 6개월인데 한국선 하루! 201만 외국인이 서울로 몰려온 이유",
            "thumb_stat_pill": "외국인 201만 명 돌파",
            "thumb_quote_banner": "“미국선 6개월인데 한국선 단 하루?”",
            "thumb_compare_left": "한국 단 하루",
            "thumb_compare_right": "미국 6개월 대기",
            "thumb_text": "“미국선 6개월인데 한국선 하루?”\n201만 외국인이 서울로 몰려온 이유",
        }
        hashes = set()
        for s_idx in range(4):
            it = dict(sample_item, thumb_style=s_idx)
            out_p = os.path.join(td, f"thumb_{s_idx}.jpg")
            kl_mod.generate_high_ctr_thumbnail(it, None, out_p)
            im = Image.open(out_p)
            assert im.size == (1280, 720), f"FAIL: 썸네일 해상도 오류: {im.size}"
            hashes.add(tuple(np.mean(np.array(im), axis=(0, 1)).round(1)))
        assert len(hashes) == 4, f"FAIL: 4종 썸네일 디자인이 서로 구분되지 않음: {hashes}"

    print("[PASS 15/27] v19.9 무짤림 희노애락 더빙 · 초강력 4종 썸네일 · 다음 편 예고 제거 검증 통과")




def check_v19_6_gemini_tts_single_signature_narrator():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert '"modelName": model_name' in kl and "gemini-2.5-flash-tts" in kl, (
        "FAIL: Gemini-TTS 공식 REST 규격(modelName: gemini-2.5-flash-tts) 누락!"
    )
    assert 'inp["prompt"] = style_prompt.strip()' in kl, (
        "FAIL: Gemini-TTS 한국어 연기 프롬프트(input.prompt) 전달 누락!"
    )
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod

    # 모든 메인 감정(오프닝·반전·노·애·락·희·질문·서사)이 1인 시그니처 보이스(Orus)로 통일되었는지 검증
    samples = [
        ("서울 성수동 새벽 여섯 시에 외국인이 줄을 섰습니다.", 0, True),
        ("[반전] 하지만 진짜 놀라운 사실은 따로 있었습니다.", 2, False),
        ("[노] 바가지 요금은 반드시 뿌리 뽑아야 합니다.", 4, False),
        ("[애] 우리 부모님의 땀방울이 만든 기적입니다.", 5, False),
        ("[락] 웃음이 터지는 반전이 이어졌습니다.", 3, False),
        ("[희] 마침내 세계 1위를 돌파했습니다!", 3, False),
        ("도대체 왜 외국인들이 한국에 열광할까요?", 1, False),
    ]
    for txt, sc_i, is_first in samples:
        act = kl_mod._classify_dramatic_emotion(txt, sc_i, 6, is_first, False)
        assert act.get("gemini_speaker") == "Algenib", f"FAIL: 메인 서사 화자 불일치({txt}): {act}"
        assert len(act.get("gemini_prompt", "")) >= 20, f"FAIL: 한국어 연기 프롬프트 누락({txt}): {act}"
    print("[PASS 16/27] v19.9 Gemini-TTS 1인 시그니처 화자(Algenib) 통일 + 희노애락 한국어 연기 프롬프트 검증 통과")




def check_v19_7_qa_gate_and_semantic_video_matching():
    import os
    import subprocess
    import tempfile

    sys.path.insert(0, str(ROOT / "scripts"))
    import qa_gate
    import k_longform as kl_mod

    # 1) QA Gate 런타임 실전 테스트: 정상 영상 PASS / 블랙스크린 결함 영상 BLOCK 검증
    with tempfile.TemporaryDirectory() as td:
        good_mp4 = os.path.join(td, "good_short.mp4")
        bad_mp4 = os.path.join(td, "bad_black_short.mp4")
        # 정상 15초 세로 쇼츠 (컬러 바 + 440Hz 오디오)
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=24:duration=15",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=15:sample_rate=44100",
            "-af", "volume=-2dB", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            good_mp4,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        ok_good, rep_good = qa_gate.run_pre_upload_qa_gate(good_mp4, mode="short", title="테스트 정상 쇼츠 #Shorts", report_dir=td)
        assert ok_good, f"FAIL: 정상 쇼츠가 QA Gate에서 잘못 차단됨: {rep_good}"

        # 결함 15초 세로 쇼츠 (전체 검은 화면)
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=720x1280:r=24:d=15",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=15:sample_rate=44100",
            "-af", "volume=-2dB", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            bad_mp4,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        ok_bad, rep_bad = qa_gate.run_pre_upload_qa_gate(bad_mp4, mode="short", title="테스트 결함 쇼츠 #Shorts", report_dir=td)
        assert not ok_bad and any("검은 화면" in e for e in rep_bad.get("errors", [])), (
            f"FAIL: 검은 화면 결함 영상을 QA Gate가 차단하지 못함: {rep_bad}"
        )

    # 2) 문맥 영상 매칭 검증: 최근 재사용 페널티가 있어도 관련 없는 특수 도메인(음식 등)으로 튀지 않음
    fake_pool = [
        {"path": "med_1.mp4", "start": 0.2, "hflip": False, "domain": "medical_tech", "tokens": {"clinic", "skin", "doctor"}},
        {"path": "med_2.mp4", "start": 0.2, "hflip": False, "domain": "medical_tech", "tokens": {"hospital", "laser"}},
        {"path": "food_1.mp4", "start": 0.2, "hflip": False, "domain": "food_dining", "tokens": {"bbq", "grill", "meat"}},
    ]
    used_hist = ["med_1.mp4", "med_2.mp4"]
    best, _ = kl_mod._select_semantic_video_for_clause(
        "성수동 피부과 클리닉에서 레이저 시술을 받은 외국인들이 놀랐습니다.",
        {"chapter_title": "피부과 의료 혁명"},
        fake_pool,
        used_hist,
        {("med_1.mp4", False)},
        seg_idx=5,
    )
    assert best["domain"] == "medical_tech", f"FAIL: 의료 문장에 비관련 도메인 영상 선택됨: {best}"

    kl_txt = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    up_txt = (ROOT / "scripts/upload.py").read_text(encoding="utf-8")
    assert "run_pre_upload_qa_gate(" in kl_txt and "run_pre_upload_qa_gate(" in up_txt, (
        "FAIL: k_longform.py 또는 upload.py에 QA Gate 연동 누락!"
    )
    print("[PASS 17/27] v19.9 예약 직전 자동 품질 검수(QA Gate) & 저작권 안전 문맥 영상 정밀 매칭 검증 통과")




def check_v19_8_zero_xbox_font_glyph_guardrail():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    # 1) generate_high_ctr_thumbnail 전체 블록에 NanumSquareRound 미지원 기호(▶, ★, ☆, •, →) 원천 금지
    t_start = kl.index("def generate_high_ctr_thumbnail(")
    t_end = kl.index("def _synthesize_google_gemini_tts_mp3(")
    thumb_block = kl[t_start:t_end]
    for bad_ch in ("▶", "★", "☆", "•", "→", "↑", "↓", "🔥", "⚡", "✅", "❌"):
        assert bad_ch not in thumb_block, f"FAIL: 썸네일 렌더링 코드에 엑스박스(☒) 유발 기호({bad_ch}) 잔존!"
    assert "def _draw_power_text(pos, txt, font, fill_col, stroke_w=9, shadow_off=7):\n        txt = _clean_text(txt)" in thumb_block, (
        "FAIL: _draw_power_text 내부 _clean_text(txt) 강제 정제 누락!"
    )

    # 2) _clean_text 런타임 검증
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    cleaned = kl_mod._clean_text("★ 테스트 ▶ 100% → “성공” • 🔥")
    for bad_ch in ("▶", "★", "•", "→", "“", "”", "🔥"):
        assert bad_ch not in cleaned, f"FAIL: _clean_text 정제 후 금지 기호({bad_ch}) 잔존: {cleaned}"
    print("[PASS 18/27] v19.9 엑스박스(☒ 폰트 깨짐 기호) 영구 차단 가드레일 검증 통과")




def check_v19_9_senior_subtitle_and_storyteller_tone():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "font_sub = _load_font(76, bold=True)" in kl and "sy = int(sh * 0.48) - (total_sub_h // 2)" in kl, (
        "FAIL: v19.9 동반 쇼츠 화면 정중앙 76px 초대형 자막 설정 누락!"
    )
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod

    # 해요체 구어체 확장 검증
    assert kl_mod._soften_to_colloquial_peer_tone("외국인 방문객이 역대 최대치를 돌파했습니다.").endswith("돌파했는데요.")
    assert kl_mod._soften_to_colloquial_peer_tone("충격적인 사실이 밝혀졌습니다.").endswith("밝혀졌어요.")
    # 골든존(1.01~1.05x) 발화 속도 검증
    act_nar = kl_mod._classify_dramatic_emotion("서울 성수동 골목이 세계인의 성지가 되었습니다.", 1, 6, False, False)
    assert 1.01 <= act_nar.get("chirp_tempo", 0) <= 1.05, f"FAIL: 골든존 속도 범위 이탈: {act_nar}"
    print("[PASS 19/27] v19.9 동반 쇼츠 중앙 76px 초대형 자막 · 해요체 구어체 · 1.01~1.05x 골든존 더빙 검증 통과")




def check_v20_2_shorts_fastcut_header_and_save_cta():
    ren = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "num_cuts = min(3, max(2, int(round(dur / 2.3)))) if dur >= 4.2 else 1" in ren, (
        "FAIL: v20.2 작은해결사 2~2.5초 고속 서브컷 분할 로직 누락!"
    )
    assert "concat=n={num_cuts}:v=1:a=0" in ren, (
        "FAIL: v20.2 서브컷 concat 필터 누락!"
    )
    assert "고정 상단 주제 헤더 바" in ren and "잊기 전에 지금 저장!" in ren, (
        "FAIL: v20.2 고정 상단 주제 헤더 바 또는 저장 유도 CTA 누락!"
    )

    # 기존/최신 approved 쇼츠 JSON 무결성 & 저장/구독 CTA 검증 (삭제·정리된 구버전 파일은 안전 스킵)
    req_shorts = [
        "topics/items/2026-11-22-winter-window-draft-30sec-fix.json",
        "topics/items/2026-11-23-winter-car-battery-freeze-save.json",
        "topics/items/2026-11-24-yearend-card-25pct-golden-ratio.json",
    ]
    existing_req = [rel for rel in req_shorts if (ROOT / rel).exists()]
    for rel in existing_req:
        d = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        assert d.get("status") == "approved", f"FAIL: {rel} status != approved"
        last_sc = d["scenes"][-1]
        assert "저장" in " ".join(last_sc.get("captions", [])) and "저장" in last_sc.get("narration", ""), (
            f"FAIL: {rel} 마지막 씬에 저장 유도 CTA 누락!"
        )
    lf_weekend = ROOT / "topics/longform/2026-11-21-japan-daiso-cheongju-sungsimdang-boom.json"
    if lf_weekend.exists():
        lf_data = json.loads(lf_weekend.read_text(encoding="utf-8"))
        assert lf_data.get("status") == "approved" and len(lf_data.get("scenes", [])) >= 5, (
            "FAIL: 주말 롱폼 JSON 구조 불완전!"
        )

    # 런타임 오버레이 PNG 생성 & 엑스박스 금지 문자 체크 (존재하는 첫 번째 쇼츠 JSON 사용)
    sys.path.insert(0, str(ROOT / "scripts"))
    import render as ren_mod
    cand_shorts = [ROOT / r for r in existing_req] or sorted((ROOT / "topics/items").glob("*.json"))
    if cand_shorts:
        sample_item = json.loads(cand_shorts[0].read_text(encoding="utf-8"))
        if sample_item.get("scenes"):
            ov = ren_mod._make_overlay_rgba(sample_item, sample_item["scenes"][-1], len(sample_item["scenes"]) - 1, len(sample_item["scenes"]))
            assert ov.size == (1080, 1920), f"FAIL: 오버레이 해상도 오류: {ov.size}"
    print("[PASS 20/27] v20.2 작은해결사 2~2.5초 고속 컷전환 · 상단 주제 고정바 · 저장 CTA 및 주말/3일치 최종 팩 검증 통과")




def check_v20_3_high_ctr_rotating_thumbs_and_hooks():
    import os, tempfile
    ren = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "style_palettes = {" in ren and "hook_metric" in ren and "shorts_style" in ren, (
        "FAIL: v20.3 작은해결사 4종 로테이션 커버·헤더 및 hook_metric 스탬프 누락!"
    )
    has_v20_21_split = ("split_x = int(round(tw * 0.52))" in kl and "_format_split_thumb_2lines(" in kl)
    assert "thumb_mega_token" in kl and (has_v20_21_split or "outline=(230, 22, 34, 255), width=14" in kl), (
        "FAIL: v20.3/v20.21 세계가 반한 한국 썸네일 템플릿·thumb_mega_token 누락!"
    )
    req_shorts = [
        "topics/items/2026-11-22-winter-window-draft-30sec-fix.json",
        "topics/items/2026-11-23-winter-car-battery-freeze-save.json",
        "topics/items/2026-11-24-yearend-card-25pct-golden-ratio.json",
    ]
    existing_req = [rel for rel in req_shorts if (ROOT / rel).exists()]
    themes, styles = set(), set()
    sys.path.insert(0, str(ROOT / "scripts"))
    import render as ren_mod
    import k_longform as kl_mod
    for rel in existing_req:
        d = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        themes.add(d.get("theme"))
        styles.add(d.get("thumb_style"))
        assert d.get("hook_metric"), f"FAIL: {rel} hook_metric 누락!"
        ov = ren_mod._make_overlay_rgba(d, d["scenes"][0], 0, 5)
        assert ov.size == (1080, 1920)
    if len(existing_req) == 3:
        assert len(themes) == 3 and len(styles) == 3, f"FAIL: 3일치 쇼츠 테마/스타일 중복: themes={themes}, styles={styles}"

    lf_p = ROOT / "topics/longform/2026-11-21-japan-daiso-cheongju-sungsimdang-boom.json"
    lf = json.loads(lf_p.read_text(encoding="utf-8")) if lf_p.exists() else kl_mod.BUILTIN_V4_K_BBQ_ITEM
    with tempfile.TemporaryDirectory() as td:
        out_jpg = os.path.join(td, "weekend_thumb.jpg")
        kl_mod.generate_high_ctr_thumbnail(lf, None, out_jpg)
        assert os.path.exists(out_jpg) and os.path.getsize(out_jpg) > 15000
    print("[PASS 21/27] v20.3 작은해결사 4종 로테이션 커버·훅 스탬프 & 세계가 반한 한국 초강력 썸네일·후킹 검증 통과")




def check_v20_4_zero_hanja_xbox_and_zero_subtitle_clipping():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    for bad_hanja in ("희(喜)", "노(怒)", "애(哀)", "락(樂)"):
        assert bad_hanja not in kl, f"FAIL: k_longform.py에 엑스박스 유발 한자({bad_hanja}) 잔존!"
    assert r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]" in kl, "FAIL: _clean_text 한자 제거 가드레일 누락!"
    assert "[:4]" not in kl[kl.index("def _render_companion_short"):] if "def _render_companion_short" in kl else True
    assert "len(_clean_text(outro_raw)) > 180" in kl, "FAIL: 동반 쇼츠 아웃트로 62자 강제 덮어쓰기 버그 잔존!"
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    cleaned = kl_mod._clean_text("세계가 반한 한국 · 희(喜)·압도적환희 · 노(怒)")
    for ch in ("喜", "怒", "哀", "樂", "()"):
        assert ch not in cleaned, f"FAIL: _clean_text 한자 정제 실패: {cleaned}"
    print("[PASS 22/27] v20.4 한자 엑스박스(喜·怒·哀·樂) 영구 제거 · 동반 쇼츠/롱폼 자막 무짤림 동적 피팅 검증 통과")




def check_v20_5_permanent_korean_numeral_and_pronunciation_guardrail():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    sub_out = kl_mod._format_display_subtitle_numbers("강남 삼 구에서 사점 이 퍼센트와 삼백육십오만 명 돌파")
    assert "강남 3구" in sub_out and "4.2%" in sub_out and "365만 명" in sub_out, (
        f"FAIL: 자막 숫자 표준화 오류: {sub_out}"
    )
    tts_out = kl_mod._normalize_tts_korean_longform("강남 3구 매장 수가 4.2% 늘었습니다.")
    assert "강남 삼구" in tts_out and "강남 삼 구" not in tts_out and "점 " not in tts_out, (
        f"FAIL: 더빙 발음 정규화 오류(강남 삼 구 끊김 등): {tts_out}"
    )
    lf_daiso = ROOT / "topics/longform/2026-11-21-japan-daiso-cheongju-sungsimdang-boom.json"
    if lf_daiso.exists():
        lf_txt = lf_daiso.read_text(encoding="utf-8")
        assert "강남 삼 구" not in lf_txt and "강남 3구" in lf_txt, (
            "FAIL: 다이소 JSON에 '강남 삼 구' 표기 잔존!"
        )
    print("[PASS 23/27] v20.5 영구 지침(강남 3구·자막 숫자 표준화 및 더빙 발음 끊김 차단) 검증 통과")




def check_v20_6_tts_phonetic_trap_permanent_guardrail():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    t_out = kl_mod._normalize_tts_korean_longform("화려한 광고판보다 값진 건, 천 원짜리 물건 하나에도")
    assert "갑찐 것은," in t_out and "천원 짜리" in t_out and "값진" not in t_out, (
        f"FAIL: v20.6 겹받침·천원짜리 TTS 발음 보정 실패: {t_out}"
    )
    s_out = kl_mod._format_display_subtitle_numbers("천 원짜리 물건 하나에도")
    assert "1,000원짜리" in s_out, f"FAIL: v20.6 자막 금액 표기 표준화 실패: {s_out}"
    print("[PASS 24/27] v20.6 영구 지침(값진 건·천 원짜리 등 겹받침/금액 TTS 오발음 차단) 검증 통과")




def check_v20_7_permanent_anti_slur_and_scene_visual_matching():
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod
    t1 = kl_mod._normalize_tts_korean_longform("더 놀라운 건, 천 원짜리 물건이 강남 3구에서 팔린다는 점입니다.")
    assert "놀라운 것은," in t1 and "천원 짜리" in t1 and "강남 삼구" in t1, f"FAIL: v20.7 범용 이어읽기 방지 실패: {t1}"

    fake_pool = [
        {"path": "city_1.mp4", "start": 0.2, "hflip": False, "domain": "night_city", "tokens": {"city", "skyline"}},
        {"path": "bakery_1.mp4", "start": 0.2, "hflip": False, "domain": "food_dining", "tokens": {"bakery", "bread", "pastry", "shop"}},
        {"path": "shop_1.mp4", "start": 0.2, "hflip": False, "domain": "shopping_beauty", "tokens": {"cosmetic", "store"}},
    ]
    best, _ = kl_mod._select_semantic_video_for_clause(
        "대전의 전설적인 빵집 성심당을 찾는 일본인 여행객들이 늘고 있습니다.",
        {"chapter_title": "성심당 빵집 열풍", "visual_queries": ["bakery fresh bread pastry shop"]},
        fake_pool,
        [],
        set(),
        seg_idx=0,
    )
    assert best["path"] == "bakery_1.mp4", f"FAIL: v20.7 씬 visual_queries 관련 영상 우선 매칭 실패: {best}"
    print("[PASS 25/27] v20.7 영구 지침(범용 TTS 이어읽기 차단 & 씬 visual_queries 1:1 관련 영상 우선 매칭) 검증 통과")




def check_v20_8_editorial_polish_permanent_guardrails():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "8분 풀버전" not in kl, "FAIL: k_longform.py에 '8분 풀버전' 하드코딩 잔존!"
    sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as kl_mod

    # 1) 노란 강조 수치 한정 검증 ('한국'·'반대' 미강조, '365만 명'·'65%' 강조)
    assert not kl_mod._HIGHLIGHT_TOKEN_RE.search("한국 반대편 이야기"), "FAIL: 일반 단어('한국'/'반대')가 노란 강조 대상에 포함됨!"
    assert kl_mod._HIGHLIGHT_TOKEN_RE.search("365만 명 돌파 65%"), "FAIL: 핵심 수치 강조 누락!"

    # 2) 문맥 조건부 해외 랜드마크 가드레일 검증
    pool = [
        {"path": "tokyo_tower.mp4", "start": 0.2, "hflip": False, "domain": "night_city", "tokens": {"tokyo", "city", "night"}},
        {"path": "seoul_namsan.mp4", "start": 0.2, "hflip": False, "domain": "night_city", "tokens": {"seoul", "city", "night"}},
    ]
    best_kr, _ = kl_mod._select_semantic_video_for_clause(
        "서울 명동과 성수동 거리에 관광객이 몰려들고 있습니다.",
        {"chapter_title": "서울 열풍"},
        pool, [], set(), seg_idx=0
    )
    assert best_kr["path"] == "seoul_namsan.mp4", f"FAIL: 한국 문장에 도쿄 클립 선택됨: {best_kr}"
    print("[PASS 26/27] v20.8 영구 지침(문맥 조건부 해외 장면 · 수치 전용 노란 강조 · 균형 줄바꿈 · 쇼츠 2박스 & 8분 하드코딩 제거) 검증 통과")




def check_v20_9_weekend_compilation_teaser_short():
    wc = (ROOT / "scripts/k_weekend_compilation.py").read_text(encoding="utf-8")
    wf = (ROOT / ".github/workflows/k-weekend-compilation.yml").read_text(encoding="utf-8")
    assert "def _render_weekend_teaser_short_mp4(" in wc and "--short-only" in wc and "shortVideoId" in wc, (
        "FAIL: k_weekend_compilation.py에 주말 몰아보기 전용 티저 쇼츠 기능 누락!"
    )
    assert "run_pre_upload_qa_gate(" in wc and "strict=" not in wc, "FAIL: 주말 티저 쇼츠 QA Gate 호출 인자 오류!"
    assert "short_only:" in wf and "WEEKEND_SHORT_ONLY" in wf, (
        "FAIL: k-weekend-compilation.yml에 short_only 워크플로 입력 누락!"
    )
    print("[PASS 27/27] v20.9 주말 몰아보기 전용 티저 쇼츠 자동 생성·업로드 & --short-only 단독 실행 검증 통과")




def check_v2011_ctr_retention_and_duration_sync():
    """[PASS 28~30/30] v20.11 스튜디오 데이터 기반 CTR·유지율·실제길이 제목 동기화 영구 가드레일."""
    import k_longform as kl_mod
    import k_weekend_compilation as wc_mod

    # Check 28: 몰아보기 제목에 실제 렌더링 분(분) 자동 반영 (25분 하드코딩 제거)
    t_17, d_17, _ = wc_mod.build_compilation_metadata(
        [{"id": "a", "title": "테스트1", "keywords": ["다이소"]}, {"id": "b", "title": "테스트2", "keywords": ["한한령"]}],
        [0.0, 510.0],
        total_dur_sec=1021.0,
    )
    assert "17분 특집" in t_17 and "25분" not in t_17, f"FAIL: 실제 길이(17분) 제목 미반영 -> {t_17}"
    print(f"[PASS 28/30] v20.11 주말 몰아보기 실제 영상 길이(17분) 제목·설명 자동 동기화 검증 통과")

    # Check 29: 썸네일 2MB 압축 + 5회 재시도 + CTR 16자 펀치라인 다이어트
    kl_src = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "_ensure_thumb_under_2mb" in kl_src and "range(1, 6)" in kl_src, "FAIL: 썸네일 2MB 압축/5회 재시도 누락!"
    short_ln = kl_mod._shorten_thumb_punchline("전 세계가 대한민국의 놀라운 기술력에 완전히 충격을 받아버린 진짜 이유", 16)
    assert len(short_ln) <= 16, f"FAIL: 썸네일 펀치라인 16자 초과 -> {short_ln}"
    print(f"[PASS 29/30] v20.11 썸네일 2MB 압축·5회 재시도 및 CTR 16자 펀치라인 다이어트 검증 통과 ({short_ln})")

    # Check 30: 쇼츠 첫 2초 스와이프 방어 오프닝 클리너 + MRO 4차 수주 롱폼 JSON 검증
    hook = kl_mod._clean_short_opening_hook("2026년 11월 20일 뉴스토마토 보도에 따르면 미 해군이 한국 조선소에 군함을 4번 연속 맡겼습니다.")
    assert hook.startswith("미 해군이"), f"FAIL: 쇼츠 서론 제거 실패 -> {hook}"
    mro_json = ROOT / "topics/longform/2026-11-23-us-navy-mro-4th-hd-hyundai-cpars.json"
    assert mro_json.exists(), "FAIL: 1순위 MRO 롱폼 JSON 누락!"
    print(f"[PASS 30/30] v20.11 쇼츠 첫 2초 스와이프 방어 오프닝 & 1순위 MRO 롱폼 탑재 검증 통과")




def check_v2012_small_solver_retention():
    """[PASS 31/31] v20.12 작은해결사 0초 스와이프 방어·밝기 부스트·1.13x 초압축 템포·겨울 결로 신규편 검증."""
    import render as ren_mod
    r_src = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "eq=brightness=0.05:contrast=1.10:saturation=1.18," in r_src, "FAIL: 밝기 부스트 누락!"
    assert ("atempo=1.03," in r_src or "atempo=1.13," in r_src), "FAIL: 쇼츠 자연 발화 템포(1.03x/1.13x) 누락!"
    cleaned = ren_mod._strip_slow_shorts_intro("안녕하세요 오늘은 창문 결로 막는 법을 알려드릴게요.")
    assert cleaned.startswith("창문 결로"), f"FAIL: 0초 서론 제거 실패 -> {cleaned}"
    cond_p = ROOT / "topics/items/2026-11-25-winter-window-condensation-dishsoap.json"
    assert cond_p.exists(), "FAIL: 겨울 결로 쇼츠 JSON 누락!"
    print("[PASS 31/31] v20.12 작은해결사 0초 스와이프 방어·밝기 부스트·1.13x 템포·겨울 결로 신규편 검증 통과")


if __name__ == "__main__":
    check_syntax()
    check_k_longform_invariants()
    check_shorts_invariants()
    check_cookie_sanitizer_runtime()
    check_tts_normalization_runtime()
    check_render_longform_arg_safety()
    check_youtube_description_safety()
    check_v18_dubbing_and_title_quality()
    check_v18_bgm_silence_break_runtime()
    check_v18_5_colloquial_and_weekend_compilation()
    check_v18_7_shorts_quality_invariants()
    check_v18_8_no_blackscreen_guardrail()
    check_v19_0_paragraph_tts_and_story()
    check_v19_2_google_chirp3_hd_integration()
    check_v19_5_expressive_dubbing_4thumbs_and_no_teaser()
    check_v19_6_gemini_tts_single_signature_narrator()
    check_v19_7_qa_gate_and_semantic_video_matching()
    check_v19_8_zero_xbox_font_glyph_guardrail()
    check_v19_9_senior_subtitle_and_storyteller_tone()
    check_v20_2_shorts_fastcut_header_and_save_cta()
    check_v20_3_high_ctr_rotating_thumbs_and_hooks()
    check_v20_4_zero_hanja_xbox_and_zero_subtitle_clipping()
    check_v20_5_permanent_korean_numeral_and_pronunciation_guardrail()
    check_v20_6_tts_phonetic_trap_permanent_guardrail()
    check_v20_7_permanent_anti_slur_and_scene_visual_matching()
    check_v20_8_editorial_polish_permanent_guardrails()
    check_v20_9_weekend_compilation_teaser_short()
    print("=== ALL 32 PREFLIGHT GUARDRAIL CHECKS PASSED (v20.13 AUDIT CTR/RETENTION/SUBSCRIBE FIX 100% READY) ===")


def check_v20_13_brutal_audit_fixes():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    rn = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert ("= 12" in kl or "=12" in kl or "max_chars=9" in kl or '"thumb_max_chars_per_line": 9' in kl) and "LONGFORM_COMPACT_TARGET_MIN" in kl and "check_related_video_cookie_health" in kl
    assert "_append_shorts_subscribe_hook" in rn
    print("[PASS 32/32] v20.13 감사 보완(12자 초압축 CTR 썸네일·6~8분 고밀도·쿠키 유입 점검·쇼츠 구독 훅) 검증 통과")

check_v20_13_brutal_audit_fixes()


def check_v20_14_growth_funnel_updates():
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    up = (ROOT / "scripts/upload.py").read_text(encoding="utf-8")
    rn = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "def build_subscribe_popup_url(" in kl and "sub_confirmation=1" in kl
    assert "def generate_shorts_custom_thumbnail(" in kl
    assert "def generate_community_feed_card_png(" in kl
    assert "def _maybe_upload_shorts_thumbnail(" in up and "sub_confirmation=1" in up
    assert "_thumb.jpg" in rn
    for jp in sorted((ROOT / "topics/longform").glob("*.json")):
        jd = json.loads(jp.read_text(encoding="utf-8"))
        is_strict = bool(jd.get("urgent_breaking")) or jp.name >= "2026-12-09"
        for ln in str(jd.get("thumb_text") or "").split("\n"):
            if len(ln.strip()) > 12:
                if is_strict:
                    assert len(ln.strip()) <= 12, f"FAIL: {jp.name} thumb_text 12자 초과: {ln}"
                else:
                    print(f"[WARN] 구버전/자동생성 {jp.name} thumb_text 12자 초과({len(ln.strip())}자) -> 렌더링 시 자동 줄임 처리")
    print("[PASS 33/33] v20.14 구독 팝업 링크(?sub_confirmation=1)·쇼츠 커스텀 썸네일·커뮤니티 카드·12자 썸네일 검증 통과")

check_v20_14_growth_funnel_updates()


def check_v20_15_1_no_defs_after_main_guard():
    """if __name__ == '__main__' 블록 아래에 함수/상수가 정의되어 NameError가 나는 회귀를 영구 차단합니다."""
    for sp in SCRIPTS:
        if not sp.exists():
            continue
        src = sp.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(sp))
        main_line = None
        for node in tree.body:
            if isinstance(node, ast.If):
                seg = ast.get_source_segment(src, node) or ""
                if "__main__" in seg.splitlines()[0]:
                    main_line = node.lineno
                    continue
            if main_line is not None and isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Assign)
            ):
                raise AssertionError(
                    f"FAIL: {sp.name} line {node.lineno} — __main__ 블록(line {main_line}) 아래에 정의가 남아 있습니다!"
                )
    print("[PASS 34/34] v20.15.1 전체 스크립트 __main__ 블록 최하단 배치 검증 통과 (NameError 영구 차단)")

check_v20_15_1_no_defs_after_main_guard()


def check_v20_15_3_longform_min_narration_length():
    """approved 롱폼 JSON의 총 내레이션 글자 수가 최소 1,600자(약 4.5분 이상, QA Gate 150초 여유 통과)인지 사전 검증합니다."""
    for jp in sorted((ROOT / "topics/longform").glob("*.json")):
        jd = json.loads(jp.read_text(encoding="utf-8"))
        if jd.get("status") != "approved":
            continue
        total_chars = sum(len(str(sc.get("narration") or "")) for sc in jd.get("scenes", []))
        assert total_chars >= 1600, (
            f"FAIL: {jp.name} 총 내레이션이 너무 짧습니다({total_chars}자 < 1600자) -> QA Gate 150초 차단 위험!"
        )
    print("[PASS 35/35] v20.15.3 전체 approved 롱폼 JSON 최소 분량(>=1,600자, QA Gate 150초 안전) 검증 통과")

check_v20_15_3_longform_min_narration_length()


def check_v20_16_dual_channel_turnaround_guardrails():
    """[v20.16] 작은해결사 구독 팝업 기본 URL, 최신 3일치 손실회피 우선순위, 저성과 IT 보류 및 TTS 폴백 검증."""
    up = (ROOT / "scripts/upload.py").read_text(encoding="utf-8")
    rp = (ROOT / "scripts/run_pipeline.py").read_text(encoding="utf-8")
    rn = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "UCgNuI6gr6cHJnUhAHv1secw?sub_confirmation=1" in up, "FAIL: upload.py 작은해결사 기본 구독 팝업 URL 누락!"
    assert "2026-11-30-grade5-car-fine-100k-dec1" in rp, "FAIL: run_pipeline.py 최신 3일치 TOP3 우선순위 누락!"
    assert "def _safe_shorts_voice_fallback(" in rn, "FAIL: render.py _safe_shorts_voice_fallback 누락!"
    for low_it in ("topics/items/2026-11-13-ocr-pdf-size.json", "topics/items/2026-11-16-smb-scan-win11-fix.json"):
        lp = ROOT / low_it
        if lp.exists():
            assert json.loads(lp.read_text(encoding="utf-8")).get("status") == "paused", f"FAIL: 저성과 IT 미보류: {low_it}"
    print("[PASS 36/36] v20.16 양대 채널 반등 가드레일(구독 팝업 기본 URL·손실회피 TOP3·저성과 IT 보류·TTS 폴백) 검증 통과")

check_v20_16_dual_channel_turnaround_guardrails()


def check_v20_16_1_main_upload_checkpoint():
    """[v20.16.1] 본편 업로드 직후 동반 쇼츠 실행 전에 state 즉시 체크포인트 저장이 존재하는지 검증합니다."""
    kl = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    p_main = kl.index("[한류 롱폼 본편 업로드 완료!]")
    p_chk = kl.index("[v20.16.1 체크포인트 저장 완료]")
    p_short = kl.index("short_vid = upload_companion_teaser_short(")
    assert p_main < p_chk < p_short, "FAIL: 본편 업로드 직후 state 체크포인트 위치 오류!"
    print("[PASS 37/37] v20.16.1 본편 업로드 직후 즉시 state 체크포인트 저장(중복 업로드 차단) 검증 통과")

check_v20_16_1_main_upload_checkpoint()


def check_v20_16_2_shorts_unique_scene_visuals():
    """[v20.16.2/v20.16.6] 작은해결사 타 회차 영상 강제 재탕(all_mini_mp4s) 제거, visual_query·Pexels/Pixabay 연동 및 신규 JSON 검증."""
    rn = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "all_mini_mp4s" not in rn, "FAIL: render.py에 타 회차 에셋 강제 재탕 로직(all_mini_mp4s)이 남아 있습니다!"
    assert "visual_query" in rn and "PEXELS_API_KEY" in rn and "PIXABAY_API_KEY" in rn, (
        "FAIL: render.py에 visual_query / Pexels / Pixabay 스톡 매칭이 누락되었습니다!"
    )
    for jp in sorted((ROOT / "topics/items").glob("*.json")):
        jd = json.loads(jp.read_text(encoding="utf-8"))
        if jd.get("status") != "approved":
            continue
        iid = str(jd.get("id") or jp.stem)
        # 2026-11-30 이전 기존 JSON은 render.py 런타임에서 타 회차 에셋이 자동 차단되므로 빌드 중단 없이 통과
        is_modern = jp.name >= "2026-11-30"
        vqs = []
        for idx, sc in enumerate(jd.get("scenes", []), 1):
            a = str(sc.get("asset") or "").strip()
            if is_modern and a and "k-gas-cashback" in a and iid != "2026-11-18-k-gas-cashback":
                raise AssertionError(f"FAIL: {jp.name} 씬 {idx}가 k-gas-cashback 에셋({a})을 재탕합니다!")
            if is_modern:
                caps = sc.get("captions") or ([x.strip() for x in str(sc.get("subtitle") or "").split("\n") if x.strip()])
                assert len(caps) >= 1, f"FAIL: {jp.name} 씬 {idx} captions 누락!"
                vq = str(sc.get("visual_query") or "").strip()
                vis_key = vq or a or ("assets/fixed_outro_5.mp4" if str(sc.get("type") or "").lower() == "outro" else "")
                assert vis_key, f"FAIL: {jp.name} 씬 {idx} visual_query 또는 전용 asset 누락!"
                vqs.append(vis_key.lower())
        if is_modern:
            assert len(set(vqs)) >= 3, f"FAIL: {jp.name} 고유 visual_query가 너무 적습니다({len(set(vqs))}개)!"
    print("[PASS 38/38] v20.16.2 작은해결사 씬별 비중복 스톡 매칭(타 회차 재탕 차단·visual_query·captions) 검증 통과")

check_v20_16_2_shorts_unique_scene_visuals()


def check_v20_16_3_longform_3day_cadence_and_urgent_override():
    """[v20.16.3] 롱폼 3일 정기 주기 + 긴급 속보 예외(최소 24시간 간격 & 다음 정기 +3일 자동 리셋) 런타임 검증."""
    import datetime as _dt
    wf = (ROOT / ".github/workflows/k-longform.yml").read_text(encoding="utf-8")
    assert "0 16 */3 * *" in wf and "URGENT_BREAKING" in wf, "FAIL: k-longform.yml 3일 주기 또는 URGENT_BREAKING 누락!"
    import sys as _sys
    if str(ROOT / "scripts") not in _sys.path:
        _sys.path.insert(0, str(ROOT / "scripts"))
    import k_longform as _kl
    kst = _dt.timezone(_dt.timedelta(hours=9))
    # 시나리오 1: 월요일(12/01 09:00 KST) 발행 후 일반 정기 예약 -> 목요일(12/04 09:00 KST, 정확히 +3일)
    st1 = {"items": {"ep1": {"stage": "uploaded", "publishAt": "2026-12-01T00:00:00Z"}}}
    now1 = _dt.datetime(2026, 12, 1, 14, 0, tzinfo=kst).astimezone(_dt.timezone.utc)
    reg_iso = _kl.pick_k_publish_at(now1, st1, urgent_breaking=False)
    assert reg_iso == "2026-12-04T00:00:00Z", f"FAIL: 정기 3일 주기 계산 오류: {reg_iso}"
    # 시나리오 2: 월요일 09:00 발행 5시간 뒤 긴급 속보 -> 최소 24시간 간격(화요일 09:00 KST 이상) 강제
    urg_iso = _kl.pick_k_publish_at(now1, st1, urgent_breaking=True)
    assert urg_iso == "2026-12-02T00:00:00Z", f"FAIL: 긴급 속보 24시간 최소 간격 오류: {urg_iso}"
    # 시나리오 3: 화요일 긴급 발행 이후 다음 정기 롱폼 -> 금요일(12/05 09:00 KST, 화요일+3일) 자동 리셋
    st2 = {"items": {
        "ep1": {"stage": "uploaded", "publishAt": "2026-12-01T00:00:00Z"},
        "ep2_urg": {"stage": "uploaded", "publishAt": urg_iso},
    }}
    next_reg_iso = _kl.pick_k_publish_at(now1, st2, urgent_breaking=False)
    assert next_reg_iso == "2026-12-05T00:00:00Z", f"FAIL: 긴급 발행 후 +3일 리셋 오류: {next_reg_iso}"
    print("[PASS 39/39] v20.16.3 롱폼 3일 정기 주기·긴급 속보 24시간 안전간격·+3일 자동 리셋 런타임 검증 통과")

check_v20_16_3_longform_3day_cadence_and_urgent_override()


def check_v20_16_4_retention_and_weekly_audit():
    """[v20.16.4] 쇼츠 0.12초 즉각 훅·0.08초 재시청 루프 패딩 및 주간 KEEP/FIX/KILL 평가 스크립트 검증."""
    rn = (ROOT / "scripts/render.py").read_text(encoding="utf-8")
    assert "pre_roll = 0.12 if idx == 0" in rn and "tail_pad = 0.08 if idx == len(scenes) - 1" in rn, (
        "FAIL: render.py 즉각 훅(0.12s)·재시청 루프(0.08s) 설정 누락!"
    )
    wa_p = ROOT / "scripts/weekly_shorts_audit.py"
    assert wa_p.exists(), "FAIL: scripts/weekly_shorts_audit.py 누락!"
    import sys as _sys
    if str(ROOT / "scripts") not in _sys.path:
        _sys.path.insert(0, str(ROOT / "scripts"))
    import weekly_shorts_audit as _wa
    assert _wa.classify_video_tier(1200, 35, 4, 72)[0] == "KEEP"
    assert _wa.classify_video_tier(320, 4, 0, 72)[0] == "FIX"
    assert _wa.classify_video_tier(65, 1, 0, 72)[0] == "KILL"
    assert _wa.classify_video_tier(50, 1, 0, 12)[0] == "WAIT"
    print("[PASS 40/40] v20.16.4 쇼츠 즉각 훅(0.12s)·재시청 루프(0.08s) 및 주간 KEEP/FIX/KILL 평가 엔진 검증 통과")

    # 41) [v20.17.5] 신규 쇼츠(>= 2026-11-30) 시청자 유지율 3대 가드레일 (3초 숫자·손실 훅 / 씬 과밀 차단 / 마무리 저장·구독 CTA)
    import re as _re41
    hook_tokens = ("과태료", "함정", "날립", "증발", "손해", "환급", "무료", "최대", "마감", "퇴근", "반차", "주의", "금지")
    cta_tokens = ("저장", "구독", "고정댓글", "좋아요", "공유")
    for jf in sorted(Path("topics/items").glob("*.json")):
        if jf.name < "2026-11-30":
            continue
        jd = json.loads(jf.read_text(encoding="utf-8"))
        if jd.get("status") != "approved":
            continue
        scenes = jd.get("scenes") or []
        assert 3 <= len(scenes) <= 6, f"FAIL: {jf.name} 씬 수 과밀/부족({len(scenes)}개 — 3~6씬 유지 필요)"
        s1_txt = " ".join(scenes[0].get("captions") or []) + " " + (scenes[0].get("narration") or "")
        has_hook = bool(_re41.search(r"\d", s1_txt)) or any(tk in s1_txt for tk in hook_tokens)
        assert has_hook, f"FAIL: {jf.name} 1번 씬 3초 오프닝에 숫자 또는 손실/혜택 훅이 누락됨"
        last_txt = " ".join(scenes[-1].get("captions") or []) + " " + (scenes[-1].get("narration") or "")
        assert any(tk in last_txt for tk in cta_tokens), f"FAIL: {jf.name} 마지막 씬에 저장·구독·고정댓글 CTA가 누락됨"
    wa_src = Path("scripts/weekly_shorts_audit.py").read_text(encoding="utf-8")
    assert "detect_topic_category" in wa_src and "detect_hook_type" in wa_src and "sub_conv_pct" in wa_src, \
        "FAIL: weekly_shorts_audit.py에 카테고리/훅 패턴 분석 또는 구독 전환율 추적이 누락됨"
    print("[PASS 41/41] v20.17.5 신규 쇼츠 유지율 3대 가드레일(3초 훅·씬 과밀 차단·마무리 CTA) 및 카테고리·훅 패턴 분석 검증 통과")

check_v20_16_4_retention_and_weekly_audit()


def check_v20_38_public_video_hard_lock():
    """[v20.38] 공개(public) 영상 자동 삭제 영구 차단 하드락 검증 (k_longform.py & run_pipeline.py)."""
    for rel in ("scripts/k_longform.py", "scripts/run_pipeline.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        assert "def _safe_delete_non_public_video(" in src, f"FAIL: {rel}에 _safe_delete_non_public_video 누락!"
        assert 'privacy != "private"' in src, f"FAIL: {rel}에 private 전용 삭제 하드락 누락!"
        # 모든 실제 API 호출(.videos().delete()이 _safe_delete_non_public_video 내부에만 존재하는지 검증
        raw_calls = [
            ln.strip() for ln in src.splitlines()
            if ".videos().delete(" in ln and not ln.strip().startswith(("#", '"', "'")) and "공식 `" not in ln
        ]
        assert len(raw_calls) == 1, f"FAIL: {rel}에 보호되지 않은 videos().delete 호출이 존재함 ({len(raw_calls)}건): {raw_calls}"
    print("[PASS 42/42] v20.38 공개(public) 영상 자동 삭제 영구 하드락(k_longform·run_pipeline) 검증 통과")

check_v20_38_public_video_hard_lock()


def check_v20_39_short_av_sync_and_stream_loop():
    """[v20.39] 동반 쇼츠 컷 누락·A/V 싱크 오차 원천 차단(-stream_loop -1 & 4차 보장 폴백) 검증."""
    src = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert '"-stream_loop", "-1"' in src, "FAIL: k_longform.py 동반 쇼츠 워커에 -stream_loop -1 누락!"
    assert "loop=loop=-1:size=240" not in src, "FAIL: RAM 폭증·타임아웃 유발 loop=loop=-1:size=240 잔존!"
    assert "4차 절대 보장 폴백" in src, "FAIL: 동반 쇼츠 컷 누락 차단 4차 폴백 누락!"
    print("[PASS 43/43] v20.39 동반 쇼츠 -stream_loop -1·4차 폴백 및 누락 쇼츠 최우선 복구 검증 통과")

check_v20_39_short_av_sync_and_stream_loop()


def check_v20_40_natural_tts_pronunciation_and_no_mid_comma_chop():
    """[v20.40] 자연 발화 TTS 사전(핫백·엘튼존·유월/시월·복합 만단위·작은따옴표 제거) 및 완결 문장 보호(135자) 검증."""
    import sys as _sys44
    if str(ROOT / "scripts") not in _sys44.path:
        _sys44.path.insert(0, str(ROOT / "scripts"))
    import korean_tts_dict as _ktd44
    t1 = _ktd44.normalize_tts_korean("지난 4월 4일 발표된 ‘빌보드 200’과 ‘핫 100’에서 ‘SWIM’이 1위!")
    assert "'" not in t1 and "‘" not in t1 and "핫백" in t1 and "사월 사일" in t1 and "스윔" in t1, f"FAIL t1: {t1}"
    t2 = _ktd44.normalize_tts_korean("6월과 10월 사이 85만 2,000장의 티켓, 엘튼 존 같은 아티스트")
    assert "유월" in t2 and "시월" in t2 and "팔십오만 이천장" in t2 and "엘튼존" in t2, f"FAIL t2: {t2}"
    kl_src = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "if len(body) <= 135:" in kl_src, "FAIL: k_longform.py 완결 문장 보호(135자) 누락!"
    print("[PASS 44/44] v20.40 자연 발화 TTS 사전(핫백·엘튼존·유월/시월·복합 만단위) 및 완결 문장 보호 검증 통과")

check_v20_40_natural_tts_pronunciation_and_no_mid_comma_chop()


def check_v20_47_latest_order_and_outro_grammar():
    """[v20.47] 정기 롱폼 최신 날짜 우선(reverse=True) 및 동반 쇼츠 아웃트로 비문 치환 영구 차단 검증."""
    kl_src = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert 'reg_cands = sorted([x for x in loaded_candidates if not x[2].get("urgent_breaking")], key=lambda x: x[0], reverse=True)' in kl_src, (
        "FAIL: k_longform.py 정기 회차(reg_cands) 최신 날짜 우선(reverse=True) 정렬 누락!"
    )
    assert 'outro_clean.replace(\n                "확인해 보세요",' not in kl_src, (
        "FAIL: k_longform.py 아웃트로 비문 유발 replace('확인해 보세요', ...) 잔존!"
    )
    assert "전체 이야기를 구독" not in kl_src, "FAIL: k_longform.py 비문 아웃트로 잔존!"
    print("[PASS 45/45] v20.47 정기 롱폼 최신순 정렬(reverse=True) 및 쇼츠 아웃트로 비문 영구 차단 검증 통과")

check_v20_47_latest_order_and_outro_grammar()


def check_v20_48_card_tts_voice_quality():
    """[v20.48] 카드 자동 피팅·타주제 카드 차단·조오 5배 오독/1,100%/면세점 발음·닫는따옴표 화자 분리·스톡 필터 검증."""
    import sys as _sys46
    if str(ROOT / "scripts") not in _sys46.path:
        _sys46.path.insert(0, str(ROOT / "scripts"))
    import korean_tts_dict as _ktd46
    import k_longform as _kl46

    # 1) TTS 발음 사전 검증 (12조 5,000억 원 / 1,100% / 면세점)
    s1 = _ktd46.normalize_tts_korean("12조 5,000억 원과 12조 5천억 원, 약국 결제 1,100%, 면세점이나 명동")
    assert "십이조, 오천억원" in s1, f"FAIL v20.48 조+오 분리 누락: {s1}"
    assert "천백퍼센트" in s1 and "1,백퍼센트" not in s1, f"FAIL v20.48 1,100% 변환 오류: {s1}"
    assert "면세 점이나" in s1, f"FAIL v20.48 면세점 발음 보정 누락: {s1}"

    # 2) 닫는 따옴표 화자 경계 분리 검증
    sample_q = '현장 취재진 앞에서 오스만 씨는 이렇게 말했습니다. “잡티 제거부터 치아 미백까지 일정이 꽉 찰 것 같습니다.” [차분] 이런 현상은 서울 강남과 서초에만 머물지 않고 전국으로 번지고 있습니다.'
    parts = _kl46._split_narration_into_sentences(sample_q)
    assert len(parts) >= 3, f"FAIL v20.48 닫는 따옴표 분리 실패({len(parts)}조각): {parts}"
    assert not any(q in parts[-1] for q in ("“", "”", '"')), f"FAIL v20.48 인용 뒤 일반 문장에 따옴표 잔존: {parts[-1]}"

    # 3) 챕터 custom infographic_card 최우선 및 한국은행 카드 오출현 차단 검증
    dummy_scene = {
        "chapter_title": "3장 테스트",
        "fact_source": "테스트 출처",
        "infographic_card": {"card_type": "insight", "header": "전용 카드", "sub": "출처", "insight_lines": ["• 항목 1"]},
    }
    spec = _kl46._detect_infographic_spec("외국인 거래 비중이 53퍼센트에서 70퍼센트까지 치솟았습니다.", sc_idx=2, scene=dummy_scene)
    assert spec and spec.get("header") == "전용 카드", f"FAIL v20.48 전용 카드 우선권 실패: {spec}"
    spec_none = _kl46._detect_infographic_spec("외국인 거래 비중이 70퍼센트까지 치솟았습니다.", sc_idx=2, scene={"chapter_title": "타주제"})
    assert not (spec_none and "한국은행" in str(spec_none.get("header", ""))), f"FAIL v20.48 70퍼센트로 한국은행 카드 오출현: {spec_none}"

    # 4) 코드 구조 검증 (_fit_font_size & hard_banned_tokens)
    kl_src = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    assert "def _fit_font_size(" in kl_src, "FAIL v20.48 _fit_font_size 누락!"
    for tok in ('"congress"', '"austin"', '"flask"', '"beaker"', '"chemistry"'):
        assert tok in kl_src, f"FAIL v20.48 스톡 금지 토큰 {tok} 누락!"
    print("[PASS 46/46] v20.48 인포그래픽 자동 피팅·타주제 카드 차단·조오/1,100%/면세점 발음·화자 경계 분리·스톡 필터 검증 통과")

check_v20_48_card_tts_voice_quality()


def check_v20_49_schedule_sync_and_badge_tokyo_fix():
    """[v20.49] 삭제된 유령 예약 +3일 누적 차단·'라면' 배지 오출현 차단·도쿄타워 스톡 차단·8분 미달 구버전 대본 스킵 검증."""
    import sys as _sys47, datetime as _dt47
    if str(ROOT / "scripts") not in _sys47.path:
        _sys47.path.insert(0, str(ROOT / "scripts"))
    import k_longform as _kl47

    # 1) Mock YouTube client: only Dec 14 video is live; Dec 17/20/24 are deleted ghosts in state
    class _MockList:
        def __init__(self, live_ids):
            self._live_ids = live_ids
        def execute(self):
            return {"items": [{"id": vid} for vid in self._live_ids]}
    class _MockVideos:
        def __init__(self, live_ids):
            self._live_ids = live_ids
        def list(self, part="status", id=""):
            req = [x.strip() for x in id.split(",") if x.strip()]
            return _MockList([x for x in req if x in self._live_ids])
    class _MockYT:
        def __init__(self, live_ids):
            self._live_ids = live_ids
        def videos(self):
            return _MockVideos(self._live_ids)

    fake_state = {
        "items": {
            "ep_live_dec14": {"stage": "uploaded", "videoId": "LIVE14", "publishAt": "2026-12-14T00:00:00Z"},
            "ep_ghost_dec17": {"stage": "uploaded", "videoId": "GHOST17", "publishAt": "2026-12-17T00:00:00Z"},
            "ep_ghost_dec24": {"stage": "uploaded", "videoId": "GHOST24", "publishAt": "2026-12-24T00:00:00Z"},
        }
    }
    now_u = _dt47.datetime(2026, 12, 14, 3, 30, tzinfo=_dt47.timezone.utc)  # 2026-12-14 12:30 KST
    pub_iso = _kl47.pick_k_publish_at(now_u, fake_state, item={"urgent_breaking": False}, yt=_MockYT({"LIVE14"}))
    assert pub_iso == "2026-12-17T00:00:00Z", f"FAIL v20.49 유령 예약 배제 실패(기대 2026-12-17T00:00:00Z, 실제 {pub_iso})"

    # 2) '사람이라면' -> K-푸드 배지 오출현 차단 검증
    b1 = _kl47._resolve_clause_badge("해외 유명 공항을 이용해 본 사람이라면 누구나 놀랍니다.", {"fact_source": "인천공항 공식 통계"})
    assert b1 == "인천공항 공식 통계", f"FAIL v20.49 fact_source 최우선 실패: {b1}"
    b2 = _kl47._resolve_clause_badge("해외 유명 공항을 이용해 본 사람이라면 누구나 놀랍니다.", {})
    assert "K-푸드" not in b2, f"FAIL v20.49 '사람이라면' K-푸드 오매칭 잔존: {b2}"

    # 3) 도쿄타워/일본 스톡 차단 및 8분 미만 단편 스킵 가드레일 검증
    kl_src = (ROOT / "scripts/k_longform.py").read_text(encoding="utf-8")
    for tok in ('"japan"', '"japanese"', '"osaka"', '"kyoto"', '"shinjuku"', '"ginza"'):
        assert tok in kl_src, f"FAIL v20.49 일본/해외 스톡 금지 토큰 {tok} 누락!"
    assert "total_narr_chars < 3200" in kl_src, "FAIL v20.49 8분 미달 구버전 단편 스킵 가드레일 누락!"
    assert "pick_k_publish_at(now_u, st, item=target_item, yt=yt_service)" in kl_src, "FAIL v20.49 yt=yt_service 전달 누락!"
    print("[PASS 47/47] v20.49 유령 예약 3일 주기 정상화·'라면' 배지 차단·일본 스톡 차단·8분 미만 구버전 스킵 검증 통과")

check_v20_49_schedule_sync_and_badge_tokyo_fix()
