"""
[v20.40 롱폼·쇼츠 단일 진실 공급원 — 한국어 방송국 표준 자연 발음 정규화 모듈]
- @세계가 반한 한국(k_longform.py)과 @작은 해결사(render.py)가 동일한 발음 사전을 공유합니다.
- v20.40 정공법 개선:
  1) 작은따옴표('...', ‘...’)·괄호 기호 제거로 Chirp 3 HD 억양 끊김(빌보드 핫 100 구간 등) 원천 차단
  2) 핫 100 -> 핫백, 엘튼 존 -> 엘튼존 등 1음절 공백 단절 외래어·차트명 자연 연결
  3) 85만 2,000장 -> 팔십오만 이천장 (반쪽 숫자 변환 '팔십오만2000장' 버그 박멸)
  4) 1~12월 표준 발음(6월->유월, 10월->시월 포함) 및 회/위/집/인 단위 자연 한글화
"""
import re

_DIGIT_KO_MAP = str.maketrans("0123456789", "공일이삼사오육칠팔구")

_MONTH_KO_MAP = {
    "1": "일월", "2": "이월", "3": "삼월", "4": "사월", "5": "오월", "6": "유월",
    "7": "칠월", "8": "팔월", "9": "구월", "10": "시월", "11": "십일월", "12": "십이월",
}


def int_to_sino_ko(num_str: str) -> str:
    """정수를 자연스러운 한글 한자어 수사로 변환 (예: 482 -> 사백팔십이, 7736 -> 칠천칠백삼십육)."""
    s = re.sub(r"[^0-9]", "", str(num_str or ""))
    if not s:
        return ""
    n = int(s)
    if n == 0:
        return "영"
    digits = ["", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]
    small = ["", "십", "백", "천"]
    big = ["", "만", "억", "조"]
    parts = []
    bi = 0
    while n > 0 and bi < len(big):
        chunk = n % 10000
        if chunk > 0:
            c_str = ""
            for si in range(4):
                d = (chunk // (10 ** si)) % 10
                if d > 0:
                    d_txt = "" if (d == 1 and si > 0) else digits[d]
                    c_str = d_txt + small[si] + c_str
            if bi == 1 and chunk == 1 and n // 10000 == 0:
                c_str = ""
            parts.append(c_str + big[bi])
        n //= 10000
        bi += 1
    return "".join(reversed(parts))


def normalize_tts_korean(text: str) -> str:
    """롱폼·쇼츠 공통 방송국 표준 자연 발음 정규화."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return ""

    # 0) [v20.40] TTS 억양 끊김 유발 기호 정리 (자막은 원문 유지, 음성 발화 텍스트만 정리)
    # 작은따옴표('...', ‘...’)가 한 문장에 여러 개 들어가면 Chirp 3 HD가 매번 끊어 읽으므로 제거
    s = s.replace("‘", "").replace("’", "").replace("'", "")
    # 괄호 안 부연 설명은 자연스러운 쉼표 호흡으로 변환 (예: 글로벌(미국 제외) -> 글로벌, 미국 제외,)
    s = re.sub(r"\(([^()]{1,24})\)", r", \1, ", s)

    # 1) 오청·단절 위험 표현 및 외래 인명/차트명 선제 교정
    s = s.replace("절대 병기", "핵심 전략 무기").replace("절대병기", "핵심 전략 무기")
    s = s.replace("한 분당", "한 사람당").replace("한분당", "한 사람당")
    s = s.replace("엘튼 존", "엘튼존")
    s = s.replace("배드 버니", "배드버니")
    s = s.replace("더 위켄드", "더위켄드")
    s = s.replace("레이디 가가", "레이디가가")
    s = s.replace("테일러 스위프트", "테일러스위프트")
    s = s.replace("면세점", "면세 점")
    s = re.sub(r"(?<!\d)0\s*원", "빵원", s)

    # 2) 대표 전화번호 하이픈 끊김 방지 (1577-1000번 -> 일오칠칠에 천번, 1397 -> 일삼구칠)
    def _phone_repl(m):
        p1, p2, suf = m.group(1), m.group(2), m.group(3) or ""
        p1_ko = p1.translate(_DIGIT_KO_MAP)
        if p2 == "1000":
            p2_ko = "천"
        elif p2.endswith("000") and p2[0] != "0":
            p2_ko = int_to_sino_ko(p2)
        else:
            p2_ko = p2.translate(_DIGIT_KO_MAP)
        return f"{p1_ko}에 {p2_ko}{suf}"

    s = re.sub(r"(?<!\d)(1[568]\d{2})\s*-\s*(\d{4})(번)?", _phone_repl, s)
    s = re.sub(r"(?<!\d)(1397|1339|110|112|119)(번)?(?!\d)", lambda m: m.group(1).translate(_DIGIT_KO_MAP) + (m.group(2) or ""), s)

    # 3) 차트 순위·대중 영단어·K-접두어 (한글 조사 붙어도 매칭되는 순수 ASCII 경계)
    pairs = [
        (r"(?:톱|탑|\bTOP)\s*3(?![0-9])", "톱쓰리"),
        (r"(?:톱|탑|\bTOP)\s*5(?![0-9])", "톱파이브"),
        (r"(?:톱|탑|\bTOP)\s*7(?![0-9])", "톱세븐"),
        (r"(?:톱|탑|\bTOP)\s*10(?![0-9])", "톱텐"),
        (r"(?:톱|탑|\bTOP)\s*20(?![0-9])", "톱트웬티"),
        (r"(?:톱|탑|\bTOP)\s*50(?![0-9])", "톱피프티"),
        (r"(?:톱|탑|\bTOP)\s*100(?![0-9])", "톱백"),
        (r"(?:핫|\bHot)\s*100(?![0-9])", "핫백"),
        (r"(?:빌보드|\bBillboard)\s*200(?![0-9])", "빌보드 이백"),
        (r"(?<![A-Za-z])SWIM(?![A-Za-z])", "스윔"),
        (r"(?<![A-Za-z])ARIRANG(?![A-Za-z])", "아리랑"),
        (r"(?<![A-Za-z])NETFLIX(?![A-Za-z])", "넷플릭스"),
        (r"(?<![A-Za-z])BILLBOARD(?![A-Za-z])", "빌보드"),
        (r"(?<![A-Za-z])YOUTUBE(?![A-Za-z])", "유튜브"),
        (r"(?<![A-Za-z])SPOTIFY(?![A-Za-z])", "스포티파이"),
        (r"(?<![A-Za-z])TGA(?![A-Za-z])", "티지에이"),
        (r"(?<![A-Za-z])LPG(?![A-Za-z])", "엘피지"),
        (r"(?<![A-Za-z])The\s*건강보험", "더건강보험"),
        (r"(?<![A-Za-z])K-?가스", "케이가스"),
        (r"(?<![A-Za-z])K-?푸드", "케이푸드"),
        (r"(?<![A-Za-z])K-?방산", "케이방산"),
        (r"(?<![A-Za-z])K-?뷰티", "케이뷰티"),
        (r"(?<![A-Za-z])K-?팝", "케이팝"),
        (r"(?<![A-Za-z])K-?드라마", "케이드라마"),
        (r"(?<![A-Za-z])K-?컬처", "케이컬처"),
        (r"(?<![A-Za-z])K-?스포츠", "케이스포츠"),
        (r"(?<![A-Za-z])K-?레이저", "케이레이저"),
        (r"(?<![A-Za-z])PDF(?![A-Za-z])", "피디에프"),
        (r"(?<![A-Za-z])OCR(?![A-Za-z])", "오씨알"),
        (r"(?<![A-Za-z])SMB(?![A-Za-z])", "에스엠비"),
        (r"(?<![A-Za-z])ICN(?![A-Za-z])", "아이씨엔"),
        (r"(?<![A-Za-z])QR(?![A-Za-z])", "큐알"),
    ]
    for pat, rep in pairs:
        s = re.sub(pat, rep, s, flags=re.IGNORECASE)

    # 4) 소수점 + 단위 (69.4% -> 육십구점사퍼센트)
    def _dec_repl(m):
        i_ko = int_to_sino_ko(m.group(1))
        f_ko = m.group(2).translate(_DIGIT_KO_MAP)
        u = "퍼센트" if m.group(3) == "%" else m.group(3)
        return f"{i_ko}점{f_ko}{u}"

    s = re.sub(r"(\d{1,3}(?:,\d{3})+|\d+)\.(\d+)\s*(%|퍼센트|만|억|조|배|도)", _dec_repl, s)
    s = re.sub(r"(\d{1,3}(?:,\d{3})+|\d+)\s*%", lambda m: f"{int_to_sino_ko(m.group(1))}퍼센트", s)

    # 5) [v20.40] 복합 만단위 선처리 (85만 2,000장 -> 팔십오만 이천장, 6만 1,800명 -> 육만 천팔백명)
    def _compound_man_repl(m):
        hi = int_to_sino_ko(m.group(1))
        lo = int_to_sino_ko(m.group(2))
        unit = m.group(3) or ""
        return f"{hi}만 {lo}{unit}"

    s = re.sub(
        r"(\d{1,4})\s*만\s*(\d{1,3}(?:,\d{3})+|\d{1,4})\s*(원|달러|장|명|건|대|회|개|가구)?",
        _compound_man_repl,
        s,
    )

    # 6) 대단위 숫자 + 금액/수량 (공백 제거로 '원' 외마디 끊김 방지)
    s = re.sub(
        r"(\d{1,3}(?:,\d{3})*|\d+)\s*(조|억|만|천)\s*(원|달러|명|건|장|대|가구)?",
        lambda m: f"{int_to_sino_ko(m.group(1))}{m.group(2)}{m.group(3) or ''}",
        s,
    )

    # 7) [v20.40] 월(1~12월) 표준 발음 (6월->유월, 10월->시월)
    s = re.sub(
        r"(?<!\d)(1[0-2]|[1-9])\s*월",
        lambda m: _MONTH_KO_MAP.get(m.group(1), int_to_sino_ko(m.group(1)) + "월"),
        s,
    )

    # 8) 일반 숫자 + 한자어 단위 (세/년/개월/일/분/초/원/배/도/회/위/집/인/분기/차례)
    s = re.sub(
        r"(\d{1,3}(?:,\d{3})*|\d+)\s*(세|년|개월|달|일|분|초|원|배|도|회|위|집|인|분기)",
        lambda m: f"{int_to_sino_ko(m.group(1))}{m.group(2)}",
        s,
    )
    s = re.sub(r"(조|억|만|천|백)\s+원", r"\1원", s)
    # [v20.48] '조 오천억'('조'+'오' 동일 모음 ㅗ 연접) TTS 음절 삼킴('십이조 천억' 5배 오독) 원천 차단
    s = re.sub(r"(조|억)\s*(오(?:천|백|십)?(?:만|억)?)", r"\1, \2", s)
    s = re.sub(r"\s*,\s*,+", ", ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s
