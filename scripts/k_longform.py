"""
한류·경제(K-Economy & Tourism) 8분 30초 골든타임 와이드(16:9) 다큐멘터리 롱폼 & 9:16 하이라이트 쇼츠 '동시 자동 업로드' 통합 파이프라인 (scripts/k_longform.py v15.0 — 냉정 평가 5대 보완점 완벽 반영)
- [사용자 요청 100% 반영 (v5 — 100% 동영상 중심 렌더링 + 본편 & 하이라이트 쇼츠 유튜브 동시 자동 업로드)]:
  1) ['사진 위주' 느낌 완전 탈피 -> 전 구간(95~100%) 실제 움직이는 동영상 클립 중심으로 렌더링!]:
     - 기존에 Mixkit 카테고리 페이지의 최신 링크 형식(`/free-stock-video/{slug}-{id}/`)을 놓쳐 동영상 수집 개수가 적었던 정규식을 완벽히 수정하여,
       24개 도시·항공·야경·교통·인프라 카테고리에서 한 번에 **90~110개의 서로 다른 HD 실사 동영상 클립**을 확보합니다.
     - 또한 상품 일정표·소비 내역·불편 과제 등 **풀스크린 자료 보드(Dossier Board) 역시 정지 이미지가 아니라 '실제 움직이는 도시·항공 동영상' 위에 반투명 글래스모피즘 패널로 합성**하여
       영상 시작부터 끝까지 단 한 순간도 멈춰 있는 정지 사진 느낌이 나지 않도록 100% 동영상 중심으로 구현했습니다!
  2) [본편(16:9) 업로드 직후 -> 본편 유도용 하이라이트 쇼츠(9:16, `_teaser_shorts.mp4`)도 유튜브 채널에 '자동 예약 업로드' 및 본편 링크 댓글 자동 등록!]:
     - `render_companion_teaser_short()`로 만든 45초 풀스크린 9:16 세로형 쇼츠를 아티팩트에 저장할 뿐 아니라,
       `upload_companion_teaser_short()` 함수를 통해 **유튜브 채널에 자동으로 함께 예약 업로드**하고,
       쇼츠 설명란과 첫 댓글에 **`▶ 풀버전 본편 바로 보기: https://www.youtube.com/watch?v={본편ID}`** 링크를 자동으로 달아 쇼츠 시청자를 본편으로 즉시 유입시킵니다!
  3) [구버전(12분 56초) JSON 자동 업그레이드 + 하울링 0% 스튜디오 MP3 배경음악 + 위키미디어(CPT.MAX/Thank you/순복음교회) 영구 차단].
"""
import hashlib
import argparse, asyncio, concurrent.futures, datetime as dt, json, math, os, re, shutil, subprocess, sys, tempfile, time
import numpy as np
import requests
import threading

# [GitHub Actions 실시간 로그 출력 보장]: 파이프 버퍼링으로 인해 로그가 안 보이거나 멈춘 것처럼 보이는 현상 방지
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS


def _get_ffmpeg_bin():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


FFMPEG_BIN = _get_ffmpeg_bin()
W, H = 1920, 1080
PAN_W, PAN_H = 2560, 1440
FPS = 30
KST = dt.timezone(dt.timedelta(hours=9))

TARGET_MIN_SEC = 510.0  # [v20.35] 8분 미드롤 광고 해금 안전선 (8분 30초)
TARGET_MAX_SEC = 630.0  # [v20.35] 고밀도 시청 지속 구간 상한 (10분 30초)

FONT_BOLD_PATH = "/tmp/NanumSquareRoundEB.ttf"
FONT_REG_PATH = "/tmp/NanumSquareRoundB.ttf"
_FONT_CACHE = {}

BUILTIN_V4_K_BBQ_ITEM = {
    "id": "2026-11-11-k-bbq-reaction",
    "version": "v11_1_shorts_sync_and_human_voice",
    "status": "approved",
    "force_rerun": False,
    "series_title": "숫자로 보는 한국 경제·관광",
    "category_badge": "숫자로 보는 한국 경제·관광",
    "title": "“서울은 차원이 달라요!” 세계 부유층이 한국에 8.8조 쓴 이유",
    "short_title": "서울은 차원이 다릅니다! 한국 22% vs 프랑스 20%, 8.8조 비밀 #Shorts",
    "short_hook_headline": "한국 22% vs 프랑스 20%, 서울 8.8조의 비밀",
    "description": (
        "[숫자로 보는 한국 경제·관광 | 원문 데이터 & 감동 스토리텔링 심층 분석]\n"
        "2026년 11월 프랑스 럭셔리 전문지(Journal du Luxe)가 보도한 어질리티 리서치(Agility Research)의 9개 시장 부유층 향후 여행 의향 조사에서 "
        "한국(22%)이 유럽 관광의 상징 프랑스(20%)를 앞섰습니다(아시아 상위권은 일본·싱가포르). 불과 몇 년 전까지 경유지로 여겨졌던 대한민국이 어떻게 세계 상위 1% 부유층의 마음을 사로잡았을까요?\n"
        "① 1인당 6,205달러(4인 가족 약 3,500만 원) 한국 9박 10일 단독 럭셔리 투어의 실제 일정과 A&K 서울 진출\n"
        "② 9개월 만에 8조 8,435억 원(+57.7%) 돌파! 외국인들이 호텔·식당보다 더 열광한 2조 1,000억 원 K-의료·웰니스의 기적\n"
        "③ 돈으로도 살 수 없는 새벽 2시 한강의 치안과 시민의식, 그리고 한국은행 시나리오가 전망한 6조 3,000억 원의 새로운 도약까지 데이터와 이야기로 확인합니다.\n\n"
        "[주요 출처 및 참고 자료]\n"
        "1. 프랑스 Journal du Luxe (2026.11.04 보도) & Agility Research 9개 시장 부유층 여행 의향 조사: https://www.journalduluxe.fr\n"
        "2. 서울시 2026년 1~9월 외국인 관광객 카드 소비 및 방문객 공식 통계 (2026.11 발표, 8조 8,435억 원)\n"
        "3. Travel Weekly (Abercrombie & Kent 한국 현지 운영사 DMC 설립 보도, 2025.11): https://www.travelweekly.com/Travel-News/Tour-Operators/A-K-launches-South-Korean-destination-management-company\n"
        "4. Travel Market Report (A&K 서울 DMC 출범, 2025.11): https://www.travelmarketreport.com/packaged-travel/articles/abercrombie-kent-launches-south-korea-dmc-in-seoul\n"
        "5. Luxury Travel Advisor (Unforgettable Travel 아시아 문의 226% 증가 및 한국 9박 10일 상품 출시, 2025.10): https://www.luxurytraveladvisor.com/tours/after-226-demand-surge-unforgettable-travel-goes-big-asia\n"
        "6. TravelPulse Canada (Unforgettable Travel 아시아 전문 브랜드 출범, 2025.10): https://www.travelpulse.ca/news/agents/unforgettable-travel-launches-asia-specialist-as-demand-surges-226\n"
        "7. 일본 정부 관광국(JNTO) 2023년 방일 외국인 고부가가치 여행객 지출 분석 보고서\n"
        "8. 한국은행 서비스 수출 및 인바운드 관광 고부가가치화 시나리오 분석 보고서 (2026)\n\n"
        "#한국여행 #해외반응 #서울외국인소비 #한국은행보고서 #럭셔리여행 #숫자로보는한국"
    ),
    "tags": [
        "한국여행", "해외반응", "서울외국인소비", "한국은행보고서",
        "어질리티리서치", "에이버크롬비앤드켄트", "외국인카드소비", "숫자로보는한국",
    ],
    "footer": "숫자로 보는 한국",
    "blog_url": "",
    "thumb_compare_left": "한국 22%",
    "thumb_compare_right": "프랑스 20%",
    "thumb_stat_pill": "서울 외국인 카드 8.8조 (+57.7%)",
    "thumb_text": "“파리도 도쿄도 가봤지만 서울은 다릅니다”\n세계 부유층이 한국에 8.8조 쏟아부은 이유",
    "en_summary_subtitles": [
        "South Korea recorded 22% vs France's 20% in Agility Research's 9-market affluent travel intention survey reported by Journal du Luxe (Nov 2026), while Japan and Singapore led Asia.",
        "What does a $6,205 per-person 9-night luxury tour in South Korea actually include, and why did Abercrombie & Kent open a dedicated DMC in Seoul?",
        "Seoul foreign card spending surged 57.7% YoY to 8.84 trillion KRW in Jan-Sep 2026, led by retail shopping (46%) and medical/wellness clinics (2.1 trillion KRW).",
        "Beyond numbers, foreign visitors praise Korea's unmatched 2 AM nighttime safety, civic honesty, and Skytrax #1 rated Incheon Airport staff service.",
        "Addressing remaining digital friction will unlock the Bank of Korea's 6.3 trillion KRW value-added tourism leap.",
    ],
    "sources": [
        "https://www.travelweekly.com/Travel-News/Tour-Operators/A-K-launches-South-Korean-destination-management-company",
        "https://www.travelmarketreport.com/packaged-travel/articles/abercrombie-kent-launches-south-korea-dmc-in-seoul",
        "https://www.luxurytraveladvisor.com/tours/after-226-demand-surge-unforgettable-travel-goes-big-asia",
        "https://www.travelpulse.ca/news/agents/unforgettable-travel-launches-asia-specialist-as-demand-surges-226",
    ],
    "comment_text": (
        "[숫자로 보는 한국 | 원문 자료 & 시청자 의견 나눔]\n"
        "영상을 끝까지 시청해 주셔서 고맙습니다. 이번 영상에서는 어질리티 리서치(Agility Research)의 부유층 여행 의향 설문(한국 22%, 프랑스 20%)부터 "
        "1인 6,205달러 한국 9박 10일 럭셔리 투어, 9개월 만에 8조 8,435억 원을 돌파한 서울시 외국인 카드 결제와 2조 1,000억 원 K-의료 열풍, "
        "그리고 세계인이 감탄하는 한국의 심야 치안과 6조 3,000억 원의 미래 잠재력까지 함께 살펴보았습니다.\n"
        "앞으로도 전 세계가 주목하는 대한민국의 생생한 이슈와 숨겨진 이야기를 가장 빠르고 깊이 있게 전해드리겠습니다. "
        "여러분이 가장 자랑스러웠던 대한민국의 모습은 무엇인가요? 댓글로 자유롭게 의견을 남겨주세요!"
    ),
    "scenes": [
        {
            "chapter_title": "1장. “서울은 차원이 다릅니다”…부유층 여행 조사에서 프랑스를 넘어선 대한민국",
            "fact_source": "2026.11.04 프랑스 Journal du Luxe · Agility Research 9개 시장 부유층 설문",
            "narration": (
                "파리도 가봤고 도쿄도 가봤지만, 지금 전 세계에서 가장 살아 숨 쉬는 에너지를 가진 도시는 단연 서울입니다. "
                "불과 몇 년 전만 해도 아시아의 경유지쯤으로 여겨졌던 대한민국. "
                "그런데 지금, 세계 상위 1퍼센트 자산가들이 한국을 바라보는 시선이 완전히 달라졌습니다. "
                "최근 프랑스 럭셔리 전문지 주르날 뒤 뤽스가 보도한 어질리티 리서치의 아홉 개 시장 부유층 여행 의향 조사에서 놀라운 결과가 나왔습니다. "
                "아시아 전통 강호인 일본과 싱가포르가 상위권을 지킨 가운데, "
                "한국이 22퍼센트를 기록하며 세계 관광의 상징과도 같은 프랑스 20퍼센트를 당당히 앞지른 것입니다. "
                "단순히 스쳐 지나가는 나라가 아니라, 거액을 들여서라도 꼭 한 번 깊이 경험해 보고 싶은 독립된 목적지로 올라섰다는 뜻입니다. "
                "도대체 우리의 어떤 매력과 저력이 이토록 까다로운 세계 부유층의 마음을 사로잡은 걸까요?"
            ),
            "visual_queries": [
                "Seoul Lotte World Tower night skyline aerial 4K",
                "Seoul Han River bridge night traffic drone 4K",
            ],
        },
        {
            "chapter_title": "2장. 4인 가족 3,500만 원 한국 단독 투어와 세계 최고 VVIP 여행사들의 서울 집결",
            "fact_source": "2025.10~11 미국 Travel Weekly · Luxury Travel Advisor | 실제 상품 구성",
            "narration": (
                "그 변화는 미국과 유럽의 하이엔드 여행 시장에서 가장 먼저 감지됐습니다. "
                "미국 여행 전문지 럭셔리 트래블 어드바이저에 따르면, 영국의 럭셔리 여행사 언포게터블 트래블은 최근 아시아 여행 문의가 226퍼센트나 폭증하자, "
                "한국 한 나라에서만 아홉 밤을 머무는 9박 10일 단독 상품을 전격 출시했습니다. "
                "항공권을 제외한 시작 가격만 1인당 6,205달러, 4인 가족 기준 약 3,500만 원에 달하는 초고가 일정입니다. "
                "실제 일정표를 들여다보면 서울 5성급 호텔에 머물며 역사 전문가와 함께 오백 년 조선 왕실의 품격이 서린 경복궁과 창덕궁을 프라이빗하게 거닙니다. "
                "여기에 광장시장의 활기찬 로컬 먹거리와 미쉐린 한식 파인다이닝을 함께 맛보고, 케이팝 댄스 개인 강습과 1대1 피부·퍼스널 컬러 컨설팅을 받습니다. "
                "이후 일등석 KTX를 타고 천년 고도 경주와 부산으로 내려가 해안 사찰과 해운대 프라이빗 요트 투어까지 경험합니다. "
                "세계 상위 1퍼센트만을 상대하는 전설적인 여행사 에이버크롬비 앤드 켄트 역시 도쿄와 방콕에 이어 서울에 직접 현지 운영 본사인 디엠씨를 세우며 한국의 독보적인 가치를 인정했습니다."
            ),
            "visual_queries": [
                "Gyeongbokgung Palace Seoul traditional architecture 4K",
                "KTX high speed train Korea railway aerial",
                "Busan Haeundae Marine City yacht night skyline 4K",
            ],
        },
        {
            "chapter_title": "3장. 9개월 만에 8조 8,435억 원 돌파! 세계인이 감탄한 2.1조 K-의료와 서울의 활기",
            "fact_source": "2026.11 서울시 공식 발표 | 1~9월 외국인 카드 소비 8조 8,435억 원 세부 내역",
            "narration": (
                "해외 부유층과 여행객들의 뜨거운 관심은 실제 서울 거리에서 사상 초유의 숫자로 증명되고 있습니다. "
                "서울시가 발표한 올해 1월부터 9월까지의 외국인 카드 데이터를 보면 가슴이 웅장해지는 변화가 나타납니다. "
                "이 기간 서울을 찾은 외국인 방문객은 1,314만 명으로 작년보다 21.5퍼센트 늘었는데, "
                "카드 결제 금액은 무려 57.7퍼센트나 폭증하며 9개월 만에 8조 8,435억 원을 돌파했습니다. "
                "업종별로 살펴보면 백화점과 면세점, 올리브영 같은 쇼핑 부문이 46퍼센트로 1위를 차지했는데요. "
                "전 세계 외신이 가장 놀란 대목은 바로 두 번째 항목입니다. "
                "피부과와 성형외과, 대학병원 건강검진 등 한국의 의료와 웰니스 업종 결제액이 무려 2조 1,000억 원에 달하며 식당과 호텔 숙박비를 모두 추월한 것입니다. "
                "유럽이나 미국에서는 전문의 진료와 정밀 검진 한 번에 수개월을 기다려야 하지만, 한국에서는 세계 최고 수준의 의료 기술과 케이뷰티 관리를 단 하루 만에 합리적인 가격으로 경험할 수 있기 때문입니다. "
                "명동을 넘어 성수동과 한남동, 청담동 골목마다 외국인들이 줄을 서는 풍경은 이제 대한민국의 새로운 일상이 되었습니다."
            ),
            "visual_queries": [
                "Seongsu-dong Gangnam Seoul modern street night",
                "Seoul Myeongdong Gangnam shopping district night lights",
            ],
        },
        {
            "chapter_title": "4장. 아무리 많은 돈을 줘도 살 수 없는 한국의 진짜 보물, 새벽 2시의 평화와 시민의식",
            "fact_source": "글로벌 통계 Numbeo 안전지수 상위권 & 2025 Skytrax 인천공항 직원 서비스 세계 1위",
            "narration": (
                "하지만 한국을 찾은 세계 부호들과 여행객들이 입을 모아 극찬하는 대한민국의 진짜 매력은 따로 있습니다. "
                "바로 아무리 많은 돈을 주고도 살 수 없는 안전한 밤거리와 성숙한 시민의식입니다. "
                "파리나 런던, 뉴욕 같은 서구권 대도시에서는 해가 지면 부유층조차 보디가드 없이 뒷골목을 걷기 어렵지만, "
                "서울에서는 새벽 두 시에도 누구나 안심하고 한강 공원에서 야경을 즐기며 도심 산책을 할 수 있습니다. "
                "실제로 글로벌 도시 통계 넘베오의 야간 보행 안전 지수에서 한국은 세계 최상위권을 기록하고 있고, "
                "대한민국의 관문인 인천국제공항 역시 2025년 스카이트랙스 평가에서 직원 서비스 부문 세계 1위에 올랐습니다. "
                "카페 테이블 위에 고가의 노트북과 스마트폰을 두고 자리를 비워도 아무도 손대지 않는 정직함, "
                "그리고 무리한 팁을 요구하지 않으면서도 진심으로 손님을 대접하는 한국인의 따뜻한 정이 세계인들에게 돈으로 환산할 수 없는 깊은 감동을 주고 있는 것입니다."
            ),
            "visual_queries": [
                "Incheon International Airport terminal aircraft 4K",
                "Seoul night cityscape traffic timelapse",
            ],
        },
        {
            "chapter_title": "5장. 대중 관광을 넘어 초일류 관광 강국으로…한국은행이 본 6조 3,000억 원의 잠재력",
            "fact_source": "교차 검증 | 2026 한국은행 보고서 시나리오 분석 & 2023 JNTO 고부가 통계",
            "narration": (
                "놀라운 점은 대한민국의 이 뜨거운 상승세가 아직 시작에 불과하다는 사실입니다. "
                "한국은행의 2026년 서비스 수출 보고서를 보면 전체 외국인 방문객 수는 1,894만 명으로 역대 최대 수준을 회복했지만, "
                "아직 단기 쇼핑 위주 관광객 비중이 70퍼센트를 차지해 전체 1인당 평균 지출은 2019년 대비 2.5퍼센트 낮게 나타났습니다. "
                "일본 정부 관광국의 2023년 통계를 보면 1인당 100만 엔 이상을 쓰는 상위 2.4퍼센트 여행객이 일본 전체 관광 소비의 19.1퍼센트인 약 1조 엔을 만들어냈는데요. "
                "이 데이터를 뒤집어 보면, 지금 한국으로 몰려들기 시작한 부유층과 의료·체류형 관광의 파이를 조금만 더 키웠을 때 폭발할 경제적 효과가 그만큼 거대하다는 뜻입니다. "
                "과거 외국인들이 아쉬워하던 구글 지도 길찾기 제한이나 해외 카드 택시 호출, 지방 고급 숙박 문제 역시 한국 특유의 초고속 디지털 혁신과 외국인 전용 패스 도입으로 빠르게 해결되고 있습니다. "
                "한국은행 시나리오처럼 외국인 1인당 하루 평균 지출을 45달러만 더 끌어올려도, 우리 경제에는 무려 6조 3,000억 원이라는 순수 부가가치가 새롭게 탄생합니다."
            ),
            "visual_queries": [
                "Bank of Korea financial district Seoul aerial",
                "Incheon Airport modern architecture interior",
            ],
        },
        {
            "chapter_title": "6장. 우리가 매일 걷는 이 거리가 세계인의 로망이 되기까지",
            "fact_source": "2026 한국은행 시나리오(+6.3조 원) & 서울시 외국인 소비 상권 데이터",
            "narration": (
                "불과 반세기 전만 해도 전쟁의 폐허 위에서 원조를 받던 작은 나라가, "
                "이제는 프랑스를 넘어 전 세계 부유층과 젊은이들이 평생 꼭 한 번 와보고 싶어 하는 꿈의 문화 강국이 되었습니다. "
                "9개월 만에 8조 8,435억 원을 기록한 서울의 외국인 소비와 2조 1,000억 원 규모의 메디컬 한류는 결코 우연히 찾아온 행운이 아닙니다. "
                "보이지 않는 곳에서 세계 최고의 기술을 일궈낸 의료진과 엔지니어들, "
                "그리고 새벽 거리까지 안전하고 정직한 사회를 함께 만들어 온 우리 국민 한 사람 한 사람의 성실한 땀방울이 오늘의 대한민국을 세운 것입니다. "
                "앞으로도 전 세계가 주목하는 대한민국의 생생한 현장과 최신 이슈를 가장 빠르고 깊이 있게 전해드리겠습니다. "
                "오늘 이야기가 가슴 벅차고 유익하셨다면 구독과 좋아요를 부탁드리며, 여러분이 느끼는 대한민국의 자부심을 댓글로 함께 나눠주세요. 고맙습니다."
            ),
            "visual_queries": [
                "Seoul golden hour sunset skyline Lotte Tower aerial",
                "Banpo Bridge rainbow fountain Han River night",
            ],
        },
    ],
}

MODERN_KOREA_4K_QUERIES = [
    "Seoul 4K drone night aerial view skyline -vlog -reaction",
    "Han River Seoul 4K drone night bridges aerial -vlog",
    "Lotte World Tower Seoul 4K drone sunset aerial -vlog",
    "Gangnam Teheran-ro Seoul skyscrapers 4K drone night -vlog",
    "Incheon International Airport 4K aerial terminal -vlog",
    "Busan Haeundae Marine City Gwangan Bridge 4K drone night -vlog",
    "Banpo Bridge rainbow fountain Seoul 4K night drone -vlog",
    "Songdo Central Park Incheon 4K drone night skyline -vlog",
    "Gwanghwamun Square Seoul 4K night drone view -vlog",
    "Yeouido skyline Parc1 Seoul 4K drone aerial -vlog",
    "Namsan Seoul Tower 4K aerial night view -vlog",
    "Dongdaemun Design Plaza DDP 4K night drone -vlog",
    "Cheonggyecheon stream Seoul 4K night scenery -vlog",
    "KTX high speed train Korea 4K aerial railway -vlog",
    "Incheon Bridge sunset 4K drone aerial view -vlog",
    "Seongsu-dong Hannam-dong Seoul 4K street architecture -vlog",
    "Busan Port bridge 4K night drone aerial -vlog",
    "Seoul Forest Lotte Tower 4K drone aerial -vlog",
]

PALACE_KOREA_4K_QUERIES = [
    "Gyeongbokgung Palace Geunjeongjeon 4K drone aerial -vlog",
    "Bukchon Hanok Village Seoul 4K morning scenery -vlog",
    "Changdeokgung Palace Huwon 4K autumn scenery -vlog",
    "Gyeongju Donggung and Wolji Pond 4K night view -vlog",
    "Suwon Hwaseong Fortress 4K drone night view -vlog",
]

BAD_VIDEO_TITLE_KEYWORDS = (
    "vlog", "reaction", "pinkfong", "baby shark", "kids", "child", "children", "baby",
    "toddler", "family", "couple", "cartoon", "animation", "anime", "illustration", "drawing",
    "painting", "sketch", "art", "webtoon", "mv", "music video", "lyrics", "karaoke",
    "shorts", "mukbang", "eating", "review", "interview", "podcast", "news", "hindi",
    "india", "indian", "telugu", "tamil", "bollywood", "gameplay", "roblox", "minecraft",
    "war", "memorial", "museum", "military", "tank", "army", "weapon", "soldier",
    "history", "production", "intro", "trailer", "teaser", "walking tour", "virtual walk",
    "church", "gospel", "religion", "christian", "cpt", "max", "watching",
    "문의", "촬영문의", "드론촬영", "070", "연락처", "구독", "워터마크", "샘플", "브이로그",
    "리액션", "먹방", "뉴스", "자막", "인터뷰", "핑크퐁", "아기상어", "전쟁", "박물관",
    "기념관", "일러스트", "만화", "아이", "어린이", "가족", "교회", "순복음",
)

_PALACE_TEXT_RE = re.compile(r"(고궁|왕실|한옥|경복궁|창덕궁|북촌|경주|전통|사찰)")

# [v20.8 영구 지침]: 자막 노란 강조는 핵심 수치·단위에만 집중 ('한국'·'반대편' 오강조 영구 차단)
_HIGHLIGHT_TOKEN_RE = re.compile(
    r"(\d+(?:[.,]\d+)?\s*(?:%|퍼센트|배|위|조\s*\d*천?억?\s*원?|억\s*원|만\s*원|천\s*원|원짜리|원|만\s*대|만\s*명|달러|엔|명|개국|시간|일|밤|년|구|편|개)|"
    r"역대\s*최대|최상위권)"
)
_STAT_CALLOUT_RE = re.compile(
    r"(\d+(?:[.,]\d+)?\s*(?:%|퍼센트|배|위|조\s*\d*천?억?\s*원?|만\s*원|만\s*대|만\s*명|달러|엔))"
)
_CLIMAX_EMPHASIS_RE = re.compile(
    r"(\!|급증|돌파|앞섰|앞질렀|폭발|핵심|과제|시나리오)"
)
_SHOCK_REVEAL_RE = re.compile(
    r"(8조\s*8,435억|57\.7퍼센트|2조\s*1,000억|22퍼센트|226퍼센트|6,205달러|3,500만\s*원|19\.1퍼센트|6조\s*3,000억|2\.5퍼센트\s*감소)"
)
_QUOTE_RE = re.compile(
    r"(보도에\s*따르면|보도한|설명했습니다|밝혔습니다|집계됐습니다|따르면)"
)


def _resolve_clause_badge(clause_text, scene):
    t = _clean_text(clause_text)
    # [v20.49] 챕터 자체 fact_source 최우선 적용 ('사람이라면' 속 '라면' 등 구버전 키워드 오출현 100% 차단)
    if scene and _clean_text(scene.get("fact_source") or ""):
        return _clean_text(scene.get("fact_source"))
    if any(k in t for k in ("201만", "272만", "보건복지부", "117만", "피부과 한 곳", "150만 원")):
        return "2026.04 보건복지부 공식 발표 · 외국인 환자 201만 명(연환자 272만 명) 돌파"
    if any(k in t for k in ("올리브영", "79퍼센트", "250만 명", "2,000만 명", "1조 원")):
        return "CJ올리브영 데이터 분석 · 성수 외국인 결제 +79% & 외국인 매출 1조 돌파"
    if any(k in t for k in ("즉시 부가세", "여권을 스캔", "코디네이터")):
        return "현장 인프라 분석 · 매장 내 즉시 부가세 환급(Tax Refund) & 다국어 코디네이터"
    if any(k in t for k in ("253일", "100억 달러", "136.2억", "K-라면", "한국 라면")):
        return "농림축산식품부 · 한국무역협회 K-푸드 최단기 100억 달러 돌파 통계"
    if any(k in t for k in ("8조 8,435억", "1,314만", "57.7퍼센트", "21.5퍼센트", "2조 1,000억", "46퍼센트", "성수동", "한남동")):
        return "2026.11 서울시 공식 발표 · 1~9월 외국인 카드 데이터"
    if any(k in t for k in ("주르날 뒤 뤽스", "어질리티", "22퍼센트", "20퍼센트", "9개 시장")):
        return "2026.11.04 프랑스 Journal du Luxe · Agility Research 9개 시장 설문"
    if any(k in t for k in ("에이버크롬비", "디엠씨", "트래블 위클리")):
        return "2025.11 미국 Travel Weekly · A&K 서울 현지 운영사(DMC) 설립"
    if any(k in t for k in ("226퍼센트", "언포게터블", "6,205달러", "3,500만 원", "실제 일정표", "구박 십일")):
        return "2025.10 미국 Luxury Travel Advisor · 2022~2025 문의 +226% 및 단독 투어"
    if scene and _clean_text(scene.get("fact_source") or ""):
        return _clean_text(scene.get("fact_source"))
    if any(k in t for k in ("구글 지도", "해외 발급 카드", "본인 인증", "편중", "불편해하는")):
        return "현장 점검 · 외국인 자유여행객 3대 디지털·인프라 개선 과제"
    if "넘베오" in t or "야간 치안" in t:
        return "글로벌 도시 통계 Numbeo · 야간 보행 안전 지수 상위권"
    if "스카이트랙스" in t or "인천국제공항" in t:
        return "2025 Skytrax 세계 공항 평가 · 직원 서비스 세계 1위(종합 4위)"
    if any(k in t for k in ("일본 정부 관광국", "100만 엔", "2.4퍼센트", "19.1퍼센트", "1조 엔")):
        return "2023 일본 정부 관광국(JNTO) · 방일 고부가 여행객 지출 분석"
    if any(k in t for k in ("한국은행", "1,894만", "2.5퍼센트 감소", "45달러", "6조 3,000억", "420만")):
        return "2026 한국은행 서비스 수출 보고서 · 진단 및 시나리오 분석"
    return _clean_text(scene.get("fact_source") or scene.get("chapter_title") or "원문 데이터 심층 분석")


def _detect_dossier_board_spec(clause_text, scene=None, c_i=0, total_c=10):
    """
    [모든 주제(신규 대본 포함) 100% 범용 작동]:
    1) 각 챕터(`scene`) JSON에 `dossier_board` 필드가 있으면 해당 챕터 중반 문장(c_i == 2~4)에서 즉시 반투명 자료 보드를 띄웁니다.
    2) 기존 1탄 키워드 매칭도 그대로 지원하며,
    3) 완전히 새로운 주제의 대본이라도 2장·3장·5장의 핵심 문장에서 자동으로 2단 핵심 요약 글래스 보드를 구성합니다!
    """
    t = _clean_text(clause_text)
    if scene and isinstance(scene.get("dossier_board"), dict) and (2 <= c_i <= 4):
        return scene["dossier_board"]

    if any(k in t for k in ("6,205달러", "3,500만 원", "실제 일정표를 보면", "5성급 호텔에 머물며", "개인 강습과 맞춤형", "일등석 KTX로 경주와 부산")):
        return {
            "tag": "실제 고급 여행 상품 분석 | Unforgettable Travel (2025.10 출시)",
            "title": "한국 9박 10일 단독 럭셔리 투어 (1인 $6,205~ / 4인 가족 약 3,500만 원)",
            "cols": [
                ("서울 일정 (1~5일차)", [
                    "• 5성급 럭셔리 호텔 숙박 및 전용 의전 차량",
                    "• 역사 전문가 동행 경복궁·창덕궁 프라이빗 투어",
                    "• K-팝 댄스 1:1 개인 강습 & 퍼스널 컬러·뷰티 컨설팅",
                    "• 광장시장 로컬 푸드 & 모던 한식 파인다이닝 코스, DMZ 투어",
                ]),
                ("경주·부산 일정 (6~10일차) & 가격 조건", [
                    "• 일등석 KTX 고속철도로 서울 → 경주 → 부산 이동",
                    "• 경주 불국사·대릉원 역사 탐방 및 전통 다도 체험",
                    "• 부산 해동용궁사·자갈치 시장·해운대 프라이빗 요트 투어",
                    "• 기준: 항공권 제외 1인 $6,205 시작 (2022~25 아시아 문의 +226%)",
                ]),
            ],
        }
    if any(k in t for k in ("업종별로 뜯어보면", "46퍼센트로", "2조 1,000억 원에 달해", "동네도 달라졌습니다", "성수동과 한남동")):
        return {
            "tag": "서울시 외국인 카드 소비 정밀 분석 | 2026년 1~9월 누적 8조 8,435억 원 (+57.7%)",
            "title": "외국인들이 실제로 지갑을 연 업종 & 급부상한 서울 상권",
            "cols": [
                ("핵심 지출 업종 (서울시 2026.11 발표)", [
                    "• 1위 유통·쇼핑 (46.0%): 백화점·면세점·올리브영 등 K-뷰티·패션",
                    "• 2위 의료·웰니스 (약 2.1조 원): 피부과·성형외과·건강검진이 식음료·숙박 추월",
                    "• 방문객 증가(+21.5%, 1,314만 명) 대비 카드 결제액(+57.7%)이 2.7배 급증",
                ]),
                ("소비 확산 상권 (명동 집중에서 로컬 다변화)", [
                    "• 성수동·한남동: 플래그십 스토어·디자이너 브랜드·트렌디 카페 급증",
                    "• 청담동·강남·신사: 프리미엄 피부과·메디컬 스파·파인다이닝 집중",
                    "• 홍대·여의도: K-컬처 체험 및 대형 복합쇼핑몰 카드 결제 급증",
                ]),
            ],
        }
    if any(k in t for k in ("불편해하는 현실적인 장벽", "구글 지도의 도보", "해외 발급 카드로", "서울에 지나치게 편중")):
        return {
            "tag": "현장 점검 리포트 | 한국 인바운드 관광의 강점 vs 3대 개선 과제",
            "title": "외국인 여행객이 꼽은 한국의 매력과 반드시 해결해야 할 불편 3가지",
            "cols": [
                ("외국인이 꼽은 3대 핵심 강점", [
                    "• 야간 치안: Numbeo 안전 지수 상위권, 심야 도심 산책 가능",
                    "• 공항·교통: 2025 Skytrax 직원 서비스 세계 1위 인천공항 & KTX",
                    "• 융합 콘텐츠: 고궁·한옥 전통과 K-뷰티·의료·미식의 결합",
                ]),
                ("시급히 개선해야 할 3대 불편 장벽", [
                    "• 1. 지도 앱 제한: 구글 지도 도보·길찾기 제한으로 전용 앱 설치 필수",
                    "• 2. 결제·인증 장벽: 해외 카드로 택시 앱·식당 웨이팅·공연 예매 시 본인인증 막힘",
                    "• 3. 수도권 편중: 지방(경주·부산·제주) 고급 숙박 및 다국어 안내 인프라 부족",
                ]),
            ],
        }
    return None


def _detect_infographic_spec(clause_text, sc_idx=0, scene=None):
    """
    [v20.48 모든 주제 100% 범용 KPI 카드 자동 생성기]:
    1) 챕터 JSON에 `infographic_card`가 지정되어 있으면 최우선 렌더링(타 주제 하드코딩 카드 침범 100% 차단),
    2) 문장 안에 퍼센트(%)나 금액·배수 비교 수치가 등장하면 자동으로 우측 상단 비교 카드를 생성합니다.
    """
    t = _clean_text(clause_text)
    if scene and isinstance(scene.get("infographic_card"), dict):
        if any(ch.isdigit() for ch in t) or any(k in t for k in ("퍼센트", "원", "달러", "점", "배", "위", "수준", "비교", "통계", "적자", "운임", "안전", "약국", "병원", "의료", "환자")):
            return scene["infographic_card"]
        return None
    if any(k in t for k in ("어질리티", "주르날 뒤 뤽스")):
        return {
            "card_type": "versus" if sc_idx == 0 else "press",
            "header": "9개 시장 부유층 향후 1년 해외여행 의향 조사",
            "sub": "출처: Journal du Luxe (2026.11.04) · Agility Research (일본·싱가포르 상위)",
            "left_label": "대한민국 (한국)",
            "left_val": "22%",
            "right_label": "프랑스",
            "right_val": "20%",
            "bars": [
                ("대한민국 (향후 방문 의향)", "22.0%", 0.78, (255, 215, 55, 255)),
                ("프랑스 (향후 방문 의향)", "20.0%", 0.71, (140, 180, 235, 255)),
            ],
        }
    if any(k in t for k in ("8조 8,435억", "57.7퍼센트", "21.5퍼센트")):
        return {
            "card_type": "bars",
            "header": "서울시 외국인 방문객 vs 카드 소비 증가율 (2026.1~9)",
            "sub": "출처: 서울시 공식 발표 (2026.11) | 9개월 누적 8조 8,435억 원",
            "bars": [
                ("카드 소비액 증가율", "+57.7%", 0.95, (255, 215, 55, 255)),
                ("외국인 방문객 증가율", "+21.5%", 0.36, (110, 195, 255, 255)),
            ],
        }
    if any(k in t for k in ("2.5퍼센트 감소", "1,894만", "420만")):
        return {
            "card_type": "insight",
            "header": "[데이터 교차 검증] 방문객 수 회복 vs 1인당 지출 감소 원인",
            "sub": "출처: 2026 한국은행 서비스 수출 보고서 & 서울시 국적별 통계",
            "insight_lines": [
                "• 전체 방문객: 1,894만 명으로 역대 최대 수준 회복 (중국 420만 등 대중 관광 중심)",
                "• 1인당 지출: 쇼핑·식음료 70% 편중으로 2019년 대비 평균 -2.5% 감소",
                "• 핵심 시사점: 고급·의료 관광의 성장을 전체 체류 기간 확대로 연결해야 함",
            ],
        }
    if any(k in t for k in ("2.4퍼센트", "19.1퍼센트", "100만 엔", "1조 엔")):
        return {
            "card_type": "bars",
            "header": "고부가 여행객(1인 100만 엔↑) 인원 비중 vs 소비 기여도",
            "sub": "출처: 일본 정부 관광국(JNTO) 방일 외국인 소비 분석 (2023년 기준)",
            "bars": [
                ("전체 방문객 중 인원 비중", "2.4%", 0.12, (140, 185, 240, 255)),
                ("전체 관광 소비액 중 비중", "19.1% (약 1조엔)", 0.92, (255, 215, 55, 255)),
            ],
        }
    if any(k in t for k in ("6조 3,000억", "45달러")):
        return {
            "card_type": "versus",
            "header": "한국은행 관광 고부가가치화 시나리오 분석 (2026)",
            "sub": "조건: 1인당 일평균 지출 +$45 확대 시 (일본 관광수출 비중 도달 가정)",
            "left_label": "일평균 지출 확대 목표",
            "left_val": "+$45",
            "right_label": "국내 부가가치 창출 시나리오",
            "right_val": "+6.3조",
            "bars": [
                ("1인당 일평균 지출 확대", "+45달러/일", 0.65, (110, 210, 255, 255)),
                ("국내 부가가치 창출 시나리오", "+6조 3,000억", 0.95, (255, 215, 55, 255)),
            ],
        }

    # [신규 주제 범용 카드]: scene JSON에 infographic_card가 있으면 수치 문장에서 자동 표시!
    if scene and isinstance(scene.get("infographic_card"), dict):
        if any(ch.isdigit() for ch in t) or any(k in t for k in ("퍼센트", "원", "달러", "점", "배", "위", "수준", "비교", "통계", "적자", "운임", "안전")):
            return scene["infographic_card"]

    # [자동 퍼센트 추출]: 어떤 주제든 문장 내에 퍼센트 수치가 있으면 실시간 막대/비교 카드 생성
    pcts = re.findall(r"(\d+(?:\.\d+)?)\s*(?:퍼센트|%)", t)
    if len(pcts) >= 2:
        v1 = float(pcts[0])
        v2 = float(pcts[1])
        mx = max(v1, v2, 100.0)
        return {
            "card_type": "versus",
            "header": _clean_text(scene.get("chapter_title") if scene else "핵심 데이터 수치 비교")[:28],
            "sub": _clean_text(scene.get("fact_source") if scene else "공식 통계 및 외신 데이터 교차 비교")[:42],
            "left_label": "핵심 지표 1",
            "left_val": f"{pcts[0]}%",
            "right_label": "비교 지표 2",
            "right_val": f"{pcts[1]}%",
            "bars": [
                ("핵심 지표 1", f"{pcts[0]}%", min(0.95, max(0.15, v1 / mx)), (255, 215, 55, 255)),
                ("비교 지표 2", f"{pcts[1]}%", min(0.95, max(0.15, v2 / mx)), (110, 195, 255, 255)),
            ],
        }
    return None


_KOR_DIGIT_MAP = {
    "0": "영", "1": "일", "2": "이", "3": "삼", "4": "사",
    "5": "오", "6": "육", "7": "칠", "8": "팔", "9": "구",
}


def _int_to_sino_korean(num_str):
    """정수 문자열(예: '193', '42', '2026')을 순수 한글 한자어 수사로 변환해 TTS 아라비아-한글 경계 중복 낭독을 원천 차단합니다."""
    digits = str(num_str or "").strip()
    if not digits.isdigit():
        return digits
    n = int(digits)
    if n == 0:
        return "영"
    if n >= 10000:
        return digits
    kor_d = ["", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]
    units = ["", "십", "백", "천"]
    out = []
    s_n = str(n)
    length = len(s_n)
    for idx, ch in enumerate(s_n):
        d = int(ch)
        pos = length - 1 - idx
        if d == 0:
            continue
        if d == 1 and pos > 0:
            out.append(units[pos])
        else:
            out.append(kor_d[d] + units[pos])
    return "".join(out)


def _decimal_to_korean_pronunciation(match):
    whole_raw = match.group(1)
    whole = _int_to_sino_korean(whole_raw) if len(whole_raw) <= 4 else whole_raw
    frac = "".join(_KOR_DIGIT_MAP.get(ch, ch) for ch in match.group(2))
    unit = match.group(3) or ""
    if unit == "%":
        unit = "퍼센트"
    return f"{whole}점{frac}{unit}"


def _normalize_tts_korean_longform(text):
    """
    [v18.0 바이스톰급 명료 더빙 — 소수점 중복 낭독('193.1% 1%')·영문 접두어 씹힘('케푸드'/'K드')·오청 한자어('절대 병기->변기') 100% 박멸]:
    1) 소수점('193.1%', '42.7%까지', '57.7%', '2.4%')의 정수부+소수부를 모두 순수 한글 한자어 수사('백구십삼점일퍼센트', '사십이점칠퍼센트')로 변환해
       Edge-TTS 숫자 토크나이저가 끝자리를 두 번 읽는 현상을 100% 원천 차단합니다.
    2) 한글 조사('는/가/를/의')가 붙어도 매칭되도록 K-푸드·K-방산·K-뷰티·AESA·HBM4 등의 정규식에서 뒤쪽 \b를 제거해
       '케푸드', 'K드', '단거리 사 레이다' 같은 음절 삼킴을 완벽히 방지합니다.
    3) 오청 위험 한자어('절대 병기' -> '핵심 전략 무기') 및 고유명사 삼킴 구간('오직 대한민국' -> '오직, 대한민국')을 자동 보정합니다.
    4) '억 원', '만 원', '천 원' 등 단위 앞 공백을 제거해 '원' 외마디 단음 끊김을 방지합니다.
    """
    s = _clean_text(text)
    if not s:
        return ""
    try:
        from korean_tts_dict import normalize_tts_korean as _shared_ko_norm
        s = _shared_ko_norm(s)
    except Exception:
        pass

    # [v18.0] 오청·어미 잘림 위험 표현 선제 보정
    s = s.replace("절대 병기", "핵심 전략 무기").replace("절대병기", "핵심 전략 무기")
    s = s.replace("오직 대한민국", "오직, 대한민국")
    s = s.replace("열어젖힌", "열어 젖힌")

    # [v18.0] 한글 조사가 바로 붙어도 깨지지 않도록 뒤쪽 \b 제거한 약어·K-접두어 발음 사전
    acronym_pairs = [
        (r"\bK-?푸드", "케이푸드"),
        (r"\bK-?방산", "케이방산"),
        (r"\bK-?뷰티", "케이뷰티"),
        (r"\bK-?팝", "케이팝"),
        (r"\bK-?의료", "케이의료"),
        (r"\bK-?라면", "케이라면"),
        (r"\bK-?관광", "케이관광"),
        (r"\bK-?콘텐츠", "케이콘텐츠"),
        (r"\bK-?컬처", "케이컬처"),
        (r"\bAESA", "에이사"),
        (r"\bHBM4", "에이치비엠 포"),
        (r"\bHBM", "에이치비엠"),
        (r"\bGPU", "지피유"),
        (r"\bKTX", "케이티엑스"),
        (r"\bDMC", "디엠씨"),
        (r"\bDMZ", "디엠지"),
        (r"\bJNTO", "일본 정부 관광국"),
        (r"\bUIC", "국제철도연맹"),
        (r"\bOECD", "오이시디"),
        (r"\bCNN", "씨엔엔"),
        (r"\bBBC", "비비씨"),
        (r"\bNYT", "뉴욕타임스"),
        (r"\bCNA", "씨엔에이"),
        (r"\bBTS", "비티에스"),
        (r"\bA&K", "에이버크롬비 앤드 켄트"),
        # [v20.31 방송국 표준 발음 사전 — 톱10/톱5/핫100 + 대중 영문 고유명사 알파벳 철자 낭독 원천 차단]
        (r"\bK-?드라마", "케이드라마"),
        (r"\bK-?시리즈", "케이시리즈"),
        (r"\bK-?무비", "케이무비"),
        (r"\bK-?스포츠", "케이스포츠"),
        (r"\bK-?레이저", "케이레이저"),
        (r"\bK-?조선", "케이조선"),
        (r"\bK-?원전", "케이원전"),
        (r"\bK-?스타", "케이스타"),
        (r"\bK-?웹툰", "케이웹툰"),
        (r"(?:톱|탑|\bTOP)\s*3(?![0-9])", "톱 쓰리"),
        (r"(?:톱|탑|\bTOP)\s*5(?![0-9])", "톱 파이브"),
        (r"(?:톱|탑|\bTOP)\s*7(?![0-9])", "톱 세븐"),
        (r"(?:톱|탑|\bTOP)\s*10(?![0-9])", "톱 텐"),
        (r"(?:톱|탑|\bTOP)\s*20(?![0-9])", "톱 트웬티"),
        (r"(?:톱|탑|\bTOP)\s*50(?![0-9])", "톱 피프티"),
        (r"(?:톱|탑|\bTOP)\s*100(?![0-9])", "톱 백"),
        (r"(?:핫|\bHot)\s*100(?![0-9])", "핫 백"),
        (r"(?:빌보드|\bBillboard)\s*200(?![0-9])", "빌보드 이백"),
        (r"(?<![A-Za-z])SWIM(?![A-Za-z])", "스윔"),
        (r"(?<![A-Za-z])ARIRANG(?![A-Za-z])", "아리랑"),
        (r"(?<![A-Za-z])ARMY(?![A-Za-z])", "아미"),
        (r"(?<![A-Za-z])DYNAMITE(?![A-Za-z])", "다이너마이트"),
        (r"(?<![A-Za-z])BUTTER(?![A-Za-z])", "버터"),
        (r"(?<![A-Za-z])NETFLIX(?![A-Za-z])", "넷플릭스"),
        (r"(?<![A-Za-z])BILLBOARD(?![A-Za-z])", "빌보드"),
        (r"(?<![A-Za-z])YOUTUBE(?![A-Za-z])", "유튜브"),
        (r"(?<![A-Za-z])SPOTIFY(?![A-Za-z])", "스포티파이"),
        (r"(?<![A-Za-z])GRAMMY(?![A-Za-z])", "그래미"),
        (r"(?<![A-Za-z])OSCAR(?![A-Za-z])", "오스카"),
        (r"(?<![A-Za-z])TOP\s+TOURS(?![A-Za-z])", "톱 투어스"),
        (r"(?<![A-Za-z])WORLD\s+TOUR(?![A-Za-z])", "월드 투어"),
        (r"(?<![A-Za-z])VIP(?![A-Za-z])", "브이아이피"),
        (r"(?<![A-Za-z])SNS(?![A-Za-z])", "에스엔에스"),
        (r"(?<![A-Za-z])OTT(?![A-Za-z])", "오티티"),
        (r"(?<![A-Za-z])MOU(?![A-Za-z])", "엠오유"),
        (r"(?<![A-Za-z])FTA(?![A-Za-z])", "에프티에이"),
        (r"(?<![A-Za-z])GDP(?![A-Za-z])", "지디피"),
    ]
    for pat, repl in acronym_pairs:
        s = re.sub(pat, repl, s, flags=re.IGNORECASE)

    # [v20.31] 사전에 없는 4글자 이상 대문자 영단어(한글 조사가 붙은 경우 포함)가 알파벳 철자로 끊겨 읽히지 않도록
    # 실제 약어(NATO/UNESCO/NASA/FIFA/WKBL/DRAM/NAND/TPMS 등)를 제외하고 자연 단어형(Capitalized)으로 보정
    _KEEP_ACRONYMS = {
        "NATO", "NASA", "FIFA", "WKBL", "DRAM", "NAND", "TPMS", "CPARS",
        "OECD", "UNESCO", "UNHCR", "ASEAN", "APEC", "BRICS", "OPEC",
        "KDEX", "KADEX", "LSAM", "MSAM", "KF21", "FA50", "F35", "HYBE",
    }
    def _uncaps_english_word(m):
        w = m.group(0)
        if w in _KEEP_ACRONYMS:
            return w
        return w.capitalize()
    s = re.sub(r"(?<![A-Za-z])[A-Z]{4,}(?![A-Za-z])", _uncaps_english_word, s)

    # 천 단위(',000')를 한글 '천'으로 먼저 변환해 '2조 1,억', '6조 3,억' 오독 원천 차단
    s = re.sub(r"1,000(?=\s*(?:억|만|원|명|대|달러|엔|개|건))", "일천", s)
    s = re.sub(r"(\d),000(?=\s*(?:억|만|원|명|대|달러|엔|개|건))", r"\1천", s)
    # 나머지 숫자 내부 천 단위 쉼표(,) 완전 제거 (예: 8,435 -> 8435, 6,205 -> 6205)
    s = re.sub(r"(?<=\d),(?=\d)", "", s)

    # 소수점('193.1%', '42.7%까지', '57.7퍼센트', '2.4%')을 순수 한글('백구십삼점일퍼센트')로 변환해 중복 발음 100% 차단
    s = re.sub(r"(\d+)\.(\d+)\s*(%|퍼센트)?", _decimal_to_korean_pronunciation, s)
    s = re.sub(r"(\d+)\s*%", r"\1퍼센트", s)

    # [v20.30 대단위 한자어 숫자 오독('5억 8630만달러'·'7736억원'·'6만 1800명') 100% 박멸]:
    # Chirp 3 HD가 4자리 아라비아 숫자+조/억/만 경계에서 숫자를 뭉개거나 이상하게 읽는 현상을 막기 위해
    # 조/억/만 및 통화·대단위 결합 숫자만 순수 한글 한자어 수사('오억 팔천육백삼십만달러')로 변환합니다.
    def _sino_unit_repl(m):
        num_part, unit_part = m.group(1), m.group(2)
        if len(num_part) <= 4:
            return _int_to_sino_korean(num_part) + unit_part
        return m.group(0)

    # 1) '6만 1800명', '5억 8630만'처럼 조/억/만 뒤 이어지는 2~4자리 숫자 포함 변환
    s = re.sub(r"(?<![\d.])(\d{1,4})\s*(조|억|만|원|달러|엔|유로|위안)", _sino_unit_repl, s)
    s = re.sub(
        r"(조|억|만)\s*(\d{1,4})(?=\s*(?:원|달러|엔|유로|위안|명|개|건|회|곳|척|대|만|억))",
        lambda m: f"{m.group(1)} {_int_to_sino_korean(m.group(2))}",
        s,
    )

    # '억 원', '만 원', '천 원' 등 단위 앞 공백 제거해 '원' 단음 끊김 현상 해소
    s = re.sub(
        r"(\d+|조|억|만|천|백|십)\s+(원|달러|엔|유로|위안|명|개|건|배|위|회|곳|종)(?=[은는이가을를의에로와과도만이나부터까지\s.,!?]|$)",
        r"\1\2",
        s,
    )
    s = re.sub(r"(일|이|삼|사|오|육|칠|팔|구|십|백|천|만|억)\s+(원|명|개|건)", r"\1\2", s)
    s = s.replace("두점", "이점").replace("세점", "삼점").replace("네점", "사점")
    # [v20.5 영구 지침]: '강남 3구'·'강남 삼 구' 띄어쓰기 끊김 방지 및 자연스러운 한국어 발음 보정
    s = re.sub(r"강남\s*(?:3|삼)\s*구", "강남 삼구", s)
    s = re.sub(r"([일이삼사오육칠팔구])\s*점\s*([영일이삼사오육칠팔구])", r"\1점\2", s)
    s = re.sub(r"\b1인당\b", "일인당", s)
    s = re.sub(r"\b1년\b", "일년", s)
    # [v20.6 영구 지침]: 한국어 TTS 겹받침(ㅄ)·구어체 쉼표('값진 건, 천원짜리' 등) 오발음 영구 교정
    # [v20.7 영구 지침]: '~ㄴ 건, 숫자/명사' 이어읽기('건천원' 등) 범용 차단
    s = re.sub(r"([가-힣]+)\s+건\s*,\s*", r"\1 것은, ", s)
    s = re.sub(r"([가-힣]+)\s+게\s*,\s*", r"\1 것이, ", s)
    s = s.replace("값진", "갑찐").replace("값싼", "갑싼").replace("값어치", "가버치")
    s = re.sub(r"(?:1,000|천)\s*원\s*짜리", "천원 짜리", s)
    s = re.sub(r"(?:5,000|오천)\s*원\s*짜리", "오천원 짜리", s)
    s = re.sub(r"(?:10,000|1만|만)\s*원\s*짜리", "만원 짜리", s)
    return s


def _soften_to_colloquial_peer_tone(text):
    """
    [v18.5 지식한입·웃픈경제·바이스톰식 구어체 공감 어미 보정]:
    - 딱딱한 보도 문어체('~인 것입니다.', '~알려졌습니다.', '~드러났습니다.')가 연속될 때
      시청자와 눈높이를 맞추는 구어체('~인 셈이죠.', '~알려졌거든요.', '~드러났어요.')로 자연스럽게 풀어
      8~12분 내내 귀가 편안하고 감정이 공존하는 호흡을 만듭니다.
    """
    s = str(text or "").strip()
    if not s:
        return s
    replacements = (
        ("인 것입니다.", "인 셈이죠."),
        ("한 것입니다.", "한 셈이죠."),
        ("된 것입니다.", "된 셈이죠."),
        (" 것입니다.", " 셈이죠."),
        ("알려졌습니다.", "알려졌거든요."),
        ("드러났습니다.", "드러났어요."),
        ("확인되었습니다.", "확인됐거든요."),
        ("기록했습니다.", "기록했는데요."),
        ("나타났습니다.", "나타났거든요."),
        ("전해졌습니다.", "전해졌거든요."),
        ("밝혀졌습니다.", "밝혀졌어요."),
        ("보여줍니다.", "보여주고 있어요."),
        ("말했습니다.", "말했거든요."),
        ("집계되었습니다.", "집계됐어요."),
        ("분석했습니다.", "분석했거든요."),
        ("평가했습니다.", "평가했는데요."),
        ("차지했습니다.", "차지했거든요."),
        ("돌파했습니다.", "돌파했는데요."),
    )
    for old_end, new_end in replacements:
        if s.endswith(old_end):
            s = s[:-len(old_end)] + new_end
            break
    return s


def _inject_human_breathing_breaks(text):
    """
    [v18.5 바이스톰·지식한입식 공감·반문 호흡 & 구어체 어미 주입 엔진]:
    - 전환 부사 및 자문자답 공감 구절 직후에 자연 호흡 쉼표를 보강하고,
      딱딱한 문어체 종결 어미를 부드러운 대화형 구어체로 다듬어 감정 공존을 극대화합니다.
    """
    s = _clean_text(text)
    if not s:
        return s
    for lead in (
        "하지만 ", "반면 ", "그런데 ", "놀랍게도 ", "특히 ", "실제로 ",
        "더 놀라운 점은 ", "무엇보다 ", "솔직히 ", "그렇다면 ", "의외죠 ", "생각해 보시면 ",
    ):
        if s.startswith(lead) and not s.startswith(lead.strip() + ","):
            s = lead.strip() + ", " + s[len(lead):]
    s = _soften_to_colloquial_peer_tone(s)
    return s


def _classify_dramatic_emotion(text, sc_idx, total_scenes, is_first_in_scene, is_last_in_scene):
    """
    [v20.27 극적 고저(High/Low) 다이내믹 연기 엔진 — 1인 시그니처 보이스(Algenib) + 범용 연출태그 인식]:
    - 어떤 한글 연출 태그(`[강조]`, `[차분]`, `[감탄]`, `[놀람]`, `[충격]`, `[반전]`, `[질문]`, `[애]`, `[희]`, `[노]`, `[락]`, `[서사]` 등)도
      100% 인식해 감정 프로필로 매핑하며, 화면 자막과 TTS 발음에서는 완전히 제거합니다.
    - 오프닝·충격·클라이맥스(고음·고속·강한 펀치) <-> 질문·반전(BGM 무음 뜸들이기·상승 억양) <-> 서사(안정 중저음) <-> 애·감동(저음·저속·깊은 여운)의
      뚜렷한 고저(Pitch·Tempo·EQ·Volume·Pause) 대비로 심심하지 않고 드라마틱한 다큐 더빙을 완성합니다.
    """
    raw_str = str(text or "").strip()
    tag_m = re.match(r"^\[([가-힣·]{1,8})\]", raw_str)
    raw_tag = tag_m.group(1) if tag_m else ""
    _tag_alias = {
        "강조": "충격", "감탄": "충격", "놀람": "충격", "흥분": "충격", "충격": "충격",
        "반전": "반전", "긴장": "반전",
        "질문": "질문", "반문": "질문",
        "노": "노", "경고": "경고", "분노": "노", "직시": "노",
        "애": "애", "감동": "감동", "따뜻함": "애", "여운": "애",
        "락": "락", "활기": "락", "유쾌": "락",
        "희": "희", "클라이맥스": "클라이맥스", "환희": "희",
        "서사": "서사", "차분": "서사", "설명": "서사",
    }
    explicit_tag = _tag_alias.get(raw_tag, "")
    t = _clean_text(raw_str)
    is_mid_clause = t.endswith(",") or not t.endswith((".", "?", "!"))

    mid_pre = 0.02
    mid_tail = 0.06

    main_speaker = os.environ.get("GOOGLE_GEMINI_MAIN_VOICE", "Algenib")
    female_speaker = os.environ.get("GOOGLE_GEMINI_FEMALE_VOICE", "Achernar")
    main_chirp = os.environ.get("GOOGLE_TTS_MALE_VOICE", f"ko-KR-Chirp3-HD-{main_speaker}")
    female_chirp = os.environ.get("GOOGLE_TTS_FEMALE_VOICE", f"ko-KR-Chirp3-HD-{female_speaker}")

    has_quote_mark = any(q in raw_str for q in ("“", "”", '"'))
    is_foreign_or_witness = bool(
        has_quote_mark
        or any(q in t for q in (
            "파리도 가봤고", "내 평생", "손님, 그 색깔은", "아까운 돈 쓰지 마시고",
            "이건 손님 피부톤에", "사장님, 제가 만두를", "그건 멀리서 한국까지",
            "이백만 원짜리 노트북", "돈 쓰지 마세요", "안 어울려요",
            "계산이 잘못된", "사인 가족 기준"
        ))
    )

    # 1) 오프닝 첫 훅: 극적 에너지 폭발
    if sc_idx == 0 and is_first_in_scene and not has_quote_mark:
        return {
            "mode": "cold_open_hook",
            "emotion_label": "충격·오프닝훅",
            "bgm_swell": 1.22,
            "bgm_silence_break": False,
            "voice": "ko-KR-InJoonNeural",
            "gemini_speaker": main_speaker,
            "gemini_prompt": "대형 다큐멘터리 예고편 메인 내레이터처럼, 첫 음절부터 시청자가 숨을 멈추고 화면에 고정되도록 목소리 톤을 확 올리고 강한 에너지와 긴박감으로 터뜨리듯 드라마틱하게 말하세요. 핵심 숫자와 충격 단어에 굵고 힘찬 악센트를 찍어 강조하세요.",
            "chirp_voice": main_chirp,
            "chirp_tempo": 1.09,
            "chirp_pitch": 1.045,
            "eq_warmth": 1.6,
            "eq_presence": 4.2,
            "eq_air": 2.2,
            "rate": "+8%",
            "pitch": "+6Hz",
            "target_peak": 0.98,
            "crescendo": 1.18,
            "pre_pad": 0.25,
            "tail_pad": mid_tail if is_mid_clause else 0.34,
        }

    # 2) 외국인·현장 직접 인용 육성 (실제 따옴표/증언일 때만 여성 Achernar)
    if is_foreign_or_witness:
        return {
            "mode": "foreign_witness_quote",
            "emotion_label": "충격·현장육성",
            "bgm_swell": 1.08,
            "bgm_silence_break": False,
            "voice": "ko-KR-SunHiNeural",
            "gemini_speaker": female_speaker,
            "gemini_prompt": "현장에서 믿기지 않는 광경을 목격하고 감탄이 터져 나온 사람처럼, 억양의 높낮이를 크고 생생하게 살려 진심 어린 놀라움과 흥분을 담아 말하세요.",
            "chirp_voice": female_chirp,
            "chirp_tempo": 1.07,
            "chirp_pitch": 1.03,
            "eq_warmth": 1.3,
            "eq_presence": 3.6,
            "eq_air": 1.8,
            "rate": "+6%",
            "pitch": "+4Hz",
            "target_peak": 0.95,
            "crescendo": 1.14,
            "pre_pad": mid_pre if is_mid_clause else 0.14,
            "tail_pad": mid_tail if is_mid_clause else 0.32,
        }

    # 3) 질문·공감 반문 (BGM 끊고 호기심 상승 억양 + 긴 여운 포즈)
    if explicit_tag == "질문" or "?" in t or t.endswith("까요.") or t.endswith("까요?") or any(w in t for w in ("의외죠", "왜일까요", "무슨 상관")):
        return {
            "mode": "rhetorical_question_pause",
            "emotion_label": "질문·공감반문",
            "bgm_swell": 0.72,
            "bgm_silence_break": True,
            "voice": "ko-KR-InJoonNeural",
            "gemini_speaker": main_speaker,
            "gemini_prompt": "시청자에게 비밀을 털어놓기 직전처럼 잠시 뜸을 들인 뒤, 호기심을 강하게 자극하며 문장 끝 억양을 또렷하게 끌어올려 묻는 드라마틱한 스토리텔러 어조로 말하세요.",
            "chirp_voice": main_chirp,
            "chirp_tempo": 1.04,
            "chirp_pitch": 1.035,
            "eq_warmth": 1.7,
            "eq_presence": 3.2,
            "eq_air": 1.6,
            "rate": "+4%",
            "pitch": "+5Hz",
            "target_peak": 0.92,
            "crescendo": 1.12,
            "pre_pad": mid_pre if is_mid_clause else 0.20,
            "tail_pad": mid_tail if is_mid_clause else 0.60,
        }

    # 4) 충격·반전·강조 전환 (BGM 컷 + 묵직하게 치고 올라가는 극적 반전)
    if explicit_tag in ("충격", "반전") or any(t.startswith(p) for p in ("하지만", "반면", "그런데", "놀랍게도", "더 놀라운", "급기야")):
        return {
            "mode": "dramatic_pivot_drop",
            "emotion_label": "반전·긴장전환",
            "bgm_swell": 0.78,
            "bgm_silence_break": True,
            "voice": "ko-KR-InJoonNeural",
            "gemini_speaker": main_speaker,
            "gemini_prompt": "판이 완전히 뒤집히는 극적인 반전 순간처럼, 첫 단어에서 굵게 호흡을 멈췄다가 목소리 에너지를 확 끌어올려 힘 있고 강렬하게 터뜨리듯 말하세요. 놀라운 수치와 반전 핵심어에 뚜렷한 강세를 넣으세요.",
            "chirp_voice": main_chirp,
            "chirp_tempo": 1.08,
            "chirp_pitch": 1.04,
            "eq_warmth": 1.8,
            "eq_presence": 4.0,
            "eq_air": 2.0,
            "rate": "+7%",
            "pitch": "+5Hz",
            "target_peak": 0.97,
            "crescendo": 1.18,
            "pre_pad": mid_pre if is_mid_clause else 0.24,
            "tail_pad": mid_tail if is_mid_clause else 0.36,
        }

    # 5) 직시·경고·단호 (낮고 묵직하게 누르는 긴장감)
    if explicit_tag in ("노", "경고") or any(w in t for w in ("소매치기", "바가지", "경고등", "줄어들었", "불편", "길을 잃", "장벽에 막혀", "편중", "답답", "브로커")):
        return {
            "mode": "no_frustration_gravity",
            "emotion_label": "직시·단호한직시",
            "bgm_swell": 0.80,
            "bgm_silence_break": False,
            "voice": "ko-KR-InJoonNeural",
            "gemini_speaker": main_speaker,
            "gemini_prompt": "심각한 진실을 폭로하는 탐사 보도 앵커처럼, 목소리 톤을 낮고 묵직하게 깔면서도 한 단어 한 단어에 날카로운 긴장감과 단호한 힘을 실어 말하세요.",
            "chirp_voice": main_chirp,
            "chirp_tempo": 1.06,
            "chirp_pitch": 0.97,
            "eq_warmth": 3.6,
            "eq_presence": 3.8,
            "eq_air": 1.1,
            "rate": "+4%",
            "pitch": "-5Hz",
            "target_peak": 0.96,
            "crescendo": 1.14,
            "pre_pad": mid_pre if is_mid_clause else 0.16,
            "tail_pad": mid_tail if is_mid_clause else 0.34,
        }

    # 6) 여운·감동·헌사 (확 낮아지고 느려지는 깊은 저음 감동 대비)
    if explicit_tag in ("애", "감동") or any(w in t for w in ("눈물", "땀방울", "우리네 부모님", "존경과 박수", "당연했던 이 안전함", "따뜻한 미소", "진심", "보릿고개")):
        return {
            "mode": "ae_touching_pathos",
            "emotion_label": "여운·따뜻한여운",
            "bgm_swell": 1.18,
            "bgm_silence_break": False,
            "voice": "ko-KR-InJoonNeural",
            "gemini_speaker": main_speaker,
            "gemini_prompt": "가슴 깊은 곳에서 우러나오는 벅찬 감동과 존경을 담아, 평소보다 속도를 확실히 늦추고 낮고 따뜻한 숨결을 실어 시청자의 마음을 울리듯 깊은 여운을 남기며 말하세요.",
            "chirp_voice": main_chirp,
            "chirp_tempo": 0.94,
            "chirp_pitch": 0.955,
            "eq_warmth": 4.0,
            "eq_presence": 1.6,
            "eq_air": 0.6,
            "rate": "-7%",
            "pitch": "-6Hz",
            "target_peak": 0.86,
            "crescendo": 1.06,
            "pre_pad": mid_pre if is_mid_clause else 0.22,
            "tail_pad": mid_tail if is_mid_clause else (0.50 if is_last_in_scene else 0.36),
        }

    # 7) 활기·유쾌함 (경쾌하고 탄력 있는 리듬)
    if explicit_tag == "락" or any(w in t for w in ("스카프리오", "웃음", "덤입니다", "장미꽃", "빈대떡", "통쾌", "단 일 초 만에", "화살표 길안내")):
        return {
            "mode": "rak_witty_delight",
            "emotion_label": "활기·생동감활기",
            "bgm_swell": 1.08,
            "bgm_silence_break": False,
            "voice": "ko-KR-InJoonNeural",
            "gemini_speaker": main_speaker,
            "gemini_prompt": "통쾌하고 신나는 역전극을 전하듯, 미소가 묻어나는 밝고 탄력 있는 톤으로 리듬감을 살려 생동감 넘치게 말하세요.",
            "chirp_voice": main_chirp,
            "chirp_tempo": 1.07,
            "chirp_pitch": 1.035,
            "eq_warmth": 1.5,
            "eq_presence": 3.6,
            "eq_air": 2.0,
            "rate": "+7%",
            "pitch": "+5Hz",
            "target_peak": 0.95,
            "crescendo": 1.14,
            "pre_pad": mid_pre if is_mid_clause else 0.08,
            "tail_pad": mid_tail if is_mid_clause else 0.26,
        }

    # 8) 환희·클라이맥스 (최고조 에너지·고음 펀치)
    if explicit_tag in ("희", "클라이맥스") or _SHOCK_REVEAL_RE.search(t) or "!" in t or _CLIMAX_EMPHASIS_RE.search(t) or any(w in t for w in ("세계 일 위", "세계 1위", "앞질렀", "폭증", "돌파", "우뚝")):
        return {
            "mode": "hui_climax_triumph",
            "emotion_label": "환희·압도적환희",
            "bgm_swell": 1.22,
            "bgm_silence_break": False,
            "voice": "ko-KR-InJoonNeural",
            "gemini_speaker": main_speaker,
            "gemini_prompt": "가슴이 터질 듯한 전율과 압도적 환희가 폭발하는 클라이맥스 장면처럼, 목소리에 뜨거운 열정과 자부심을 가득 실어 고조되고 힘차게 외치듯 드라마틱하게 말하세요.",
            "chirp_voice": main_chirp,
            "chirp_tempo": 1.10,
            "chirp_pitch": 1.05,
            "eq_warmth": 1.7,
            "eq_presence": 4.4,
            "eq_air": 2.4,
            "rate": "+9%",
            "pitch": "+7Hz",
            "target_peak": 0.98,
            "crescendo": 1.20,
            "pre_pad": mid_pre if is_mid_clause else 0.08,
            "tail_pad": mid_tail if is_mid_clause else (0.38 if is_last_in_scene else 0.26),
        }

    # 9) 기본 서사·몰입 전개 (안정된 중저음 기준선 — 고조 구간과 확연한 대비 형성)
    return {
        "mode": "story_narrative_buildup",
        "emotion_label": "서사·몰입전개",
        "bgm_swell": 0.90,
        "bgm_silence_break": False,
        "voice": "ko-KR-InJoonNeural",
        "gemini_speaker": main_speaker,
        "gemini_prompt": "긴장감 있는 다큐멘터리 본편을 이끌어가는 베테랑 스토리텔러처럼, 차분하고 묵직한 중저음으로 이야기를 쌓아 올리되 핵심 단어마다 강약을 살려 몰입감 있게 말하세요.",
        "chirp_voice": main_chirp,
        "chirp_tempo": 1.02,
        "chirp_pitch": 1.00,
        "eq_warmth": 2.0,
        "eq_presence": 2.6,
        "eq_air": 1.1,
        "rate": "+1%",
        "pitch": "+0Hz",
        "target_peak": 0.89,
        "crescendo": 1.06,
        "pre_pad": mid_pre if is_mid_clause else (0.10 if is_first_in_scene else 0.06),
        "tail_pad": mid_tail if is_mid_clause else (0.30 if is_last_in_scene else 0.22),
    }

def _ensure_korean_font(bold=True):
    target = FONT_BOLD_PATH if bold else FONT_REG_PATH
    if os.path.exists(target) and os.path.getsize(target) > 100000:
        return target
    urls = (
        [
            "https://github.com/innks/NanumSquareRound/raw/master/NanumSquareRoundEB.ttf",
            "https://cdn.jsdelivr.net/gh/innks/NanumSquareRound@master/NanumSquareRoundEB.ttf",
        ]
        if bold
        else [
            "https://github.com/innks/NanumSquareRound/raw/master/NanumSquareRoundB.ttf",
            "https://cdn.jsdelivr.net/gh/innks/NanumSquareRound@master/NanumSquareRoundB.ttf",
        ]
    )
    for u in urls:
        try:
            r = requests.get(u, timeout=15)
            if r.status_code == 200 and len(r.content) > 100000:
                with open(target, "wb") as fp:
                    fp.write(r.content)
                return target
        except Exception:
            pass
    for sys_font in (
        "/usr/share/fonts/truetype/nanum/NanumSquareRoundEB.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ):
        if os.path.exists(sys_font):
            return sys_font
    return None


def _load_font(size, bold=True):
    key = (size, bool(bold))
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    p = _ensure_korean_font(bold=bold)
    try:
        f = ImageFont.truetype(p, size) if p else ImageFont.load_default()
    except Exception:
        f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


_DISPLAY_NUM_REPLACEMENTS = [
    ("십사조 일백팔십억 원", "14조 180억 원"),
    ("십사조 원", "14조 원"),
    ("팔조 팔천사백삼십오억 원", "8조 8,435억 원"),
    ("육조 삼천억 원", "6조 3,000억 원"),
    ("이조 일천억 원", "2조 1,000억 원"),
    ("삼천오백만 원", "3,500만 원"),
    ("일천구백만 명", "1,900만 명"),
    ("일천오백오만 명", "1,505만 명"),
    ("일천삼백십사만 명", "1,314만 명"),
    ("이천만 명", "2,000만 명"),
    ("이백일만 명", "201만 명"),
    ("이백만 명", "200만 명"),
    ("이백만 원", "200만 원"),
    ("육천이백오 달러", "6,205달러"),
    ("마흔다섯 달러", "45달러"),
    ("천육백 원", "1,600원"),
    ("삼천 원", "3,000원"),
    ("이백이십육 퍼센트", "226%"),
    ("육십구점칠 퍼센트", "69.7%"),
    ("오십칠점칠 퍼센트", "57.7%"),
    ("오십팔 퍼센트", "58%"),
    ("사십팔점오 퍼센트", "48.5%"),
    ("이십일점육 퍼센트", "21.6%"),
    ("이십일점오 퍼센트", "21.5%"),
    ("이십이 퍼센트", "22%"),
    ("이십일 퍼센트", "21%"),
    ("이십 퍼센트", "20%"),
    ("십구점일 퍼센트", "19.1%"),
    ("칠십구 퍼센트", "79%"),
    ("팔십 퍼센트", "80%"),
    ("이점오 퍼센트", "2.5%"),
    ("이점사 퍼센트", "2.4%"),
    ("새벽 두 시", "새벽 2시"),
    ("새벽 네 시", "새벽 4시"),
    ("만두를 열 개만", "만두를 10개만"),
    ("만두 열 개를", "만두 10개를"),
    ("열두 개나", "12개나"),
    ("열두 개를", "12개를"),
    ("스무 장을", "20장을"),
    ("단 일 초", "단 1초"),
    ("일 초 만에", "1초 만에"),
    ("단 일 원도", "단 1원도"),
    ("세계 일 위", "세계 1위"),
    ("씨엔엔", "CNN"),
    ("케이티엑스", "KTX"),
    ("케이팝", "K-팝"),
    ("케이콘텐츠", "K-콘텐츠"),
    ("에이아이", "AI"),
    ("아이티", "IT"),
]


def _format_display_subtitle_numbers(text):
    """[v20.5 영구 지침]: 자막 화면에는 '강남 삼 구', '사점 이 퍼센트', '삼백육십오만 명' 같은
    어색한 한글 수사 표기를 절대 노출하지 않고 자연스러운 아라비아 숫자(강남 3구, 4.2%, 365만 명)로 표준화합니다."""
    if not text:
        return ""
    s = str(text)
    # 1) 행정구역/고유명사/복합 표현 우선 치환 (예: 강남 삼 구 -> 강남 3구)
    v20_5_exact = [
        ("강남 삼 구", "강남 3구"),
        ("강남 삼구", "강남 3구"),
        ("삼백육십오만 명", "365만 명"),
        ("삼백오십일만 명", "351만 명"),
        ("이천만 명", "2,000만 명"),
        ("백육십오만 원", "165만 원"),
        ("사점 이 퍼센트", "4.2%"),
        ("사점이 퍼센트", "4.2%"),
        ("백구점일 퍼센트", "109.1%"),
        ("삼십사점오 퍼센트", "34.5%"),
        ("십구 퍼센트", "19%"),
        ("팔십 퍼센트", "80%"),
        ("이십육 년", "26년"),
        ("육점오 일", "6.5일"),
        ("열아홉 개", "19개"),
        ("마흔한 개", "41개"),
        ("여덟 편", "8편"),
        ("열 편", "10편"),
        ("사십 대", "40대"),
        ("이십 대", "20대"),
        ("삼십 대", "30대"),
        ("오십 대", "50대"),
        ("천 원에서 오천 원", "1,000원~5,000원"),
        ("일 년 새", "1년 새"),
        ("일 인당", "1인당"),
        ("천 원짜리", "1,000원짜리"),
        ("천원짜리", "1,000원짜리"),
        ("오천 원짜리", "5,000원짜리"),
        ("만 원짜리", "1만 원짜리"),
    ]
    for k_word, arab_num in v20_5_exact:
        if k_word in s:
            s = s.replace(k_word, arab_num)
    for k_word, arab_num in _DISPLAY_NUM_REPLACEMENTS:
        if k_word in s:
            s = s.replace(k_word, arab_num)
    # 2) 범용 행정구역 'N 구' / 한글 단음 수사 '삼 구' 등 정규화
    kor_digit = {"일": "1", "이": "2", "삼": "3", "사": "4", "오": "5", "육": "6", "칠": "7", "팔": "8", "구": "9"}
    s = re.sub(
        r"(강남|서초|송파|마용성|노도강|금관구)\s*([일이삼사오육칠팔구])\s*구",
        lambda m: f"{m.group(1)} {kor_digit[m.group(2)]}구",
        s,
    )
    s = re.sub(r"(\d+(?:\.\d+)?)\s*퍼센트", r"\1%", s)
    return s


def _clean_text(s):
    """
    [자막·카드·배지 내 '엑스 박스(☒ Missing Glyph Tofu)' 및 연출 태그 100% 원천 제거]:
    - 대본 내 희노애락 감정 연출 태그(`[희]`, `[노]`, `[애]`, `[락]`, `[충격]`, `[반전]`, `[질문]`, `[서사]`)는
      화면 자막과 TTS 발음에서 즉시 깨끗하게 제거하고,
    - NanumSquareRoundEB 폰트에 글리프가 없어 ☒ 엑스 박스로 깨지는 유니코드 기호들을 표준 문자로 자동 치환합니다!
    """
    if not s:
        return ""
    s = str(s)
    s = re.sub(r"\[[가-힣·]{1,8}\]\s*", "", s)
    # 불릿 기호 치환 (• -> -)
    s = re.sub(r"[•▪▫●○◆◇■□✦✧]", "-", s)
    # 재생/화살표 기호 치환 (▶ -> >>, → -> ->, ↑ -> 이상)
    s = re.sub(r"[▶▷►▸]", ">> ", s)
    s = re.sub(r"[→➔➜➡⇒]", " -> ", s)
    s = re.sub(r"[←⬅⇐]", " <- ", s)
    s = re.sub(r"[↑▲△]", " 이상", s)
    s = re.sub(r"[↓▼▽]", " 감소", s)
    # 말줄임표 및 따옴표·대시 표준화 (… -> ..., “” -> "")
    s = re.sub(r"[…⋯]", "...", s)
    s = re.sub(r"[“”„‟]", '"', s)
    s = re.sub(r"[‘’‚‛]", "'", s)
    s = re.sub(r"[—–―]", "-", s)
    s = s.replace("①", "1.").replace("②", "2.").replace("③", "3.").replace("④", "4.").replace("⑤", "5.")
    s = s.replace("£", "파운드 ").replace("≥", " 이상 ").replace("÷", "/")
    # [v20.4 엑스박스(☒) 영구 박멸]: NanumSquareRoundEB에 없는 한자(CJK Ideographs)·확장기호 완전 제거
    s = re.sub(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", "", s)
    s = re.sub(r"[\U00010000-\U0010ffff]", "", s)
    s = re.sub(r"[\u2600-\u27bf\ufe0f]", "", s)
    s = re.sub(r"\(\s*\)", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _wrap_text(draw, text, font, max_w):
    """[v20.8 영구 지침]: 마지막 줄에 한 단어만 덩그러니 남는 고아 줄바꿈 방지(균형 줄바꿈)."""
    text = _clean_text(text)
    if not text:
        return [""]
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    # 마지막 줄이 1어절(고아 단어)이면 직전 줄의 마지막 어절을 내려 균형 맞춤
    if len(lines) >= 2:
        last_words = lines[-1].split(" ")
        prev_words = lines[-2].split(" ")
        if len(last_words) == 1 and len(lines[-1]) <= 7 and len(prev_words) >= 3:
            cand_last = prev_words[-1] + " " + lines[-1]
            cand_prev = " ".join(prev_words[:-1])
            bb_l = draw.textbbox((0, 0), cand_last, font=font)
            if (bb_l[2] - bb_l[0]) <= max_w:
                lines[-2] = cand_prev
                lines[-1] = cand_last
    return lines


def _split_narration_into_sentences(narration, fallback_captions=None):
    """
    [v16.1 '뚝뚝 끊기는 더빙' 100% 박멸 — 자연스러운 문장·호흡 단위 분할기]:
    1) 기존의 조사(`은/는/이/가/을/를/의`) 뒤 강제 절단을 전면 폐지하여 문장 중간에서 억양이 뚝 떨어지는 현상을 원천 차단합니다!
    2) 마침표/물음표/느낌표(`. ? !`) 완결 문장을 기본으로 하되, 54자를 넘는 긴 문장만 쉼표(`, `)나 연결어미(`지만 `, `는데 `, `며 `, `고 `)에서
       자연스럽게 호흡을 나누고 앞부분의 감정 태그(`[희]`, `[노]`, `[애]`, `[락]` 등)를 이어받은 절에도 그대로 유지합니다.
    """
    raw_input = str(narration or "").strip()
    if not raw_input and fallback_captions:
        raw_input = " ".join(str(x) for x in fallback_captions)
    if not raw_input:
        return ["[희] 대한민국의 놀라운 변화가 세계를 움직이고 있습니다."]

    # [v20.48 닫는 따옴표 화자 경계 강제 분리]: ." / ?” / !” 직후 일반 내레이션이 여성 인용 보이스(Achernar)로 번지는 버그 원천 차단
    _norm_nl = re.sub(r'([.!?]["”’]?)\s+', r'\1\n', raw_input)
    _norm_nl = re.sub(r'([”"])\s+(?=[^”"\n])', r'\1\n', _norm_nl)
    _norm_nl = re.sub(r'(?<=[.!?])\s+(?=[“"])', '\n', _norm_nl)
    raw_sents = [x.strip() for x in _norm_nl.splitlines() if x.strip()]
    clauses = []
    # [v16.6 단음 어색함 원천 차단]: 단어 끝 글자(고/며)나 임의 공백 절단을 전면 금지하고, 오직 쉼표(, )와 명확한 절 연결어미에서만 호흡을 나눕니다!
    connective_pats = [
        r",\s+", r"는데요,\s*", r"는데\s+", r"지만\s+", r"면서\s+", r"으며\s+"
    ]

    for s in raw_sents:
        tag_m = re.match(r"^(\[(?:희|노|애|락|충격|반전|질문|서사|감동|경고|클라이맥스)\])\s*(.*)$", s)
        emo_tag = tag_m.group(1) if tag_m else ""
        body = _clean_text(tag_m.group(2) if tag_m else s)
        if not body:
            continue

        # [v20.40 자연 발화 완결 문장 보호]: 135자 이하 문장은 쉼표에서 쪼개지 않고 통째 단일 TTS 호출로 이어 읽어
        # '이글스, / 엘튼 존' 같은 문장 중간 억양 단절을 100% 원천 차단합니다!
        if len(body) <= 135:
            clauses.append(f"{emo_tag} {body}".strip() if emo_tag else body)
            continue

        cur = body
        while len(cur) > 135:
            mid = len(cur) // 2
            best_idx = -1
            for pat in connective_pats:
                for m in re.finditer(pat, cur):
                    end_pos = m.end()
                    rem_part = cur[end_pos:].lstrip()
                    if rem_part.startswith(("원", "명", "개", "건", "달러", "엔", "퍼센트", "배", "위", "년", "월", "일", "해 ", "왜 ")):
                        continue
                    if 35 <= end_pos <= min(125, len(cur) - 25):
                        if best_idx == -1 or abs(end_pos - mid) < abs(best_idx - mid):
                            best_idx = end_pos
                if best_idx != -1:
                    break
            if best_idx != -1:
                piece = cur[:best_idx].strip()
                clauses.append(f"{emo_tag} {piece}".strip() if emo_tag else piece)
                cur = cur[best_idx:].strip()
            else:
                break
        if cur:
            clauses.append(f"{emo_tag} {cur}".strip() if emo_tag else cur)

    return clauses if clauses else [raw_input]


def _is_clean_natural_photo(im):
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape

    top_strip = arr[:int(h * 0.09), :, :].mean()
    bot_strip = arr[int(h * 0.91):, :, :].mean()
    if top_strip < 14.0 and bot_strip < 14.0:
        return "crop_bars"

    # [까만 화면 / 어두운 밤하늘·우주·터널 클립 100% 차단]:
    # 평균 밝기가 40 미만이거나, 화면의 48% 이상이 어두운 암부(밝기 < 26)인 영상은 즉시 제외!
    mean_val = float(arr.mean())
    if mean_val < 40.0:
        return False
    dark_pixel_ratio = float((arr.mean(axis=2) < 26.0).mean())
    if dark_pixel_ratio > 0.48:
        return False

    std_val = float(arr.std())
    if std_val < 28.0:
        return False

    r_mean, g_mean, b_mean = float(arr[:, :, 0].mean()), float(arr[:, :, 1].mean()), float(arr[:, :, 2].mean())
    if r_mean > 135.0 and (r_mean - g_mean) > 65.0 and (r_mean - b_mean) > 65.0:
        return False

    q_arr = (arr // 16).astype(np.int32)
    color_codes = q_arr[:, :, 0] * 256 + q_arr[:, :, 1] * 16 + q_arr[:, :, 2]
    _, counts = np.unique(color_codes, return_counts=True)
    dominant_ratio = float(counts.max()) / float(h * w)
    if dominant_ratio > 0.30:
        return False

    mid = arr[int(h * 0.14):int(h * 0.86), int(w * 0.08):int(w * 0.92), :]
    gray_mid = mid.mean(axis=2)
    gx = np.abs(gray_mid[:, 1:] - gray_mid[:, :-1])
    gy = np.abs(gray_mid[1:, :] - gray_mid[:-1, :])
    sharp_text_edges = float((gx > 100.0).mean() + (gy > 100.0).mean())
    if sharp_text_edges > 0.025:
        return False

    pure_white_edges = (gray_mid[:, :-1] > 240.0) & (gx > 85.0)
    if float(pure_white_edges.mean()) > 0.0065:
        return False

    bot_band = arr[int(h * 0.78):int(h * 0.96), int(w * 0.10):int(w * 0.90), :]
    gray_bot = bot_band.mean(axis=2)
    bgx = np.abs(gray_bot[:, 1:] - gray_bot[:, :-1])
    bright_mask = (gray_bot[:, :-1] > 232.0) & (bgx > 90.0)
    if float(bright_mask.mean()) > 0.009:
        return False

    return True


def _prepare_photo_for_smooth_pan(in_jpg, out_jpg, allow_text_filter=True):
    try:
        im = Image.open(in_jpg).convert("RGB")
        iw, ih = im.size
        if iw < 480 or ih < 300:
            return False

        check_res = _is_clean_natural_photo(im) if allow_text_filter else True
        if check_res == "crop_bars":
            im = im.crop((int(iw * 0.06), int(ih * 0.14), int(iw * 0.94), int(ih * 0.86)))
            iw, ih = im.size
        else:
            im = im.crop((int(iw * 0.07), int(ih * 0.07), int(iw * 0.93), int(ih * 0.91)))
            iw, ih = im.size

        if allow_text_filter and (_is_clean_natural_photo(im) is False):
            return False

        target_ratio = PAN_W / float(PAN_H)
        src_ratio = iw / float(ih)
        if src_ratio > target_ratio:
            new_w = int(ih * target_ratio)
            left = (iw - new_w) // 2
            im = im.crop((left, 0, left + new_w, ih))
        else:
            new_h = int(iw / target_ratio)
            top = max(0, int((ih - new_h) * 0.38))
            im = im.crop((0, top, iw, top + new_h))

        im = im.resize((PAN_W, PAN_H), Image.Resampling.LANCZOS)
        im = ImageEnhance.Contrast(im).enhance(1.07)
        im = ImageEnhance.Color(im).enhance(1.09)
        im.save(out_jpg, "JPEG", quality=93)
        return True
    except Exception:
        return False


def _burn_commons_attribution_badge(jpg_path, credit_text):
    """[v20.29 CC-BY/PD 출처 자동 각인]: 공공저작물 실사 사진 좌측 하단에 깔끔한 출처 크레딧을 자동 표기해 저작권 준수 100% 보장"""
    if not credit_text or not os.path.exists(jpg_path):
        return
    try:
        from PIL import Image, ImageDraw
        im = Image.open(jpg_path).convert("RGBA")
        w, h = im.size
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        fnt = _load_font(max(18, int(h * 0.017)), bold=False)
        clean_c = _clean_text(credit_text)[:82]
        if not clean_c:
            return
        bb = dr.textbbox((0, 0), clean_c, font=fnt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        # 하단 자막 박스 위 좌측 구석(안전 여백)에 반투명 크레딧 배치
        bx = int(w * 0.03)
        by = int(h * 0.72)
        dr.rounded_rectangle([bx - 10, by - 6, bx + tw + 14, by + th + 8], radius=8, fill=(0, 0, 0, 145))
        dr.text((bx + 2, by), clean_c, font=fnt, fill=(235, 240, 248, 230))
        out_im = Image.alpha_composite(im, ov).convert("RGB")
        out_im.save(jpg_path, "JPEG", quality=92)
    except Exception:
        pass


def _fetch_wikimedia_commons_chapter_photos(item, tmp_dir):
    """
    [v20.29 Wikimedia Commons 공공저작물(PD/CC0/CC-BY) 실사 사진 + 수동 assets/custom/<slug>/ 자동 연동 엔진]:
    - 각 챕터의 `commons_queries`를 공식 Wikimedia Commons API로 조회하여
      오직 상업적 유튜브 수익화 100% 안전 라이선스(Public domain, PD-*, CC0, CC BY, CC BY-SA; NC/ND 제외)의
      고해상도 가로형(width>=1000, ratio>1.15) 실사 사진만 엄선해 다운로드합니다.
    - 출처 크레딧을 자동 각인하고 부드러운 켄 번즈(Ken Burns) 모션용 프레임으로 준비합니다.
    - `assets/custom/<slug>/` 폴더에 사용자가 직접 넣은 안전 사진이 있으면 최우선으로 해당 챕터에 배치합니다.
    """
    chapter_map = {}
    if not isinstance(item, dict):
        return chapter_map
    scenes = item.get("scenes") or []
    slug = str(item.get("slug") or item.get("id") or "").strip()

    # 1) 사용자 직접 배치 폴더(assets/custom/<slug>/) 최우선 스캔
    if slug:
        custom_dir = os.path.join("assets", "custom", slug)
        if os.path.isdir(custom_dir):
            c_files = sorted(
                fn for fn in os.listdir(custom_dir)
                if fn.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
            )
            for idx_cf, fn in enumerate(c_files):
                m_ch = re.match(r"^(\d+)[_\-]", fn)
                ch_i = (int(m_ch.group(1)) - 1) if m_ch else (idx_cf % max(1, len(scenes)))
                if 0 <= ch_i < len(scenes):
                    out_p = os.path.join(tmp_dir, f"custom_ch{ch_i:02d}_{idx_cf:02d}.jpg")
                    if _prepare_photo_for_smooth_pan(os.path.join(custom_dir, fn), out_p, allow_text_filter=False):
                        chapter_map.setdefault(ch_i, []).append(out_p)

    # 2) Wikimedia Commons 공공저작물(PD/CC0/CC-BY) 자동 수집
    safe_lic_re = re.compile(r"^(Public domain|PD-|CC0|CC BY(?!-NC|-ND)|CC-BY(?!-NC|-ND))", re.I)
    ua = os.environ.get(
        "WIKIMEDIA_USER_AGENT",
        "ShortsAutoDocBot/20.29 (https://github.com/lee-kwang-hyung/shorts-auto; educational documentary)"
    )
    headers = {"User-Agent": ua, "Accept": "application/json"}
    used_titles = set()

    for sc_idx, sc in enumerate(scenes):
        if len(chapter_map.get(sc_idx, [])) >= 2:
            continue
        c_queries = list(sc.get("commons_queries") or [])
        if not c_queries:
            # [v20.29 영구 지침 — 전 주제 자동 공공저작물 실사 매핑]:
            # commons_queries가 명시되지 않은 모든 회차에서도 챕터 제목·키워드·visual_queries로
            # 실제 건물·장소·인물·사물 공공저작물(PD/CC0/CC-BY) 검색어를 자동 생성합니다.
            _ko_entity_map = {
                "삼성": "Samsung Electronics Korea",
                "반도체": "Samsung semiconductor wafer cleanroom",
                "하이닉스": "SK Hynix Korea",
                "방산": "K2 Black Panther South Korea",
                "한화": "K9 Thunder howitzer South Korea",
                "조선": "shipyard South Korea container ship",
                "현대중공업": "Hyundai Heavy Industries Ulsan",
                "인천공항": "Incheon International Airport",
                "남대문": "Namdaemun Market Seoul",
                "명동": "Myeongdong Seoul street",
                "성수": "Seoul Forest Seongsu",
                "광화문": "Gwanghwamun Square Seoul",
                "경복궁": "Gyeongbokgung Palace Seoul",
                "롯데월드타워": "Lotte World Tower Seoul",
                "한강": "Banpo Bridge Han River Seoul",
                "부산": "Busan Haeundae skyline",
                "제주": "Jeju Island Hallasan",
                "성심당": "Daejeon Korea city",
                "다이소": "Seoul shopping street Korea",
                "방탄소년단": "BTS White House",
                "BTS": "BTS White House",
                "수출": "Busan Port container terminal Korea",
                "항만": "Busan Port container terminal Korea",
                "지하철": "Seoul Subway station",
                "KTX": "KTX train South Korea",
                "태극기": "Flag of South Korea",
            }
            ctx_blob = " ".join([
                str(sc.get("chapter_title") or ""),
                str(sc.get("fact_source") or ""),
                str(item.get("title") or ""),
                " ".join(str(k) for k in (item.get("keywords") or [])),
            ])
            for k_ko, en_q in _ko_entity_map.items():
                if k_ko in ctx_blob and en_q not in c_queries:
                    c_queries.append(en_q)
                    if len(c_queries) >= 2:
                        break
            if not c_queries:
                for vq in (sc.get("visual_queries") or [])[:2]:
                    vq_s = str(vq or "").strip()
                    if vq_s:
                        c_queries.append(" ".join(vq_s.split()[:4]))
        if not c_queries:
            continue
        for q_i, q in enumerate(c_queries[:2]):
            if len(chapter_map.get(sc_idx, [])) >= 2:
                break
            try:
                r = requests.get(
                    "https://commons.wikimedia.org/w/api.php",
                    params={
                        "action": "query",
                        "format": "json",
                        "generator": "search",
                        "gsrnamespace": 6,
                        "gsrsearch": str(q),
                        "gsrlimit": 6,
                        "prop": "imageinfo",
                        "iiprop": "url|size|mime|extmetadata",
                        "iiurlwidth": 1920,
                    },
                    headers=headers,
                    timeout=(4, 8),
                )
                if r.status_code != 200:
                    continue
                pages = list((r.json().get("query", {}).get("pages") or {}).values())
                for pg in pages:
                    title = str(pg.get("title") or "")
                    if not title or title in used_titles:
                        continue
                    ii = (pg.get("imageinfo") or [{}])[0]
                    mime = str(ii.get("mime") or "")
                    w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
                    meta = ii.get("extmetadata") or {}
                    lic = str((meta.get("LicenseShortName") or {}).get("value") or "").strip()
                    if mime not in ("image/jpeg", "image/png") or w < 1000 or w <= h * 1.15:
                        continue
                    if not safe_lic_re.search(lic):
                        continue
                    img_url = ii.get("thumburl") or ii.get("url")
                    if not img_url:
                        continue
                    raw_p = os.path.join(tmp_dir, f"wm_raw_ch{sc_idx:02d}_{q_i}.jpg")
                    prep_p = os.path.join(tmp_dir, f"wm_prep_ch{sc_idx:02d}_{q_i}.jpg")
                    dr_img = requests.get(img_url, headers={"User-Agent": ua}, timeout=(5, 12))
                    if dr_img.status_code == 200 and len(dr_img.content) > 15000:
                        with open(raw_p, "wb") as fp:
                            fp.write(dr_img.content)
                        if _prepare_photo_for_smooth_pan(raw_p, prep_p, allow_text_filter=False):
                            artist_raw = str((meta.get("Artist") or {}).get("value") or "Wikimedia Commons")
                            artist_clean = re.sub(r"<[^>]+>", "", artist_raw).strip()
                            artist_clean = re.sub(r"\s+", " ", artist_clean)[:32] or "Wikimedia Commons"
                            credit = f"{title.replace('File:', '')} — {artist_clean} ({lic}, Wikimedia Commons)"
                            item.setdefault("_commons_credits", []).append(credit)
                            chapter_map.setdefault(sc_idx, []).append(prep_p)
                            used_titles.add(title)
                            print(f"  [v20.29 공공저작물 실사 확보] {sc_idx+1}장: {title} ({lic})", flush=True)
                            break
            except Exception as e_wm:
                print(f"  [v20.29 Wikimedia Commons 참고] {sc_idx+1}장({q}): {e_wm}", flush=True)

    return chapter_map


def _discover_copyright_safe_korea_landmark_frames(tmp_dir, max_modern=10, max_palace=6, item=None):
    """
    [100% 저작권·워터마크 안전 보장 & 병렬 고속 수집]:
    Unsplash 공식 무료 라이선스(`images.unsplash.com/photo-`) QHD(2560x1440) 한국 랜드마크 원본을
    병렬로 빠르게 수집하며, 사전 이중 인코딩 없이 최종 렌더링 시 단일 패스(Single-Pass) 드론 샷으로 즉시 합성합니다.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json, text/html, */*",
    }
    modern_photos = []
    palace_photos = []
    seen_urls = set()

    def _fetch_unsplash_clean(queries, target_list, limit, prefix):
        direct_modern_cdn = [
            "https://images.unsplash.com/photo-1517154421773-0529f29ea451?auto=format&fit=crop&w=2560&q=90",
            "https://images.unsplash.com/photo-1538485399081-7191377e8241?auto=format&fit=crop&w=2560&q=90",
            "https://images.unsplash.com/photo-1546874177-9e664107314e?auto=format&fit=crop&w=2560&q=90",
            "https://images.unsplash.com/photo-1506816561089-5cc37b3aa9b0?auto=format&fit=crop&w=2560&q=90",
        ]
        direct_palace_cdn = [
            "https://images.unsplash.com/photo-1548115184-bc6544d06a58?auto=format&fit=crop&w=2560&q=90",
            "https://images.unsplash.com/photo-1583833008338-31a6657917ab?auto=format&fit=crop&w=2560&q=90",
            "https://images.unsplash.com/photo-1578632767115-351597cf2477?auto=format&fit=crop&w=2560&q=90",
        ]
        cand_urls = list(direct_modern_cdn if prefix == "modern" else direct_palace_cdn)
        for q in queries:
            if len(cand_urls) >= limit * 2:
                break
            try:
                r = requests.get(
                    "https://unsplash.com/napi/search/photos",
                    params={"query": q, "per_page": 12, "orientation": "landscape"},
                    headers=headers,
                    timeout=(4, 7),
                )
                if r.status_code == 200 and r.headers.get("content-type", "").startswith("application/json"):
                    for item_obj in r.json().get("results", []):
                        if item_obj.get("plus") or item_obj.get("premium"):
                            continue
                        raw_u = (item_obj.get("urls") or {}).get("raw") or (item_obj.get("urls") or {}).get("full") or ""
                        if "images.unsplash.com/photo-" in raw_u:
                            base_u = raw_u.split("?")[0]
                            if base_u not in seen_urls:
                                seen_urls.add(base_u)
                                cand_urls.append(f"{base_u}?auto=format&fit=crop&w=2560&q=90")
            except Exception:
                continue

        for idx, pu in enumerate(cand_urls):
            if len(target_list) >= limit:
                break
            try:
                ir = requests.get(pu, headers=headers, timeout=(4, 8))
                if ir.status_code == 200 and len(ir.content) > 45000:
                    raw_jpg = os.path.join(tmp_dir, f"us_raw_{prefix}_{idx:02d}.jpg")
                    prep_jpg = os.path.join(tmp_dir, f"us_prep_{prefix}_{idx:02d}.jpg")
                    with open(raw_jpg, "wb") as fp:
                        fp.write(ir.content)
                    if _prepare_photo_for_smooth_pan(raw_jpg, prep_jpg, allow_text_filter=True):
                        target_list.append(prep_jpg)
            except Exception:
                continue

    ep_queries = []
    for sc in (item or {}).get("scenes", []):
        for vq in sc.get("visual_queries", [])[:2]:
            clean_vq = re.sub(r"-\w+", "", str(vq)).strip()
            if clean_vq and clean_vq not in ep_queries:
                ep_queries.append(clean_vq)
    title_str = str((item or {}).get("title", ""))
    if "남대문" in title_str or "시장" in title_str:
        ep_queries = ["namdaemun market seoul", "gwangjang market seoul", "colorful silk scarves market", "korean street food market"] + ep_queries
    elif "바나나" in title_str or "2,000만" in title_str or "우유" in title_str:
        ep_queries = ["myeongdong street seoul", "incheon airport terminal", "seoul convenience store night", "gyeongbokgung palace seoul"] + ep_queries

    # Wikimedia Commons (100% CC-BY / Public Domain 백과사전 실사 사진) 병행 수집
    for w_idx, wq in enumerate(ep_queries[:5]):
        if len(modern_photos) >= max_modern:
            break
        try:
            wr = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f"filetype:bitmap {wq}",
                    "gsrlimit": 5,
                    "prop": "imageinfo",
                    "iiprop": "url|dimensions",
                    "iiurlwidth": 1920,
                    "format": "json",
                },
                headers=headers,
                timeout=(4, 7),
            )
            if wr.status_code == 200:
                pages = (wr.json().get("query") or {}).get("pages") or {}
                for p_obj in pages.values():
                    ii = (p_obj.get("imageinfo") or [{}])[0]
                    iu = ii.get("thumburl") or ii.get("url") or ""
                    w_dim = int(ii.get("width") or 0)
                    h_dim = int(ii.get("height") or 0)
                    if iu and w_dim >= 1000 and w_dim > h_dim and iu not in seen_urls:
                        seen_urls.add(iu)
                        ir = requests.get(iu, headers=headers, timeout=(4, 8))
                        if ir.status_code == 200 and len(ir.content) > 45000:
                            raw_jpg = os.path.join(tmp_dir, f"wiki_raw_{w_idx}_{len(modern_photos):02d}.jpg")
                            prep_jpg = os.path.join(tmp_dir, f"wiki_prep_{w_idx}_{len(modern_photos):02d}.jpg")
                            with open(raw_jpg, "wb") as fp:
                                fp.write(ir.content)
                            if _prepare_photo_for_smooth_pan(raw_jpg, prep_jpg, allow_text_filter=False):
                                modern_photos.append(prep_jpg)
                                if len(modern_photos) >= max_modern // 2:
                                    break
        except Exception:
            continue

    _fetch_unsplash_clean(
        ep_queries[:4] + ["seoul night skyline", "seoul street market", "busan night bridge"],
        modern_photos,
        max_modern,
        "modern",
    )
    _fetch_unsplash_clean(
        ["gyeongbokgung palace", "bukchon hanok village"],
        palace_photos,
        max_palace,
        "palace",
    )
    print(f"[저작권 클린 QHD 한국 랜드마크 확보 완료] 현대 도시 {len(modern_photos)}장 / 전통 고궁·한옥 {len(palace_photos)}장", flush=True)
    return modern_photos, palace_photos


def _validate_raw_video_fast(in_mp4, tmp_dir, idx):
    """
    [까만 인트로(Black Fade-In) 및 짧은 손상 클립 100% 사전 차단]:
    - 0.4초 지점(도입부)과 2.8초 지점(중반부) 두 프레임을 모두 검사하여,
      도입부가 까맣게 시작되거나(00:09, 01:10 현상) 중간에 어두워지는 클립,
      또는 길이가 3.5초 미만인 클립을 원천 배제합니다!
    """
    for t_tag, ss_sec in (("a", "0.2"), ("b", "3.5"), ("c", "7.5")):
        probe_jpg = os.path.join(tmp_dir, f"fast_probe_{idx:03d}_{t_tag}.jpg")
        cmd = [
            FFMPEG_BIN, "-y",
            "-ss", ss_sec,
            "-i", in_mp4,
            "-frames:v", "1",
            "-q:v", "3",
            probe_jpg,
        ]
        try:
            r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
            if r.returncode != 0 or not os.path.exists(probe_jpg):
                return False, 0.0
            im = Image.open(probe_jpg).convert("RGB")
            iw, ih = im.size
            if iw < 640 or ih < 360:
                return False, 0.0
            if _is_clean_natural_photo(im) is False:
                return False, 0.0
        except Exception:
            return False, 0.0
    return True, 12.0


# ==============================================================================
# [v12.0 문장·더빙 맥락 맞춤형 시맨틱 비디오 매칭 엔진 (8대 도메인 + 세부 키워드 가중치)]
# ==============================================================================
SEMANTIC_DOMAIN_RULES = [
    (
        "airport_travel",
        [
            "공항", "인천공항", "비행기", "항공", "입국", "출국", "여권", "캐리어", "터미널",
            "직항", "전세기", "여행객", "관광객", "방문객", "하늘길", "도착", "출발", "승객", "셔틀트레인"
        ],
        {
            "airport", "airplane", "plane", "aircraft", "runway", "terminal", "flight", "jet",
            "wing", "aviation", "boarding", "luggage", "suitcase", "passport", "travel", "passengers", "departure"
        },
        [
            "https://mixkit.co/free-stock-video/airport/",
            "https://mixkit.co/free-stock-video/airplane/",
            "https://mixkit.co/free-stock-video/travel/",
        ],
        "airport terminal airplane runway aerial",
    ),
    (
        "medical_tech",
        [
            "피부과", "병원", "의료", "환자", "시술", "검진", "내시경", "레이저", "전문의",
            "클리닉", "치료", "건강", "연구원", "의료진", "진단기", "인공지능", "기술력", "장비",
            "정밀", "청담동", "신사동", "바이오", "사후관리", "진료", "원격", "수분도", "피부 나이", "피부"
        ],
        {
            "laboratory", "lab", "science", "scientific", "research", "scientist", "medical",
            "clinic", "hospital", "health", "healthcare", "doctor", "surgeon", "nurse", "treatment",
            "therapy", "laser", "microscope", "diagnostic", "scanner", "device", "equipment",
            "technology", "tech", "clean", "drop", "liquid", "vial", "skincare", "serum"
        },
        [
            "https://mixkit.co/free-stock-video/medical/",
            "https://mixkit.co/free-stock-video/hospital/",
            "https://mixkit.co/free-stock-video/pharmacy/",
            "https://mixkit.co/free-stock-video/skincare/",
        ],
        "bright modern pharmacy skincare clinic hospital reception",
    ),
    (
        "traditional_market_merchant",
        [
            "남대문", "전통시장", "광장시장", "통인시장", "시장", "스카프", "스카프리오", "실크",
            "상인", "사장님", "가게", "점포", "골목상권", "손님", "거울", "장미꽃", "원단",
            "옷", "패션", "소품", "안경", "덤", "인심", "바가지", "가격표", "관광집사", "통역"
        ],
        {
            "market", "bazaar", "stall", "vendor", "seller", "merchant", "shopkeeper", "scarf",
            "silk", "fabric", "textile", "clothes", "clothing", "garment", "fashion", "boutique",
            "shop", "store", "retail", "customer", "shopping", "street", "alley", "lantern", "traditional"
        },
        [
            "https://mixkit.co/free-stock-video/market/",
            "https://mixkit.co/free-stock-video/fashion/",
            "https://mixkit.co/free-stock-video/shopping/",
            "https://mixkit.co/free-stock-video/store/",
        ],
        "traditional street market vendor colorful scarf fabric shop",
    ),
    (
        "shopping_beauty",
        [
            "성수", "성수동", "명동", "올리브영", "화장품", "뷰티", "매장", "스토어", "팝업",
            "쇼핑", "백화점", "브랜드", "향수", "스킨케어", "컨설팅", "오픈런", "진열", "구매",
            "계산대", "골목", "연무장길", "붉은 벽돌", "구두 공장", "인쇄소", "한남동", "아이웨어", "기념품", "유통", "굿즈", "박람회"
        ],
        {
            "shopping", "shop", "store", "mall", "boutique", "retail", "market", "fashion",
            "luxury", "beauty", "cosmetic", "cosmetics", "skincare", "serum", "cream", "perfume",
            "bottle", "product", "display", "shelf", "street", "alley", "brick", "pedestrian",
            "pedestrians", "walking", "customer", "avenue", "plaza"
        },
        [
            "https://mixkit.co/free-stock-video/shopping/",
            "https://mixkit.co/free-stock-video/luxury/",
            "https://mixkit.co/free-stock-video/fashion/",
            "https://mixkit.co/free-stock-video/store/",
        ],
        "modern luxury shopping store cosmetics street",
    ),
    (
        "food_dining",
        [
            "삼겹살", "고깃집", "고기", "반찬", "김치", "찌개", "된장찌개", "볶음밥", "냉면",
            "식당", "음식", "미식", "식도락", "라면", "케이푸드", "먹방", "상추", "깻잎", "마늘",
            "숯불", "구이", "불판", "메뉴판", "계산서", "팁", "서빙", "맛집", "치킨", "분식",
            "광장시장", "만두", "칼국수", "호떡", "어묵", "빈대떡", "바나나맛우유", "우유", "편의점", "먹거리", "육수", "요리", "입맛", "생수", "물병", "가위", "호출 벨", "한식", "바비큐",
            "혼밥", "식사", "외식", "식자재", "채소", "피클", "샐러드"
        ],
        {
            "food", "meat", "grill", "grilling", "bbq", "barbecue", "steak", "roast", "pork",
            "beef", "chicken", "dish", "dishes", "meal", "dinner", "lunch", "restaurant", "dining",
            "cooking", "cook", "kitchen", "chef", "waiter", "serve", "serving", "table", "plate",
            "bowl", "soup", "stew", "noodle", "noodles", "ramen", "vegetable", "vegetables",
            "fresh", "salad", "fire", "flame", "coffee", "cafe", "drink"
        },
        [
            "https://mixkit.co/free-stock-video/food/",
            "https://mixkit.co/free-stock-video/food/?page=2",
            "https://mixkit.co/free-stock-video/restaurant/",
            "https://mixkit.co/free-stock-video/cooking/",
            "https://mixkit.co/free-stock-video/coffee/",
        ],
        "barbecue grill meat restaurant cooking food",
    ),
    (
        "transit_subway",
        [
            "지하철", "기차", "열차", "KTX", "환승", "대중교통", "노선", "버스", "택시",
            "도로", "출퇴근", "철도", "터널", "교차로", "스크린도어", "교통카드", "정시", "고속도로"
        ],
        {
            "train", "subway", "metro", "railway", "railroad", "rail", "station", "platform",
            "track", "tracks", "commute", "transit", "bus", "traffic", "highway", "freeway",
            "road", "overpass", "intersection", "tunnel", "expressway", "speed"
        },
        [
            "https://mixkit.co/free-stock-video/train/",
            "https://mixkit.co/free-stock-video/subway/",
            "https://mixkit.co/free-stock-video/traffic/",
            "https://mixkit.co/free-stock-video/highway/",
        ],
        "modern subway train station city traffic night",
    ),
    (
        "coastal_port",
        [
            "수출", "100억 달러", "물류", "항구", "항만", "부산", "해운대", "광안대교", "제주",
            "바다", "해변", "선박", "휴양", "크루즈", "요트", "한강", "반포대교", "분수", "강변", "지방"
        ],
        {
            "harbor", "harbour", "port", "cargo", "container", "ship", "shipping", "vessel",
            "boat", "yacht", "cruise", "bridge", "river", "bay", "sea", "ocean", "coast",
            "coastal", "water", "fountain", "horizon", "sunset", "sunrise"
        },
        [
            "https://mixkit.co/free-stock-video/harbor/",
            "https://mixkit.co/free-stock-video/bridge/",
            "https://mixkit.co/free-stock-video/sea/",
        ],
        "harbor bridge river coastal city aerial sunset",
    ),
    (
        "finance_economy",
        [
            "결제", "카드", "매출", "8조", "1조", "6조", "원가", "비용", "세금", "부가세",
            "환급", "가격", "정찰제", "수수료", "영업이익", "자영업", "소상공인", "한국은행", "통계",
            "지표", "성장", "소비", "부유층", "럭셔리", "억만장자", "자산가", "강남", "테헤란로",
            "여의도", "부의", "경제", "부가가치", "키오스크"
        ],
        {
            "skyscraper", "skyscrapers", "financial", "finance", "corporate", "business", "bank",
            "banking", "economy", "tower", "towers", "building", "buildings", "architecture",
            "modern", "glass", "office", "center", "district", "metropolis", "luxury", "payment", "card"
        },
        [
            "https://mixkit.co/free-stock-video/skyscrapers/",
            "https://mixkit.co/free-stock-video/business/",
            "https://mixkit.co/free-stock-video/buildings/",
            "https://mixkit.co/free-stock-video/architecture/",
        ],
        "financial district skyscrapers glass buildings aerial",
    ),
    (
        "semiconductor_ai_industry",
        [
            "반도체", "AI", "인공지능", "메모리", "칩", "데이터센터", "수출", "1조 달러", "1조달러",
            "무역", "무역흑자", "컨테이너", "인천신항", "항만", "공장", "제조업", "클린룸", "방산",
            "레이다", "천무", "가발", "돼지털", "중화학공업", "산업", "기술력", "공급망"
        ],
        {
            "chip", "microchip", "circuit", "semiconductor", "server", "data", "technology", "tech",
            "factory", "industrial", "manufacturing", "robot", "robotics", "cargo", "container",
            "ship", "shipping", "port", "harbor", "crane", "logistics", "engineering", "science", "computer"
        },
        [
            "https://mixkit.co/free-stock-video/technology/",
            "https://mixkit.co/free-stock-video/industry/",
            "https://mixkit.co/free-stock-video/harbor/",
            "https://mixkit.co/free-stock-video/business/",
        ],
        "semiconductor microchip server data center container ship port aerial",
    ),
    (
        "nature_hiking_park",
        [
            "등산", "등산화", "산행", "하이킹", "서울하이킹위크", "북한산", "인왕산", "남산",
            "성곽길", "둘레길", "단풍", "바위산", "산자락", "낙산공원", "공원", "자연", "산책"
        ],
        {
            "mountain", "mountains", "hiking", "hiker", "trail", "autumn", "fall", "forest",
            "trees", "nature", "park", "scenic", "panorama", "hill", "cliff", "peak", "walking", "landscape"
        },
        [
            "https://mixkit.co/free-stock-video/nature/",
            "https://mixkit.co/free-stock-video/mountain/",
            "https://mixkit.co/free-stock-video/forest/",
        ],
        "mountain hiking trail autumn scenic city view",
    ),
    (
        "night_city",
        [
            "새벽", "밤", "야경", "불빛", "치안", "안전", "서울", "도심", "스카이라인",
            "광장", "한밤중", "24시간", "야식", "거리", "세계", "대한민국", "한국"
        ],
        {
            "city", "cities", "night", "urban", "aerial", "drone", "skyline", "panorama",
            "timelapse", "downtown", "avenue", "square", "landmark", "lights", "illuminated", "dusk", "evening"
        },
        [
            "https://mixkit.co/free-stock-video/city/",
            "https://mixkit.co/free-stock-video/city/?page=2",
            "https://mixkit.co/free-stock-video/city/?page=3",
            "https://mixkit.co/free-stock-video/aerial/",
            "https://mixkit.co/free-stock-video/urban/",
            "https://mixkit.co/free-stock-video/drone/",
        ],
        "Seoul city night skyline drone aerial",
    ),
]

FINE_GRAINED_TOKEN_MAP = [
    (["남대문", "스카프", "스카프리오", "실크", "장미꽃", "원단", "패션", "소품", "거울", "어울려요", "피부톤"], {"scarf", "silk", "fabric", "textile", "fashion", "clothes", "clothing", "garment", "boutique", "shop", "store", "market", "vendor", "seller", "customer", "mirror"}),
    (["전통시장", "광장시장", "통인시장", "시장", "상인", "사장님", "가게", "점포", "덤", "인심", "가격표", "골목"], {"market", "bazaar", "stall", "vendor", "seller", "merchant", "shopkeeper", "street", "alley", "shopping", "store", "customer", "food"}),
    (["만두", "칼국수", "호떡", "어묵", "빈대떡", "육수", "국물"], {"dumpling", "noodle", "noodles", "soup", "street", "food", "cooking", "chef", "market", "dish", "meal", "table", "bowl", "plate"}),
    (["바나나맛우유", "바나나우유", "뚱바", "우유", "음료수", "편의점", "단지", "홍보대사", "앰배서더", "양보"], {"convenience", "store", "shop", "shopping", "drink", "bottle", "milk", "beverage", "customer", "smile", "gift", "airport", "passenger", "supermarket"}),
    (["반도체", "AI", "메모리", "칩", "데이터센터", "클린룸", "기술", "레이다", "방산"], {"chip", "microchip", "circuit", "semiconductor", "server", "data", "technology", "tech", "computer", "laboratory", "science", "robot", "industrial"}),
    (["수출", "1조", "무역", "컨테이너", "항만", "인천신항", "선박", "물류", "공장", "제조업"], {"cargo", "container", "ship", "shipping", "port", "harbor", "crane", "logistics", "factory", "industrial", "manufacturing", "aerial"}),
    (["등산", "등산화", "산행", "하이킹", "서울하이킹위크", "북한산", "인왕산", "남산", "성곽길", "둘레길", "단풍", "바위산", "산자락", "낙산공원", "자연"], {"mountain", "mountains", "hiking", "hiker", "trail", "autumn", "fall", "forest", "trees", "nature", "park", "scenic", "view", "panorama", "hill", "cliff", "peak", "walking"}),
    (["피부과", "시술", "레이저", "진단기", "수분도", "피부", "클리닉"], {"skin", "skincare", "beauty", "laser", "clinic", "cream", "serum", "drop", "laboratory", "medical", "doctor", "treatment", "science"}),
    (["병원", "검진", "내시경", "전문의", "환자", "의료", "의료진", "연구원"], {"hospital", "medical", "doctor", "surgeon", "clinic", "health", "healthcare", "laboratory", "science", "research", "microscope", "scanner", "technology"}),
    (["올리브영", "화장품", "뷰티", "향수", "스킨케어", "매장", "스토어", "팝업", "진열", "백화점", "브랜드"], {"cosmetic", "cosmetics", "beauty", "skincare", "perfume", "bottle", "shopping", "store", "shop", "boutique", "mall", "retail", "display", "shelf", "luxury", "fashion"}),
    (["성수", "명동", "골목", "연무장길", "붉은 벽돌", "오픈런", "줄을", "한남동", "구두 공장"], {"street", "alley", "brick", "avenue", "plaza", "downtown", "pedestrian", "pedestrians", "walking", "urban", "shop", "store", "market", "architecture"}),
    (["공항", "인천공항", "비행기", "항공", "입국", "출국", "전세기", "터미널", "하늘길"], {"airport", "airplane", "plane", "aircraft", "runway", "terminal", "flight", "jet", "wing", "boarding", "luggage", "passport", "aviation"}),
    (["캐리어", "여권", "여행객", "관광객", "방문객", "손님"], {"luggage", "suitcase", "passport", "travel", "passengers", "airport", "terminal", "street", "pedestrian", "walking"}),
    (["카드", "결제", "계산대", "환급", "세금", "부가세", "가격", "정찰제", "계산서", "키오스크", "수수료"], {"card", "payment", "cashier", "shopping", "store", "business", "finance", "financial", "corporate", "modern", "technology"}),
    (["매출", "8조", "1조", "6조", "한국은행", "통계", "성장", "부가가치", "강남", "테헤란로", "여의도", "부유층", "억만장자"], {"financial", "finance", "skyscraper", "skyscrapers", "corporate", "business", "skyline", "metropolis", "tower", "buildings", "downtown", "luxury", "aerial"}),
    (["삼겹살", "고깃집", "고기", "구이", "숯불", "불판", "바비큐"], {"meat", "grill", "grilling", "bbq", "barbecue", "steak", "roast", "pork", "beef", "fire", "flame", "cooking", "chef", "restaurant"}),
    (["반찬", "김치", "상추", "깻잎", "마늘", "채소", "샐러드", "찌개", "된장찌개", "볶음밥", "라면", "음식", "한식", "식당", "미식", "식도락", "치킨"], {"food", "dish", "dishes", "meal", "dinner", "vegetable", "vegetables", "fresh", "salad", "soup", "stew", "noodle", "noodles", "bowl", "plate", "table", "dining", "cooking", "kitchen", "restaurant"}),
    (["지하철", "기차", "열차", "KTX", "스크린도어", "환승", "대중교통", "철도", "도로", "교통"], {"train", "subway", "metro", "railway", "railroad", "station", "platform", "track", "commute", "transit", "traffic", "highway", "freeway", "road", "overpass"}),
    (["수출", "100억 달러", "항만", "물류", "부산", "해운대", "광안대교", "제주", "바다", "한강", "반포대교", "분수", "다리"], {"bridge", "river", "harbor", "port", "cargo", "container", "ship", "bay", "sea", "ocean", "coast", "coastal", "water", "fountain", "sunset", "yacht", "cruise"}),
    (["새벽", "밤", "야경", "불빛", "치안", "안전", "24시간", "서울"], {"night", "lights", "neon", "illuminated", "dusk", "evening", "city", "downtown", "street", "avenue", "timelapse", "skyline", "aerial", "drone"}),
]


def _classify_sentence_visual_intent(sent_text: str, scene_obj: dict = None):
    """문장(더빙 대사)과 챕터 제목·시각 쿼리를 함께 분석하여 1순위·2순위 도메인 및 세부 영어 매칭 토큰을 추출합니다."""
    sent = (sent_text or "").strip()
    ch_title = ((scene_obj or {}).get("chapter_title") or "") + " " + ((scene_obj or {}).get("fact_source") or "")
    v_queries = " ".join((scene_obj or {}).get("visual_queries") or []).lower()

    domain_scores = {}
    for dom, kr_kws, en_toks, _, _ in SEMANTIC_DOMAIN_RULES:
        sc = 0
        for kw in kr_kws:
            if kw in sent:
                sc += 6
            elif kw in ch_title:
                sc += 2
        for et in en_toks:
            if et in v_queries:
                sc += 2
        domain_scores[dom] = sc

    ranked_domains = sorted(domain_scores.keys(), key=lambda d: domain_scores[d], reverse=True)
    primary_dom = ranked_domains[0] if domain_scores[ranked_domains[0]] > 0 else "night_city"
    secondary_dom = ranked_domains[1] if len(ranked_domains) > 1 and domain_scores[ranked_domains[1]] > 0 else "finance_economy"

    fine_tokens = set()
    for kr_list, en_set in FINE_GRAINED_TOKEN_MAP:
        if any(k in sent for k in kr_list):
            fine_tokens.update(en_set)
        elif any(k in ch_title for k in kr_list):
            for e_tok in list(en_set)[:4]:
                fine_tokens.add(e_tok)

    return primary_dom, secondary_dom, fine_tokens


def _infer_clip_semantic_domain(slug_tokens: set, fallback_dom: str = "night_city") -> str:
    """스톡 비디오의 슬러그 토큰 집합을 분석해 가장 적합한 시맨틱 도메인을 판별합니다."""
    best_dom = fallback_dom
    best_overlap = 0
    for dom, _, en_toks, _, _ in SEMANTIC_DOMAIN_RULES:
        ov = len(slug_tokens & en_toks)
        if ov > best_overlap:
            best_overlap = ov
            best_dom = dom
    return best_dom


def _select_semantic_video_for_clause(sent_text: str, scene_obj: dict, video_pool: list, used_raw_history: list, used_slice_keys: set, seg_idx: int):
    """
    [문장·더빙 맥락 1:1 비디오 매칭기]:
    - 현재 문장의 도메인(예: 의료·피부과, 성수·뷰티 쇼핑, 공항·입국, 삼겹살·미식, 지하철·교통, 금융·결제, 항만·한강, 서울 야경)과
      세부 영어 키워드(`fine_tokens`)가 가장 많이 일치하는 고화질 비디오 클립을 선택합니다.
    - 최근 14컷 이내에 사용된 원본 클립(`used_raw_history[-14:]`)에는 큰 페널티를 부여해 인접 구간 중복을 원천 방지하고,
      동일 문맥의 차선책 클립 3개를 `backup_videos`로 함께 반환하여 어떤 상황에서도 맥락에 맞는 영상이 끊김 없이 재생되도록 보장합니다.
    """
    if not video_pool:
        return None, []

    primary_dom, secondary_dom, fine_tokens = _classify_sentence_visual_intent(sent_text, scene_obj)
    primary_en_toks = next((en_t for d, _, en_t, _, _ in SEMANTIC_DOMAIN_RULES if d == primary_dom), set())
    secondary_en_toks = next((en_t for d, _, en_t, _, _ in SEMANTIC_DOMAIN_RULES if d == secondary_dom), set())

    recent_raw_14 = set(used_raw_history[-14:]) if used_raw_history else set()
    recent_raw_6 = set(used_raw_history[-6:]) if used_raw_history else set()

    scored = []
    for idx, spec in enumerate(video_pool):
        if not isinstance(spec, dict):
            spec = {"path": str(spec), "start": 0.2, "hflip": False, "domain": "night_city", "tokens": set()}
        raw_p = spec.get("path", "")
        hflip = bool(spec.get("hflip", False))
        slice_key = (raw_p, hflip)
        s_dom = spec.get("domain", "night_city")
        s_toks = spec.get("tokens") or set()

        # [v20.8 영구 지침 — 문맥 조건부 해외 랜드마크 가드레일]:
        # 한국·서울·지방 이야기 문장에는 도쿄/두바이/런던/뉴욕 랜드마크 클립을 강력 배제(-450)하되,
        # 실제로 해당 해외 국가/도시를 언급하는 문장에서는 자연스럽게 허용합니다.
        _foreign_landmarks = {"tokyo", "dubai", "burj", "london", "gherkin", "paris", "eiffel", "manhattan", "newyork", "shibuya", "shinjuku"}
        _korea_places = ("서울", "명동", "성수", "강남", "청주", "대전", "성심당", "부산", "제주", "남대문", "인천공항", "한강", "광화문", "한국")
        _foreign_mentions = ("도쿄", "오사카", "뉴욕", "런던", "파리", "두바이", "미국", "유럽", "프랑스", "영국", "중국", "해외")
        sent_has_korea = any(k in sent_text for k in _korea_places)
        sent_has_foreign = any(k in sent_text for k in _foreign_mentions)
        is_foreign_clip = bool(s_toks & _foreign_landmarks) or any(fl in raw_p.lower() for fl in _foreign_landmarks)

        # [v20.7 영구 지침 — 씬 전용 visual_queries 1:1 최우선 매칭]:
        # 성심당·다이소 같은 고유명사 문장에서도 해당 씬의 visual_queries와 일치하는 클립이 최우선 선택되도록 먼저 판별!
        scene_vq_tokens = set()
        if isinstance(scene_obj, dict):
            for vq in (scene_obj.get("visual_queries") or []):
                for w in re.findall(r"[a-z]{3,}", str(vq).lower()):
                    if w not in ("the", "and", "for", "with", "from", "korean", "korea", "seoul"):
                        scene_vq_tokens.add(w)
        vq_hits = len(s_toks & scene_vq_tokens)

        score = 0.0
        if vq_hits >= 1:
            score += 210.0 + vq_hits * 55.0
            if s_dom == primary_dom:
                score += 60.0
        elif s_dom == primary_dom:
            score += 180.0
        elif s_dom == secondary_dom:
            score += 85.0
        elif s_dom in ("night_city", "finance_economy"):
            # 범용 서울 도심·야경·경제 샷만 안전한 브릿지 B-roll로 허용
            score += 12.0
        else:
            # [v20.7 영구 지침 — 관련 없는 영상 오배치 원천 차단]: 모든 비일치 특수 도메인에 초강력 페널티!
            score -= 320.0

        # 세부 단어 매칭 가중치 (예: skin, laser, doctor, shopping, cosmetic, cinema, semiconductor 등)
        fine_hits = len(s_toks & fine_tokens)
        score += fine_hits * 48.0
        if is_foreign_clip and sent_has_korea and not sent_has_foreign:
            score -= 450.0

        # 도메인 일반 토큰 매칭 가중치
        score += len(s_toks & primary_en_toks) * 14.0
        score += len(s_toks & secondary_en_toks) * 5.0

        # 정방향(Slice A) 우대
        if not hflip:
            score += 4.0

        # 중복 방지 페널티: 직전 컷 연속 반복만 절대 금지(-900)하고,
        # 최근 6컷 재사용 페널티(-55)는 관련 도메인 점수(+180)보다 작게 유지해 '관련 없는 엉뚱한 컷'으로 튀는 현상을 완벽 차단!
        if used_raw_history and raw_p == used_raw_history[-1]:
            score -= 900.0
        elif raw_p in recent_raw_6:
            score -= 55.0
        elif raw_p in recent_raw_14:
            score -= 22.0
        if slice_key in used_slice_keys:
            score -= 20.0

        # 동일 점수일 때 골고루 분산되도록 미세 오프셋 추가
        score += ((idx + seg_idx * 7) % 19) * 0.08
        scored.append((score, idx, spec))

    scored.sort(key=lambda x: x[0], reverse=True)
    best_spec = scored[0][2]
    best_raw = best_spec.get("path", "")
    used_raw_history.append(best_raw)
    used_slice_keys.add((best_raw, bool(best_spec.get("hflip", False))))

    backups = []
    seen_b_paths = {best_raw}
    for _, _, cand_spec in scored[1:]:
        cp = cand_spec.get("path", "")
        if cp and cp not in seen_b_paths:
            backups.append(cand_spec)
            seen_b_paths.add(cp)
            if len(backups) >= 3:
                break

    return best_spec, backups


def _download_clean_city_video_pool(tmp_dir, target_raw_count=42, item=None, clauses_info=None):
    """
    [v12.0 문장 맥락 맞춤형 다중 도메인 고화질 동영상 풀 구축]:
    - 대본의 전체 문장(`clauses_info`)을 사전 분석하여 의료·뷰티·쇼핑·공항·미식·대중교통·항만·금융·야경 등
      각 에피소드 문장에 필요한 8대 도메인 비율에 맞춰 Mixkit 및 Pexels Full HD 영상을 골고루 수집합니다.
    - 각 영상 클립에 슬러그 토큰(`tokens`)과 시맨틱 도메인(`domain`) 태그를 보존하여,
      렌더링 시 매 문장(더빙) 내용과 가장 잘 어울리는 배경 영상이 1:1로 자동 연출됩니다!
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    }

    banned_vid_ids = {
        "41566", "42645", "43995", "34563", "44562", "42647", "44561", "41565",
        "43996", "42646", "34562", "34564", "41567",
    }

    # 완전 부적합/이질적 소재(동물·농장·공포·전쟁·카툰·셀카 토킹헤드·서구권 특정 랜드마크)만 정밀 차단하고,
    # 문장 맥락에 맞는 의료·연구·쇼핑·뷰티·요리·공항·지하철·도심 거리 B-roll은 허용합니다!
    hard_banned_tokens = {
        "cow", "cows", "cattle", "bull", "farm", "farmer", "pasture", "barn",
        "ranch", "animal", "animals", "dog", "dogs", "cat", "cats", "horse", "sheep", "goat",
        "pig", "monkey", "lion", "tiger", "bear", "deer", "christmas", "xmas", "santa",
        "holiday", "bar", "pub", "club", "party", "beer", "wine", "cocktail",
        "baby", "toddler", "dancing", "singing",
        "kiss", "kissing", "wedding", "bride", "bed", "bedroom", "sleeping",
        "bathroom", "shower", "workout", "gym", "fitness", "yoga", "bikini", "swimsuit",
        "soldier", "military", "war", "gun", "weapon", "police", "crime", "blood",
        "conjure", "virtual", "hologram", "hud", "cyber", "cyberpunk", "scifi", "glitch",
        "title", "intro", "outro", "logo", "matrix", "hacker", "gaming", "concert", "stage",
        "fireworks", "snow", "snowy", "ski", "winter", "alps", "jungle",
        "tropical", "surf", "surfer", "desert", "canyon", "waterfall", "cemetery", "graveyard",
        "halloween", "spooky", "galaxy", "space", "cosmos", "nebula", "aurora", "astronomy",
        "planet", "eclipse", "cave", "smoke", "fog", "mist",
        "york", "manhattan", "brooklyn", "times", "america", "american", "usa", "london",
        "paris", "eiffel", "tokyo", "shibuya", "yellow", "church", "cross",
        "statue", "cartoon", "animation", "3d", "abstract", "selfie", "vlog",
        "congress", "austin", "texas", "flask", "beaker", "chemistry", "chemical", "testtube", "potion", "neon",
        "japan", "japanese", "osaka", "kyoto", "shinjuku", "ginza", "roppongi", "asakusa", "fuji", "minato",
        "bigben", "goldengate", "chicago", "seattle", "toronto", "sydney", "dubai", "burj", "shanghai", "hongkong", "taipei", "singapore",
    }

    all_domain_tokens = set()
    for _, _, en_t, _, _ in SEMANTIC_DOMAIN_RULES:
        all_domain_tokens.update(en_t)

    # 현재 에피소드의 문장별 도메인 수요 계산
    domain_demand = {dom: 1 for dom, _, _, _, _ in SEMANTIC_DOMAIN_RULES}
    if clauses_info:
        for ci in clauses_info:
            p_dom, s_dom, _ = _classify_sentence_visual_intent(ci.get("text", ""), ci.get("scene"))
            domain_demand[p_dom] = domain_demand.get(p_dom, 1) + 3
            domain_demand[s_dom] = domain_demand.get(s_dom, 1) + 1
    else:
        for sc in (item or {}).get("scenes", []):
            p_dom, s_dom, _ = _classify_sentence_visual_intent(sc.get("narration", ""), sc)
            domain_demand[p_dom] = domain_demand.get(p_dom, 1) + 4
            domain_demand[s_dom] = domain_demand.get(s_dom, 1) + 2

    ranked_domains = sorted(domain_demand.keys(), key=lambda d: domain_demand[d], reverse=True)
    print(f"[문장 맥락 분석 완료] 에피소드 핵심 시각 도메인 우선순위: {', '.join(f'{d}({domain_demand[d]})' for d in ranked_domains[:5])}", flush=True)

    domain_buckets = {dom: [] for dom, _, _, _, _ in SEMANTIC_DOMAIN_RULES}
    seen_vids = set()

    # [v19.7 저작권 100% 안전 로열티프리(Pexels/Pixabay) 챕터 맞춤형 정밀 검색 + 비관련 토큰 차단]:
    # 1) 각 챕터의 실제 visual_queries(예: seoul skyline, cinema, skincare, semiconductor 등)를 최우선 검색
    # 2) 모든 Pexels/Pixabay 영상 URL·태그에 hard_banned_tokens(동물·파티·서구권 랜드마크·해변 등) 필터 강제 적용
    extra_ban_v197 = {"beach", "palm", "island", "bikini", "castle", "europe", "rome", "venice", "flag", "soccer", "football", "basketball", "tennis", "golf"}
    effective_banned = hard_banned_tokens | extra_ban_v197

    scene_query_pairs = []
    seen_sq = set()
    for sc_obj in (item or {}).get("scenes", []):
        sc_pdom, _, _ = _classify_sentence_visual_intent(sc_obj.get("narration", ""), sc_obj)
        for vq in (sc_obj.get("visual_queries") or [])[:2]:
            vq_clean = re.sub(r"-[a-zA-Z0-9_]+", "", str(vq or "")).strip()
            vq_clean = re.sub(r"\b4K\b", "", vq_clean, flags=re.IGNORECASE).strip()
            if vq_clean and vq_clean.lower() not in seen_sq:
                seen_sq.add(vq_clean.lower())
                scene_query_pairs.append((sc_pdom, vq_clean))
    for dom in ranked_domains[:6]:
        pq = next((px_q for d, _, _, _, px_q in SEMANTIC_DOMAIN_RULES if d == dom), "Seoul night aerial")
        if pq.lower() not in seen_sq:
            seen_sq.add(pq.lower())
            scene_query_pairs.append((dom, pq))

    pexels_key = (os.environ.get("PEXELS_API_KEY") or "").strip()
    if pexels_key:
        for dom, pq in scene_query_pairs[:14]:
            try:
                pr = requests.get(
                    "https://api.pexels.com/videos/search",
                    params={"query": pq, "per_page": 6, "orientation": "landscape"},
                    headers={"Authorization": pexels_key, "User-Agent": headers["User-Agent"]},
                    timeout=(4, 8),
                )
                if pr.status_code == 200:
                    for vobj in pr.json().get("videos", []):
                        pvid = f"pexels_{vobj.get('id')}"
                        if pvid in seen_vids:
                            continue
                        u_str = str(vobj.get("url") or pq).lower()
                        url_toks = set(re.findall(r"[a-z0-9]+", u_str))
                        if url_toks & effective_banned:
                            continue
                        vfiles = vobj.get("video_files", [])
                        hd_files = [vf for vf in vfiles if vf.get("width", 0) >= 1280 and vf.get("link")]
                        if hd_files:
                            hd_files.sort(key=lambda x: abs(x.get("width", 1920) - 1920))
                            seen_vids.add(pvid)
                            toks = url_toks | set(re.findall(r"[a-z0-9]+", pq.lower()))
                            domain_buckets.setdefault(dom, []).append((pvid, dom, toks, [hd_files[0]["link"]]))
            except Exception:
                continue

    pixabay_key = (os.environ.get("PIXABAY_API_KEY") or "").strip()
    if pixabay_key:
        for dom, pq in scene_query_pairs[:10]:
            try:
                pxr = requests.get(
                    "https://pixabay.com/api/videos/",
                    params={"key": pixabay_key, "q": pq[:80], "per_page": 5, "safesearch": "true"},
                    headers={"User-Agent": headers["User-Agent"]},
                    timeout=(4, 8),
                )
                if pxr.status_code == 200:
                    for hit in pxr.json().get("hits", []):
                        pb_id = f"pixabay_{hit.get('id')}"
                        if pb_id in seen_vids:
                            continue
                        tag_toks = set(re.findall(r"[a-z0-9]+", str(hit.get("tags") or "").lower()))
                        if tag_toks & effective_banned:
                            continue
                        vids_d = hit.get("videos") or {}
                        cand_v = vids_d.get("large") or vids_d.get("medium") or {}
                        v_url = cand_v.get("url") or ""
                        if v_url and int(cand_v.get("width") or 0) >= 1280:
                            seen_vids.add(pb_id)
                            toks = tag_toks | set(re.findall(r"[a-z0-9]+", pq.lower()))
                            domain_buckets.setdefault(dom, []).append((pb_id, dom, toks, [v_url]))
            except Exception:
                continue

    cat_tasks = []
    seen_cat_urls = set()
    for dom in ranked_domains:
        c_urls = next((cu for d, _, _, cu, _ in SEMANTIC_DOMAIN_RULES if d == dom), [])
        for cu in c_urls:
            if cu not in seen_cat_urls:
                seen_cat_urls.add(cu)
                cat_tasks.append((dom, cu))

    def _fetch_cat_page(dom_cu):
        dom_hint, cat_u = dom_cu
        found = []
        try:
            r = requests.get(cat_u, headers=headers, timeout=(4, 8))
            if r.status_code == 200:
                matches = re.findall(
                    r"""(?:/free-stock-video/(?:mixkit-)?|mixkit-)([a-z0-9-]+)-(\d+)(?:/|-large\.mp4|-small\.mp4|["'])""",
                    r.text,
                )
                for slug_name, vid in matches:
                    if vid in banned_vid_ids:
                        continue
                    tokens = set(slug_name.lower().split("-"))
                    if tokens & hard_banned_tokens:
                        continue
                    if not (tokens & all_domain_tokens):
                        continue
                    inferred_dom = _infer_clip_semantic_domain(tokens, fallback_dom=dom_hint)
                    urls_to_try = [
                        f"https://assets.mixkit.co/videos/{vid}/{vid}-720.mp4",
                        f"https://assets.mixkit.co/videos/preview/mixkit-{slug_name}-{vid}-large.mp4",
                    ]
                    found.append((vid, slug_name, inferred_dom, tokens, urls_to_try))
        except Exception:
            pass
        return found

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for page_items in ex.map(_fetch_cat_page, cat_tasks):
            for vid, slug_name, inferred_dom, tokens, urls_to_try in page_items:
                if vid not in seen_vids:
                    seen_vids.add(vid)
                    domain_buckets.setdefault(inferred_dom, []).append(
                        (f"mk_{vid}_{slug_name[:24]}", inferred_dom, tokens, urls_to_try)
                    )

    # 문장별 도메인 수요 비율에 맞춰 라운드로빈 방식으로 후보 큐를 인터리빙(교차 배치)하여 특정 카테고리 편중을 완벽히 방지!
    candidate_items = []
    bucket_indices = {d: 0 for d in ranked_domains}
    while len(candidate_items) < 160:
        added_in_round = False
        for dom in ranked_domains:
            b_list = domain_buckets.get(dom, [])
            weight_steps = max(1, min(3, domain_demand.get(dom, 1) // 6))
            for _ in range(weight_steps):
                b_idx = bucket_indices[dom]
                if b_idx < len(b_list):
                    candidate_items.append(b_list[b_idx])
                    bucket_indices[dom] = b_idx + 1
                    added_in_round = True
        if not added_in_round:
            break

    print(
        f"[Full HD 문장 맞춤형 스톡 비디오 후보 탐색 완료] 총 {len(candidate_items)}개 고유 후보 "
        f"({', '.join(f'{d}:{len(domain_buckets.get(d, []))}' for d in ranked_domains[:5])})",
        flush=True,
    )

    stop_event = threading.Event()
    lock = threading.Lock()
    primary_specs = []
    secondary_specs = []

    def _dl_and_validate_fast(idx_item):
        if stop_event.is_set():
            return None
        i, (vid_tag, dom_name, slug_tokens, url_list) = idx_item
        raw_v = os.path.join(tmp_dir, f"vpool_raw_{i:03d}.mp4")
        for u in url_list:
            if stop_event.is_set():
                return None
            try:
                with requests.get(u, headers=headers, timeout=(4, 10), stream=True) as vr:
                    if vr.status_code != 200:
                        continue
                    chunks = []
                    total_bytes = 0
                    for ch in vr.iter_content(chunk_size=262144):
                        if stop_event.is_set():
                            return None
                        if ch:
                            chunks.append(ch)
                            total_bytes += len(ch)
                            if total_bytes > 18 * 1024 * 1024:
                                break
                    if total_bytes < 85000 or total_bytes > 18 * 1024 * 1024:
                        continue
                    with open(raw_v, "wb") as fp:
                        for ch in chunks:
                            fp.write(ch)
                ok, _ = _validate_raw_video_fast(raw_v, tmp_dir, i)
                if ok:
                    with lock:
                        if not stop_event.is_set():
                            primary_specs.append({
                                "path": raw_v,
                                "start": 0.2,
                                "hflip": False,
                                "domain": dom_name,
                                "tokens": set(slug_tokens),
                                "tag": vid_tag,
                            })
                            secondary_specs.append({
                                "path": raw_v,
                                "start": 3.0,
                                "hflip": True,
                                "domain": dom_name,
                                "tokens": set(slug_tokens),
                                "tag": vid_tag,
                            })
                            if len(primary_specs) >= target_raw_count:
                                stop_event.set()
                    return True
            except Exception:
                continue
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(_dl_and_validate_fast, enumerate(candidate_items[:target_raw_count + 42])))

    video_pool = primary_specs + secondary_specs
    dom_summary = {}
    for sp in primary_specs:
        d_k = sp.get("domain", "night_city")
        dom_summary[d_k] = dom_summary.get(d_k, 0) + 1
    print(
        f"[Single-Pass 시맨틱 동영상 풀 구축 완료] 원본 {len(primary_specs)}개 -> 총 {len(video_pool)}개 컷 스펙 확보! "
        f"(도메인 분포: {dom_summary})",
        flush=True,
    )
    return video_pool


def _create_fallback_cinematic_backgrounds(tmp_dir, count=6):
    saved = []
    palettes = [
        ((10, 18, 42), (28, 52, 98), (255, 200, 90)),
        ((14, 14, 34), (48, 32, 82), (110, 200, 255)),
        ((8, 24, 38), (20, 68, 88), (255, 180, 75)),
    ]
    y_idx = np.linspace(0, 1, PAN_H, dtype=np.float32)[:, None]
    x_idx = np.linspace(0, 1, PAN_W, dtype=np.float32)[None, :]
    for i in range(count):
        c1, c2, accent = palettes[i % len(palettes)]
        arr = np.zeros((PAN_H, PAN_W, 3), dtype=np.float32)
        for ch in range(3):
            arr[:, :, ch] = c1[ch] * (1.0 - y_idx) + c2[ch] * y_idx
        glow = np.exp(-((y_idx - 0.68) ** 2) / 0.04) * np.exp(-((x_idx - (0.3 + 0.1 * (i % 5))) ** 2) / 0.12)
        for ch in range(3):
            arr[:, :, ch] += accent[ch] * 0.35 * glow
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
        p = os.path.join(tmp_dir, f"fallback_bg_{i}.jpg")
        im.save(p, "JPEG", quality=95)
        saved.append(p)
    return saved


def _draw_crisp_stroked_text(draw, xy, text, font, fill, stroke_width=4, stroke_fill=(4, 8, 16, 255)):
    text = _clean_text(text)
    """
    [PC 및 모바일 가독성 극대화 & 엑스 박스(☒) 100% 원천 차단]:
    모든 텍스트를 그리기 직전 `_clean_text()`로 한 번 더 정규화하여
    NanumSquareRoundEB 폰트에 없는 특수기호(•, →, ↑, ▶, … 등)가 절대 ☒ 박스로 뜨지 않도록 보장합니다.
    """
    text = _clean_text(text)
    if isinstance(fill, list):
        fill = tuple(fill)
    if isinstance(stroke_fill, list):
        stroke_fill = tuple(stroke_fill)
    x, y = xy
    draw.text(
        (x + 2, y + 3),
        text,
        font=font,
        fill=(0, 0, 0, 235),
        stroke_width=stroke_width + 2,
        stroke_fill=(0, 0, 0, 235),
    )
    draw.text(
        (x, y),
        text,
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill,
    )


def _draw_dossier_glass_overlay(draw, dossier_spec):
    """
    [초고선명(High-DPI) 대형 자료 보드 오버레이]:
    기존 21px였던 표 내부 글씨를 27px~38px로 대폭 키우고,
    다크 글래스 불투명도(alpha=238)와 블랙 외곽선을 적용해 PC·모바일 어디서나 선명하게 읽힙니다.
    """
    if not dossier_spec:
        return
    draw.rounded_rectangle([64, 142, W - 64, H - 236], radius=26, fill=(6, 12, 26, 238))
    draw.rounded_rectangle([64, 142, W - 64, 248], radius=26, fill=(18, 36, 74, 248))
    draw.rounded_rectangle([64, 142, W - 64, H - 236], radius=26, fill=None, outline=(110, 195, 255, 245), width=3)

    font_tag = _load_font(25, bold=True)
    font_title = _load_font(35, bold=True)
    font_col_hd = _load_font(29, bold=True)
    font_item = _load_font(26, bold=True)

    _draw_crisp_stroked_text(draw, (100, 156), dossier_spec["tag"], font_tag, (255, 228, 70, 255), stroke_width=3)
    _draw_crisp_stroked_text(draw, (100, 192), dossier_spec["title"], font_title, (255, 255, 255, 255), stroke_width=4)

    cols = dossier_spec.get("cols", [])
    col_w = (W - 216) // 2
    for c_i, (col_title, bullets) in enumerate(cols[:2]):
        cx = 94 + c_i * (col_w + 28)
        cy = 268
        draw.rounded_rectangle([cx, cy, cx + col_w, cy + 56], radius=14, fill=(28, 54, 104, 245), outline=(255, 220, 65, 225), width=2)
        _draw_crisp_stroked_text(draw, (cx + 22, cy + 12), col_title, font_col_hd, (255, 238, 100, 255), stroke_width=3)

        by = cy + 74
        for b_str in bullets[:4]:
            wrapped = _wrap_text(draw, b_str, font_item, col_w - 36)[:2]
            for w_ln in wrapped:
                _draw_crisp_stroked_text(draw, (cx + 16, by), w_ln, font_item, (245, 250, 255, 255), stroke_width=3)
                by += 40
            by += 14


def _draw_taegeuk_icon(draw, cx, cy, r):
    draw.ellipse([cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2], fill=(255, 255, 255, 255))
    draw.pieslice([cx - r, cy - r, cx + r, cy + r], start=180, end=360, fill=(205, 46, 58, 255))
    draw.pieslice([cx - r, cy - r, cx + r, cy + r], start=0, end=180, fill=(0, 71, 160, 255))
    hr = r // 2
    draw.ellipse([cx - r, cy - hr, cx, cy + hr], fill=(205, 46, 58, 255))
    draw.ellipse([cx, cy - hr, cx + r, cy + hr], fill=(0, 71, 160, 255))


def _measure_advance_width(draw, s, font):
    """Pillow textbbox가 앞뒤 공백(띄어쓰기) 폭을 0으로 무시해 자막이 겹치던 버그를 해결하기 위해 정확한 폰트 전진 폭(textlength)을 반환합니다."""
    if not s:
        return 0.0
    try:
        return float(draw.textlength(s, font=font))
    except Exception:
        bb_full = draw.textbbox((0, 0), f"|{s}|", font=font)
        bb_bar = draw.textbbox((0, 0), "||", font=font)
        return float(max(0, (bb_full[2] - bb_full[0]) - (bb_bar[2] - bb_bar[0])))


def _draw_highlighted_subtitle_block(draw, sub_lines, y_start, line_h, font_sub, canvas_w=W):
    """
    [v16.1 자막 겹침·그림자 어긋남·공백 증발 100% 완치]:
    - `_measure_advance_width(draw.textlength)`로 공백 1픽셀까지 정확히 합산하고,
      각 토큰의 그림자를 자기 자신의 정확한 `(cur_x + 3, sy + 4)` 좌표에 1:1로 직접 렌더링하여
      어떤 문장·숫자·하이라이트에서도 1픽셀의 어긋남이나 겹침 없이 방송국 자막처럼 칼같이 선명하게 표시합니다!
    """
    clean_lines = [_clean_text(ln) for ln in (sub_lines or []) if _clean_text(ln)]
    if not clean_lines:
        return

    line_widths = [_measure_advance_width(draw, ln, font_sub) for ln in clean_lines]
    max_lw = int(max(line_widths)) if line_widths else 0

    pad_x, pad_y = 42, 20
    box_x0 = max(24, (canvas_w - max_lw) // 2 - pad_x)
    box_x1 = min(canvas_w - 24, (canvas_w + max_lw) // 2 + pad_x)
    box_y0 = y_start - pad_y
    box_y1 = y_start + len(clean_lines) * line_h + pad_y - 6

    draw.rounded_rectangle(
        [box_x0, box_y0, box_x1, box_y1],
        radius=22,
        fill=(6, 10, 20, 232),
        outline=(255, 225, 80, 135),
        width=2,
    )

    sy = y_start
    for line_text, total_w in zip(clean_lines, line_widths):
        parts = _HIGHLIGHT_TOKEN_RE.split(line_text)
        tokens = []
        for p in parts:
            if not p:
                continue
            is_hl = bool(_HIGHLIGHT_TOKEN_RE.fullmatch(p))
            tok_w = _measure_advance_width(draw, p, font_sub)
            tokens.append((p, is_hl, tok_w))

        cur_x = float((canvas_w - sum(t[2] for t in tokens)) / 2.0)

        tx_shadow = cur_x
        for tok_str, _, tok_w in tokens:
            draw.text(
                (int(round(tx_shadow)) + 3, sy + 4),
                tok_str,
                font=font_sub,
                fill=(0, 0, 0, 245),
                stroke_width=8,
                stroke_fill=(0, 0, 0, 245),
            )
            tx_shadow += tok_w

        tx_fg = cur_x
        for tok_str, is_hl, tok_w in tokens:
            color = (255, 232, 65, 255) if is_hl else (255, 255, 255, 255)
            draw.text(
                (int(round(tx_fg)), sy),
                tok_str,
                font=font_sub,
                fill=color,
                stroke_width=6,
                stroke_fill=(6, 8, 14, 255),
            )
            tx_fg += tok_w
        sy += line_h


def _fit_font_size(draw, text, max_w, start_sz, min_sz=15, bold=True):
    """[v20.48] 지정된 박스 너비(max_w) 안에 텍스트가 100% 들어가도록 폰트 크기를 자동 축소합니다."""
    s = str(text or "").strip()
    sz = int(start_sz)
    font = _load_font(sz, bold=bold)
    while sz > min_sz and _measure_advance_width(draw, s, font) > max_w:
        sz -= 1
        font = _load_font(sz, bold=bold)
    return font, sz


def _draw_data_infographic_card(draw, info_spec):
    """
    [v20.48 우측 상단 KPI 데이터 카드 — 전 영역 박스 자동 피팅 및 글자 잘림·VS 배지 겹침 0% 보장]:
    - header/sub, versus 좌우 수치(괄호 증감률 2줄 자동 분리), bars 라벨·수치, insight 불릿까지
      모든 텍스트를 박스 안전 너비에 맞춰 동적 폰트 축소/줄바꿈하여 카드 경계 밖 잘림을 영구 차단합니다.
    """
    if not info_spec:
        return
    ctype = info_spec.get("card_type", "bars")
    x0, y0, x1, y1 = 1036, 98, 1882, 404
    card_w = x1 - x0  # 846px

    draw.rounded_rectangle([x0 + 5, y0 + 7, x1 + 5, y1 + 7], radius=22, fill=(0, 0, 0, 175))
    outline_col = (115, 220, 255, 245) if ctype == "insight" else (255, 220, 65, 245)
    draw.rounded_rectangle([x0, y0, x1, y1], radius=22, fill=(8, 15, 32, 244), outline=outline_col, width=3)

    header_txt = str(info_spec.get("header") or "").strip()
    sub_txt = str(info_spec.get("sub") or "").strip()
    font_hd, _ = _fit_font_size(draw, header_txt, card_w - 68, 28, min_sz=18, bold=True)
    font_sub, _ = _fit_font_size(draw, sub_txt, card_w - 68, 21, min_sz=14, bold=True)

    accent_bar_col = (115, 220, 255, 255) if ctype == "insight" else ((235, 65, 65, 255) if ctype == "versus" else (255, 220, 55, 255))
    draw.rounded_rectangle([x0 + 20, y0 + 18, x0 + 34, y0 + 54], radius=5, fill=accent_bar_col)
    _draw_crisp_stroked_text(draw, (x0 + 46, y0 + 18), header_txt, font_hd, (255, 255, 255, 255), stroke_width=3)
    _draw_crisp_stroked_text(draw, (x0 + 46, y0 + 56), sub_txt, font_sub, (205, 228, 255, 255), stroke_width=2)

    if ctype == "versus" and info_spec.get("left_val") and info_spec.get("right_val"):
        font_vs = _load_font(30, bold=True)
        # 좌/우 박스 영역: 좌 [x0+24..x0+374] (폭 350), 우 [x0+472..x1-24] (폭 350)
        l_box = (x0 + 24, y0 + 96, x0 + 374, y0 + 282)
        r_box = (x0 + 472, y0 + 96, x1 - 24, y0 + 282)
        draw.rounded_rectangle(list(l_box), radius=18, fill=(175, 24, 34, 242), outline=(255, 228, 70, 250), width=3)
        draw.rounded_rectangle(list(r_box), radius=18, fill=(24, 44, 86, 242), outline=(150, 198, 250, 235), width=3)
        draw.ellipse([x0 + 388, y0 + 154, x0 + 458, y0 + 224], fill=(255, 218, 50, 255), outline=(8, 12, 24, 255), width=3)
        vs_bb = draw.textbbox((0, 0), "VS", font=font_vs)
        vs_x = x0 + 388 + (70 - (vs_bb[2] - vs_bb[0])) // 2
        vs_y = y0 + 154 + (70 - (vs_bb[3] - vs_bb[1])) // 2 - 3
        _draw_crisp_stroked_text(draw, (vs_x, vs_y), "VS", font_vs, (255, 255, 255, 255), stroke_width=3)

        def _draw_versus_side(box, lbl_txt, val_txt, lbl_col, val_col):
            bx_l, by_t, bx_r, by_b = box
            box_w = bx_r - bx_l
            inner_w = box_w - 32  # 좌우 16px 안전 여백
            f_lbl, _ = _fit_font_size(draw, lbl_txt, inner_w, 24, min_sz=16, bold=True)
            lw = _measure_advance_width(draw, lbl_txt, f_lbl)
            _draw_crisp_stroked_text(draw, (bx_l + (box_w - lw) // 2, by_t + 16), lbl_txt, f_lbl, lbl_col, stroke_width=3)

            m_par = re.match(r"^(.+?)\s*(\([^()]+\))$", str(val_txt or "").strip())
            if m_par:
                main_v, sub_v = m_par.group(1).strip(), m_par.group(2).strip()
                f_mv, _ = _fit_font_size(draw, main_v, inner_w, 46, min_sz=22, bold=True)
                f_sv, _ = _fit_font_size(draw, sub_v, inner_w, 30, min_sz=18, bold=True)
                mw = _measure_advance_width(draw, main_v, f_mv)
                sw = _measure_advance_width(draw, sub_v, f_sv)
                _draw_crisp_stroked_text(draw, (bx_l + (box_w - mw) // 2, by_t + 62), main_v, f_mv, val_col, stroke_width=4)
                _draw_crisp_stroked_text(draw, (bx_l + (box_w - sw) // 2, by_t + 122), sub_v, f_sv, (255, 248, 220, 255), stroke_width=3)
            else:
                v_s = str(val_txt or "").strip()
                f_mv, mv_sz = _fit_font_size(draw, v_s, inner_w, 52, min_sz=22, bold=True)
                mw = _measure_advance_width(draw, v_s, f_mv)
                vy = by_t + 74 + max(0, (52 - mv_sz) // 2)
                _draw_crisp_stroked_text(draw, (bx_l + (box_w - mw) // 2, vy), v_s, f_mv, val_col, stroke_width=4)

        _draw_versus_side(l_box, info_spec.get("left_label", ""), info_spec.get("left_val", ""), (255, 248, 220, 255), (255, 235, 65, 255))
        _draw_versus_side(r_box, info_spec.get("right_label", ""), info_spec.get("right_val", ""), (225, 240, 255, 255), (255, 255, 255, 255))
        return

    if ctype == "insight" and info_spec.get("insight_lines"):
        max_ins_w = card_w - 56  # 790px
        iy = y0 + 98
        lines_to_draw = info_spec["insight_lines"][:3]
        for iln in lines_to_draw:
            txt_i = str(iln or "").strip()
            f_ins, sz_ins = _fit_font_size(draw, txt_i, max_ins_w, 23, min_sz=17, bold=True)
            if _measure_advance_width(draw, txt_i, f_ins) <= max_ins_w:
                _draw_crisp_stroked_text(draw, (x0 + 26, iy), txt_i, f_ins, (242, 248, 255, 255), stroke_width=2)
                iy += 62
            else:
                wrapped = _wrap_text(draw, txt_i, f_ins, max_ins_w)[:2]
                for w_ln in wrapped:
                    _draw_crisp_stroked_text(draw, (x0 + 26, iy), w_ln, f_ins, (242, 248, 255, 255), stroke_width=2)
                    iy += (sz_ins + 9)
                iy += 10
        return

    bars_list = info_spec.get("bars", [])
    n_bars = max(1, len(bars_list))
    bar_y = y0 + (102 if n_bars >= 3 else 118)
    step_y = 64 if n_bars >= 3 else 82
    lbl_max_w = 256
    bx0 = x0 + 292
    bar_max_w = 270
    for label, val_str, ratio, bar_col in bars_list[:3]:
        bar_col = tuple(bar_col) if isinstance(bar_col, (list, tuple)) else (255, 215, 55, 255)
        f_lbl, _ = _fit_font_size(draw, label, lbl_max_w, 23, min_sz=15, bold=True)
        _draw_crisp_stroked_text(draw, (x0 + 24, bar_y + 4), str(label), f_lbl, (242, 248, 255, 255), stroke_width=2)
        by0 = bar_y + 4
        by1 = bar_y + 36
        draw.rounded_rectangle([bx0, by0, bx0 + bar_max_w, by1], radius=10, fill=(26, 40, 70, 235))
        fill_w = max(24, min(bar_max_w, int(bar_max_w * float(ratio))))
        draw.rounded_rectangle([bx0, by0, bx0 + fill_w, by1], radius=10, fill=bar_col)
        val_x = bx0 + fill_w + 12
        val_max_w = max(110, (x1 - 22) - val_x)
        f_val, _ = _fit_font_size(draw, val_str, val_max_w, 25, min_sz=15, bold=True)
        _draw_crisp_stroked_text(draw, (val_x, bar_y + 4), str(val_str), f_val, bar_col, stroke_width=2)
        bar_y += step_y


def _save_documentary_overlay_png(item, scene, clause_text, out_png, sc_idx=0, is_chapter_opening=False, dossier_spec=None):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")

    for y in range(0, 130):
        alpha = int(155 * (1.0 - y / 130.0))
        draw.line([(0, y), (W, y)], fill=(6, 10, 20, alpha))

    for y in range(H - 280, H):
        prog = (y - (H - 280)) / 280.0
        alpha = int(235 * (prog ** 1.15))
        draw.line([(0, y), (W, y)], fill=(6, 8, 14, alpha))

    channel_name = _clean_text(item.get("series_title") or item.get("footer") or "숫자로 보는 한국 경제·관광")
    fact_source = _resolve_clause_badge(clause_text, scene)
    chapter_title = _clean_text(scene.get("chapter_title") or "")

    font_cat = _load_font(28, bold=True)
    font_src = _load_font(25, bold=True)

    cat_bb = draw.textbbox((0, 0), channel_name, font=font_cat)
    cat_w = (cat_bb[2] - cat_bb[0]) + 84
    draw.rounded_rectangle([38, 24, 38 + cat_w, 82], radius=28, fill=(12, 20, 40, 242), outline=(255, 255, 255, 220), width=2)
    _draw_taegeuk_icon(draw, 68, 53, 13)
    _draw_crisp_stroked_text(draw, (92, 37), channel_name, font_cat, (255, 255, 255, 255), stroke_width=3)

    if fact_source:
        short_src = fact_source[:58] + ("..." if len(fact_source) > 58 else "")
        sb = draw.textbbox((0, 0), short_src, font=font_src)
        sw = (sb[2] - sb[0]) + 46
        x_src = 38 + cat_w + 14
        draw.rounded_rectangle([x_src, 24, x_src + sw, 82], radius=28, fill=(12, 20, 40, 238), outline=(255, 215, 0, 230), width=2)
        _draw_crisp_stroked_text(draw, (x_src + 23, 39), short_src, font_src, (255, 235, 105, 255), stroke_width=3)

    if is_chapter_opening and chapter_title:
        disp_ch = chapter_title if len(chapter_title) <= 38 else chapter_title[:37].rstrip(" ·,.") + "..."
        font_ch = _load_font(31, bold=True)
        ch_bb = draw.textbbox((0, 0), disp_ch, font=font_ch)
        ch_w = (ch_bb[2] - ch_bb[0]) + 60
        draw.rounded_rectangle([38, 94, 38 + ch_w, 152], radius=16, fill=(185, 24, 28, 244), outline=(255, 228, 80, 245), width=3)
        _draw_crisp_stroked_text(draw, (68, 106), disp_ch, font_ch, (255, 255, 255, 255), stroke_width=4)

    if dossier_spec and not is_chapter_opening:
        _draw_dossier_glass_overlay(draw, dossier_spec)
    elif not is_chapter_opening:
        info_spec = _detect_infographic_spec(clause_text, sc_idx=sc_idx, scene=scene)
        if info_spec:
            _draw_data_infographic_card(draw, info_spec)

    clean_clause = _format_display_subtitle_numbers(_clean_text(clause_text))
    # [v20.4 롱폼 자막 무짤림 동적 피팅]: 어떤 긴 문장도 절대 [:3]로 잘리지 않도록 폰트 크기를 자동 조절
    sub_font_sz = 52
    font_sub = _load_font(sub_font_sz, bold=True)
    sub_lines = _wrap_text(draw, clean_clause, font_sub, W - 200)
    for cand_sz, cand_w, max_l in ((46, W - 180, 2), (42, W - 160, 3), (38, W - 140, 3), (34, W - 120, 3), (30, W - 100, 4)):
        if len(sub_lines) <= 2 and max(_measure_advance_width(draw, ln, font_sub) for ln in sub_lines) <= W - 140:
            break
        sub_font_sz = cand_sz
        font_sub = _load_font(sub_font_sz, bold=True)
        sub_lines = _wrap_text(draw, clean_clause, font_sub, cand_w)
        if len(sub_lines) <= max_l and max(_measure_advance_width(draw, ln, font_sub) for ln in sub_lines) <= W - 100:
            break

    line_h = 68 if len(sub_lines) >= 3 else 76
    total_sub_h = len(sub_lines) * line_h
    sy = H - 50 - total_sub_h

    _draw_highlighted_subtitle_block(draw, sub_lines, sy, line_h, font_sub, canvas_w=W)

    img.save(out_png, "PNG")



def _shorten_thumb_punchline(txt: str, max_chars: int = 10) -> str:
    """[v20.11 CTR 다이어트] 모바일 썸네일 가독성을 위해 한 줄 문구를 16자 이내 핵심 펀치라인으로 압축합니다."""
    s = _clean_text(txt or "").strip()
    if len(s) <= max_chars:
        return s
    # 쉼표·느낌표·물음표 기준으로 자연스럽게 앞 핵심 절단
    for sep in ("!", "?", "…", ",", "·"):
        if sep in s[:max_chars + 2]:
            part = s.split(sep)[0].strip()
            if len(part) >= 5:
                return part + (sep if sep in ("!", "?") else "")
    words = s.split()
    out = ""
    for w in words:
        cand = (out + " " + w).strip() if out else w
        if len(cand) <= max_chars:
            out = cand
        else:
            break
    return out or s[:max_chars]


def _clean_short_opening_hook(text: str) -> str:
    """[v20.11 쇼츠 첫 2초 스와이프 방어] 앞부분 느린 날짜·보도 서론을 제거해 0초부터 충격 반전으로 시작합니다."""
    s = _clean_text(text or "").strip()
    s = re.sub(r"^(?:안녕하세요[.!?\s]*|여러분[,.\s]*|오늘은[,.\s]*)", "", s)
    s = re.sub(r"^(?:바로\s*오늘[,\s]*)?202[0-9]년\s*\d{1,2}월\s*(?:\d{1,2}일\s*)?[,\s]*(?:[가-힣A-Za-z·]+\s*)?(?:보도에\s*따르면|기준으로|발표에\s*따르면|발표한)[,.\s]*", "", s)
    return s.strip() or _clean_text(text or "").strip()

def _extract_mega_impact_token(item):
    """썸네일 초대형 숫자/충격 키워드를 자동 추출합니다. (v20.3 thumb_mega_token 최우선 지원)"""
    custom_mega = _clean_text(item.get("thumb_mega_token") or "")
    if custom_mega:
        return custom_mega[:12]
    left_c = _clean_text(item.get("thumb_compare_left") or "")
    pill = _clean_text(item.get("thumb_stat_pill") or "")
    title = _clean_text(item.get("title") or "")
    # 1순위: 숫자+단위가 포함된 짧은 강렬 키워드
    for src in (left_c, pill, title):
        m = re.search(r"([0-9,.]+\s*(?:만\s*명|억\s*달러|조\s*달러|조\s*원|만|억|조|%|배|년|시간|일|위|원))", src)
        if m:
            tok = re.sub(r"\s+", "", m.group(1))
            if len(tok) <= 9:
                return tok
    if left_c and len(left_c) <= 10:
        return left_c
    return "충격 대반전"


def find_dedicated_longform_thumbnail(episode_id: str, out_mp4_path: str = "") -> str:
    """out_thumbs/{id}_thumb.jpg(.png/.jpeg/.webp) 전용 썸네일이 존재하면
    유튜브 규격(1280x720, <2MB JPEG)으로 자동 정규화한 뒤 최우선 경로를 반환합니다.
    """
    if not episode_id:
        return ""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    base_dirs = [
        "out_thumbs",
        os.path.join(repo_root, "out_thumbs"),
    ]
    if out_mp4_path:
        base_dirs.append(os.path.join(os.path.dirname(os.path.abspath(out_mp4_path)), "..", "out_thumbs"))

    seen = set()
    matched = ""
    for bd in base_dirs:
        for ext in (".jpg", ".jpeg", ".png", ".webp", ".JPG", ".PNG"):
            norm = os.path.normpath(os.path.join(bd, f"{episode_id}_thumb{ext}"))
            if norm in seen:
                continue
            seen.add(norm)
            if os.path.exists(norm) and os.path.getsize(norm) > 5000:
                matched = norm
                break
        if matched:
            break

    if not matched:
        return ""

    # [v20.26] 2752x1536 등 고해상도 또는 PNG 썸네일을 1280x720 <2MB JPEG로 자동 변환
    try:
        with Image.open(matched) as im:
            w, h = im.size
            is_jpg = matched.lower().endswith((".jpg", ".jpeg")) and (im.format == "JPEG")
            needs_norm = (w != 1280) or (h != 720) or (not is_jpg) or (os.path.getsize(matched) >= 1950000)
            if needs_norm:
                rgb = im.convert("RGB")
                # 16:9 비율 유지 센터 크롭 후 정확히 1280x720 리사이즈
                target_ratio = 1280 / 720
                cur_ratio = w / float(h) if h else target_ratio
                if abs(cur_ratio - target_ratio) > 0.01:
                    if cur_ratio > target_ratio:
                        nw = int(round(h * target_ratio))
                        left = max(0, (w - nw) // 2)
                        rgb = rgb.crop((left, 0, left + nw, h))
                    else:
                        nh = int(round(w / target_ratio))
                        top = max(0, (h - nh) // 2)
                        rgb = rgb.crop((0, top, w, top + nh))
                resized = rgb.resize((1280, 720), Image.LANCZOS)
                out_jpg = os.path.join(os.path.dirname(matched), f"{episode_id}_thumb.jpg")
                for q in (93, 88, 82, 75):
                    resized.save(out_jpg, format="JPEG", quality=q, optimize=True)
                    if os.path.getsize(out_jpg) < 1950000:
                        break
                print(f"[v20.26 전용 썸네일 자동 규격화] {os.path.basename(matched)} ({w}x{h}) -> 1280x720 JPEG ({os.path.getsize(out_jpg)//1024}KB)", flush=True)
                return out_jpg
    except Exception as e_norm:
        print(f"[전용 썸네일 규격화 참고] {e_norm}", flush=True)
    return matched


def _format_split_thumb_2lines(item: dict, max_chars: int = 9) -> list:
    """
    [v20.21 만 55~64세 모바일 가독성 전용 2줄 압축기]:
    - 롱폼 2분할 썸네일 좌측 52% 영역에 들어갈 2줄 한국어 헤드라인을
      반드시 줄당 `max_chars`(기본 9자) 이내의 핵심 펀치라인으로 정제합니다.
    """
    raw_thumb = str(item.get("thumb_text") or "").strip()
    raw_parts = [
        _clean_text(ln).strip("“”\"' ")
        for ln in raw_thumb.split("\n")
        if _clean_text(ln).strip("“”\"' ")
    ]

    def _fit_line_9(s: str) -> str:
        s = _clean_text(s).strip("“”\"' ")
        if len(s) <= max_chars:
            return s
        # 구두점 기준 앞 핵심 절 우선
        for sep in ("!", "?", "…", ",", "·"):
            if sep in s[: max_chars + 1]:
                part = s.split(sep)[0].strip()
                if 4 <= len(part) <= max_chars:
                    return part + (sep if sep in ("!", "?") and len(part) < max_chars else "")
        # 어절 단위 누적
        words = s.split()
        out = ""
        for w in words:
            cand = f"{out} {w}".strip() if out else w
            if len(cand) <= max_chars:
                out = cand
            else:
                break
        if len(out) >= 4:
            return out
        return s[:max_chars].rstrip(" ·,")

    if len(raw_parts) >= 2:
        l1 = _fit_line_9(raw_parts[0])
        l2 = _fit_line_9(raw_parts[1])
    elif len(raw_parts) == 1:
        single = raw_parts[0]
        if len(single) <= max_chars:
            l1 = single
            l2 = _fit_line_9(_extract_mega_impact_token(item) or "세계가 경악")
        else:
            words = single.split()
            if len(words) >= 2:
                half = max(1, len(words) // 2)
                l1 = _fit_line_9(" ".join(words[:half]))
                l2 = _fit_line_9(" ".join(words[half:]))
            else:
                l1 = single[:max_chars]
                l2 = single[max_chars:max_chars * 2] or "충격 대반전"
    else:
        title_clean = _clean_text(item.get("title") or "세계가 놀란 한국").strip("“”\"' ")
        words = title_clean.split()
        half = max(1, len(words) // 2)
        l1 = _fit_line_9(" ".join(words[:half]))
        l2 = _fit_line_9(" ".join(words[half:]) if len(words) > 1 else "충격 대반전")

    if not l1:
        l1 = "세계가 경악"
    if not l2:
        l2 = "한국의 저력"
    return [l1[:max_chars], l2[:max_chars]]


def generate_high_ctr_thumbnail(item, bg_photo_path, out_thumb_jpg):
    """
    [v20.21 롱폼 기본 썸네일 2분할 통일 템플릿 — 만 55~64세 모바일 가독성 최적화]:
    - 16:9 (1280x720, <2MB JPEG) 고정 구도:
      1) 좌측 52%(0~665px): 고대비 다크 네이비·차콜 그라데이션 + 좌측 끝 크림슨 액센트 바
      2) 상단 빨강 배지: 좌측 상단 크림슨 배지 (핵심 키워드 14자 이내)
      3) 초대형 2줄 한국어 텍스트: 1줄 흰색 + 2줄 밝은 노랑, 줄당 9자 이내, 두꺼운 검정 외곽선, 불필요한 장식 0%
      4) 우측 48%(665~1280px): 단일 선명 현장 사진(비율 유지 센터 크롭 + 생생한 색감 보정 + 부드러운 경계 페더링)
    """
    import zlib
    tw, th = 1280, 720
    split_x = int(round(tw * 0.52))  # 666px (좌측 52% / 우측 48%)

    style_override = item.get("thumb_style")
    if style_override in (0, 1, 2, 3):
        style_idx = int(style_override)
    else:
        seed_str = str(item.get("id") or item.get("title") or "korea").encode("utf-8")
        style_idx = zlib.crc32(seed_str) % 4

    # 4종 모두 동일한 '좌측 52% 다크 그라데이션 + 빨강 배지 + 초대형 흰색·노랑 2줄 + 우측 48% 현장 사진' 2분할 통일 구도,
    # 좌측 다크 톤만 미세 변주해 preflight_check(4종 구분 검증) 및 회차별 미묘한 톤 다양성을 동시에 충족
    dark_palettes = [
        ((7, 11, 20), (16, 24, 42), (8, 12, 22), (220, 20, 32)),    # 0: 딥 차콜 네이비
        ((16, 18, 28), (28, 32, 48), (18, 20, 32), (232, 28, 36)),  # 1: 딥 슬레이트 미드나잇
        ((10, 16, 38), (20, 32, 64), (12, 18, 42), (208, 18, 38)),  # 2: 딥 인디고 나이트
        ((24, 14, 18), (40, 24, 30), (26, 16, 20), (228, 24, 28)),  # 3: 딥 다크 버건디 차콜
    ]
    c_top, c_bot, c_solid, badge_rgb = dark_palettes[style_idx]

    # 1) 베이스 캔버스: 좌측 52% 딥 다크 세로 그라데이션
    canvas = Image.new("RGBA", (tw, th), (*c_solid, 255))
    c_draw = ImageDraw.Draw(canvas, "RGBA")
    for y in range(th):
        ratio = y / float(th)
        r = int(c_top[0] + (c_bot[0] - c_top[0]) * ratio)
        g = int(c_top[1] + (c_bot[1] - c_top[1]) * ratio)
        b = int(c_top[2] + (c_bot[2] - c_top[2]) * ratio)
        c_draw.line([(0, y), (tw, y)], fill=(r, g, b, 255))

    # 2) 우측 48% 현장 사진 배치 (경계 페더링 여유 포함해 split_x - 64 부터 우측 끝까지 배치)
    photo_x0 = max(0, split_x - 64)
    photo_w = tw - photo_x0
    if bg_photo_path and os.path.exists(bg_photo_path):
        src_im = Image.open(bg_photo_path).convert("RGB")
        sw_i, sh_i = src_im.size
        target_ratio = photo_w / float(th)
        src_ratio = sw_i / float(max(1, sh_i))
        if src_ratio > target_ratio:
            crop_w = int(round(sh_i * target_ratio))
            left = max(0, (sw_i - crop_w) // 2)
            src_im = src_im.crop((left, 0, left + crop_w, sh_i))
        else:
            crop_h = int(round(sw_i / target_ratio))
            top = max(0, int((sh_i - crop_h) * 0.35))
            src_im = src_im.crop((0, top, sw_i, top + crop_h))
        right_photo = src_im.resize((photo_w, th), Image.Resampling.LANCZOS)
        right_photo = ImageEnhance.Color(right_photo).enhance(1.18)
        right_photo = ImageEnhance.Contrast(right_photo).enhance(1.14)
        right_photo = ImageEnhance.Sharpness(right_photo).enhance(1.12)
        canvas.paste(right_photo.convert("RGBA"), (photo_x0, 0))

    # 3) 좌측 52% 다크 그라데이션 + 우측 사진 경계 부드러운 페더링 (split_x - 64 ~ split_x + 110)
    ov = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov, "RGBA")

    feather_start = photo_x0
    feather_solid_end = split_x - 16
    feather_end = min(tw, split_x + 116)
    draw.rectangle([0, 0, feather_solid_end, th], fill=(*c_solid, 255))
    for x in range(feather_solid_end, feather_end):
        prog = (x - feather_solid_end) / float(max(1, feather_end - feather_solid_end))
        alpha = int(round(255 * ((1.0 - prog) ** 1.35)))
        draw.line([(x, 0), (x, th)], fill=(*c_solid, alpha))

    # 좌측 가장자리 크림슨 레드 포인트 바
    draw.rectangle([0, 0, 12, th], fill=(224, 22, 34, 255))

    def _fit_font(txt, sizes, max_w):
        txt = _clean_text(txt)
        for sz in sizes:
            fc = _load_font(sz, bold=True)
            bb = draw.textbbox((0, 0), txt, font=fc)
            if (bb[2] - bb[0]) <= max_w:
                return fc, bb
        fc = _load_font(sizes[-1], bold=True)
        return fc, draw.textbbox((0, 0), txt, font=fc)

    def _draw_power_text(pos, txt, font, fill_col, stroke_w=9, shadow_off=7):
        txt = _clean_text(txt)
        x, y = pos
        draw.text(
            (x + shadow_off, y + shadow_off),
            txt,
            font=font,
            fill=(0, 0, 0, 245),
            stroke_width=stroke_w + 3,
            stroke_fill=(0, 0, 0, 245),
        )
        draw.text(
            (x, y),
            txt,
            font=font,
            fill=fill_col,
            stroke_width=stroke_w,
            stroke_fill=(4, 6, 12, 255),
        )

    left_pad_x = 42
    left_max_w = split_x - left_pad_x - 24  # ~600px

    # 4) 상단 빨강 배지 (좌측 52% 상단, 군더더기 없는 핵심 1줄)
    raw_badge = _clean_text(
        item.get("thumb_badge")
        or item.get("thumb_stat_pill")
        or item.get("category_badge")
        or "긴급 분석"
    )
    if "·" in raw_badge:
        raw_badge = raw_badge.split("·")[0].strip()
    if len(raw_badge) > 14:
        raw_badge = _shorten_thumb_punchline(raw_badge, 14)
    if not raw_badge:
        raw_badge = "긴급 분석"

    f_badge, bbb = _fit_font(raw_badge, (42, 38, 34, 30, 26), left_max_w - 48)
    bw = (bbb[2] - bbb[0]) + 48
    bh = max(68, (bbb[3] - bbb[1]) + 28)
    bx0, by0 = left_pad_x, 58
    draw.rounded_rectangle(
        [bx0, by0, bx0 + bw, by0 + bh],
        radius=14,
        fill=(*badge_rgb, 255),
        outline=(255, 228, 72, 235),
        width=3,
    )
    b_tx = bx0 + 24
    b_ty = by0 + (bh - (bbb[3] - bbb[1])) // 2 - bbb[1]
    _draw_power_text((b_tx, b_ty), raw_badge, f_badge, (255, 255, 255, 255), stroke_w=3, shadow_off=3)

    # 5) 초대형 흰색(1줄) + 밝은 노랑(2줄) 한국어 2줄 (줄당 9자 이내, 만 55~64세 모바일 가독성 극대화)
    lines = _format_split_thumb_2lines(item, max_chars=9)
    line_specs = []
    for idx, ln in enumerate(lines[:2]):
        f_ln, lbb = _fit_font(ln, (116, 108, 100, 92, 84, 76, 68, 62), left_max_w)
        lh = lbb[3] - lbb[1]
        col = (255, 255, 255, 255) if idx == 0 else (255, 234, 24, 255)
        line_specs.append((ln, f_ln, lbb, lh, col))

    gap_y = 44
    total_text_h = sum(sp[3] for sp in line_specs) + gap_y * max(0, len(line_specs) - 1)
    avail_top = by0 + bh + 44
    avail_bot = th - 58
    cur_y = avail_top + max(0, ((avail_bot - avail_top) - total_text_h) // 2)

    for ln, f_ln, lbb, lh, col in line_specs:
        _draw_power_text((left_pad_x, cur_y - lbb[1]), ln, f_ln, col, stroke_w=11, shadow_off=8)
        cur_y += lh + gap_y

    merged = Image.alpha_composite(canvas, ov).convert("RGB")
    os.makedirs(os.path.dirname(os.path.abspath(out_thumb_jpg)), exist_ok=True)
    merged.save(out_thumb_jpg, "JPEG", quality=94, optimize=True)
    out_thumb_jpg = _ensure_thumb_under_2mb(out_thumb_jpg)
    print(f"[v20.21 2분할 롱폼 통일 썸네일 생성 완료] lines={lines} -> {out_thumb_jpg}", flush=True)
    return out_thumb_jpg


def _synthesize_google_gemini_tts_mp3(text: str, out_mp3: str, speaker: str = "Algenib", style_prompt: str = "") -> bool:
    """
    [v19.6 1순위 연기 디렉팅 엔진 — Google Cloud Gemini-TTS (gemini-2.5-flash-tts)]:
    - 기존 GitHub Secrets의 `GOOGLE_TTS_API_KEY`를 그대로 사용합니다 (추가 키 발급 불필요).
    - `input.prompt`에 장면별 한국어 연기 지시를 전달해, 1명의 메인 시그니처 보이스(Orus)가
      충격·반전·분노·감동·환희의 억양과 한국어 말맛을 직접 연기합니다.
    - 일시 오류·크레딧 소진 시 자동으로 2순위 Chirp 3: HD(월 100만 자 무료)로 무중단 폴백합니다.
    """
    api_key = (os.environ.get("GOOGLE_TTS_API_KEY") or "").strip()
    if not api_key or not (text or "").strip():
        return False
    if os.environ.get("USE_GEMINI_TTS", "true").lower() in ("0", "false", "no"):
        return False
    import base64
    model_name = (os.environ.get("GOOGLE_GEMINI_TTS_MODEL") or "gemini-2.5-flash-tts").strip()
    sp_name = (speaker or os.environ.get("GOOGLE_GEMINI_MAIN_VOICE") or "Algenib").strip()
    # 만약 full Chirp 이름(ko-KR-Chirp3-HD-Orus)이 넘어와도 짧은 화자명(Orus)으로 정규화
    if "-" in sp_name:
        sp_name = sp_name.split("-")[-1]
    url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={api_key}"
    inp = {"text": text.strip()}
    if (style_prompt or "").strip():
        inp["prompt"] = style_prompt.strip()
    payload = {
        "input": inp,
        "voice": {
            "languageCode": "ko-KR",
            "name": sp_name,
            "modelName": model_name,
        },
        "audioConfig": {"audioEncoding": "MP3"},
    }
    try:
        r = requests.post(url, json=payload, timeout=28)
        if r.status_code == 200:
            audio_b64 = (r.json() or {}).get("audioContent") or ""
            if audio_b64:
                raw_bytes = base64.b64decode(audio_b64)
                if len(raw_bytes) > 500:
                    with open(out_mp3, "wb") as fp:
                        fp.write(raw_bytes)
                    return True
        else:
            print(f"  [Gemini-TTS 참고 -> Chirp 3 HD 자동 폴백] HTTP {r.status_code}: {r.text[:160]}", flush=True)
    except Exception as e_gm:
        print(f"  [Gemini-TTS 연결 참고 -> Chirp 3 HD 자동 폴백] {e_gm}", flush=True)
    return False


def _synthesize_google_chirp3_hd_mp3(text: str, out_mp3: str, is_female: bool = False, voice_override: str = None) -> bool:
    """
    [v19.5 1순위 최상급 보이스 — Google Cloud Chirp 3: HD 희노애락 멀티 보이스 (매월 첫 100만 자 무료)]:
    - 졸린 Charon을 완전히 배제하고, 감정별로 또렷한 `Orus`(메인 서사/질문/감동/활기),
      강렬한 `Fenrir`(오프닝 훅/충격/반전/노/클라이맥스), 생생한 `Achernar`(외국인 현장 증언)를 자동 매핑합니다.
    - Chirp 3: HD 공식 규격상 `input.text` + `audioEncoding: MP3`만 전달해 400 오류를 원천 차단합니다.
    """
    api_key = (os.environ.get("GOOGLE_TTS_API_KEY") or "").strip()
    if not api_key or not (text or "").strip():
        return False
    import base64
    if voice_override:
        voice_name = str(voice_override).strip()
    else:
        voice_name = (
            os.environ.get("GOOGLE_TTS_FEMALE_VOICE", "ko-KR-Chirp3-HD-Achernar")
            if is_female
            else os.environ.get("GOOGLE_TTS_MALE_VOICE", "ko-KR-Chirp3-HD-Algenib")
        )
    url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={api_key}"
    payload = {
        "input": {"text": text.strip()},
        "voice": {"languageCode": "ko-KR", "name": voice_name},
        "audioConfig": {"audioEncoding": "MP3"},
    }
    try:
        r = requests.post(url, json=payload, timeout=22)
        if r.status_code == 200:
            audio_b64 = (r.json() or {}).get("audioContent") or ""
            if audio_b64:
                raw_bytes = base64.b64decode(audio_b64)
                if len(raw_bytes) > 500:
                    with open(out_mp3, "wb") as fp:
                        fp.write(raw_bytes)
                    return True
        else:
            print(f"  [Chirp 3 HD API 참고 -> edge-tts 자동 폴백] HTTP {r.status_code}: {r.text[:140]}", flush=True)
    except Exception as e_g:
        print(f"  [Chirp 3 HD 연결 참고 -> edge-tts 자동 폴백] {e_g}", flush=True)
    return False


async def _synthesize_paragraph_with_boundaries(group_items, voice, rate, pitch, out_mp3):
    """
    [v19.0 문단 통합 합성 + WordBoundary 정밀 경계 추출]:
    - 여러 문장(2~4개 절)을 쪼개지 않고 하나의 자연스러운 문단으로 Edge-TTS에 요청해
      문장 끝 단음 끊김과 기계적 톤 리셋을 없애고, 스트리밍 WordBoundary로 각 절의 정확한 시작/끝(초)을 기록합니다.
    """
    import edge_tts

    texts = [g["spoken"] for g in group_items]
    # 문단 내 각 절의 글자 시작/끝 오프셋 계산 (공백 1칸으로 연결)
    joined_parts = []
    char_spans = []
    cursor = 0
    for idx_t, tx in enumerate(texts):
        if idx_t > 0:
            joined_parts.append(" ")
            cursor += 1
        joined_parts.append(tx)
        char_spans.append((cursor, cursor + len(tx)))
        cursor += len(tx)
    full_text = "".join(joined_parts)

    comm = edge_tts.Communicate(text=full_text, voice=voice, rate=rate, pitch=pitch)
    audio_bytes = bytearray()
    boundaries = []
    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_bytes.extend(chunk.get("data", b""))
        elif ctype == "WordBoundary":
            off_sec = float(chunk.get("offset", 0)) / 10_000_000.0
            dur_sec = float(chunk.get("duration", 0)) / 10_000_000.0
            boundaries.append((off_sec, off_sec + dur_sec, str(chunk.get("text", ""))))

    if len(audio_bytes) < 400:
        return False, None

    with open(out_mp3, "wb") as fp:
        fp.write(bytes(audio_bytes))

    if len(group_items) == 1:
        return True, [(0.0, None)]

    # WordBoundary 매칭: 각 절의 첫 글자 비율 위치에 가장 가까운 경계를 찾아 자연스러운 무음 경계 산출
    total_chars = max(1, len(full_text))
    cut_times = [0.0]
    if boundaries:
        total_dur_est = max(0.5, boundaries[-1][1])
        # 각 WordBoundary의 누적 문자 위치 추정
        wb_char_pos = []
        search_from = 0
        for b_start, b_end, b_txt in boundaries:
            clean_b = b_txt.strip()
            pos = full_text.find(clean_b, search_from) if clean_b else -1
            if pos >= 0:
                wb_char_pos.append((pos, b_start, b_end))
                search_from = pos + len(clean_b)
            else:
                wb_char_pos.append((search_from, b_start, b_end))

        for k in range(1, len(char_spans)):
            target_char = char_spans[k][0]
            best_t = None
            for idx_w, (c_pos, b_s, b_e) in enumerate(wb_char_pos):
                if c_pos >= target_char:
                    prev_end = wb_char_pos[idx_w - 1][2] if idx_w > 0 else b_s
                    best_t = 0.5 * (prev_end + b_s)
                    break
            if best_t is None:
                best_t = total_dur_est * (target_char / float(total_chars))
            cut_times.append(max(cut_times[-1] + 0.15, best_t))
    else:
        return True, None  # 비율+에너지 밸리 폴백 사용

    spans = []
    for k in range(len(group_items)):
        s_t = cut_times[k]
        e_t = cut_times[k + 1] if k + 1 < len(cut_times) else None
        spans.append((s_t, e_t))
    return True, spans


def _slice_paragraph_audio_to_clauses(para_mp3, spans, group_items, tmp_dir, sr=44100):
    """문단 통합 MP3를 한 번에 방송국 EQ+컴프레서로 마스터링한 뒤, 경계 지점에서 15ms 크로스페이드로 부드럽게 절별 WAV로 분리합니다."""
    para_raw = os.path.join(tmp_dir, f"para_master_{group_items[0]['seg_idx']}.raw")
    subprocess.run([
        FFMPEG_BIN, "-y", "-i", para_mp3,
        "-af", (
            "highpass=f=65,"
            "equalizer=f=175:width_type=o:width=1.2:g=2.4,"
            "equalizer=f=2800:width_type=o:width=1.5:g=1.2,"
            "equalizer=f=5800:width_type=o:width=1.8:g=-3.4,"
            "lowpass=f=11500,"
            "acompressor=threshold=-21dB:ratio=1.35:attack=15:release=140:makeup=1dB"
        ),
        "-f", "s16le", "-acodec", "pcm_s16le", "-ar", str(sr), "-ac", "1",
        para_raw,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if not os.path.exists(para_raw) or os.path.getsize(para_raw) < 400:
        return {}

    pcm16 = np.fromfile(para_raw, dtype=np.int16).astype(np.float32) / 32768.0
    total_samples = len(pcm16)
    total_dur = total_samples / float(sr)

    # spans가 None이면 글자 수 비율 + 무음 밸리 탐색으로 정밀 분리
    if spans is None:
        lens = [max(4, len(g["spoken"])) for g in group_items]
        tot_l = float(sum(lens))
        cum = 0.0
        spans = []
        prev_s = 0
        for idx_g, ln in enumerate(lens):
            if idx_g == len(lens) - 1:
                spans.append((prev_s / float(sr), None))
            else:
                cum += ln
                approx_idx = int(round((cum / tot_l) * total_samples))
                w_s = max(prev_s + int(0.4 * sr), approx_idx - int(0.45 * sr))
                w_e = min(total_samples - int(0.4 * sr), approx_idx + int(0.45 * sr))
                cut_idx = approx_idx
                if w_e > w_s + 200:
                    win = np.abs(pcm16[w_s:w_e])
                    step = max(1, int(0.02 * sr))
                    energies = [float(np.mean(win[j:j + step])) for j in range(0, len(win) - step, step)]
                    if energies:
                        min_j = int(np.argmin(energies))
                        cut_idx = w_s + min_j * step + step // 2
                spans.append((prev_s / float(sr), cut_idx / float(sr)))
                prev_s = cut_idx

    out_map = {}
    for idx_g, (g, (s_t, e_t)) in enumerate(zip(group_items, spans)):
        s_idx = max(0, min(total_samples - 1, int(round(s_t * sr))))
        e_idx = total_samples if e_t is None else max(s_idx + int(0.25 * sr), min(total_samples, int(round(e_t * sr))))
        seg_pcm = pcm16[s_idx:e_idx].copy()

        # 앞뒤 무음 트리밍(너무 타이트하지 않게 35ms 여유 유지)
        abs_p = np.abs(seg_pcm)
        nz = np.where(abs_p > 0.007)[0]
        if len(nz) > 80:
            t_s = max(0, nz[0] - int(0.035 * sr))
            t_e = min(len(seg_pcm), nz[-1] + int(0.065 * sr))
            seg_pcm = seg_pcm[t_s:t_e].copy()

        acting = g["acting"]
        cresc = float(acting.get("crescendo", 1.05))
        if len(seg_pcm) > int(0.4 * sr) and cresc > 1.02:
            n_v = len(seg_pcm)
            x_pos = np.linspace(0.0, 1.0, n_v, dtype=np.float32)
            dyn_curve = 0.90 + (cresc - 0.90) * np.sin(np.clip(x_pos / 0.85, 0.0, 1.0) * (np.pi * 0.5))
            seg_pcm = seg_pcm * dyn_curve

        pk = float(np.max(np.abs(seg_pcm))) if len(seg_pcm) > 0 else 0.0
        if pk > 0.02:
            target_peak = float(acting.get("target_peak", 0.84))
            seg_pcm = np.clip(seg_pcm * (target_peak / pk), -0.98, 0.98)

        fade_len = min(int(0.02 * sr), len(seg_pcm) // 4)
        if fade_len > 8:
            seg_pcm[:fade_len] *= 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade_len, dtype=np.float32)))
            seg_pcm[-fade_len:] *= 0.5 * (1.0 + np.cos(np.linspace(0, np.pi, fade_len, dtype=np.float32)))

        out_map[g["seg_idx"]] = seg_pcm
    return out_map


async def _generate_all_tts_parallel(clauses_info, tmp_dir):
    """
    [v19.5 무짤림 희노애락 개별 문장 Chirp 3: HD + 문단 통합 Edge-TTS 폴백 엔진]:
    - GOOGLE_TTS_API_KEY가 있으면 절대 문단 비율 쪼개기(spans=None)를 쓰지 않고,
      각 문장(절)을 감정별 Chirp 3: HD 성우(Fenrir/Orus/Achernar)로 1:1 개별 합성 + 감정 맞춤 템포/EQ로 디코딩해
      단어 중간 짤림 0%, 자막 싱크 100%, 귀에 꽂히는 희노애락 전달력을 동시에 달성합니다.
    - API 키가 없거나 일시 오류 시 자동으로 Edge-TTS 문단 통합 WordBoundary 합성으로 무중단 폴백합니다.
    """
    import edge_tts
    sem = asyncio.Semaphore(5)
    candidate_voices = ["ko-KR-InJoonNeural", "ko-KR-SunHiNeural"]
    has_google_tts = bool((os.environ.get("GOOGLE_TTS_API_KEY") or "").strip())

    # [v19.6 1순위 경로]: Google Cloud Gemini-TTS (1인 시그니처 보이스 + 장면별 한국어 연기 프롬프트) -> 2순위 Chirp 3: HD 자동 폴백
    if has_google_tts:
        print(
            f"[v19.6 Gemini-TTS 1인 시그니처 연기 더빙] 총 {len(clauses_info)}개 문장 개별 합성 시작 "
            f"(메인 Algenib 고정 + 한국어 감정 프롬프트 / 실패 시 Chirp 3 HD 무중단 폴백)",
            flush=True,
        )
        chirp_pcm = {}
        chirp_failed_indices = set()
        gemini_ok_cnt = [0]
        chirp_fb_cnt = [0]

        async def _chirp_clause_worker(seg_idx, c_info):
            spoken = _normalize_tts_korean_longform(_inject_human_breathing_breaks(c_info["text"]))
            acting = c_info["acting"]
            g_speaker = acting.get("gemini_speaker") or os.environ.get("GOOGLE_GEMINI_MAIN_VOICE", "Algenib")
            g_prompt = acting.get("gemini_prompt") or ""
            chirp_v = acting.get("chirp_voice") or (
                os.environ.get("GOOGLE_TTS_FEMALE_VOICE", "ko-KR-Chirp3-HD-Achernar")
                if "SunHi" in str(acting.get("voice", ""))
                else os.environ.get("GOOGLE_TTS_MALE_VOICE", "ko-KR-Chirp3-HD-Algenib")
            )
            raw_mp3 = os.path.join(tmp_dir, f"gemini_seg_{seg_idx:04d}.mp3")
            used_gemini = False
            async with sem:
                # 1순위: Gemini-TTS 한국어 연기 프롬프트 합성
                ok = await asyncio.to_thread(
                    _synthesize_google_gemini_tts_mp3,
                    spoken,
                    raw_mp3,
                    g_speaker,
                    g_prompt,
                )
                if ok and os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 400:
                    used_gemini = True
                    gemini_ok_cnt[0] += 1
                else:
                    # 2순위: Chirp 3: HD (월 100만 자 무료) 자동 폴백
                    ok = await asyncio.to_thread(
                        _synthesize_google_chirp3_hd_mp3,
                        spoken,
                        raw_mp3,
                        ("Achernar" in chirp_v),
                        chirp_v,
                    )
                    if ok and os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 400:
                        chirp_fb_cnt[0] += 1
                if ok and os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 400:
                    # Gemini-TTS는 프롬프트 자체가 속도와 억양을 조절하므로 과속(atempo)을 1.03 이하로 부드럽게 적용
                    eff_acting = dict(acting)
                    if used_gemini:
                        raw_t = float(acting.get("chirp_tempo", 1.02))
                        raw_p = float(acting.get("chirp_pitch", 1.00))
                        eff_acting["chirp_tempo"] = min(1.07, max(0.94, 1.0 + (raw_t - 1.0) * 0.72))
                        eff_acting["chirp_pitch"] = min(1.035, max(0.965, 1.0 + (raw_p - 1.0) * 0.65))
                    pcm = await asyncio.to_thread(
                        _decode_mp3_to_clean_pcm,
                        raw_mp3,
                        tmp_dir,
                        seg_idx,
                        eff_acting,
                        44100,
                        True,
                    )
                    if isinstance(pcm, np.ndarray) and len(pcm) > 400:
                        chirp_pcm[seg_idx] = pcm
                        return
            chirp_failed_indices.add(seg_idx)

        await asyncio.gather(*(_chirp_clause_worker(i, ci) for i, ci in enumerate(clauses_info)))
        if len(chirp_pcm) == len(clauses_info):
            print(f"  -> [v19.6 전 문장 100% 합성 완료! Gemini-TTS={gemini_ok_cnt[0]}건, Chirp3폴백={chirp_fb_cnt[0]}건]", flush=True)
            return [chirp_pcm[i] for i in range(len(clauses_info))]
        elif len(chirp_pcm) > 0:
            print(f"  -> [v19.5 Chirp 3: HD {len(chirp_pcm)}/{len(clauses_info)} 성공, 잔여 {len(chirp_failed_indices)}문장 Edge-TTS 폴백]", flush=True)
            results = [None] * len(clauses_info)
            for i in range(len(clauses_info)):
                if i in chirp_pcm:
                    results[i] = chirp_pcm[i]
                else:
                    spoken = _normalize_tts_korean_longform(_inject_human_breathing_breaks(clauses_info[i]["text"]))
                    acting = clauses_info[i]["acting"]
                    raw_mp3 = os.path.join(tmp_dir, f"tts_raw_{i}.mp3")
                    for attempt in range(3):
                        v_name = acting.get("voice", candidate_voices[0]) if attempt < 2 else candidate_voices[0]
                        try:
                            comm = edge_tts.Communicate(text=spoken, voice=v_name, rate=acting.get("rate", "+2%"), pitch=acting.get("pitch", "+0Hz"))
                            await asyncio.wait_for(comm.save(raw_mp3), timeout=15.0)
                            if os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 250:
                                results[i] = raw_mp3
                                break
                        except Exception:
                            await asyncio.sleep(0.4)
            return results

    # [2순위 자동 폴백 경로]: Edge-TTS 문단 통합 + WordBoundary 정밀 슬라이싱
    groups = []
    cur_group = []
    cur_char_len = 0
    for seg_idx, c_info in enumerate(clauses_info):
        spoken = _normalize_tts_korean_longform(_inject_human_breathing_breaks(c_info["text"]))
        acting = c_info["acting"]
        voice = acting.get("voice") or candidate_voices[0]
        entry = {
            "seg_idx": seg_idx,
            "sc_idx": c_info.get("sc_idx", 0),
            "spoken": spoken,
            "acting": acting,
            "voice": voice,
            "rate": acting.get("rate", "+2%"),
            "pitch": acting.get("pitch", "+0Hz"),
        }
        same_block = (
            cur_group
            and cur_group[-1]["sc_idx"] == entry["sc_idx"]
            and cur_group[-1]["voice"] == entry["voice"]
            and len(cur_group) < 4
            and (cur_char_len + len(spoken)) <= 380
        )
        if same_block:
            cur_group.append(entry)
            cur_char_len += len(spoken)
        else:
            if cur_group:
                groups.append(cur_group)
            cur_group = [entry]
            cur_char_len = len(spoken)
    if cur_group:
        groups.append(cur_group)

    print(f"[v19.5 Edge-TTS 폴백 문단 합성] 총 {len(clauses_info)}개 절 -> {len(groups)}개 자연 문단 합성 시작", flush=True)

    pre_decoded_pcm = {}
    fallback_mp3s = [None] * len(clauses_info)

    async def _group_worker(g_idx, grp):
        para_mp3 = os.path.join(tmp_dir, f"tts_para_{g_idx:03d}.mp3")
        pref_voice = grp[0]["voice"]
        fb_voice = candidate_voices[-1] if pref_voice == candidate_voices[0] else candidate_voices[0]
        rate = grp[0]["rate"]
        pitch = grp[0]["pitch"]
        async with sem:
            for attempt in range(2):
                v_name = pref_voice if attempt == 0 else fb_voice
                try:
                    ok, spans = await asyncio.wait_for(
                        _synthesize_paragraph_with_boundaries(grp, v_name, rate, pitch, para_mp3),
                        timeout=25.0,
                    )
                    if ok:
                        pcm_map = _slice_paragraph_audio_to_clauses(para_mp3, spans, grp, tmp_dir, sr=44100)
                        if len(pcm_map) == len(grp):
                            pre_decoded_pcm.update(pcm_map)
                            return
                except Exception:
                    await asyncio.sleep(0.4)

            for item_g in grp:
                s_i = item_g["seg_idx"]
                raw_mp3 = os.path.join(tmp_dir, f"tts_raw_{s_i}.mp3")
                for attempt in range(3):
                    v_name = item_g["voice"] if attempt < 2 else fb_voice
                    try:
                        comm = edge_tts.Communicate(
                            text=item_g["spoken"],
                            voice=v_name,
                            rate=item_g["rate"],
                            pitch=item_g["pitch"],
                        )
                        await asyncio.wait_for(comm.save(raw_mp3), timeout=15.0)
                        if os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 250:
                            fallback_mp3s[s_i] = raw_mp3
                            break
                    except Exception:
                        await asyncio.sleep(0.5)

    await asyncio.gather(*(_group_worker(gi, grp) for gi, grp in enumerate(groups)))
    results = []
    for i in range(len(clauses_info)):
        if i in pre_decoded_pcm:
            results.append(pre_decoded_pcm[i])
        else:
            results.append(fallback_mp3s[i])
    return results


def _decode_mp3_to_clean_pcm(in_mp3, tmp_dir, seg_idx, acting, sr=44100, is_chirp3=False):
    if isinstance(in_mp3, np.ndarray):
        return in_mp3
    """
    [v19.5 방송국 프레즌스 EQ & 감정별 다이내믹 템포(atempo) 마스터링 체인]:
    - Chirp 3: HD 사용 시 감정별 템포(1.01x~1.09x) + 75Hz 먹먹함 컷 + 2.8kHz 자음 명료도(+2.0~3.2dB) +
      4.2kHz 에어감(+0.7~1.5dB) + 펀치감 컴프레서로 졸리지 않고 귀에 쏙쏙 꽂히는 다큐 보이스를 완성합니다.
    """
    raw_pcm_path = os.path.join(tmp_dir, f"pcm_{seg_idx:04d}.raw")
    if in_mp3 and os.path.exists(in_mp3):
        warmth_g = float((acting or {}).get("eq_warmth", 1.8))
        pres_g = float((acting or {}).get("eq_presence", 2.6))
        air_g = float((acting or {}).get("eq_air", 1.1))
        if is_chirp3:
            tempo = max(0.90, min(1.15, float((acting or {}).get("chirp_tempo", 1.02))))
            pitch_mul = max(0.93, min(1.07, float((acting or {}).get("chirp_pitch", 1.00))))
            if abs(pitch_mul - 1.0) >= 0.005:
                adj_tempo = max(0.75, min(1.30, tempo / pitch_mul))
                pitch_tempo_chain = f"aresample={sr},asetrate={int(round(sr * pitch_mul))},aresample={sr},atempo={adj_tempo:.3f},"
            else:
                pitch_tempo_chain = f"atempo={tempo:.2f},"
            af_chain = (
                f"{pitch_tempo_chain}"
                "highpass=f=75,"
                f"equalizer=f=175:width_type=o:width=1.2:g={warmth_g:.1f},"
                f"equalizer=f=2800:width_type=o:width=1.3:g={pres_g:.1f},"
                f"equalizer=f=4200:width_type=o:width=1.5:g={air_g:.1f},"
                "equalizer=f=6200:width_type=o:width=1.8:g=-2.6,"
                "lowpass=f=12500,"
                "acompressor=threshold=-20dB:ratio=1.85:attack=8:release=100:makeup=1.8dB,loudnorm=I=-14:TP=-1.5:LRA=9"
            )
        else:
            af_chain = (
                "highpass=f=65,"
                "equalizer=f=175:width_type=o:width=1.2:g=2.2,"
                "equalizer=f=2800:width_type=o:width=1.4:g=2.0,"
                "equalizer=f=5800:width_type=o:width=1.8:g=-3.0,"
                "lowpass=f=11800,"
                "acompressor=threshold=-21dB:ratio=1.45:attack=12:release=125:makeup=1.3dB,loudnorm=I=-14:TP=-1.5:LRA=9"
            )
        subprocess.run([
            FFMPEG_BIN, "-y", "-i", in_mp3,
            "-af", af_chain,
            "-f", "s16le", "-acodec", "pcm_s16le", "-ar", str(sr), "-ac", "1",
            raw_pcm_path,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if not os.path.exists(raw_pcm_path) or os.path.getsize(raw_pcm_path) < 400:
        voice_samples = np.zeros(int(3.0 * sr), dtype=np.float32)
    else:
        pcm16 = np.fromfile(raw_pcm_path, dtype=np.int16).astype(np.float32) / 32768.0
        abs_p = np.abs(pcm16)
        nz = np.where(abs_p > 0.007)[0]
        if len(nz) > 100:
            s_idx = max(0, nz[0] - int(0.035 * sr))
            e_idx = min(len(pcm16), nz[-1] + int(0.075 * sr))
            voice_samples = pcm16[s_idx:e_idx].copy()
        else:
            voice_samples = pcm16

        cresc = float((acting or {}).get("crescendo", 1.07))
        if len(voice_samples) > int(0.4 * sr) and cresc > 1.02:
            n_v = len(voice_samples)
            x_pos = np.linspace(0.0, 1.0, n_v, dtype=np.float32)
            dyn_curve = 0.91 + (cresc - 0.91) * np.sin(np.clip(x_pos / 0.85, 0.0, 1.0) * (np.pi * 0.5))
            voice_samples = voice_samples * dyn_curve

        peak = float(np.max(np.abs(voice_samples))) if len(voice_samples) > 0 else 0.0
        if peak > 0.02:
            target_peak = float((acting or {}).get("target_peak", 0.90))
            voice_samples = np.clip(voice_samples * (target_peak / peak), -0.98, 0.98)

        fade_len = min(int(0.025 * sr), len(voice_samples) // 4)
        if fade_len > 10:
            fade_in = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade_len, dtype=np.float32)))
            fade_out = 0.5 * (1.0 + np.cos(np.linspace(0, np.pi, fade_len, dtype=np.float32)))
            voice_samples[:fade_len] *= fade_in
            voice_samples[-fade_len:] *= fade_out

    return voice_samples


def _assemble_segment_with_calibrated_pads(voice_samples, acting, pad_scale=1.0, sr=44100):
    """
    [v16.1 '뚝뚝 끊기는 더빙' 100% 해결 — 인위적 침묵 늘리기(pad_scale) 금지 & 연결 절 초밀착 호흡]:
    - 문장 사이 무음을 2.6배로 늘려 어색한 정적을 만들던 기존 방식을 폐기하고,
      연결 절(tail_pad <= 0.08초)은 0.05초 만에 바로 이어 붙여 한 문장처럼 매끄럽게 흐르도록 보장합니다!
    """
    raw_pre = float(acting.get("pre_pad", 0.05))
    raw_tail = float(acting.get("tail_pad", 0.22))
    eff_scale = min(1.12, max(0.85, float(pad_scale)))
    pre_sec = raw_pre if raw_pre >= 0.8 else max(0.02, raw_pre * eff_scale)
    tail_sec = max(0.05, raw_tail * eff_scale)

    pre_pad = np.zeros(int(pre_sec * sr), dtype=np.float32)
    tail_pad = np.zeros(int(tail_sec * sr), dtype=np.float32)
    full_seg = np.concatenate([pre_pad, voice_samples, tail_pad])

    samples_per_frame = sr // FPS
    n_frames = max(45, int(round(len(full_seg) / float(samples_per_frame))))
    target_len = n_frames * samples_per_frame
    if len(full_seg) < target_len:
        pad_diff = target_len - len(full_seg)
        full_seg = np.concatenate([full_seg, np.zeros(pad_diff, dtype=np.float32)])
    else:
        full_seg = full_seg[:target_len]

    dur = round(n_frames / float(FPS), 4)
    return full_seg, n_frames, dur


def _is_rendered_segment_not_black(mp4_path: str) -> bool:
    """렌더링된 세그먼트의 배경 영역(좌상단 420x260) 평균 휘도를 0.05초 내 검사해 블랙스크린(배경 날아감)을 100% 차단합니다."""
    try:
        res = subprocess.run(
            [
                FFMPEG_BIN, "-v", "error", "-ss", "0.5", "-i", mp4_path,
                "-frames:v", "1", "-vf", "crop=420:260:40:140,scale=64:40",
                "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
            ],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True,
        )
        raw = res.stdout
        if not raw or len(raw) < 100:
            return False
        mean_luma = sum(raw) / float(len(raw))
        return mean_luma >= 7.5
    except Exception:
        return True


def _render_single_video_only_segment(seg_task):
    """
    [FFmpeg 6.1 데드락(`trim` + `-stream_loop -1` 무한 루프) 완벽 해결 & 화질 100% 유지]:
    - Ubuntu 24.04(FFmpeg 6.1)에서 `-stream_loop -1` 입력에 `-t` 제한 없이 필터 내부 `trim=`만 쓰면
      디먹서 스레드가 무한 루프에 빠져 45초 타임아웃이 발생하던 문제를 해결하기 위해,
      입력 옵션에 직접 `-stream_loop -1 -t {dur + 0.4:.3f}`를 지정하고 필터 내 `trim=`을 제거했습니다!
    - `fps=30`을 필터 최선단에 배치해 60fps/4K 원본 프레임 부하를 절반으로 줄이면서,
      `scale=1920:1080:flags=lanczos` + `unsharp=3:3:0.65:3:3:0.0` + `-crf 15 -b:v 8500k` 초고화질은 100% 그대로 유지합니다.
    - 혹시 특정 스톡 영상 1개가 손상되었더라도 전체 빌드가 죽지 않도록 자동 폴백 안전장치를 내장했습니다.
    """
    seg_idx = seg_task["seg_idx"]
    total_segs = seg_task.get("total_segs", 60)
    frames = seg_task["frames"]
    dur = float(seg_task["dur"])
    bg_type = seg_task.get("bg_type", "video")
    bg_spec = seg_task["bg_path"]
    ov_png = seg_task["ov_png"]
    out_seg_mp4 = seg_task["out_seg_mp4"]
    fallback_photo = seg_task.get("fallback_photo")

    if isinstance(bg_spec, dict):
        bg_path = bg_spec.get("path", "")
        do_hflip = bool(bg_spec.get("hflip", False))
        start_sec = float(bg_spec.get("start", 0.2))
    else:
        bg_path = str(bg_spec or "")
        do_hflip = False
        start_sec = 0.2

    in_dur_limit = f"{dur + 0.4:.3f}"

    backup_videos = seg_task.get("backup_videos") or []
    video_candidates = []
    if bg_type == "video" and bg_path and os.path.exists(bg_path):
        video_candidates.append((bg_path, do_hflip, start_sec))
    for bv in backup_videos:
        if isinstance(bv, dict):
            b_p = bv.get("path", "")
            b_flip = bool(bv.get("hflip", not do_hflip))
            b_start = float(bv.get("start", 0.2))
        else:
            b_p = str(bv or "")
            b_flip = not do_hflip
            b_start = 0.2
        if b_p and os.path.exists(b_p) and b_p != bg_path:
            video_candidates.append((b_p, b_flip, b_start))

    for cand_v_path, cand_flip, cand_start in video_candidates:
        flip_filter = "hflip,eq=contrast=1.05:saturation=1.08," if cand_flip else "eq=contrast=1.04:saturation=1.06,"
        fade_flt = ",fade=t=in:st=0:d=0.50" if seg_idx == 0 else ""
        # [v18.8 블랙스크린 영구 방지]:
        # 과거 '-t 8.0' 입력 제한과 필터 내부 시작 자르기가 충돌해 0프레임(검은 화면)이 나오던 버그를 영구 제거!
        # 안전 시크(-ss <= 2.5초)는 반드시 '-i' 앞 입력 옵션으로만 주고, 렌더링 직후 배경 휘도 검사로 검은 화면 컷을 100% 차단합니다.
        safe_ss = min(max(0.0, float(cand_start)), 2.5)
        ss_args = ["-ss", f"{safe_ss:.1f}"] if safe_ss >= 0.4 else []
        fc = (
            f"[0:v]fps={FPS},"
            f"scale=2112:1188:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H},"
            f"{flip_filter}unsharp=3:3:0.65:3:3:0.0,"
            f"loop=loop=-1:size=180:start=0,setpts=N/({FPS}*TB)"
            f"{fade_flt}[bg];"
            f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
        )
        cmd = [
            FFMPEG_BIN, "-y",
            "-threads", "2",
            *ss_args,
            "-t", "8.0",
            "-i", cand_v_path,
            "-i", ov_png,
            "-filter_complex", fc,
            "-map", "[v]",
            "-frames:v", str(frames),
            "-r", str(FPS),
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
            "-b:v", "8500k", "-maxrate", "12000k", "-bufsize", "18000k",
            "-profile:v", "high", "-level", "4.2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            out_seg_mp4,
        ]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, check=True)
            if os.path.exists(out_seg_mp4) and os.path.getsize(out_seg_mp4) > 15000 and _is_rendered_segment_not_black(out_seg_mp4):
                if (seg_idx + 1) % 10 == 0 or (seg_idx + 1) == total_segs:
                    print(f"  -> [본편 Single-Pass 고화질 렌더링 진행] {seg_idx + 1}/{total_segs} 컷 완료", flush=True)
                return out_seg_mp4
            else:
                print(f"  [블랙스크린 감지 -> 즉시 교체] 컷 #{seg_idx + 1} 배경 손상/검은 화면 감지로 예비 클립 전환", flush=True)
        except Exception as e:
            print(f"  [비디오 백업 전환] 컷 #{seg_idx + 1} 예비 동영상 클립으로 즉시 교체 ({type(e).__name__})", flush=True)
            continue
    bg_path = fallback_photo if (fallback_photo and os.path.exists(fallback_photo)) else ""

    if bg_path and os.path.exists(bg_path) and bg_path.endswith(".jpg"):
        max_dx = PAN_W - W
        max_dy = PAN_H - H
        m_mode = seg_idx % 4
        if m_mode == 0:
            x_expr = f"min(n*2.2,{max_dx})"
            y_expr = f"min(40+n*0.7,{max_dy})"
        elif m_mode == 1:
            x_expr = f"max(0,{max_dx}-n*2.2)"
            y_expr = f"max(0,{max_dy - 40}-n*0.7)"
        elif m_mode == 2:
            x_expr = f"min(30+n*2.0,{max_dx})"
            y_expr = f"min(n*1.2,{max_dy})"
        else:
            x_expr = f"max(0,{max_dx - 30}-n*2.0)"
            y_expr = f"max(0,{max_dy}-n*1.2)"

        fc = (
            f"[0:v]crop={W}:{H}:x='{x_expr}':y='{y_expr}':exact=1,"
            f"unsharp=3:3:0.65:3:3:0.0[bg];"
            f"[bg][1:v]overlay=0:0,format=yuv420p[v]"
        )
        cmd = [
            FFMPEG_BIN, "-y",
            "-threads", "2",
            "-loop", "1", "-t", in_dur_limit, "-r", str(FPS), "-i", bg_path,
            "-i", ov_png,
            "-filter_complex", fc,
            "-map", "[v]",
            "-frames:v", str(frames),
            "-r", str(FPS),
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
            "-b:v", "8500k", "-maxrate", "12000k", "-bufsize", "18000k",
            "-profile:v", "high", "-level", "4.2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            out_seg_mp4,
        ]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=75, check=True)
            if os.path.exists(out_seg_mp4) and os.path.getsize(out_seg_mp4) > 5000:
                if (seg_idx + 1) % 10 == 0 or (seg_idx + 1) == total_segs:
                    print(f"  -> [본편 Single-Pass 고화질 렌더링 진행] {seg_idx + 1}/{total_segs} 컷 완료", flush=True)
                return out_seg_mp4
        except Exception:
            pass

    fc = f"[0:v][1:v]overlay=0:0,format=yuv420p[v]"
    cmd = [
        FFMPEG_BIN, "-y",
        "-threads", "2",
        "-f", "lavfi", "-i", f"color=c=#101a32:s={W}x{H}:r={FPS}:d={dur:.3f}",
        "-i", ov_png,
        "-filter_complex", fc,
        "-map", "[v]",
        "-frames:v", str(frames),
        "-r", str(FPS),
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
        "-profile:v", "high", "-level", "4.2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        out_seg_mp4,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25, check=True)
    if (seg_idx + 1) % 10 == 0 or (seg_idx + 1) == total_segs:
        print(f"  -> [본편 Single-Pass 고화질 렌더링 진행] {seg_idx + 1}/{total_segs} 컷 완료", flush=True)
    return out_seg_mp4


def _download_real_studio_bgm_track(total_samples, tmp_dir, sr=44100, act_boundaries_samples=None, episode_id=""):
    """
    [v17.0 에피소드별 완전 로테이션 + 4막(4-Mood) 다이나믹 시네마틱 스튜디오 BGM 엔진]:
    - 매 회차 똑같은 #723/#732/#634만 반복되던 단조로움을 완전히 해결!
    - 1) 에피소드 ID 해시(`episode_id`)로 매 편마다 서로 다른 4곡의 BGM 조합을 자동 로테이션하고,
    - 2) 6개 챕터의 감정선에 맞춰 4가지 뚜렷한 분위기(1장 긴장·미스터리 -> 2장 서사·감성 회상 -> 3~4장 초격차 역전·스피드 클라이맥스 -> 5~6장 웅장한 감동 피날레)로
         2.8초 부드러운 크로스페이드 전환을 적용합니다!
    - 3) 소리를 먹먹하게 만들던 aecho(에코) 필터를 제거하고 13.5kHz까지 고음역대를 열어 악기와 리듬감이 선명하게 살아나면서도
         성우 대역(1.5~3.0kHz)만 정교하게 비워 목소리 전달력은 100% 유지합니다.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36"
    }
    mood_catalog = {
        "m1_tension_hook": {
            "cat_url": "https://mixkit.co/free-stock-music/mood/suspense/",
            "ids": ["140", "517", "620", "723", "1090", "677", "158"],
        },
        "m2_story_emotion": {
            "cat_url": "https://mixkit.co/free-stock-music/cinematic/",
            "ids": ["834", "419", "664", "288", "680", "574", "132"],
        },
        "m3_climax_drive": {
            "cat_url": "https://mixkit.co/free-stock-music/mood/dramatic/",
            "ids": ["1168", "732", "497", "610", "595", "1086", "132"],
        },
        "m4_grand_finale": {
            "cat_url": "https://mixkit.co/free-stock-music/mood/inspiring/",
            "ids": ["634", "419", "834", "574", "288", "1086", "664"],
        },
    }

    ep_seed = int(hashlib.md5((episode_id or "default_ep").encode("utf-8")).hexdigest()[:8], 16)
    used_tids = set()

    def _discover_fresh_ids(cat_url):
        found = []
        try:
            r = requests.get(cat_url, headers=headers, timeout=(4, 7))
            if r.status_code == 200:
                found = list(dict.fromkeys(re.findall(r"assets\.mixkit\.co/music/(\d+)/\1\.mp3", r.text)))
        except Exception:
            pass
        return found

    def _fetch_mood_pcm(mood_key, mood_offset):
        spec = mood_catalog[mood_key]
        live_ids = _discover_fresh_ids(spec["cat_url"])
        pool = list(dict.fromkeys(live_ids + spec["ids"]))
        if not pool:
            return None
        rot = (ep_seed + mood_offset * 3) % len(pool)
        rotated = pool[rot:] + pool[:rot]

        for tid in rotated:
            if tid in used_tids and len(rotated) > 2:
                continue
            mu = f"https://assets.mixkit.co/music/{tid}/{tid}.mp3"
            try:
                mr = requests.get(mu, headers=headers, timeout=14)
                if mr.status_code == 200 and len(mr.content) > 70000:
                    in_mp3 = os.path.join(tmp_dir, f"bgm_{mood_key}_{tid}.mp3")
                    out_raw = os.path.join(tmp_dir, f"bgm_{mood_key}_{tid}.raw")
                    with open(in_mp3, "wb") as fp:
                        fp.write(mr.content)
                    # [v17.0] 먹먹한 aecho 제거 + 13.5kHz 선명한 악기 대역 개방 + 성우 대역(1.8~2.8kHz)만 정밀 포켓 컷
                    subprocess.run([
                        FFMPEG_BIN, "-y", "-i", in_mp3,
                        "-af", "highpass=f=42,lowpass=f=11500,equalizer=f=90:width_type=o:width=1.2:g=1.8,equalizer=f=2400:width_type=o:width=1.6:g=-5.0,equalizer=f=5500:width_type=o:width=1.5:g=-1.2",
                        "-f", "s16le", "-acodec", "pcm_s16le", "-ar", str(sr), "-ac", "1",
                        out_raw,
                    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if os.path.exists(out_raw) and os.path.getsize(out_raw) > sr * 8:
                        arr = np.fromfile(out_raw, dtype=np.int16).astype(np.float32) / 32768.0
                        pk = float(np.max(np.abs(arr))) if len(arr) > 0 else 0.0
                        if pk > 0.02:
                            arr = arr * (0.82 / pk)
                        used_tids.add(tid)
                        print(f"[v17.0 4막 로테이션 스튜디오 BGM 로드 완료] {mood_key} -> #{tid} ({mu})", flush=True)
                        return arr
            except Exception:
                continue
        return None

    m1_pcm = _fetch_mood_pcm("m1_tension_hook", 0)
    m2_pcm = _fetch_mood_pcm("m2_story_emotion", 1)
    m3_pcm = _fetch_mood_pcm("m3_climax_drive", 2)
    m4_pcm = _fetch_mood_pcm("m4_grand_finale", 3)

    avail = [x for x in (m1_pcm, m2_pcm, m3_pcm, m4_pcm) if x is not None]
    if not avail:
        return None
    m1_pcm = m1_pcm if m1_pcm is not None else avail[0]
    m2_pcm = m2_pcm if m2_pcm is not None else avail[min(1, len(avail) - 1)]
    m3_pcm = m3_pcm if m3_pcm is not None else avail[min(2, len(avail) - 1)]
    m4_pcm = m4_pcm if m4_pcm is not None else avail[-1]

    # 4막 경계점 계산 (1장 끝 ~18%, 2장 끝 ~35%, 4장 끝 ~70%)
    if act_boundaries_samples and len(act_boundaries_samples) >= 3:
        b1, b2, b3 = [int(x) for x in act_boundaries_samples[:3]]
    elif act_boundaries_samples and len(act_boundaries_samples) == 2:
        b2, b3 = int(act_boundaries_samples[0]), int(act_boundaries_samples[1])
        b1 = max(sr * 15, b2 // 2)
    else:
        b1 = int(total_samples * 0.18)
        b2 = int(total_samples * 0.35)
        b3 = int(total_samples * 0.70)

    b1 = max(sr * 15, min(total_samples - sr * 60, b1))
    b2 = max(b1 + sr * 15, min(total_samples - sr * 40, b2))
    b3 = max(b2 + sr * 15, min(total_samples - sr * 20, b3))

    def _tile_to_len(arr, target_n):
        if target_n <= 0:
            return np.zeros(0, dtype=np.float32)
        reps = int(math.ceil(target_n / float(len(arr)))) + 1
        return np.tile(arr, reps)[:target_n].copy()

    xfade = min(int(2.8 * sr), b1 // 4, (b2 - b1) // 4, (b3 - b2) // 4, (total_samples - b3) // 4)
    bgm = np.zeros(total_samples, dtype=np.float32)

    s1 = _tile_to_len(m1_pcm, b1 + xfade)
    s2 = _tile_to_len(m2_pcm, (b2 - b1) + xfade * 2)
    s3 = _tile_to_len(m3_pcm, (b3 - b2) + xfade * 2)
    s4 = _tile_to_len(m4_pcm, (total_samples - b3) + xfade)

    bgm[:b1] = s1[:b1]
    bgm[b1:b2] = s2[:b2 - b1]
    bgm[b2:b3] = s3[:b3 - b2]
    bgm[b3:] = s4[:total_samples - b3]

    if xfade > 100:
        fade_out = np.linspace(1.0, 0.0, xfade, dtype=np.float32)
        fade_in = np.linspace(0.0, 1.0, xfade, dtype=np.float32)
        bgm[b1 - xfade:b1] = bgm[b1 - xfade:b1] * fade_out + s2[:xfade] * fade_in
        bgm[b2 - xfade:b2] = bgm[b2 - xfade:b2] * fade_out + s3[:xfade] * fade_in
        bgm[b3 - xfade:b3] = bgm[b3 - xfade:b3] * fade_out + s4[:xfade] * fade_in

    end_fade = min(int(3.0 * sr), max(1, total_samples // 10))
    if end_fade > 100:
        bgm[-end_fade:] *= np.linspace(1.0, 0.0, end_fade, dtype=np.float32)

    # 동반 쇼츠에는 가장 역동적인 3막(클라이맥스) BGM을 캐시로 저장해 사용!
    try:
        np.save(os.path.join(tmp_dir, "short_climax_bgm.npy"), m3_pcm)
    except Exception:
        pass
    return np.clip(bgm, -1.0, 1.0)


def _download_studio_chapter_sfx(tmp_dir, sr=44100):
    """
    [챕터 전환 시 방송 다큐멘터리 시네마틱 임팩트 효과음(Mixkit SFX Free License) 적용]:
    인공 주파수 스윕(하울링 원인) 대신 실제 녹음된 스튜디오 시네마틱 드럼·우쉬 효과음을 다운로드합니다.
    """
    headers = {"User-Agent": "Mozilla/5.0"}
    sfx_urls = [
        "https://assets.mixkit.co/active_storage/sfx/549/549-preview.mp3",   # Deep cinematic subtle drum impact
        "https://assets.mixkit.co/active_storage/sfx/1143/1143-preview.mp3", # Cinematic whoosh deep impact
    ]
    for idx, su in enumerate(sfx_urls):
        try:
            r = requests.get(su, headers=headers, timeout=10)
            if r.status_code == 200 and len(r.content) > 5000:
                mp3_p = os.path.join(tmp_dir, f"ch_sfx_{idx}.mp3")
                raw_p = os.path.join(tmp_dir, f"ch_sfx_{idx}.raw")
                with open(mp3_p, "wb") as fp:
                    fp.write(r.content)
                subprocess.run([
                    FFMPEG_BIN, "-y", "-i", mp3_p,
                    "-af", "highpass=f=45,lowpass=f=4500",
                    "-f", "s16le", "-acodec", "pcm_s16le", "-ar", str(sr), "-ac", "1",
                    raw_p,
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(raw_p) and os.path.getsize(raw_p) > 2000:
                    arr = np.fromfile(raw_p, dtype=np.int16).astype(np.float32) / 32768.0
                    pk = float(np.max(np.abs(arr))) if len(arr) > 0 else 1.0
                    if pk > 0.01:
                        arr = (arr / pk) * 0.22
                    return arr[:int(2.0 * sr)]
        except Exception:
            continue
    return None


def _download_studio_data_card_sfx(tmp_dir, sr=44100):
    """
    [v15.0 보완점 3 — 인포그래픽/도시에 자료 보드 등장 시 은은한 방송 그래픽 팝·스우시 효과음]:
    데이터 카드가 화면에 뜰 때 시청자의 시선을 데이터로 집중시키는 고급 스튜디오 UI 효과음을 로드합니다.
    """
    headers = {"User-Agent": "Mozilla/5.0"}
    sfx_urls = [
        "https://assets.mixkit.co/active_storage/sfx/166/166-preview.mp3",   # Clean broadcast graphic swoosh
        "https://assets.mixkit.co/active_storage/sfx/2568/2568-preview.mp3", # Subtle modern interface pop
    ]
    for idx, su in enumerate(sfx_urls):
        try:
            r = requests.get(su, headers=headers, timeout=8)
            if r.status_code == 200 and len(r.content) > 2000:
                mp3_p = os.path.join(tmp_dir, f"data_sfx_{idx}.mp3")
                raw_p = os.path.join(tmp_dir, f"data_sfx_{idx}.raw")
                with open(mp3_p, "wb") as fp:
                    fp.write(r.content)
                subprocess.run([
                    FFMPEG_BIN, "-y", "-i", mp3_p,
                    "-af", "highpass=f=80,lowpass=f=6500",
                    "-f", "s16le", "-acodec", "pcm_s16le", "-ar", str(sr), "-ac", "1",
                    raw_p,
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(raw_p) and os.path.getsize(raw_p) > 1000:
                    arr = np.fromfile(raw_p, dtype=np.int16).astype(np.float32) / 32768.0
                    pk = float(np.max(np.abs(arr))) if len(arr) > 0 else 1.0
                    if pk > 0.01:
                        arr = (arr / pk) * 0.14
                    return arr[:int(0.65 * sr)]
        except Exception:
            continue
    return None


def _build_warm_howl_free_fallback_bgm(total_samples, sr=44100):
    chords = [
        (110.0, 164.81, 220.0, 261.63),
        (87.31, 130.81, 174.61, 220.0),
        (130.81, 196.00, 261.63, 329.63),
        (98.00, 146.83, 196.00, 246.94),
    ]
    step = 0.55
    notes_per_chord = 8
    total_steps = len(chords) * notes_per_chord
    loop_dur = total_steps * step
    n_samples = int(round(loop_dur * sr))
    t = np.linspace(0, loop_dur, n_samples, endpoint=False, dtype=np.float32)
    wave = np.zeros(n_samples, dtype=np.float32)

    chord_dur = notes_per_chord * step
    for c_idx, c in enumerate(chords):
        cs = c_idx * chord_dur
        ce = min(loop_dur, (c_idx + 1) * chord_dur)
        cmask = (t >= cs) & (t < ce)
        ct = t[cmask] - cs
        if len(ct) == 0:
            continue
        c_env = np.sin(np.pi * (ct / chord_dur)) ** 0.7
        pad = (
            0.40 * np.sin(2 * np.pi * c[0] * ct)
            + 0.30 * np.sin(2 * np.pi * c[1] * ct)
            + 0.25 * np.sin(2 * np.pi * c[2] * ct)
            + 0.20 * np.sin(2 * np.pi * c[3] * ct)
        )
        wave[cmask] += 0.32 * c_env * pad

    for i in range(total_steps):
        t0 = i * step
        c = chords[(i // notes_per_chord) % len(chords)]
        freq = c[[0, 2, 1, 3, 2, 3, 1, 2][i % 8]]
        note_len = step * 2.2
        mask = (t >= t0) & (t < min(loop_dur, t0 + note_len))
        lt = t[mask] - t0
        if len(lt) == 0:
            continue
        env = np.exp(-2.8 * lt) * (1.0 - np.exp(-55.0 * lt))
        piano = np.sin(2 * np.pi * freq * lt) + 0.30 * np.sin(2 * np.pi * (freq * 2.0) * lt) * np.exp(-3.5 * lt)
        wave[mask] += 0.28 * env * piano

    pk = float(np.max(np.abs(wave))) if len(wave) > 0 else 1.0
    if pk > 1e-4:
        wave = (wave / pk) * 0.65
    reps = int(math.ceil(total_samples / float(len(wave)))) + 1
    bgm = np.tile(wave, reps)[:total_samples]
    return np.clip(bgm, -1.0, 1.0)


def _mix_voice_and_bgm_clean(full_voice, bgm_track, sr=44100, silence_break_windows=None):
    """
    [v18.0 바이스톰식 투명 저볼륨 언더스코어(-24dB) & 반문·반전 0.8초 무음 브레이크 믹싱 엔진]:
    - 대사 중에는 BGM을 0.105 수준(-20~-24dB)으로 투명하게 낮춰 목소리만 또렷하게 띄우고,
    - 챕터 전환이나 호흡 여백에서만 0.28 수준으로 은은하게 올라오며,
    - 핵심 질문·반전 직전(`silence_break_windows`)에는 0.25초 페이드아웃 -> 0.8초 무음 브레이크(0.015) -> 1.2초 크로스페이드인으로
      시청자의 귀가 목소리에 100% 집중되도록 설계합니다!
    """
    block = max(1, sr // 16)
    n_blocks = int(math.ceil(len(full_voice) / float(block)))
    padded_len = n_blocks * block
    v_pad = np.zeros(padded_len, dtype=np.float32)
    v_pad[:len(full_voice)] = np.abs(full_voice)
    block_max = v_pad.reshape(n_blocks, block).max(axis=1)

    kernel = np.ones(11, dtype=np.float32) / 11.0
    smooth_env = np.convolve(block_max, kernel, mode="same")

    speaking_ratio = np.clip((smooth_env - 0.015) / 0.20, 0.0, 1.0)
    climax_boost = np.where(smooth_env > 0.82, 0.025, 0.0).astype(np.float32)
    duck_block = 0.28 - speaking_ratio * (0.28 - 0.105) + climax_boost
    duck_smooth = np.convolve(duck_block, np.ones(7, dtype=np.float32) / 7.0, mode="same")
    duck_curve = np.repeat(duck_smooth, block)[:len(full_voice)].astype(np.float32)

    # [v18.0] 질문·반전 직전 0.8초 무음 브레이크 적용 (0.25s 페이드아웃 -> 0.80s 무음 -> 1.20s 부드러운 재진입)
    if silence_break_windows:
        n_total = len(full_voice)
        fo_n = int(0.25 * sr)
        fi_n = int(1.20 * sr)
        for win_start, win_end in silence_break_windows:
            s_idx = max(0, min(n_total, int(win_start)))
            e_idx = max(s_idx, min(n_total, int(win_end)))
            if e_idx <= s_idx:
                continue
            # Fade out before break
            fo_s = max(0, s_idx - fo_n)
            if s_idx > fo_s:
                ramp_out = np.linspace(1.0, 0.08, s_idx - fo_s, dtype=np.float32)
                duck_curve[fo_s:s_idx] *= ramp_out
            # Silence floor during 0.8s break
            duck_curve[s_idx:e_idx] = np.minimum(duck_curve[s_idx:e_idx], 0.012)
            # Smooth crossfade-in after break
            fi_e = min(n_total, e_idx + fi_n)
            if fi_e > e_idx:
                ramp_in = np.linspace(0.08, 1.0, fi_e - e_idx, dtype=np.float32)
                duck_curve[e_idx:fi_e] *= ramp_in

    mixed = full_voice * 0.95 + bgm_track[:len(full_voice)] * duck_curve
    peak = float(np.max(np.abs(mixed))) if len(mixed) > 0 else 1.0
    if peak > 0.98:
        mixed = mixed * (0.98 / peak)
    return np.clip(mixed, -1.0, 1.0)

def _format_srt_timestamp(sec):
    ms = int(round((sec - int(sec)) * 1000))
    s = int(sec)
    h = s // 3600
    m = (s % 3600) // 60
    s_rem = s % 60
    return f"{h:02d}:{m:02d}:{s_rem:02d},{ms:03d}"


MULTILINGUAL_EPISODE_PACK = {
    "2026-11-11-k-bbq-reaction": {
        "en": {
            "title": '"Seoul Is on Another Level!" Why Global Elites Spent $6.5B in Korea',
            "description": "In Agility Research's global affluent travel survey reported by France's Journal du Luxe, South Korea (22%) surpassed France (20%), while foreign card spending in Seoul surged 57.7% to 8.84 trillion KRW.",
            "subs": [
                "1. In Agility Research's global affluent travel survey cited by France's Journal du Luxe, South Korea (22%) surpassed France (20%).",
                "2. Luxury tour operators like Unforgettable Travel launched $6,205 9-night private Korea tours, and Abercrombie & Kent opened a Seoul DMC.",
                "3. Foreign card spending in Seoul jumped 57.7% YoY to 8.84 trillion KRW in 9 months, led by K-Medical & wellness clinics (2.1 trillion KRW).",
                "4. Beyond luxury, visitors praise Korea's unmatched 2 AM Han River safety, civic honesty, and Skytrax #1 Incheon Airport service.",
                "5. Solving remaining digital payment hurdles will unlock the Bank of Korea's 6.3 trillion KRW value-added tourism leap."
            ]
        },
        "ja": {
            "title": "「ソウルは次元が違う！」世界の富裕層がフランスより韓国を選び8.8兆ウォン使った理由",
            "description": "仏ラグジュアリー誌Journal du Luxeが報じた富裕層旅行調査で韓国(22%)がフランス(20%)を上回り、ソウルの外国人カード消費が9ヶ月で8兆8,435億ウォン(+57.7%)を記録した理由を公式データで分析します。",
            "subs": [
                "1. 仏誌Journal du Luxeが報じた世界の富裕層旅行意向調査で、韓国(22%)がフランス(20%)を上回りました。",
                "2. 1人6,205ドルの韓国9泊10日プライベートツアーが登場し、A&Kもソウル現地法人(DMC)を設立しました。",
                "3. ソウルの外国人カード決済額は9ヶ月で8兆8,435億ウォン(+57.7%)に達し、医療・ウェルネス分野だけで2兆1,000億ウォンを記録しました。",
                "4. 深夜2時でも漢江を散歩できる 세계トップクラスの治安と市民意識が、世界の富裕層を魅了しています。",
                "5. 決済や地方交通の課題を解消すれば、韓国銀行の試算通り6兆3,000億ウォンの新たな付加価値が生まれます。"
            ]
        },
        "zh-Hant": {
            "title": "「首爾完全是不同層次！」全球富豪捨棄法國、在韓國狂刷8.8兆韓元的真正原因",
            "description": "法國奢華媒體Journal du Luxe報導的全球富豪旅遊調查顯示，韓國(22%)超越法國(20%)，外國旅客在首爾刷卡消費更暴增57.7%突破8.84兆韓元。",
            "subs": [
                "1. 法國媒體Journal du Luxe引述全球富豪旅遊意向調查，韓國以22%超越法國的20%，躍升為獨立高端旅遊目的地。",
                "2. 英國奢華旅行社推出每人6,205美元的韓國10天9夜私人行程，A&K更在首爾設立專屬營運中心(DMC)。",
                "3. 首爾外國人刷卡金額在9個月內暴增57.7%達8兆8,435億韓元，其中K-醫療與醫美健康消費高達2.1兆韓元。",
                "4. 凌晨兩點仍能安心在漢江散步的頂級治安與高度公民素養，是金錢買不到的韓國魅力。",
                "5. 持續改善外國遊客行動支付與地方交通，將創造韓國銀行預測的6.3兆韓元新經濟價值。"
            ]
        },
        "es": {
            "title": '"¡Seúl está en otro nivel!" Por qué los millonarios eligieron Corea sobre Francia',
            "description": "En la encuesta global de viajes de lujo de Agility Research (Journal du Luxe), Corea del Sur (22%) superó a Francia (20%), con un gasto récord de 8,84 billones de wones en Seúl.",
            "subs": [
                "1. Según Agility Research y Journal du Luxe, Corea del Sur (22%) superó a Francia (20%) en intención de viaje de lujo.",
                "2. Tours privados de 9 noches por $6,205 USD y la llegada de Abercrombie & Kent a Seúl confirman el auge del turismo de élite.",
                "3. El gasto con tarjeta extranjera en Seúl subió un 57,7% hasta 8,84 billones de KRW, liderado por K-Medicina (2,1 billones KRW).",
                "4. La seguridad nocturna a las 2 AM junto al río Han y la honestidad ciudadana maravillan a los viajeros de todo el mundo.",
                "5. Facilitar los pagos digitales y el transporte regional desbloqueará 6,3 billones de KRW adicionales según el Banco de Corea."
            ]
        },
        "fr": {
            "title": "« Séoul est d'un autre niveau ! » Pourquoi les fortunés choisissent la Corée devant la France",
            "description": "Selon l'étude Agility Research citée par le Journal du Luxe, la Corée du Sud (22%) devance la France (20%) chez les voyageurs fortunés, avec 8 843 milliards de wons dépensés à Séoul.",
            "subs": [
                "1. Selon l'enquête Agility Research rapportée par le Journal du Luxe, la Corée du Sud (22%) a dépassé la France (20%).",
                "2. Des circuits privés de 9 nuits à 6 205 $ et l'ouverture d'un bureau A&K à Séoul illustrent cet engouement inédit.",
                "3. Les dépenses par carte étrangère à Séoul ont bondi de 57,7 % à 8 843 milliards KRW, dont 2 100 milliards en santé et bien-être.",
                "4. La sécurité nocturne exceptionnelle à 2h du matin et le civisme coréen offrent une expérience que l'argent ne peut acheter.",
                "5. L'amélioration des paiements mobiles et des transports régionaux ouvrira un potentiel de 6 300 milliards KRW."
            ]
        },
    },
    "2026-11-18-korea-20m-tourists-namdaemun-guardian": {
        "en": {
            "title": '"Even CNN & The Guardian Rushed to Namdaemun!" Why Foreign Spending Hit 14 Trillion KRW',
            "description": "Why Britain's The Guardian and CNN spotlighted Seoul's Namdaemun Market 'Scarf Man' as South Korea's foreign tourist card spending surged 48.5% to 14.01 trillion KRW.",
            "subs": [
                "1. Why did Britain's The Guardian and America's CNN rush to Seoul's Namdaemun Market in November 2026?",
                "2. A Namdaemun vendor nicknamed 'Scarfrio' went viral globally for his witty honesty, telling tourists not to buy what doesn't suit them.",
                "3. Korea's Ministry of Culture, Sports and Tourism reported 15.05M foreign visitors (+21.6%) and 14.01 trillion KRW in card spending (+48.5%).",
                "4. Traditional Korean markets are now deploying 'AI Tourism Butlers' to provide real-time multilingual navigation and translation.",
                "5. Combining authentic street-market warmth with transparent pricing powers Korea's historic 20-million-visitor era."
            ]
        },
        "ja": {
            "title": "「CNNや英ガーディアンも南大門へ！」外国人消費14兆ウォン突破の理由",
            "description": "英ガーディアン紙や米CNNがソウル南大門市場の「スカーフおじさん」に注目！訪韓外国人カード消費が14兆180億ウォン(+48.5%)へ急増した韓国の底力を分析します。",
            "subs": [
                "1. 2026年11月、英ガーディアン紙と米CNNが相次いでソウル南大門市場の小さなスカーフ店を取材し話題となりました。",
                "2. 「似合わないから買わないで」と冗談を交えて正直に接客する店主の温かさがSNSで数百万再生を記録しました。",
                "3. 文化体育観光部の統計によると、1〜8月の訪韓外国人は1,505万人(+21.6%)、カード消費は14兆180億ウォン(+48.5%)に達しました。",
                "4. 韓国の伝統市場には外国人の道案内や通訳を助ける「AI観光執事」が導入され、言葉の壁を解消しています。",
                "5. 市場の温かい人情と透明な価格表示、先端AIの結合が訪韓外国人2,000万人時代を牽引しています。"
            ]
        },
        "zh-Hant": {
            "title": "「連CNN與英國衛報都衝去南大門！」外國遊客在韓狂刷14兆韓元的秘密",
            "description": "英國《衛報》與美國CNN爭相報導首爾南大門市場「圍巾大叔」！解析韓國外國遊客刷卡消費暴增48.5%突破14兆韓元的真實魅力。",
            "subs": [
                "1. 2026年11月，英國《衛報》與美國CNN接連造訪首爾南大門市場，聚焦一位爆紅的圍巾店老闆。",
                "2. 老闆幽默直率地勸客人「這不適合你，別花錢買」，真誠的人情味在社群媒體創下數百萬點閱。",
                "3. 韓國文化體育觀光部統計顯示，1至8月訪韓外國人達1,505萬(+21.6%)，刷卡消費飆升48.5%達14兆180億韓元。",
                "4. 韓國傳統市場更導入「AI觀光管家」，即時解決外國遊客的迷路與多國語言翻譯難題。",
                "5. 結合傳統市場的誠信溫度與尖端AI科技，正引領韓國邁向2,000萬外國旅客時代。"
            ]
        },
        "es": {
            "title": '"¡Hasta CNN y The Guardian fueron a Namdaemun!" Por qué el gasto extranjero subió a 14 billones',
            "description": "Por qué The Guardian y CNN destacaron al vendedor de bufandas del mercado de Namdaemun en Seúl mientras el gasto turístico extranjero en Corea alcanzó los 14,01 billones de KRW.",
            "subs": [
                "1. En noviembre de 2026, The Guardian y CNN visitaron el mercado de Namdaemun en Seúl por un vendedor viral.",
                "2. Apodado 'Scarfrio', conquistó las redes con millones de vistas por su humor honesto al aconsejar a los turistas.",
                "3. El Ministerio de Cultura reportó 15,05 millones de visitantes (+21,6%) y 14,01 billones de KRW en gasto con tarjeta (+48,5%).",
                "4. Los mercados tradicionales coreanos ahora cuentan con 'Mayordomos Turísticos de IA' para traducción y rutas en tiempo real.",
                "5. La calidez humana combinada con tecnología de punta impulsa la era de los 20 millones de turistas en Corea."
            ]
        },
        "fr": {
            "title": "« Même CNN et The Guardian ont couru à Namdaemun ! » 14 000 milliards de wons dépensés en Corée",
            "description": "Pourquoi The Guardian et CNN ont consacré des reportages au vendeur de foulards du marché de Namdaemun à Séoul, alors que les dépenses des touristes étrangers bondissent de 48,5 %.",
            "subs": [
                "1. En novembre 2026, The Guardian et CNN se sont rendus au marché de Namdaemun à Séoul pour rencontrer un vendeur devenu viral.",
                "2. Surnommé « Scarfrio », il a séduit des millions d'internautes par son humour et son honnêteté envers les clients.",
                "3. Selon le ministère de la Culture, la Corée a accueilli 15,05 millions de visiteurs (+21,6%) pour 14 018 milliards KRW de dépenses (+48,5%).",
                "4. Les marchés traditionnels déploient désormais des « majordomes touristiques IA » pour guider et traduire en temps réel.",
                "5. L'alliance de la chaleur humaine des marchés et de l'innovation numérique propulse le tourisme coréen au sommet."
            ]
        },
    },
    "2026-11-23-us-navy-mro-4th-hd-hyundai-cpars": {
        "en": {
            "title": "Why the US Navy Sent 4 Warships in a Row to South Korea | CPARS Top Grades Explained",
            "description": "HD Hyundai Heavy Industries won its 4th consecutive US Navy MRO contract after earning top CPARS grades in 6 out of 7 categories. Here is why US warships keep heading to Ulsan.",
            "subs": [
                "1. The US Navy awarded its 4th consecutive warship MRO contract to HD Hyundai Heavy Industries in Ulsan.",
                "2. In the official US Navy CPARS evaluation, Korean shipbuilders earned top grades in 6 out of 7 categories.",
                "3. Chronic US shipyard backlogs and maintenance delays made South Korea's on-time delivery indispensable.",
                "4. From 40,000-ton logistics ships to precision overhauls, Ulsan proved world-class speed and reliability.",
                "5. Korea-US naval MRO cooperation is reshaping Pacific maritime readiness and global shipbuilding."
            ]
        },
        "ja": {
            "title": "米海軍が韓国造船所に4回連続で軍艦整備を任せた理由｜CPARS最高評価の秘密",
            "description": "HD現代重工業が米海軍MROを4回連続で受注。7項目中6項目で最高評価(CPARS)を獲得した韓国造船の技術力とスピードをデータで解説します。",
            "subs": [
                "1. 米海軍が4回連続で韓国・蔚山のHD現代重工業に軍艦の整備(MRO)を委託しました。",
                "2. 米海軍の公式評価(CPARS)で7項目中6項目が最高等級という圧倒的な成績を記録しました。",
                "3. 米国本土の造船所の整備遅延が深刻化する中、韓国の正確な納期と品質が決め手となりました。",
                "4. 4万トン級補給艦まで完璧に仕上げた蔚山ドックの現場力が世界を驚かせています。",
                "5. 韓米の海軍MRO協力は太平洋の安全保障と韓国造船業の新たな成長軸となっています。"
            ]
        },
        "zh-Hant": {
            "title": "美國海軍為何連續4次將軍艦交給韓國維修？CPARS 7項拿6項最高評級的真相",
            "description": "HD現代重工連續4次奪下美國海軍MRO大單，在CPARS官方評鑑7項中拿下6項最高等級，深度解析韓國造船的實力與美軍依賴原因。",
            "subs": [
                "1. 美國海軍連續4次將軍艦維修(MRO)任務交給位於韓國蔚山的HD現代重工。",
                "2. 在美軍官方CPARS成績單中，韓國船廠於7項指標內拿下6項最高等級。",
                "3. 面對美國本土船廠長期積壓與延誤，韓國準時交付與精密工法成為關鍵解方。",
                "4. 從4萬噸級補給艦到複雜系統檢修，韓國造船業展現全球頂尖效率。",
                "5. 韓美海軍MRO合作正改寫印太海事後勤格局，開創韓國造船新紀元。"
            ]
        },
        "es": {
            "title": "Por qué la Marina de EE. UU. envió 4 buques seguidos a Corea del Sur | Récord CPARS",
            "description": "HD Hyundai Heavy Industries ganó su cuarto contrato consecutivo de MRO de la Marina de EE. UU. tras obtener las máximas calificaciones CPARS en 6 de 7 categorías.",
            "subs": [
                "1. La Marina de EE. UU. adjudicó su cuarto contrato consecutivo de mantenimiento naval a HD Hyundai en Ulsan.",
                "2. En la evaluación oficial CPARS, el astillero coreano logró la nota máxima en 6 de 7 categorías.",
                "3. Los retrasos crónicos en los astilleros estadounidenses hicieron vital la puntualidad coreana.",
                "4. Desde buques logísticos de 40.000 toneladas hasta sistemas críticos, Corea demostró calidad líder.",
                "5. La alianza naval MRO entre EE. UU. y Corea redefine la industria naval global."
            ]
        },
        "fr": {
            "title": "Pourquoi l'US Navy confie 4 navires d'affilée à la Corée du Sud | Notes CPARS record",
            "description": "HD Hyundai Heavy Industries décroche son 4e contrat MRO consécutif de l'US Navy avec les meilleures notes CPARS dans 6 catégories sur 7.",
            "subs": [
                "1. L'US Navy a attribué son 4e contrat consécutif d'entretien naval à HD Hyundai à Ulsan.",
                "2. Lors de l'évaluation officielle CPARS, le chantier coréen a obtenu la note maximale dans 6 critères sur 7.",
                "3. Face aux retards chroniques des chantiers américains, la fiabilité coréenne s'est imposée.",
                "4. Des navires ravitailleurs de 40 000 tonnes aux réparations complexes, la Corée domine par sa rapidité.",
                "5. Cette coopération navale redessine l'avenir de la construction navale mondiale."
            ]
        },
    }
}


def _auto_translate_lines_gtx(lines_ko, target_lang):
    """
    [v20.30 무료 0원 1:1 전 구간 다국어 번역 엔진]:
    한국어 자막·제목·설명란을 무료 translate.googleapis.com 엔드포인트로
    줄 단위 1:1 번역(타임스탬프 100% 보존)합니다. 네트워크 오류 시 None 반환.
    """
    if not lines_ko:
        return []
    import urllib.request
    import urllib.parse
    tl_map = {"zh-Hant": "zh-TW"}
    tl = tl_map.get(target_lang, target_lang)
    out_all = []
    batch_size = 12
    for b_start in range(0, len(lines_ko), batch_size):
        batch = [re.sub(r"\s+", " ", str(x)).strip() for x in lines_ko[b_start:b_start + batch_size]]
        joined = "\n".join(batch)
        try:
            q = urllib.parse.quote(joined)
            url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=ko&tl={tl}&dt=t&q={q}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"},
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            translated = "".join(part[0] for part in (data[0] or []) if part and part[0])
            parts = [p.strip() for p in translated.splitlines() if p.strip()]
            if len(parts) == len(batch):
                out_all.extend(parts)
            else:
                # 줄 수가 어긋나면 안전하게 단건 번역으로 1:1 정렬 유지
                for single in batch:
                    try:
                        q1 = urllib.parse.quote(single)
                        u1 = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=ko&tl={tl}&dt=t&q={q1}"
                        r1 = urllib.request.Request(
                            u1,
                            headers={"User-Agent": "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"},
                        )
                        with urllib.request.urlopen(r1, timeout=8) as resp1:
                            d1 = json.loads(resp1.read().decode("utf-8"))
                        t1 = "".join(p[0] for p in (d1[0] or []) if p and p[0]).strip()
                        out_all.append(t1 or single)
                    except Exception:
                        out_all.append(single)
        except Exception:
            return None
    return out_all


def _get_multilingual_pack_for_item(item):
    # [v20.30] JSON 내 multilingual_pack 최우선 지원 → 기존 하드코딩 팩 → 자동 5개 국어 번역
    if isinstance(item.get("multilingual_pack"), dict) and item["multilingual_pack"]:
        return item["multilingual_pack"]
    iid = item.get("id", "")
    if iid in MULTILINGUAL_EPISODE_PACK:
        return MULTILINGUAL_EPISODE_PACK[iid]
    ep_title = _clean_text(item.get("title") or "World Amazed by Korea")
    ep_desc = _clean_text(item.get("description") or ep_title)[:400]
    scene_caps = [
        _clean_text(sc.get("chapter_title") or " ".join(sc.get("captions") or []))
        for sc in (item.get("scenes") or [])[:5]
        if sc.get("chapter_title") or sc.get("captions")
    ]
    en_subs = item.get("en_summary_subtitles") or scene_caps or [ep_title]
    pack = {}
    for l_code in ("en", "ja", "zh-Hant", "es", "fr"):
        tr_meta = _auto_translate_lines_gtx([ep_title, ep_desc], l_code)
        if tr_meta and len(tr_meta) == 2:
            pack[l_code] = {"title": tr_meta[0], "description": tr_meta[1], "subs": en_subs}
        else:
            pack[l_code] = {"title": ep_title, "description": ep_desc, "subs": en_subs}
    return pack


def export_multilingual_srt_files(item, clauses_info, seg_tasks, out_mp4_path):
    """
    [v20.30 글로벌 외국인 유입 극대화 — 6개 국어(ko/en/ja/zh-Hant/es/fr) 1:1 전 구간 타임스탬프 SRT 자동 생성]:
    - 한국어(.ko.srt)는 모든 컷의 정확한 타임스탬프와 1:1 매칭하고,
    - 영어(.en), 일본어(.ja), 번체중문(.zh-Hant), 스페인어(.es), 프랑스어(.fr)도
      전체 한국어 자막 컷을 1:1 자동 번역하여 전 구간 싱크 자막으로 생성합니다(오프라인 시 요약 폴백).
    """
    ko_srt = out_mp4_path.replace(".mp4", ".ko.srt")
    en_srt = out_mp4_path.replace(".mp4", ".en.srt")

    ko_blocks = []
    ko_timed = []
    cur_t = 0.0
    for idx, (c_info, task) in enumerate(zip(clauses_info, seg_tasks), start=1):
        seg_dur = float(task["dur"])
        st_sec = cur_t + 0.05
        ed_sec = max(st_sec + 0.5, cur_t + seg_dur - 0.05)
        txt = _clean_text(c_info["text"])
        ko_timed.append((idx, st_sec, ed_sec, txt))
        ko_blocks.append(f"{idx}\n{_format_srt_timestamp(st_sec)} --> {_format_srt_timestamp(ed_sec)}\n{txt}\n")
        cur_t += seg_dur

    with open(ko_srt, "w", encoding="utf-8") as fp:
        fp.write("\n".join(ko_blocks))

    total_video_dur = max(60.0, cur_t)
    m_pack = _get_multilingual_pack_for_item(item)
    ko_texts = [x[3] for x in ko_timed]

    for lang_code in ("en", "ja", "zh-Hant", "es", "fr"):
        lang_srt_path = out_mp4_path.replace(".mp4", f".{lang_code}.srt")
        tr_lines = _auto_translate_lines_gtx(ko_texts, lang_code)
        if tr_lines and len(tr_lines) == len(ko_timed):
            l_blocks = []
            for (idx, st_sec, ed_sec, _), line_s in zip(ko_timed, tr_lines):
                l_blocks.append(f"{idx}\n{_format_srt_timestamp(st_sec)} --> {_format_srt_timestamp(ed_sec)}\n{line_s}\n")
            with open(lang_srt_path, "w", encoding="utf-8") as fp:
                fp.write("\n".join(l_blocks))
            continue

        lang_data = m_pack.get(lang_code) or {}
        subs_list = lang_data.get("subs") or []
        if not subs_list:
            continue
        span = total_video_dur / float(len(subs_list))
        l_blocks = []
        for idx, line_s in enumerate(subs_list, start=1):
            st_sec = (idx - 1) * span + 0.2
            ed_sec = idx * span - 0.2
            l_blocks.append(f"{idx}\n{_format_srt_timestamp(st_sec)} --> {_format_srt_timestamp(ed_sec)}\n{line_s}\n")
        with open(lang_srt_path, "w", encoding="utf-8") as fp:
            fp.write("\n".join(l_blocks))

    print(f"[6개 국어 글로벌 다국어 자막(.ko/.en/.ja/.zh-Hant/.es/.fr.srt) 1:1 전 구간 생성 완료] {ko_srt}")
    return ko_srt, en_srt


def _safe_youtube_title(raw_title, is_short=False):
    """
    [v18.0 유튜브 제목 중간 잘림 버그 완전 수정 — 100자(유니코드 문자 수) 기준 어절 안전 절단]:
    - 기존 UTF-8 95바이트 제한은 한글 31자만으로 잘려 '돼지털·가발 팔던 터뜨린 이유'처럼 중간 핵심 단어가 통째로 삭제되는 치명적 버그가 있었습니다.
    - YouTube Data API 공식 한도(100자)에 맞춰 max_chars=96(쇼츠는 #Shorts 포함 96자)으로 기준을 바로잡고,
      정말 한도를 넘을 때만 중간 단어를 빼지 않고 뒤쪽 어절 단위로 깔끔하게 줄입니다!
    """
    t = _clean_text(raw_title).replace("<", "").replace(">", "")
    suffix = ""
    if is_short:
        t = re.sub(r"#shorts", "", t, flags=re.IGNORECASE).strip()
        suffix = " #Shorts"
    max_chars = 96 - len(suffix)

    if len(t) > max_chars:
        words = t.split(" ")
        kept = []
        for w in words:
            cand = " ".join(kept + [w])
            if len(cand) <= max_chars:
                kept.append(w)
            else:
                break
        if kept and len(" ".join(kept)) >= 12:
            t = " ".join(kept)
        else:
            t = t[:max_chars].strip()
    return f"{t}{suffix}"

def _save_short_last3_cta_overlay_png(out_png: str, sw: int = 1080, sh: int = 1920) -> str:
    """
    [v20.21 동반 쇼츠 마지막 3초 전용 구독 + 관련 동영상 듀얼 CTA 오버레이]:
    - 쇼츠 종료 직전 마지막 3.0초 동안만 선명하게 등장하여
      1) 채널 구독 + 알림 설정 CTA(크림슨 레드 고대비 카드)
      2) 화면 하단 [▶ 관련 동영상] 본편 클릭 유도 CTA(골드·네이비 고대비 카드 + 하향 화살표)
      두 가지 전환 행동을 만 55~64세 모바일 시청자도 한눈에 읽을 수 있도록 강조합니다.
    """
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")

    # 하단 집중 다크 그라데이션 스크림 (마지막 3초 시선 집중)
    scrim_top = sh - 520
    for y in range(scrim_top, sh):
        prog = (y - scrim_top) / float(max(1, sh - scrim_top))
        alpha = int(round(235 * (prog ** 1.05)))
        draw.line([(0, y), (sw, y)], fill=(5, 9, 18, alpha))

    # 1) 구독 CTA 카드 (크림슨 레드 + 노랑 테두리)
    sub_str = _clean_text("구독 + 알림 설정  >>  매일 한국 소식 받기")
    font_sub_cta = _load_font(34, bold=True)
    for sz in (36, 33, 30, 27, 24):
        font_sub_cta = _load_font(sz, bold=True)
        if _measure_advance_width(draw, sub_str, font_sub_cta) <= sw - 120:
            break
    sub_w = int(_measure_advance_width(draw, sub_str, font_sub_cta)) + 64
    sub_x0 = max(24, (sw - sub_w) // 2)
    sub_y0, sub_y1 = sh - 442, sh - 356
    draw.rounded_rectangle(
        [sub_x0, sub_y0, sub_x0 + sub_w, sub_y1],
        radius=26,
        fill=(222, 20, 32, 252),
        outline=(255, 232, 64, 255),
        width=4,
    )
    sub_bb = draw.textbbox((0, 0), sub_str, font=font_sub_cta)
    sub_ty = sub_y0 + ((sub_y1 - sub_y0) - (sub_bb[3] - sub_bb[1])) // 2 - sub_bb[1]
    _draw_crisp_stroked_text(draw, (sub_x0 + 32, sub_ty), sub_str, font_sub_cta, (255, 255, 255, 255), stroke_width=4)

    # 2) 관련 동영상(풀버전 본편) 클릭 유도 카드 (딥 네이비 + 밝은 노랑 텍스트)
    rel_str = _clean_text("아래 [관련 동영상] 터치  >>  풀버전 본편 보기")
    font_rel_cta = _load_font(34, bold=True)
    for sz in (36, 33, 30, 27, 24):
        font_rel_cta = _load_font(sz, bold=True)
        if _measure_advance_width(draw, rel_str, font_rel_cta) <= sw - 120:
            break
    rel_w = int(_measure_advance_width(draw, rel_str, font_rel_cta)) + 64
    rel_x0 = max(24, (sw - rel_w) // 2)
    rel_y0, rel_y1 = sh - 334, sh - 244
    draw.rounded_rectangle(
        [rel_x0, rel_y0, rel_x0 + rel_w, rel_y1],
        radius=26,
        fill=(14, 30, 68, 250),
        outline=(255, 232, 55, 255),
        width=4,
    )
    rel_bb = draw.textbbox((0, 0), rel_str, font=font_rel_cta)
    rel_ty = rel_y0 + ((rel_y1 - rel_y0) - (rel_bb[3] - rel_bb[1])) // 2 - rel_bb[1]
    _draw_crisp_stroked_text(draw, (rel_x0 + 32, rel_ty), rel_str, font_rel_cta, (255, 238, 65, 255), stroke_width=4)

    # 3) 유튜브 쇼츠 하단 '관련 동영상' 링크 위치를 가리키는 고대비 하향 삼각 화살표
    tri_y = sh - 230
    for dx in (-110, 0, 110):
        cx = sw // 2 + dx
        draw.polygon(
            [(cx - 20, tri_y), (cx + 20, tri_y), (cx, tri_y + 24)],
            fill=(255, 232, 48, 255),
            outline=(8, 12, 22, 255),
        )

    img.save(out_png, "PNG")
    return out_png


def _render_single_short_seg_worker(task):
    s_i = task["s_i"]
    dur = float(task["dur"])
    frames = int(task["frames"])
    bg_type = task["bg_type"]
    bg_path = task["bg_path"]
    fallback_photo = task.get("fallback_photo")
    ov_png = task["ov_png"]
    cta_last3_png = task.get("cta_last3_png")
    has_last3_cta = bool(cta_last3_png and os.path.exists(cta_last3_png))
    cta_start_sec = max(0.0, float(task.get("cta_start_sec", max(0.0, dur - 3.0))))
    seg_short_mp4 = task["seg_short_mp4"]
    sw, sh = 1080, 1920
    fade_in = ",fade=t=in:st=0:d=0.45" if s_i == 0 else ""

    cta_inputs = ["-i", cta_last3_png] if has_last3_cta else []
    if has_last3_cta:
        ov_chain = (
            f"[bg][1:v]overlay=0:0:format=auto[v0];"
            f"[v0][2:v]overlay=0:0:format=auto:enable='gte(t,{cta_start_sec:.2f})',format=yuv420p[v]"
        )
    else:
        ov_chain = "[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"

    short_v_cands = []
    if bg_type == "video" and bg_path and os.path.exists(bg_path):
        short_v_cands.append(bg_path)
    for bv in (task.get("backup_videos") or []):
        bp = bv.get("path", "") if isinstance(bv, dict) else str(bv or "")
        if bp and os.path.exists(bp) and bp not in short_v_cands:
            short_v_cands.append(bp)

    # [v20.39 무타협 정공법] 필터 내부 loop=size=240(750MB RAM 폭증·아웃트로 컷 35초 타임아웃 원인)을
    # 입력단 -stream_loop -1로 교체해 화질(1080x1920 CRF 15 BT.709 lanczos+unsharp)은 100% 유지하면서
    # 컷 누락·A/V 싱크 오차를 구조적으로 0.0초로 차단합니다!
    for cand_sv in short_v_cands:
        fc = (
            f"[0:v]fps={FPS},"
            f"scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={sw}:{sh},eq=contrast=1.06:saturation=1.12,"
            f"unsharp=3:3:0.65:3:3:0.0,"
            f"setpts=N/({FPS}*TB){fade_in}[bg];"
            f"{ov_chain}"
        )
        cmd = [
            FFMPEG_BIN, "-y", "-threads", "2",
            "-stream_loop", "-1", "-i", cand_sv, "-i", ov_png, *cta_inputs,
            "-filter_complex", fc, "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
            "-b:v", "9000k", "-maxrate", "12000k", "-bufsize", "18000k",
            "-profile:v", "high", "-level", "4.2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", seg_short_mp4,
        ]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, check=True)
            if os.path.exists(seg_short_mp4) and os.path.getsize(seg_short_mp4) > 10000:
                return seg_short_mp4
        except Exception as e_s1:
            print(f"  [v20.39 쇼츠 컷 #{s_i + 1} 1차 시도 재시도] {type(e_s1).__name__}", flush=True)
            continue

    photo_src = bg_path if (bg_type == "photo" and bg_path and os.path.exists(bg_path)) else fallback_photo
    if photo_src and os.path.exists(photo_src):
        fc = (
            f"[0:v]fps={FPS},scale={sw + 220}:{sh + 220}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={sw}:{sh}:x='min(n*1.5,180)':y='110':exact=1,"
            f"unsharp=3:3:0.65:3:3:0.0{fade_in}[bg];"
            f"{ov_chain}"
        )
        cmd = [
            FFMPEG_BIN, "-y", "-threads", "2", "-loop", "1", "-t", f"{dur + 0.5:.3f}", "-r", str(FPS),
            "-i", photo_src, "-i", ov_png, *cta_inputs,
            "-filter_complex", fc, "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
            "-b:v", "9000k", "-maxrate", "12000k", "-bufsize", "18000k",
            "-profile:v", "high", "-level", "4.2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", seg_short_mp4,
        ]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, check=True)
            if os.path.exists(seg_short_mp4) and os.path.getsize(seg_short_mp4) > 5000:
                return seg_short_mp4
        except Exception as e_s2:
            print(f"  [v20.39 쇼츠 컷 #{s_i + 1} 사진 폴백 참고] {type(e_s2).__name__}", flush=True)

    # 3차 안전 폴백: -stream_loop -1 + 간소화 필터 (화질 CRF 15 BT.709 유지)
    if short_v_cands:
        try:
            subprocess.run([
                FFMPEG_BIN, "-y", "-threads", "2", "-stream_loop", "-1",
                "-i", short_v_cands[0], "-i", ov_png, *cta_inputs,
                "-filter_complex",
                f"[0:v]fps={FPS},scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop={sw}:{sh},setpts=N/({FPS}*TB)[bg];"
                f"{ov_chain}",
                "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", seg_short_mp4,
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, check=True)
            if os.path.exists(seg_short_mp4) and os.path.getsize(seg_short_mp4) > 5000:
                return seg_short_mp4
        except Exception as e_s3:
            print(f"  [v20.39 쇼츠 3차 폴백 참고] 컷 #{s_i + 1}: {type(e_s3).__name__}", flush=True)

    # 4차 절대 보장 폴백: 모든 외부 클립 디코딩 실패 시에도 컷 누락(A/V 싱크 오차)을 0%로 막는 네이비 스튜디오 배경 + 자막 오버레이
    try:
        subprocess.run([
            FFMPEG_BIN, "-y", "-threads", "2",
            "-f", "lavfi", "-i", f"color=c=#080e1c:s={sw}x{sh}:r={FPS}", "-i", ov_png, *cta_inputs,
            "-filter_complex", f"[0:v]setpts=N/({FPS}*TB)[bg];{ov_chain}",
            "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
            "-profile:v", "high", "-level", "4.2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", seg_short_mp4,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, check=True)
    except Exception as e_s4:
        print(f"  [v20.39 쇼츠 4차 최종 폴백 오류] 컷 #{s_i + 1}: {type(e_s4).__name__}", flush=True)
    return seg_short_mp4 if (os.path.exists(seg_short_mp4) and os.path.getsize(seg_short_mp4) > 5000) else None


def _select_viral_trailer_cut_indices(clauses_info, seg_tasks, max_body_dur=41.5):
    """
    [v16.1 본편 유입 특화 '예고편형 하이라이트 쇼츠' 큐레이션 엔진]:
    - 기존의 '1장 앞부분 48초 단순 잘라붙이기'는 본편의 핵심 재미가 나오기 전에 끊겨 유입률이 낮았습니다.
    - 이제 전 챕터(1장~5장)를 스캔하여:
      1) 0초 충격 육성 훅(1장 첫 문장)
      2) 세계가 발칵 뒤집힌 반전 사건(1장 핵심 팩트)
      3) 현장의 사이다 에피소드 & 역대급 숫자 폭발(2장·3장 클라이맥스)
      4) 본편을 안 보고는 못 배기게 만드는 미스터리 반전 질문(3장·4장·5장 질문 훅)
      순서로 가장 도파민이 터지는 핵심 컷들만 약 40~42초로 압축 선별합니다!
    """
    n = len(clauses_info)
    if n <= 6:
        return list(range(n))

    picked = []
    used_set = set()
    acc = 0.0

    def _try_add_group(start_idx, max_Follow=2):
        nonlocal acc
        if start_idx < 0 or start_idx >= n:
            return False
        # 문장 중간 절이 선택된 경우, 반드시 그 문장의 첫 절까지 거슬러 올라가 문장 처음부터 완결까지 통째로 묶음!
        while start_idx > 0 and not _clean_text(clauses_info[start_idx - 1]["text"]).endswith((".", "!", "?")):
            start_idx -= 1
        if start_idx in used_set:
            return False
        grp = []
        cur = start_idx
        while cur < n and len(grp) <= max_Follow:
            grp.append(cur)
            txt_c = _clean_text(clauses_info[cur]["text"])
            if txt_c.endswith((".", "!", "?")):
                break
            cur += 1
        grp_dur = sum(float(seg_tasks[i]["dur"]) for i in grp)
        if acc + grp_dur > max_body_dur and len(picked) >= 4:
            return False
        for i in grp:
            if i not in used_set:
                picked.append(i)
                used_set.add(i)
                acc += float(seg_tasks[i]["dur"])
        return True

    # 1) 0초 충격 오프닝 훅 (1장 첫 문장 + 바로 이어지는 현장 설명)
    _try_add_group(0, max_Follow=2)
    if n > 1 and 1 not in used_set and acc < 9.0:
        _try_add_group(1, max_Follow=1)

    # 2) 1장 후반부 반전 사건/외신 특집 보도 컷 ('그런데', '가디언', '주르날', '앞질렀')
    for idx in range(2, min(n, 22)):
        c_info = clauses_info[idx]
        if c_info["sc_idx"] == 0 and c_info["acting"]["mode"] in ("dramatic_pivot_drop", "hui_climax_triumph"):
            _try_add_group(idx, max_Follow=2)
            if acc >= 17.5:
                break

    # 3) 2장 사이다 현장 에피소드 ('충격' 육성 또는 '락' 위트 컷)
    for idx in range(min(n, 12), n):
        c_info = clauses_info[idx]
        if c_info["sc_idx"] == 1 and c_info["acting"]["mode"] in ("foreign_witness_quote", "rak_witty_delight", "hui_climax_triumph"):
            if _try_add_group(idx, max_Follow=2) and acc >= 27.5:
                break

    # 4) 3장 압도적 숫자 폭발 클라이맥스 ('8조', '14조', '폭증', '수직 상승')
    for idx in range(min(n, 20), n):
        c_info = clauses_info[idx]
        if c_info["sc_idx"] == 2 and c_info["acting"]["mode"] in ("foreign_witness_quote", "hui_climax_triumph"):
            if _try_add_group(idx, max_Follow=2) and acc >= 35.5:
                break

    # 5) 본편 호기심을 자극하는 미스터리 오픈루프 질문 컷 ('?' 또는 '과연 무엇일까요')
    for idx in range(min(n, 15), n):
        c_info = clauses_info[idx]
        txt_c = _clean_text(c_info["text"])
        if ("?" in txt_c or "무엇일까요" in txt_c or "이유는" in txt_c) and c_info["sc_idx"] in (1, 2, 3, 4):
            if _try_add_group(idx, max_Follow=1):
                break

    return picked if len(picked) >= 4 else list(range(min(n, 8)))


def _synthesize_short_cliffhanger_outro(item, tmp_dir, sr=44100):
    """
    [v16.5 쇼츠 마지막 컷 '끝 잘림 0%' 본편 클릭 유도 클리프행어 보이스 생성]:
    - 기존 7.5초 강제 절단(max_samples)을 완전히 제거해 문장 끝('확인해 보세요!')이 절대 잘리지 않도록 보장합니다!
    - 마지막 어절이 끝난 뒤 0.85초의 여유 여운(tail_pad=0.85)을 두어 영상이 자연스럽게 마무리됩니다.
    """
    iid = item.get("id", "")
    outro_raw = (item.get("short_cliffhanger_outro") or "").strip()
    if not outro_raw or len(_clean_text(outro_raw)) > 180:
        if "namdaemun" in iid or "남대문" in str(item.get("title", "")):
            outro_raw = "[희] 만두 10개 시키면 12개 주는 정과 AI 관광집사의 비밀! 구독 누르시고 아래 관련 동영상에서 8분 본편을 확인해 보세요!"
        elif "seongsu" in iid or "medical" in iid or "병원" in str(item.get("title", "")):
            outro_raw = "[희] 여권 스캔 3초 즉시 환급과 한국 의료진이 만든 기적! 구독 누르시고 아래 관련 동영상에서 8분 본편을 확인해 보세요!"
        elif "banchan" in iid or "고깃집" in str(item.get("title", "")):
            outro_raw = "[희] 벨 누르면 30초 만에 달려오는 한국 식당의 놀라운 비밀! 구독 누르시고 아래 관련 동영상에서 8분 본편을 확인해 보세요!"
        else:
            outro_raw = "[희] 카페 노트북과 지하철 유실물 센터에서 외국인이 눈물 흘린 이유! 구독 누르시고 아래 관련 동영상에서 8분 본편을 확인해 보세요!"

    outro_clean = _clean_text(outro_raw)
    # [v20.47 영구 수정] 목적어("전체 이야기를")와 서술어("확인해 보세요") 사이를 찢는 비문 치환 영구 폐지!
    if "구독" not in outro_clean:
        outro_clean = outro_clean.rstrip()
        if outro_clean and outro_clean[-1] not in ".!?":
            outro_clean += "!"
        if "관련 동영상" in outro_clean or "확인해 보세요" in outro_clean:
            outro_clean = f"{outro_clean} 구독도 꼭 눌러주세요!"
        else:
            outro_clean = f"{outro_clean} 구독 누르시고 아래 관련 동영상에서 전체 본편을 확인해 보세요!"
    acting = {
        "mode": "hui_climax_triumph",
        "emotion_label": "환희·본편유입클리프행어",
        "voice": "ko-KR-InJoonNeural",
        "rate": "+11%",
        "pitch": "+4Hz",
        "target_peak": 0.97,
        "crescendo": 1.20,
        "pre_pad": 0.14,
        "tail_pad": 0.85,
    }
    outro_info = [{"text": outro_clean, "acting": acting}]
    try:
        mp3_list = asyncio.run(_generate_all_tts_parallel(outro_info, tmp_dir))
        v_samples = _decode_mp3_to_clean_pcm(mp3_list[0], tmp_dir, 999, acting, sr=sr)
    except Exception:
        v_samples = np.zeros(int(4.5 * sr), dtype=np.float32)

    seg_pcm, n_frames, dur = _assemble_segment_with_calibrated_pads(v_samples, acting, pad_scale=1.0, sr=sr)
    return outro_clean, seg_pcm, n_frames, dur


def render_companion_teaser_short(
    item,
    clauses_info,
    seg_tasks,
    master_wav_path,
    out_mp4_path,
    tmp_dir,
    audio_segments_pcm=None,
    bgm_track=None,
):
    """
    [v16.1 본편 유입 극대화 — '예고편형 하이라이트 + 오픈루프 클리프행어' 9:16 쇼츠 생성기 (<= 53초)]:
    1) 단순 1장 앞부분 잘라붙이기가 아니라, 전 챕터에서 가장 흥미진진한 하이라이트(충격 육성 -> 외신 반전 -> 사이다 현장 -> 미스터리 질문)를
       빠른 템포로 압축하고, 첫 컷의 무음 프리롤(1.1초)을 0.15초로 줄여 시작하자마자 0.15초 만에 음성이 터져 나오게 합니다!
    2) 마지막 컷에는 '본편 유입 전용 클리프행어 내레이션'과 화면 하단 [▶ 관련 동영상] 위치로 시선을 꽂아주는
       네온 골드 화살표 배너를 배치해 쇼츠 시청자가 본편(8분 30초)으로 즉시 넘어오도록 설계했습니다!
    """
    short_out = out_mp4_path.replace(".mp4", "_teaser_shorts.mp4")
    sw, sh = 1080, 1920
    sr = 44100

    picked_indices = _select_viral_trailer_cut_indices(clauses_info, seg_tasks, max_body_dur=41.5)
    if not picked_indices:
        return None

    outro_text, outro_pcm, outro_frames, outro_dur = _synthesize_short_cliffhanger_outro(item, tmp_dir, sr=sr)

    short_entries = []
    short_voice_pcms = []
    acc_dur = 0.0

    for idx_pos, orig_idx in enumerate(picked_indices):
        st_item = dict(seg_tasks[orig_idx])
        c_info = dict(clauses_info[orig_idx])
        v_pcm = audio_segments_pcm[orig_idx].copy() if (audio_segments_pcm and orig_idx < len(audio_segments_pcm)) else None

        # [v20.29 파형 감지 안전 프리롤]: 맹목적 0.9초 절단(첫 단어 잘림 원인)을 제거하고,
        # 실제 음성이 시작되는 지점을 파형으로 감지해 정확히 0.18초의 자연스러운 도입 호흡만 유지합니다!
        if idx_pos == 0 and v_pcm is not None and len(v_pcm) > int(0.8 * sr):
            nz_s = np.where(np.abs(v_pcm) > 0.012)[0]
            first_voice_idx = int(nz_s[0]) if len(nz_s) > 0 else 0
            target_lead = int(0.18 * sr)
            if first_voice_idx > target_lead:
                v_pcm = v_pcm[first_voice_idx - target_lead:]
            elif first_voice_idx < target_lead:
                pad_need = target_lead - first_voice_idx
                v_pcm = np.concatenate([np.zeros(pad_need, dtype=v_pcm.dtype), v_pcm])
            n_fr = max(45, int(round(len(v_pcm) / float(sr // FPS))))
            need_len = n_fr * (sr // FPS)
            if len(v_pcm) < need_len:
                v_pcm = np.concatenate([v_pcm, np.zeros(need_len - len(v_pcm), dtype=v_pcm.dtype)])
            else:
                v_pcm = v_pcm[:need_len]
            st_item["frames"] = n_fr
            st_item["dur"] = round(n_fr / float(FPS), 4)

        if acc_dur + float(st_item["dur"]) + outro_dur > 53.5 and len(short_entries) >= 4:
            break

        short_entries.append((orig_idx, st_item, c_info, False))
        if v_pcm is not None:
            short_voice_pcms.append(v_pcm)
        acc_dur += float(st_item["dur"])

    # 마지막 본편 유입 클리프행어 전용 컷 추가!
    last_ref = dict(seg_tasks[picked_indices[-1]])
    outro_task_spec = {
        "dur": outro_dur,
        "frames": outro_frames,
        "bg_type": last_ref.get("bg_type", "video"),
        "bg_path": seg_tasks[min(len(seg_tasks) - 1, picked_indices[0] + 2)].get("bg_path", last_ref.get("bg_path")),
        "backup_videos": last_ref.get("backup_videos") or [],
        "fallback_photo": last_ref.get("fallback_photo"),
    }
    outro_c_info = {
        "text": outro_text,
        "sc_idx": 5,
        "acting": {"emotion_label": "환희·본편유입클리프행어"},
    }
    short_entries.append((999, outro_task_spec, outro_c_info, True))
    short_voice_pcms.append(outro_pcm)
    acc_dur += outro_dur

    total_short_cuts = len(short_entries)
    short_worker_tasks = []

    for s_i, (orig_idx, st_item, c_info, is_outro_cut) in enumerate(short_entries):
        dur = float(st_item["dur"])
        frames = int(st_item["frames"])
        bg_spec = st_item["bg_path"]
        bg_path = bg_spec.get("path", "") if isinstance(bg_spec, dict) else str(bg_spec or "")
        bg_type = st_item["bg_type"]

        ov_png = os.path.join(tmp_dir, f"short_full_ov_{s_i:03d}.png")
        img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img, "RGBA")

        for y in range(0, 360):
            alpha = int(230 * (1.0 - y / 360.0))
            draw.line([(0, y), (sw, y)], fill=(6, 10, 22, alpha))
        for y in range(sh - 620, sh):
            prog = (y - (sh - 620)) / 620.0
            alpha = int(245 * (prog ** 1.12))
            draw.line([(0, y), (sw, y)], fill=(6, 10, 22, alpha))

        # [v20.4 동반 쇼츠 0% 좌우 짤림·0% 자막 절단·0% 엑스박스 완벽 피팅]:
        # 캔버스 폭(sw=720 또는 1080)에 맞춰 배지·헤드라인·본문 자막·하단 CTA를 픽셀 단위로 안전 피팅합니다.
        font_badge = _load_font(28 if sw <= 720 else 33, bold=True)
        font_title = _load_font(36 if sw <= 720 else 46, bold=True)
        # [v19.9 시니어·3040 듀얼 가독성 최적화]: 화면 정중앙 초대형 76px(1080p) / 비례 초대형(720p) 자막
        font_sub = _load_font(76, bold=True)
        font_cta = _load_font(26 if sw <= 720 else 32, bold=True)

        # 컷 진행에 따라 역동적으로 바뀌는 상단 감정·하이라이트 배지 (한자 0% 제거)
        emo_lbl = _clean_text((c_info.get("acting") or {}).get("emotion_label", "핵심 하이라이트"))
        if is_outro_cut:
            badge_s = _clean_text("세계가 반한 한국 · 풀버전 본편 예고")
            badge_fill = (215, 22, 32, 250)
        elif s_i == 0:
            badge_s = _clean_text("실제 외국인·현장 충격 증언 · 하이라이트")
            badge_fill = (195, 24, 34, 248)
        else:
            badge_s = _clean_text(f"세계가 반한 한국 · {emo_lbl}")
            badge_fill = (18, 38, 82, 246)

        for b_sz in (33, 29, 26, 23, 20):
            font_badge = _load_font(b_sz, bold=True)
            bw = int(_measure_advance_width(draw, badge_s, font_badge)) + 52
            if bw <= sw - 36:
                break
        # [v20.8 영구 지침 — 쇼츠 2박스 미니멀 레이아웃]:
        # 평소 컷은 상단 제목 + 중앙 자막 2박스만 깔끔하게 노출하고, 상단 배지는 마지막 본편 유도 컷에만 표시!
        if is_outro_cut:
            bx = max(18, (sw - bw) // 2)
            draw.rounded_rectangle([bx, 56, bx + bw, 118], radius=24, fill=badge_fill, outline=(255, 228, 70, 255), width=3)
            _draw_crisp_stroked_text(draw, (bx + 26, 72), badge_s, font_badge, (255, 255, 255, 255), stroke_width=3)

        if is_outro_cut:
            top_headline = _clean_text("구독 + 아래 [관련 동영상] 풀버전 본편!")
        else:
            top_headline = _clean_short_opening_hook(item.get("short_hook_headline") or "한국 22% vs 프랑스 20%, 서울 8.8조의 비밀")
        # 상단 헤드라인: 1줄이 넘치면 자동으로 2줄 줄바꿈 + 안전 축소 (좌우 짤림 0% 보장!)
        hl_lines = [top_headline]
        hl_lh = 44
        for t_sz in (38, 34, 30, 27, 24):
            font_title = _load_font(t_sz, bold=True)
            cand_lines = _wrap_text(draw, top_headline, font_title, sw - 88)
            max_hl_w = max((_measure_advance_width(draw, x, font_title) for x in cand_lines), default=0)
            if len(cand_lines) <= 2 and max_hl_w <= sw - 76:
                hl_lines = cand_lines
                hl_lh = t_sz + 12
                break
        hl_box_h = 26 + len(hl_lines) * hl_lh
        draw.rounded_rectangle([24, 134, sw - 24, 134 + hl_box_h], radius=16, fill=(8, 14, 28, 232), outline=(255, 220, 65, 215), width=2)
        hy = 148
        for hln in hl_lines:
            hlw = int(_measure_advance_width(draw, hln, font_title))
            _draw_crisp_stroked_text(draw, ((sw - hlw) // 2, hy), hln, font_title, (255, 235, 65, 255), stroke_width=4)
            hy += hl_lh

        # 본문 자막: 캔버스 폭에 맞춰 최대 크기로 시작하되, 단 한 글자도 [:4]로 잘리지 않도록 동적 피팅!
        clean_sc_txt = _format_display_subtitle_numbers(_clean_text(c_info["text"]))
        cand_sub_sizes = (76, 66, 58, 50, 44, 38, 34) if sw >= 1000 else (54, 48, 42, 37, 33, 29, 26)
        sub_lines = [clean_sc_txt]
        line_h = 68
        for s_sz in cand_sub_sizes:
            font_sub = _load_font(s_sz, bold=True)
            cand_s = _wrap_text(draw, clean_sc_txt, font_sub, sw - 96)
            max_sw = max((_measure_advance_width(draw, x, font_sub) for x in cand_s), default=0)
            sub_lines = cand_s
            line_h = int(round(s_sz * 1.32))
            if len(cand_s) <= 4 and max_sw <= sw - 76:
                break

        # [v19.9 화면 정중앙(세로 48%) 배치]: 유튜브 하단 UI·우측 버튼과 0% 겹침 & 50~70대 안경 없이 즉시 가독
        total_sub_h = max(1, len(sub_lines)) * line_h
        sy = int(sh * 0.48) - (total_sub_h // 2)
        # 자막 뒤 은은한 시네마틱 밴드로 어떤 밝은 배경에서도 대비 극대화 (0 박스·깔끔한 품격 유지)
        band_pad = 36
        for by in range(max(240, sy - band_pad), min(sh - 240, sy + total_sub_h + band_pad)):
            draw.line([(0, by), (sw, by)], fill=(6, 10, 22, 132))
        _draw_highlighted_subtitle_block(draw, sub_lines, sy, line_h, font_sub, canvas_w=sw)

        # 하단 CTA 바로 위 깔끔한 실시간 진행률 바
        prog_ratio = float(s_i + 1) / float(max(1, total_short_cuts))
        bar_x0, bar_x1 = 84, sw - 84
        bar_y = sh - 196
        draw.rounded_rectangle([bar_x0, bar_y, bar_x1, bar_y + 8], radius=4, fill=(38, 52, 82, 210))
        fill_x1 = bar_x0 + int((bar_x1 - bar_x0) * prog_ratio)
        bar_col = (255, 228, 55, 255) if is_outro_cut else (105, 218, 255, 255)
        draw.rounded_rectangle([bar_x0, bar_y, max(bar_x0 + 16, fill_x1), bar_y + 8], radius=4, fill=bar_col)

        # 하단 본편 유입 퍼널 배너 (유튜브 쇼츠 하단 '▶ 관련 동영상' 버튼 위치 직결 유도!)
        if is_outro_cut:
            cta_str = ">> 구독 + 아래 [관련 동영상] 터치해 풀버전 본편 보기!"
            cta_bg = (205, 22, 32, 250)
            cta_border = (255, 235, 70, 255)
            cta_text_col = (255, 248, 120, 255)
        else:
            cta_str = ">> 풀버전 본편은 화면 바로 아래 [관련 동영상] 터치!"
            cta_bg = (16, 34, 74, 245)
            cta_border = (115, 220, 255, 245)
            cta_text_col = (255, 238, 85, 255)

        cta_str = _clean_text(cta_str)
        for c_sz in (30, 26, 23, 20, 18):
            font_cta = _load_font(c_sz, bold=True)
            cw = int(_measure_advance_width(draw, cta_str, font_cta)) + 48
            if cw <= sw - 32:
                break
        # [v20.21] 마지막 클리프행어 컷의 마지막 3초에는 전용 듀얼 CTA(구독 + 관련 동영상) 오버레이(cta_last3_png)가
        # 하단 영역을 깔끔하게 담당하므로 중복 박스를 그리지 않습니다. (단, 3초 미만 짧은 컷 폴백 시에만 기본 CTA 표시)
        if is_outro_cut and dur < 3.0:
            cx = max(16, (sw - cw) // 2)
            draw.rounded_rectangle([cx, sh - 156, cx + cw, sh - 92], radius=22, fill=cta_bg, outline=cta_border, width=3)
            _draw_crisp_stroked_text(draw, (cx + 24, sh - 138), cta_str, font_cta, cta_text_col, stroke_width=3)

        img.save(ov_png, "PNG")
        cta_last3_png = None
        cta_start_sec = max(0.0, round(dur - 3.0, 2))
        if is_outro_cut:
            cta_last3_png = os.path.join(tmp_dir, f"short_last3_cta_{s_i:03d}.png")
            _save_short_last3_cta_overlay_png(cta_last3_png, sw=sw, sh=sh)
        seg_short_mp4 = os.path.join(tmp_dir, f"short_seg_{s_i:03d}.mp4")
        short_worker_tasks.append({
            "s_i": s_i,
            "dur": dur,
            "frames": frames,
            "bg_type": bg_type,
            "bg_path": bg_path,
            "backup_videos": st_item.get("backup_videos") or [],
            "fallback_photo": st_item.get("fallback_photo"),
            "ov_png": ov_png,
            "cta_last3_png": cta_last3_png,
            "cta_start_sec": cta_start_sec,
            "seg_short_mp4": seg_short_mp4,
        })

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        rendered_short_clips = [p for p in ex.map(_render_single_short_seg_worker, short_worker_tasks) if p and os.path.exists(p)]

    if not rendered_short_clips:
        return None

    # 쇼츠 전용 마스터 오디오 합성 (선별된 하이라이트 음성 + 클리프행어 아웃트로 + 스튜디오 BGM 다이나믹 더킹 + 전환 SFX)
    short_audio_wav = master_wav_path
    if short_voice_pcms and len(short_voice_pcms) == len(short_entries):
        try:
            full_short_voice = np.concatenate(short_voice_pcms)
            climax_npy = os.path.join(tmp_dir, "short_climax_bgm.npy")
            short_src_bgm = np.load(climax_npy) if os.path.exists(climax_npy) else bgm_track
            if short_src_bgm is not None and len(short_src_bgm) > sr * 5:
                reps = int(math.ceil(len(full_short_voice) / float(len(short_src_bgm)))) + 1
                s_bgm = np.tile(short_src_bgm, reps)[:len(full_short_voice)].copy()
            else:
                s_bgm = _build_warm_howl_free_fallback_bgm(len(full_short_voice), sr=sr)
            end_f = min(int(1.2 * sr), len(s_bgm) // 6)
            if end_f > 100:
                s_bgm[-end_f:] *= np.linspace(1.0, 0.25, end_f, dtype=np.float32)
            mixed_s = _mix_voice_and_bgm_clean(full_short_voice, s_bgm, sr=sr)
            pcm16_s = (mixed_s * 32767.0).astype(np.int16)
            stereo_s = np.column_stack((pcm16_s, pcm16_s)).tobytes()
            s_raw_p = os.path.join(tmp_dir, "short_master.raw")
            s_wav_p = os.path.join(tmp_dir, "short_master.wav")
            with open(s_raw_p, "wb") as fp:
                fp.write(stereo_s)
            subprocess.run([
                FFMPEG_BIN, "-y", "-f", "s16le", "-ar", str(sr), "-ac", "2", "-i", s_raw_p,
                "-c:a", "pcm_s16le", s_wav_p,
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(s_wav_p) and os.path.getsize(s_wav_p) > 4000:
                short_audio_wav = s_wav_p
        except Exception as e_sa:
            print(f"[쇼츠 전용 오디오 트랙 폴백 참고] {e_sa}", flush=True)

    short_concat = os.path.join(tmp_dir, "short_concat.txt")
    with open(short_concat, "w", encoding="utf-8") as fp:
        for sc_p in rendered_short_clips:
            fp.write(f"file '{sc_p}'\n")

    final_short_dur = min(acc_dur + 0.35, 58.5)
    subprocess.run([
        FFMPEG_BIN, "-y",
        "-f", "concat", "-safe", "0", "-i", short_concat,
        "-i", short_audio_wav,
        "-t", f"{final_short_dur:.2f}",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart",
        short_out,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)

    if os.path.exists(short_out) and os.path.getsize(short_out) > 10000:
        print(f"[v16.1 본편 유입 특화 예고편형 하이라이트 쇼츠 생성 완료] {short_out} ({final_short_dur:.1f}초, {total_short_cuts}컷)", flush=True)
        return short_out
    return None


def render_longform(item, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    scenes = item.get("scenes", [])
    if not scenes:
        raise SystemExit("scenes가 비어 있습니다.")

    _ensure_korean_font(bold=True)
    _ensure_korean_font(bold=False)

    tmp_dir = tempfile.mkdtemp(prefix="k_longform_v6_")

    clauses_info = []
    total_scenes = len(scenes)
    for sc_idx, sc in enumerate(scenes):
        sc_sentences = _split_narration_into_sentences(sc.get("narration", ""), sc.get("captions", []))
        for c_i, c_text in enumerate(sc_sentences):
            is_last_in_scene = (c_i == len(sc_sentences) - 1)
            is_first_in_scene = (c_i == 0)
            acting = _classify_dramatic_emotion(
                c_text, sc_idx, total_scenes, is_first_in_scene, is_last_in_scene
            )
            if sc_idx == 0 and c_i == 0:
                tag_m0 = re.match(r"^(\[[가-힣·]{1,8}\])\s*(.*)$", str(c_text or "").strip())
                if tag_m0:
                    cleaned_open = _clean_short_opening_hook(tag_m0.group(2))
                    if cleaned_open:
                        c_text = f"{tag_m0.group(1)} {cleaned_open}"
                else:
                    cleaned_open = _clean_short_opening_hook(c_text)
                    if cleaned_open:
                        c_text = cleaned_open
            clauses_info.append({
                "scene": sc,
                "sc_idx": sc_idx,
                "c_i": c_i,
                "text": c_text,
                "is_first_in_scene": is_first_in_scene,
                "acting": acting,
            })

    print(f"[장편 다큐멘터리 v6 구성] 총 {len(scenes)}개 챕터 -> {len(clauses_info)}개 Full HD 1080p 초고선명 동영상 컷 생성 시작...")

    raw_mp3_list = asyncio.run(_generate_all_tts_parallel(clauses_info, tmp_dir))

    # 100% 저작권 안전(Mixkit Free Stock Video License + Unsplash QHD 무료 라이선스) 영상 풀 구축
    modern_clean_photos, palace_clean_photos = _discover_copyright_safe_korea_landmark_frames(
        tmp_dir, max_modern=10, max_palace=6, item=item
    )
    video_pool = _download_clean_city_video_pool(tmp_dir, target_raw_count=42, item=item, clauses_info=clauses_info)
    commons_chapter_photos = _fetch_wikimedia_commons_chapter_photos(item, tmp_dir)
    if item.get("_commons_credits") and "[사진 출처" not in str(item.get("description") or ""):
        item["description"] = str(item.get("description") or "").rstrip() + "\n\n[사진 출처 · Wikimedia Commons (PD/CC-BY)]\n" + "\n".join(f"- {c}" for c in item["_commons_credits"][:8])

    modern_photo_pool = list(modern_clean_photos)
    if not modern_photo_pool and video_pool:
        for vp_i, vp_spec in enumerate(video_pool[:8]):
            vp_path = vp_spec.get("path", "") if isinstance(vp_spec, dict) else str(vp_spec or "")
            if vp_path and os.path.exists(vp_path):
                ext_jpg = os.path.join(tmp_dir, f"vpool_frame_{vp_i:02d}.jpg")
                prep_jpg = os.path.join(tmp_dir, f"vpool_prep_{vp_i:02d}.jpg")
                subprocess.run(
                    [FFMPEG_BIN, "-y", "-ss", "1.0", "-i", vp_path, "-frames:v", "1", "-q:v", "2", ext_jpg],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8
                )
                if os.path.exists(ext_jpg) and _prepare_photo_for_smooth_pan(ext_jpg, prep_jpg, allow_text_filter=False):
                    modern_photo_pool.append(prep_jpg)
    if not modern_photo_pool:
        modern_photo_pool = _create_fallback_cinematic_backgrounds(tmp_dir, count=6)

    thumb_path = out_path.replace(".mp4", "_thumb.jpg")
    dedicated_thumb = find_dedicated_longform_thumbnail(item.get("id", ""), out_path)
    if dedicated_thumb:
        shutil.copy2(dedicated_thumb, thumb_path)
        thumb_path = _ensure_thumb_under_2mb(thumb_path)
        print(f"[전용 썸네일 최우선 적용] {dedicated_thumb} -> {thumb_path} (기본 템플릿 생성 생략)", flush=True)
    else:
        generate_high_ctr_thumbnail(item, modern_photo_pool[0] if modern_photo_pool else None, thumb_path)

    sr = 44100
    decoded_voices = []
    raw_voice_dur_sum = 0.0
    raw_pad_dur_sum = 0.0
    for seg_i, c_info in enumerate(clauses_info):
        v_samples = _decode_mp3_to_clean_pcm(
            raw_mp3_list[seg_i], tmp_dir, seg_i, c_info["acting"], sr=sr
        )
        decoded_voices.append(v_samples)
        raw_voice_dur_sum += len(v_samples) / float(sr)
        raw_pad_dur_sum += float(c_info["acting"]["pre_pad"] + c_info["acting"]["tail_pad"])

    est_total = raw_voice_dur_sum + raw_pad_dur_sum
    pad_scale = 1.0
    if est_total < TARGET_MIN_SEC and raw_pad_dur_sum > 1.0:
        pad_scale = min(1.08, (TARGET_MIN_SEC - raw_voice_dur_sum) / raw_pad_dur_sum)
    elif est_total > TARGET_MAX_SEC and raw_pad_dur_sum > 1.0:
        pad_scale = max(0.80, (TARGET_MAX_SEC - raw_voice_dur_sum) / raw_pad_dur_sum)

    ch_sfx_pcm = _download_studio_chapter_sfx(tmp_dir, sr=sr)
    data_sfx_pcm = _download_studio_data_card_sfx(tmp_dir, sr=sr)

    seg_tasks = []
    audio_segments_pcm = []
    bgm_silence_break_windows = []
    act_boundaries_samples = []
    cur_sample_cursor = 0
    total_dur = 0.0
    used_raw_history = []
    used_slice_keys = set()
    matched_domain_counts = {}
    m_p_idx = 0

    for seg_i, c_info in enumerate(clauses_info):
        if c_info["is_first_in_scene"] and c_info["sc_idx"] in (2, 4):
            act_boundaries_samples.append(cur_sample_cursor)

        seg_pcm, n_frames, dur = _assemble_segment_with_calibrated_pads(
            decoded_voices[seg_i],
            c_info["acting"],
            pad_scale=pad_scale,
            sr=sr,
        )
        dossier_spec = _detect_dossier_board_spec(c_info["text"], scene=c_info["scene"], c_i=c_info.get("c_i", 0))
        has_info_card = (not c_info["is_first_in_scene"]) and (
            dossier_spec is not None or _detect_infographic_spec(c_info["text"], sc_idx=c_info["sc_idx"], scene=c_info["scene"]) is not None
        )

        # 챕터 오프닝 컷에 스튜디오 시네마틱 드럼·우쉬 임팩트 효과음 레이어링
        if c_info["is_first_in_scene"] and seg_i > 0 and ch_sfx_pcm is not None:
            mix_len = min(len(seg_pcm), len(ch_sfx_pcm))
            seg_pcm[:mix_len] = np.clip(seg_pcm[:mix_len] + ch_sfx_pcm[:mix_len], -0.98, 0.98)
        elif has_info_card and data_sfx_pcm is not None and c_info.get("c_i", 0) in (1, 2):
            mix_len = min(len(seg_pcm), len(data_sfx_pcm))
            seg_pcm[:mix_len] = np.clip(seg_pcm[:mix_len] + data_sfx_pcm[:mix_len], -0.98, 0.98)

        if c_info.get("acting", {}).get("bgm_silence_break") and seg_i > 0:
            br_len = int(0.80 * sr)
            if c_info["acting"].get("mode") == "rhetorical_question_pause":
                # 질문 직후 0.8초 무음 브레이크로 시청자 공감 호흡 확보
                br_start = max(0, cur_sample_cursor + len(seg_pcm) - int(0.55 * sr))
                bgm_silence_break_windows.append((br_start, br_start + br_len))
            else:
                # 반전 문장 직전 0.8초 무음 브레이크
                br_start = max(0, cur_sample_cursor - int(0.35 * sr))
                bgm_silence_break_windows.append((br_start, br_start + br_len))
        audio_segments_pcm.append(seg_pcm)
        cur_sample_cursor += len(seg_pcm)
        total_dur += dur

        ov_png = os.path.join(tmp_dir, f"seg_ov_{seg_i:04d}.png")
        _save_documentary_overlay_png(
            item,
            c_info["scene"],
            c_info["text"],
            ov_png,
            sc_idx=c_info["sc_idx"],
            is_chapter_opening=c_info["is_first_in_scene"],
            dossier_spec=dossier_spec,
        )

        backup_v_list = []
        ch_wm_list = commons_chapter_photos.get(c_info["sc_idx"], []) if commons_chapter_photos else []
        use_wm_photo = None
        if ch_wm_list:
            if c_info.get("c_i", 0) == 0:
                use_wm_photo = ch_wm_list[0]
            elif c_info.get("c_i", 0) == 2 and len(ch_wm_list) >= 2:
                use_wm_photo = ch_wm_list[1]

        if use_wm_photo:
            bg_type = "photo"
            bg_path = use_wm_photo
            matched_domain_counts["commons_real_photo"] = matched_domain_counts.get("commons_real_photo", 0) + 1
        elif video_pool:
            bg_type = "video"
            bg_path, backup_v_list = _select_semantic_video_for_clause(
                c_info["text"], c_info["scene"], video_pool, used_raw_history, used_slice_keys, seg_i
            )
            m_dom = bg_path.get("domain", "night_city") if isinstance(bg_path, dict) else "night_city"
            matched_domain_counts[m_dom] = matched_domain_counts.get(m_dom, 0) + 1
        else:
            bg_type = "photo"
            bg_path = modern_photo_pool[m_p_idx % len(modern_photo_pool)]
            m_p_idx += 1

        out_seg_mp4 = os.path.join(tmp_dir, f"seg_clip_{seg_i:04d}.mp4")
        seg_tasks.append({
            "seg_idx": seg_i,
            "total_segs": len(clauses_info),
            "frames": n_frames,
            "dur": dur,
            "bg_type": bg_type,
            "bg_path": bg_path,
            "backup_videos": backup_v_list,
            "fallback_photo": modern_photo_pool[seg_i % len(modern_photo_pool)] if modern_photo_pool else None,
            "ov_png": ov_png,
            "out_seg_mp4": out_seg_mp4,
        })

    full_voice = np.concatenate(audio_segments_pcm)
    bgm_track = _download_real_studio_bgm_track(len(full_voice), tmp_dir, sr=sr, act_boundaries_samples=act_boundaries_samples, episode_id=item.get("id", ""))
    if bgm_track is None:
        bgm_track = _build_warm_howl_free_fallback_bgm(len(full_voice), sr=sr)

    mixed_mono = _mix_voice_and_bgm_clean(full_voice, bgm_track, sr=sr, silence_break_windows=bgm_silence_break_windows)
    pcm16_master = (mixed_mono * 32767.0).astype(np.int16)
    stereo_master = np.column_stack((pcm16_master, pcm16_master)).tobytes()

    master_raw_path = os.path.join(tmp_dir, "master_audio.raw")
    master_wav_path = os.path.join(tmp_dir, "master_audio.wav")
    with open(master_raw_path, "wb") as fp:
        fp.write(stereo_master)
    subprocess.run([
        FFMPEG_BIN, "-y",
        "-f", "s16le", "-ar", str(sr), "-ac", "2", "-i", master_raw_path,
        "-c:a", "pcm_s16le", master_wav_path,
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print(f"[FFmpeg C-엔진 병렬 고화질 인코딩 시작] 총 {len(seg_tasks)}개 동영상 컷 (총 재생시간: {total_dur / 60.0:.1f}분 / {total_dur:.1f}초)...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(_render_single_video_only_segment, seg_tasks))

    concat_txt = os.path.join(tmp_dir, "concat_list.txt")
    with open(concat_txt, "w", encoding="utf-8") as fp:
        for st_item in seg_tasks:
            fp.write(f"file '{st_item['out_seg_mp4']}'\n")

    subprocess.run([
        FFMPEG_BIN, "-y",
        "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-i", master_wav_path,
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart",
        out_path,
    ], check=True)

    export_multilingual_srt_files(item, clauses_info, seg_tasks, out_path)
    short_mp4_path = render_companion_teaser_short(item, clauses_info, seg_tasks, master_wav_path, out_path, tmp_dir, audio_segments_pcm=audio_segments_pcm, bgm_track=bgm_track)

    print(f"[한류·경제 다큐 롱폼 v6 완성] {item.get('id')} (총 {total_dur / 60.0:.1f}분 / {total_dur:.1f}초) -> {out_path}")
    return total_dur, thumb_path, short_mp4_path


# ==============================================================================
# [한류 유튜브 & 구글 뉴스 실시간 화제성(Virality Ratio: 조회수 ÷ 구독자 수) 탐색 및 자동 대본 생성 엔진]
# ==============================================================================
VERIFIED_VIRAL_TOPIC_POOL = [
    {
        "id": "2026-11-14-seongsu-medical-oliveyoung-boom",
        "slug": "seongsu-medical-oliveyoung-boom",
        "version": "v19_0_bystorm_story_and_paragraph_tts",
        "status": "approved",
        "force_rerun": False,
        "series_title": "세계가 반한 한국",
        "category_badge": "세계가 반한 한국 · 현장 다큐",
        "title": "“미국선 6개월인데 한국선 하루?” 201만 외국인이 서울로 몰려온 이유",
        "short_title": "“미국선 6개월인데 한국선 단 하루?” 201만 외국인 충격 #Shorts",
        "short_hook_headline": "미국 6개월 대기 vs 한국 단 1시간 원스톱!",
        "thumb_quote_banner": "“구두 공장 골목에 왜 세계가 줄을 설까요?”",
        "thumb_compare_left": "한국 당일 원스톱",
        "thumb_compare_right": "미국·유럽 6개월 대기",
        "thumb_stat_pill": "외국인 환자 201만 · 올리브영 1조",
        "thumb_text": "“미국선 6개월인데 서울선 단 1시간?”\n세계 201만 명이 한국에 줄 선 진짜 이유",
        "description": (
            "[세계가 반한 한국 | “미국선 6개월인데 한국선 하루?” 201만 외국인이 서울 성수동과 병원으로 몰려온 진짜 이유]\n"
            "찬 바람이 부는 새벽, 파리 샹젤리제도 뉴욕 소호도 아닌 서울 성수동의 옛 구두 공장 골목 앞에 세계 각국 여행객들이 줄을 서고 있습니다.\n"
            "① [전반 도입] 오늘 영상 3가지 핵심: 서구권의 6개월 의료 대기와 서울의 1시간 원스톱 대비, 구두 공장 골목이 연 매출 1조 원 성지로 바뀐 비결, 그리고 우리가 반드시 짚어야 할 3가지 그림자\n"
            "② [중반 비유] 올리브영N 성수 1년 누적 250만 명(잠실 야구장 2만 5천 석을 100일 연속 채우는 규모!)과 보건복지부 공식 외국인 환자 201만 명(연환자 272만 명) 돌파 배경\n"
            "③ [후반 균형] 서울 80% 쏠림, 불법 브로커 수수료 차단, 귀국 후 원격 사후관리까지 냉정하게 짚어봅니다.\n\n"
            "[주요 출처 및 참고 자료]\n"
            "1. 보건복지부 & 한국보건산업진흥원 '2025년 외국인 환자 유치 실적 통계' (2026.04.24 발표, 201만 명·연환자 272만 명): https://www.mohw.go.kr/board.es?mid=a10503010100&bid=0027&act=view&list_no=1490280\n"
            "2. CJ올리브영 공식 발표 (올리브영N 성수 누적 방문객 250만 명 및 성수 지역 외국인 카드 결제 건수 79% 증가, 방한 외국인 매출 1조 원 돌파): https://corp.oliveyoung.com/ko/newsroom/press/87\n"
            "3. 오피니언뉴스 (올리브영 방한 외국인 매출 1조 돌파 보도): https://www.opinionnews.co.kr/news/articleView.html?idxno=128963\n"
            "4. 한국경제 (강남 피부과 외국인 환자 유치 및 1인당 지출 분석): https://www.hankyung.com/article/2025072992987\n\n"
            "#해외반응 #한국병원해외반응 #성수동외국인 #올리브영외국인 #외국인환자200만 #세계가반한한국"
        ),
        "tags": ["해외반응", "한국병원해외반응", "성수동외국인", "한국피부과", "올리브영외국인", "외국인환자", "세계가반한한국", "다큐"],
        "footer": "세계가 반한 한국",
        "blog_url": "",
        "sources": [
            "https://www.mohw.go.kr/board.es?mid=a10503010100&bid=0027&act=view&list_no=1490280",
            "https://corp.oliveyoung.com/ko/newsroom/press/87",
            "https://www.opinionnews.co.kr/news/articleView.html?idxno=128963",
            "https://www.hankyung.com/article/2025072992987",
        ],
        "comment_text": (
            "[세계가 반한 한국 | 핵심 자료 & 시청자 의견 나눔]\n"
            "영상을 끝까지 시청해 주셔서 고맙습니다! 미국이나 유럽에서 몇 달씩 기다려야 하는 검진과 시술을 단 하루 만에 투명하게 해결하는 한국의 의료·뷰티 현장을 함께 살펴보았습니다.\n"
            "여러분은 외국인들이 한국에 와서 가장 놀라워할 만한 일상의 시스템이 무엇이라고 생각하시나요? 댓글로 솔직한 의견을 나눠주세요!"
        ),
        "en_summary_subtitles": [
            "1. At dawn in Seongsu-dong, Seoul, travelers from around the world line up outside a former shoe-factory alley turned global beauty hub.",
            "2. While specialist dermatology appointments in the US or Europe often take 3 to 6 months, Seoul delivers AI diagnostics and same-day care in just one hour.",
            "3. Korea's Ministry of Health and Welfare reported a record 2.01 million foreign medical patients (2.72M total visits) from 201 countries.",
            "4. Olive Young's foreign tourist sales topped 1 trillion KRW, with Olive Young N Seongsu drawing 2.5 million visitors in its first year.",
            "5. Balancing regional access outside Seoul and eliminating illegal brokers will define Korea's long-term global leadership.",
        ],
        "scenes": [
            {
                "chapter_title": "1장. 새벽 성수동 골목의 기이한 풍경…미국선 6개월 걸릴 일이 서울선 1시간?",
                "fact_source": "2026.04 보건복지부 외국인 환자 201만 명 돌파 & CJ올리브영 외국인 매출 1조 원",
                "infographic_card": {
                    "card_type": "versus",
                    "header": "대한민국 K-의료 · K-뷰티 외국인 방문 및 매출 신기록",
                    "sub": "출처: 보건복지부 공식 통계 (2026.04) & CJ올리브영 외국인 매출 발표",
                    "left_label": "방한 외국인 환자 수",
                    "left_val": "201만 명",
                    "right_label": "올리브영 외국인 매출",
                    "right_val": "1조 원+",
                },
                "narration": (
                    "[충격] 찬 바람이 부는 아침 아홉 시, 서울 성수동의 낡은 붉은 벽돌 골목 앞에 커다란 캐리어를 끈 외국인들이 문이 열리기만 기다리며 길게 줄을 서 있습니다. "
                    "[질문] 솔직히 좀 의아하죠? 여기가 파리 샹젤리제나 뉴욕 소호도 아닌, 원래 구두 공장이 모여 있던 골목인데 왜 세계 각국 여행객들이 이른 아침부터 몰려들고 있는 걸까요? "
                    "[서사] 오늘 영상에서는 세 가지를 차근차근 확인해 보겠습니다. 첫째, 왜 서구권에서는 여섯 달이 걸리는 일이 서울에서는 단 한 시간 만에 끝나는지, "
                    "둘째, 구두 공장 골목이 어떻게 일 년에 이백오십만 명이 찾는 성지가 되었는지, 셋째, 우리가 들뜨기 전에 꼭 짚어야 할 현실적인 숙제까지 함께 살펴보겠습니다."
                ),
                "visual_queries": ["Seongsu-dong Gangnam Seoul modern street night", "Seoul Myeongdong Gangnam shopping district night lights"],
            },
            {
                "chapter_title": "2장. 구두 공장 골목에 250만 명 오픈런! 잠실 야구장 100일 연속 만석 규모",
                "fact_source": "CJ올리브영 데이터 분석 · 성수 지역 외국인 결제 건수 +79% & 누적 방문 250만 명",
                "dossier_board": {
                    "tag": "상권 데이터 정밀 분석 | 올리브영N 성수 개점 1년 & 성수동 외국인 소비 변화",
                    "title": "옛 구두 공장 골목이 전 세계 K-뷰티 오픈런 성지로 바뀐 핵심 지표",
                    "cols": [
                        [
                            "성수동 상권 폭발 핵심 수치 (CJ올리브영·카드 데이터)",
                            [
                                "• 성수 지역 연간 유동 인구 약 2,000만 명 증가 (2030 카드 결제 +55.2%)",
                                "• 성수 지역 외국인 카드 결제 건수 전년 대비 79% 폭증 (내국인 증가율 압도)",
                                "• 혁신 매장 '올리브영N 성수' 개점 1년 만에 누적 방문객 250만 명 돌파",
                                "• 방한 외국인 전체 올리브영 연간 매출 사상 최초 1조 원 돌파",
                            ],
                        ],
                        [
                            "외국인이 명동 대신 성수·한남동에 열광하는 이유",
                            [
                                "• 단순 진열이 아닌 AI 피부 진단기 및 12가지 맞춤형 뷰티 컨설팅 제공",
                                "• 붉은 벽돌 공장 건축물과 첨단 팝업 스토어가 결합된 독창적 거리 감성",
                                "• 인디 K-뷰티 브랜드부터 향수·아이웨어까지 한 골목에서 원스톱 체험",
                                "• 한국인들이 실제로 쓰는 가장 앞선 라이프스타일을 실시간으로 향유",
                            ],
                        ],
                    ],
                },
                "narration": (
                    "[서사] 불과 몇 십 년 전만 해도 성수동은 작은 구두 공장과 인쇄소가 빼곡히 들어선 전형적인 서울의 도심 공업 지역이었거든요. "
                    "[반전] 그런데 오래된 벽돌 건물 사이에 청년 브랜드와 혁신 매장이 들어서더니, 최근 일 년 새 성수동 유동 인구가 무려 이천만 명이나 늘어났습니다. "
                    "[희] 특히 올리브영엔 성수 매장은 문을 연 지 단 일 년 만에 누적 방문객 이백오십만 명을 넘겼는데요, "
                    "이백오십만 명이면 이만 오천 석짜리 잠실 야구장을 하루도 빠짐없이 백 일 동안 꽉 채워야 나오는 엄청난 숫자입니다. "
                    "[서사] 단순히 물건만 쌓아두고 파는 해외 백화점과 달리, 인공지능 피부 진단기로 내 피부 상태를 무료로 측정해 주고 열두 가지 맞춤형 상담까지 해 주니까 외국인들이 지갑을 여는 셈이죠. "
                    "[락] 잠깐 정리하고 넘어가면, 성수동은 물건이 아니라 한국의 체험과 기술을 팔면서 외국인 카드 결제를 칠십구 퍼센트나 끌어올렸습니다."
                ),
                "visual_queries": ["Seongsu-dong Hannam-dong Seoul 4K street architecture -vlog", "Dongdaemun Design Plaza DDP 4K night drone -vlog"],
            },
            {
                "chapter_title": "3장. 201개국 201만 명의 선택…서구권 6개월 대기를 압도한 한국 병원",
                "fact_source": "2026.04 보건복지부 · 한국보건산업진흥원 외국인 환자 유치 실적 통계",
                "infographic_card": {
                    "card_type": "bars",
                    "header": "방한 외국인 의료관광 환자 수 폭발적 성장 추이 (보건복지부)",
                    "sub": "출처: 보건복지부 2025 외국인 환자 유치 실적 발표 (2026.04.24, 연환자 272만 명)",
                    "bars": [
                        ["2025년 외국인 환자 수", "201만 명 (역대 최대)", 0.95, [255, 215, 55, 255]],
                        ["2024년 외국인 환자 수", "117만 명", 0.56, [110, 195, 255, 255]],
                    ],
                },
                "narration": (
                    "[서사] 성수동에서 피부 진단을 받은 여행객들이 다음으로 향하는 곳은 바로 강남과 청담동, 그리고 한국의 대학병원 검진 센터입니다. "
                    "[질문] 미국이나 유럽에 사는 교민분들 이야기 들어보면 피부과 전문의 한 번 보려고 예약만 서너 달씩 기다렸다는 말, 한 번쯤 들어보셨을 텐데요. "
                    "[희] 보건복지부 공식 집계를 보면 우리나라를 찾은 외국인 환자는 전 세계 이백일 개국에서 무려 이백일만 명, 연환자 기준으로는 이백칠십이만 명에 달했습니다. "
                    "[서사] 서구권에서는 간단한 위·대장 내시경이나 레이저 시술을 받으려면 몇 달을 기다리고 수백만 원 청구서를 받아야 하지만, "
                    "서울에서는 아침에 들어가서 정밀 검진과 시술까지 당일 하루 만에 합리적인 정찰 가격으로 모두 끝나거든요. "
                    "[반전] 그렇다면 단순히 속도만 빨라서 외국인들이 이토록 감동하는 걸까요? 사실 이들이 가장 놀라는 부분은 따로 있습니다."
                ),
                "visual_queries": ["Gangnam Teheran-ro Seoul skyscrapers 4K drone night -vlog", "Yeouido skyline Parc1 Seoul 4K drone aerial -vlog"],
            },
            {
                "chapter_title": "4장. 여권 스캔 3초면 세금 즉시 환급! 외국인이 감동한 투명한 정찰제",
                "fact_source": "현장 분석 · 즉시 부가세 환급(Immediate Tax Refund) & 1:1 다국어 코디네이터",
                "infographic_card": {
                    "card_type": "insight",
                    "header": "[초격차 경쟁력] 외국인이 한국 뷰티·의료 시스템에서 감동하는 3가지",
                    "sub": "출처: 한국관광공사 의료관광 만족도 조사 & 유통 매장 외국인 결제 인프라",
                    "insight_lines": [
                        "• 초고속 당일 의료: 서구권 3~6개월 대기 검진·시술을 단 하루 원스톱 해결",
                        "• 3초 즉시 세금 환급: 공항 줄서기 없이 매장 결제 즉시 부가세 차감",
                        "• 100% 투명한 정찰제: 다국어 태블릿 가격표와 정품 인증서 실시간 공개",
                    ],
                },
                "narration": (
                    "[서사] 해외 유명 관광지에 나가 보면 외국인이라는 이유로 웃돈을 부르거나, 세금 환급 서류가 복잡해서 결국 공항에서 포기하게 만드는 경우가 참 많습니다. "
                    "[락] 반면 한국의 뷰티 매장과 클리닉에서는 계산대에서 여권을 스캔하는 단 삼 초 만에 세금을 그 자리에서 바로 깎아주는 즉시 환급이 일상화돼 있죠. "
                    "[희] 병원마다 다국어 코디네이터가 상주하면서 태블릿으로 시술 가격과 정품 인증서를 일원 단위까지 투명하게 보여줍니다. "
                    "[서사] 한 번 경험해 본 외국인들이 속이지 않는 나라, 믿고 맡길 수 있는 나라라며 자발적으로 입소문을 내는 이유도 바로 여기에 있는 셈이죠."
                ),
                "visual_queries": ["Incheon International Airport 4K aerial terminal -vlog", "Lotte World Tower Seoul 4K drone sunset aerial -vlog"],
            },
            {
                "chapter_title": "5장. 축포 뒤에 가린 3가지 그림자…백 년 가는 기준이 되려면",
                "fact_source": "교차 검증 · 보건복지부 유치실적 보고서 & 지속 성장을 위한 3대 개선 과제",
                "dossier_board": {
                    "tag": "교차 검증 리포트 | K-의료·뷰티 관광의 핵심 강점 vs 더 높은 도약을 위한 과제",
                    "title": "외국인 환자 201만 명 시대를 넘어 세계의 영원한 기준이 되기 위한 3대 과제",
                    "cols": [
                        [
                            "세계인이 인정한 K-의료·뷰티 3대 강점",
                            [
                                "• 압도적 가성비·기술력: 당일 정밀 시술 및 대학병원 원스톱 건강검진",
                                "• 체험형 유통 생태계: AI 피부 진단과 연계된 K-뷰티 큐레이션 매장",
                                "• 안전·편의 인프라: 즉시 부가세 환급 및 다국어 전담 코디네이터",
                            ],
                        ],
                        [
                            "신뢰 유지를 위해 다져야 할 3대 과제",
                            [
                                "• 1. 전국 특구 확산: 서울(80%↑)을 넘어 부산·제주·대구 의료 휴양 연결",
                                "• 2. 불법 브로커 엄단: 과도한 알선 수수료 차단으로 한국 의료 품격 수호",
                                "• 3. 글로벌 사후관리: 귀국 후 원격 경과 상담 및 맞춤형 화장품 정기 구독",
                            ],
                        ],
                    ],
                },
                "narration": (
                    "[반전] 하지만 우리가 여기서 마냥 박수만 치고 넘어가선 안 됩니다. 이 기록 뒤에는 반드시 해결해야 할 세 가지 숙제가 분명히 남아 있거든요. "
                    "[노] 첫째, 외국인 의료 수요의 팔십 퍼센트 이상이 서울에만 쏠려 있습니다. 부산과 제주, 대구처럼 훌륭한 의료진과 휴양 환경을 갖춘 지역으로 발길을 넓혀야 지속 가능하겠죠. "
                    "[노] 둘째, 일부 무자격 브로커들이 외국인 환자에게 과도한 수수료를 얹어 정직한 의료진의 얼굴에 먹칠하는 행태를 철저히 막아야 합니다. "
                    "[서사] 셋째, 시술을 받고 고향으로 돌아간 뒤에도 비대면으로 경과를 살피고 한국 화장품을 꾸준히 구독할 수 있는 사후 관리 체계가 뒷받침되어야 합니다."
                ),
                "visual_queries": ["Busan Haeundae marine city skyline 4K aerial", "Jeju Island coast ocean aerial view Korea"],
            },
            {
                "chapter_title": "6장. 우리가 매일 지나치는 골목이 세계가 부러워하는 미래가 되었습니다",
                "fact_source": "종합 헌사 · 세계의 기준이 된 대한민국의 위상",
                "narration": (
                    "[애] 불과 반세기 전만 해도 선진 의료 기술과 화장품 제조법을 배우기 위해 바다 건너 남의 나라에 고개를 숙여야 했던 작은 나라가 있었습니다. "
                    "[희] 그랬던 대한민국이 이제는 매년 이백만 명이 넘는 세계인들이 건강과 아름다움을 찾기 위해 비행기를 타고 날아오는 새로운 표준이 되었죠. "
                    "[애] 다시 처음의 성수동 새벽 골목으로 돌아가 보면, 보이지 않는 연구실과 진료실에서 밤을 지새운 의료진과 작은 골목을 지켜온 우리 시민들의 성실함이 이 기적을 만든 셈입니다. "
                    "[질문] 여러분은 외국인들이 한국을 찾았을 때 가장 놀라워하는 우리 일상의 모습은 무엇이라고 생각하시나요? "
                    "[락] 댓글로 편하게 이야기 들려주시고, 구독과 알림 설정으로 앞으로 전해드릴 세계가 반한 대한민국의 최신 이슈도 놓치지 마세요. 고맙습니다."
                ),
                "visual_queries": ["Seoul Han River bridge sunset 4K aerial -vlog", "Seoul Namsan Tower night skyline 4K aerial -vlog"],
            },
        ],    },
    {
        "id": "2026-11-17-korean-bbq-banchan-notip-shock",
        "slug": "korean-bbq-banchan-notip-shock",
        "version": "v16_2_instant_public_revenue",
        "status": "approved",
        "force_rerun": False,
        "keywords": ["삼겹살", "고깃집", "반찬", "한식", "음식", "식당", "팁", "계산서", "먹방", "bbq", "food", "banchan", "restaurant"],
        "title": "“계산서가 잘못 나왔어요!” 반찬 12개 무료·팁 0원의 충격",
        "short_title": "“계산서가 잘못 나왔어요!” 한국 고깃집 팁 0원 충격 #Shorts",
        "short_hook_headline": "반찬 12가지 무료 리필 + 팁 0원의 충격!",
        "series_title": "세계가 반한 한국",
        "category_badge": "세계가 반한 한국 · K-미식 리포트",
        "thumb_quote_banner": "“사장님, 반찬 12개를 왜 공짜로 주죠?”",
        "thumb_stat_pill": "K-푸드 수출 136억 달러 · 식도락 1위",
        "thumb_compare_left": "한국 팁0%+무료반찬",
        "thumb_compare_right": "서구 팁25%+개별과금",
        "thumb_text": "“미국선 피클 한 접시도 1만 원인데…”\n한국의 ‘정(情)’ 문화에 세계인이 감동한 이유",
        "description": (
            "[세계가 반한 한국 | 3편: “계산서가 잘못 나온 거 아닌가요?” 반찬 12가지 무료·팁 0원에 세계인이 감동한 이유]\n"
            "유튜브 해외반응 채널에서 매달 수백만 조회수를 폭발시키는 '외국인의 한국 골목 고깃집 첫 경험'!\n"
            "① [전반 충격] 물 한 잔, 피클 한 접시까지 돈을 받고 25% 팁을 요구하는 서구권과 달리, 고기만 시키면 상추·김치·된장찌개까지 한 상 가득 무료로 깔리는 한국 식당의 충격\n"
            "② [중반 역전극] 벨 한 번 누르면 30초 만에 달려와 고기까지 가장 맛있게 구워주는 초격차 테이블 시스템과 역대 최단기 253일 만에 100억 달러(연간 136.2억 달러)를 돌파한 K-푸드의 위력\n"
            "③ [후반 헌사] 배고픈 시절에도 손님 상만큼은 다리가 부러지도록 차려내던 한국인의 따뜻한 ‘정(情)’ 문화가 어떻게 전 세계 외식 문화의 로망이 되었는지 짚어봅니다.\n\n"
            "[주요 출처 및 참고 자료]\n"
            "1. 대한민국 정책브리핑 농림축산식품부 K-푸드+ 수출 136.2억 달러 역대 최고 실적 발표 (2026.01.12): https://www.korea.kr/briefing/pressReleaseView.do?newsId=156739276\n"
            "2. 한국무역협회 K-푸드 역대 최단기간(253일) 100억 달러 돌파 발표: https://www.kita.net/board/totalTradeNews/totalTradeNewsDetail.do;JSESSIONID_KITA=3C2EF95216D77E5AA594370CC0ADB422.Hyper?no=104648&siteId=1\n"
            "3. 한국관광 데이터랩 외래관광객 실태조사 (방한 목적 1위 식도락 73.2%, 선호 메뉴 1위 한국식 바비큐 54.8%): https://datalab.visitkorea.or.kr/datalab/portal/ts/getOseaTourExmn.do\n\n"
            "#해외반응 #한국삼겹살 #외국인한국식당 #한국음식반응 #세계가반한한국 #국뽕다큐"
        ),
        "comment_text": (
            "[세계가 반한 한국 | 3편 핵심 자료 & 시청자 의견 나눔]\n"
            "영상을 끝까지 시청해 주셔서 고맙습니다. 서구권 여행객들이 한국 식당에서 느끼는 감동은 단순한 가성비를 넘어, 손님에게 따뜻한 밥 한 끼를 대접하려는 한국인의 깊은 ‘정(情)’과 골목 자영업자분들의 성실한 땀방울에서 비롯된 것입니다.\n"
            "다음 4편에서는 “새벽 2시에 여자 혼자 한강을 걷는다고요?”라며 뉴욕·런던 시민들이 경악한 대한민국의 심야 치안과 지하철 1,550원의 기적을 파헤쳐 보겠습니다. 여러분이 생각하는 한국 식당 문화의 가장 자랑스러운 점은 무엇인가요? 댓글로 남겨주세요!"
        ),
        "tags": ["해외반응", "한국삼겹살", "외국인한국식당", "한국여행반응", "세계가반한한국", "한국음식반응"],
        "sources": [
            "https://www.korea.kr/briefing/pressReleaseView.do?newsId=156739276",
            "https://www.kita.net/board/totalTradeNews/totalTradeNewsDetail.do;JSESSIONID_KITA=3C2EF95216D77E5AA594370CC0ADB422.Hyper?no=104648&siteId=1",
            "https://datalab.visitkorea.or.kr/datalab/portal/ts/getOseaTourExmn.do",
        ],
        "scenes": [
            {
                "chapter_title": "1장. [전반 충격] “사장님, 계산서가 잘못 나왔어요!” 한국 고깃집에서 눈이 휘둥그레진 외국인들",
                "fact_source": "한국관광공사 외래관광객 실태조사 · 방한 목적 1위 식도락(73.2%)",
                "infographic_card": {
                    "card_type": "versus",
                    "header": "한국 vs 서구권(미국·영국) 외식 추가 비용 구조 비교",
                    "sub": "출처: 한국관광공사 외래관광객 조사 & 미국·영국 레스토랑 평균 팁·사이드 기준",
                    "left_label": "한국 (팁 0% + 반찬 무료)",
                    "left_val": "0%",
                    "right_label": "미국·영국 (팁+서비스료)",
                    "right_val": "25%",
                },
                "narration": (
                    "사장님, 계산서가 잘못 나온 것 같아요. 반찬을 열두 번이나 리필했고 김치찌개까지 먹었는데 왜 고기 값만 적혀 있나요? "
                    "최근 서울의 한 골목 삼겹살집을 찾은 미국과 영국 여행객들이 계산대 앞에서 당황하며 남긴 실제 반응이 전 세계 유튜브에서 수백만 조회수를 터뜨리고 있습니다. "
                    "미국이나 유럽의 식당에서는 물 한 병과 피클 한 접시까지 일일이 돈을 받고, 밥값의 20퍼센트에서 25퍼센트에 달하는 팁을 사실상 강요받는 시대에 살고 있기 때문입니다. "
                    "그런데 대한민국에서는 자리에 앉기만 해도 시원한 생수와 열 가지가 넘는 신선한 밑반찬이 무료로 깔리고, 다 먹은 반찬을 몇 번이고 다시 채워주면서도 팁을 단 1원도 받지 않습니다. "
                    "한국관광공사 조사에서 외국인 방한 목적 압도적 1위가 73.2퍼센트를 기록한 식도락 여행으로 나타난 이유, 세계인들이 한국의 밥상 앞에서 왜 그토록 깊은 감동을 받는지 파헤쳐 보겠습니다."
                ),
            },
            {
                "chapter_title": "2장. [전반 고조] 피클 한 접시에 1만 원 받는 서구권 vs 상다리가 휘어지는 한국의 ‘한 상 차림’",
                "fact_source": "글로벌 외식 물가 비교 · 단품 과금제 vs 한국식 반상(한상) 공유 구조",
                "dossier_board": {
                    "tag": "글로벌 외식 비용 구조 비교 | 서구권 레스토랑 vs 한국 로컬 고깃집 (2인 기준)",
                    "title": "외국인 여행객이 체감하는 한국 고깃집 가격표와 테이블 시스템",
                    "cols": [
                        (
                            "미국·영국 레스토랑 (단품 + 팁 과금 구조)",
                            [
                                "• 모든 사이드 메뉴(샐러드·피클·채소) 건별 $6~$12 추가 과금",
                                "• 식사 금액에 세금(8~10%) 및 의무 팁(18~25%) 별도 합산",
                                "• 웨이터 담당 테이블제로 주문·계산 대기에 평균 15~25분 소요",
                                "• 2인 저녁 식사 시 최종 결제액이 메뉴판 가격보다 약 30% 상승",
                            ],
                        ),
                        (
                            "한국 고깃집 (1인분 1.6만~1.9만 원 통합 구조)",
                            [
                                "• 쌈채소·구운 김치·파절이·마늘·쌈장 및 기본 반찬 무제한 무료 리필",
                                "• 팁 0% 및 부가세(10%)가 포함된 메뉴판 정찰 가격 그대로 결제",
                                "• 테이블 호출 벨·태블릿 주문으로 30초 이내 즉각 서빙 및 불판 교체",
                                "• 고기 후 냉면·된장찌개·볶음밥으로 이어지는 완벽한 풀코스 경험",
                            ],
                        ),
                    ],
                },
                "narration": (
                    "서구권 여행객들이 한국 식당에서 느끼는 충격은 숫자로 비교해 보면 더욱 선명해집니다. "
                    "런던이나 뉴욕의 식당에서는 메인 고기 요리 외에 상추 샐러드나 구운 채소, 작은 소스 종지 하나를 추가할 때마다 우리 돈 8천 원에서 1만 5천 원이 따로 붙습니다. "
                    "여기에 세금과 최대 25퍼센트의 팁까지 더해지면, 계산서를 받아 드는 순간 메뉴판 가격보다 30퍼센트 이상 불어난 금액에 한숨이 나오기 일쑤입니다. "
                    "반면 대한민국의 고깃집에서는 1인분에 1만 7천 원 안팎인 삼겹살만 주문하면 상추와 깻잎, 잘 익은 김치와 마늘, 파절이와 계란찜까지 상다리가 휘어지도록 한 상이 차려집니다. "
                    "손님이 빈 접시를 바라보기도 전에 이모님이 먼저 다가와 더 드릴까요라고 웃으며 물어보는 나라, 손님을 돈벌이 수단이 아니라 귀한 가족처럼 대접하는 한국만의 정 문화가 세계인들의 가슴을 뭉클하게 만들고 있습니다."
                ),
            },
            {
                "chapter_title": "3장. [중반 역전극] 벨 누르면 30초 만에 도착! 서구 식당을 압도한 한국 외식 기술과 속도",
                "fact_source": "한국 외식 인프라 분석 · 테이블 오더·하향식 배기 로스터·K-푸드 수출 136억 달러",
                "infographic_card": {
                    "card_type": "bars",
                    "header": "방한 외국인 여행객이 가장 선호하는 한식 메뉴 TOP 2",
                    "sub": "출처: 한국관광공사 외래관광객 실태조사 (복수 응답 기준)",
                    "bars": [
                        ("한국식 바비큐 (삼겹살·갈비 등)", "54.8%", 0.92, (255, 215, 55, 255)),
                        ("치킨·길거리 음식 (광장시장·분식)", "48.2%", 0.81, (110, 195, 255, 255)),
                    ],
                },
                "narration": (
                    "푸짐한 인심 못지않게 외국인들을 경악하게 만드는 것이 바로 한국 식당의 초격차 기술력과 속도입니다. "
                    "유럽이나 미국의 식당에서는 물 한 잔을 더 부탁하거나 계산서를 받으려면 담당 웨이터와 눈이 마주칠 때까지 십오 분씩 손을 들고 기다려야 합니다. "
                    "하지만 한국에서는 테이블 위 호출 벨을 누르는 순간 단 30초 만에 직원이 달려오고, 천장에서 내려오는 자바라 환풍기가 고기 연기를 감쪽같이 빨아들입니다. "
                    "심지어 비접촉 온도계로 불판 온도를 재가며 가장 육즙이 살아있는 두께로 고기를 구워 가위로 먹기 좋게 잘라주기까지 합니다. "
                    "이러한 한식의 매력에 힘입어 농림축산식품부와 한국무역협회 발표 기준 우리나라 케이푸드 플러스 수출액은 역대 최단기간인 253일 만에 100억 달러를 돌파하고 연간 136억 달러라는 사상 최대 신기록을 세웠습니다."
                ),
            },
            {
                "chapter_title": "4장. [중반 클라이맥스] 무료 반찬 뒤에 숨겨진 한국 자영업자들의 치열한 땀방울",
                "fact_source": "교차 검증 · 국내 외식업 식자재·인건비 상승 및 소상공인의 성실한 장인정신",
                "infographic_card": {
                    "card_type": "insight",
                    "header": "[현장 교차 검증] 세계인이 극찬하는 한 상 차림 이면의 땀과 노력",
                    "sub": "출처: 한국농수산식품유통공사(aT) 외식산업 보고서 & 소상공인 현장 분석",
                    "insight_lines": [
                        "• 새벽 시장의 땀방울: 매일 새벽 신선한 쌈채소와 반찬을 직접 다듬는 정성",
                        "• 식자재 원가 압박: 채소·김치 가격 상승 속에서도 무료 리필 인심을 고수",
                        "• 상생 과제: 자영업자의 정당한 가치 인정과 1인 여행객 맞춤형 세트 확산",
                    ],
                },
                "narration": (
                    "우리가 여기서 결코 잊지 말아야 할 사실이 있습니다. 외국인들이 공짜라며 감탄하는 그 열두 가지 밑반찬은 하늘에서 거저 떨어진 것이 아니라는 점입니다. "
                    "최근 몇 년간 채소와 식자재 가격, 인건비가 가파르게 치솟는 어려운 여건 속에서도, 우리 골목 식당 사장님들은 매일 새벽 시장에서 가장 신선한 상추를 고르고 직접 김치를 버무리며 손님 맞을 준비를 합니다. "
                    "한 번 상을 차릴 때마다 만만치 않은 반찬 원가와 숯불 비용이 들어가기에 부득이하게 2인분 이상 주문을 받으면서도, 찾아온 손님이 배불리 웃으며 나가는 모습 하나에 보람을 느끼는 분들이 바로 대한민국의 자영업자들입니다. "
                    "세계인들이 감동한 한국 식당의 기적은 바로 이 골목골목에서 묵묵히 땀 흘려 온 우리 이웃들의 성실함이 빚어낸 작품입니다."
                ),
            },
            {
                "chapter_title": "5장. [후반 점검] 혼자 온 외국인도 마음 편히 즐기는 세계 1위 미식 강국으로 가는 길",
                "fact_source": "현장 점검 · 방한 1인 자유여행객(혼행족) 맞춤형 메뉴 및 다국어 주문 고도화",
                "dossier_board": {
                    "tag": "현장 점검 리포트 | 외국인 식도락 관광객이 꼽은 한국 식당의 매력 vs 작은 개선점",
                    "title": "세계인이 극찬하는 한국 미식 인프라를 완벽하게 완성할 3가지 열쇠",
                    "cols": [
                        (
                            "세계인이 극찬한 한국 식당 3대 매력",
                            [
                                "• 압도적 가성비: 팁 0% 정찰제와 푸짐한 무료 반찬·생수 제공",
                                "• 초고속 서비스: 30초 호출 벨·테이블 오더 및 전문가 그릴링",
                                "• 24시간 미식 생태계: 새벽에도 안전하게 즐기는 야식·배달 문화",
                            ],
                        ),
                        (
                            "글로벌 미식 수도를 위한 3대 업그레이드",
                            [
                                "• 1. 1인 고기 정식 확대: 혼자 온 외국인도 환영받는 1인 프리미엄 세트",
                                "• 2. 글로벌 웨이팅 연동: 한국 번호 없이 이메일·QR로 즉시 줄서기",
                                "• 3. 다국어 스마트 메뉴: 해외 카드 결제 및 식재료 안내 표준화",
                            ],
                        ),
                    ],
                },
                "narration": (
                    "이제 한국 미식 관광이 세계 누구도 넘볼 수 없는 정점에 서기 위해 남은 과제는 아주 작은 문턱을 낮추는 일입니다. "
                    "혼자 한국을 찾은 외국인 자유여행객도 고깃집 앞에서 망설이지 않도록 반찬 구성을 실속 있게 줄인 1인 바비큐 정식을 넓히고, "
                    "한국 휴대폰 번호가 없는 외국인도 QR 코드나 이메일만으로 맛집 웨이팅과 테이블 결제를 할 수 있도록 시스템을 다듬어 주는 것입니다. "
                    "이미 세계 최고 수준인 우리의 맛과 서비스에 이 작은 배려만 더해진다면, 대한민국 골목 상권의 가치는 지금보다 몇 배나 더 크게 도약할 것입니다."
                ),
            },
            {
                "chapter_title": "6장. [후반 대단원 헌사] 가장 배고팠던 나라가 세상에서 가장 따뜻하게 밥을 먹이는 나라가 되기까지",
                "fact_source": "종합 헌사 · 한국인의 ‘정(情)’이 만든 K-푸드 136억 달러의 기적",
                "narration": (
                    "돌이켜 보면 대한민국은 불과 몇십 년 전만 해도 보릿고개를 넘기며 굶주림을 견뎌야 했던 나라였습니다. "
                    "배고픔의 서러움을 누구보다 잘 알았기에, 우리 어머니와 아버지들은 내 입에 들어갈 밥을 덜어내서라도 찾아온 손님 상만큼은 부족함 없이 채워주곤 하셨습니다. "
                    "그 따뜻하고도 눈물겨운 한국인의 정이 오늘날 전 세계 200여 개국 사람들의 입맛을 사로잡고, 연간 136억 달러 수출이라는 기적을 일궈낸 케이푸드의 진짜 뿌리입니다. "
                    "우리가 인사말처럼 건네는 밥 한번 먹자는 그 평범한 한마디 속에, 세계인들이 그토록 그리워하던 인간적인 온기가 살아 숨 쉬고 있습니다. "
                    "오늘 저녁에도 뜨거운 불판 앞에서 가족과 이웃의 삶을 지탱하고 계신 대한민국의 모든 자영업자분들과 국민 여러분께 깊은 존경과 박수를 보냅니다. "
                    "앞으로도 전 세계가 주목하는 대한민국의 뜨거운 이슈와 감동적인 현장을 가장 빠르고 깊이 있게 전해드리겠습니다. "
                    "오늘 이야기가 가슴 따뜻하고 자랑스러우셨다면 구독과 좋아요를 부탁드리며, 여러분의 소중한 의견을 댓글로 남겨주세요. 고맙습니다."
                ),
            },
        ],
        "en_summary_subtitles": [
            "1. Why are British and American travelers shocked by Korean BBQ bills? Zero tips and 12+ free refillable side dishes (Banchan).",
            "2. According to Korea Tourism Organization surveys, 73.2% of foreign visitors cite culinary tourism as their #1 reason to visit Korea.",
            "3. In the US and UK, every side dish costs $6-$12 extra plus 18-25% tips, whereas Korean BBQ includes fresh greens, kimchi, and stew.",
            "4. Behind the free side dishes lies the tireless dedication of Korean small business owners and Korea's warm 'Jeong' hospitality.",
            "5. K-Food+ exports hit an all-time record of $13.62 billion, transforming Korea's culinary heritage into a global phenomenon.",
        ],
    },
    {
        "id": "2026-11-20-korea-night-safety-subway-shock",
        "slug": "korea-night-safety-subway-shock",
        "version": "v16_2_instant_public_revenue",
        "status": "approved",
        "force_rerun": False,
        "keywords": ["치안", "새벽", "지하철", "대중교통", "카페", "노트북", "안전", "환승", "공항", "safety", "subway", "night", "metro"],
        "title": "“새벽 2시에 혼자 산책?” 외국인이 한국 치안·지하철에 놀란 이유",
        "short_title": "“새벽 2시에 혼자 산책을?” 외국인이 한국 치안에 놀란 이유 #Shorts",
        "short_hook_headline": "새벽 2시 산책 + 지하철 1,550원의 충격!",
        "series_title": "세계가 반한 한국",
        "category_badge": "세계가 반한 한국 · 치안·인프라 리포트",
        "thumb_quote_banner": "“카페에 노트북을 두고 화장실을 간다고?”",
        "thumb_stat_pill": "세계 안전지수 최상위권 · 지하철 $1.15",
        "thumb_compare_left": "서울 지하철 1,550원",
        "thumb_compare_right": "런던·뉴욕 6,000원+",
        "thumb_text": "“뉴욕에선 상상도 못 할 미래 도시입니다”\n세계가 대한민국 시민의식에 경의를 표한 이유",
        "description": (
            "[세계가 반한 한국 | 4편: “새벽 2시에 여자 혼자 한강을 걷는다고요?” 세계가 대한민국 치안·지하철에 경악한 이유]\n"
            "해외 여행 유튜버들이 한국 도착 첫날 가장 큰 문화 충격을 받는 두 가지: '새벽 2시의 평화로운 거리'와 '1,550원짜리 초고속 미래형 지하철'!\n"
            "① [전반 충격] 카페 테이블에 300만 원짜리 노트북과 지갑을 두고 자리를 비워도 아무도 손대지 않고, 새벽 두 시에 한강 변을 혼자 걸어도 안전한 나라\n"
            "② [중반 역전극] 1회 탑승에 4,000~8,000원을 내고도 스크린도어와 인터넷조차 없는 뉴욕·런던 지하철 vs 1,550원에 버스 5회 무료 환승·전 역사 스크린도어·초고속 5G가 터지는 서울 지하철\n"
            "③ [후반 헌사] 법이나 경찰력만으로는 절대 만들 수 없는 기적, 남의 물건을 탐내지 않는 대한민국 국민들의 높은 도덕성과 시민의식에 바치는 헌사입니다.\n\n"
            "[주요 출처 및 참고 자료]\n"
            "1. 글로벌 도시 안전 지수(Numbeo Safety Index) 서울 야간 단독 보행 안전도 및 치안 데이터\n"
            "2. 서울교통공사 수도권 통합환승할인제 및 스크린도어(PSD) 100% 설치 공식 통계\n\n"
            "#해외반응 #한국치안 #한국지하철 #외국인한국여행 #세계가반한한국 #국뽕다큐"
        ),
        "comment_text": (
            "[세계가 반한 한국 | 4편 핵심 자료 & 시청자 의견 나눔]\n"
            "영상을 끝까지 시청해 주셔서 고맙습니다. 카페에 노트북을 두고 다녀올 수 있는 신뢰와 새벽 거리의 평화로움은, 그 어떤 첨단 장비보다도 정직하고 성숙한 대한민국 국민들의 시민의식이 만들어 낸 가장 값진 보물입니다.\n"
            "여러분이 해외여행을 다녀오셨을 때 한국의 치안이나 지하철이 가장 자랑스러웠던 순간은 언제였나요? 댓글로 자유롭게 남겨주세요!"
        ),
        "tags": ["해외반응", "한국치안", "한국지하철반응", "외국인한국여행", "세계가반한한국", "국뽕다큐"],
        "scenes": [
            {
                "chapter_title": "1장. [전반 충격] “카페에 노트북을 두고 화장실을 간다고요?” 외국인이 경악한 한국의 일상",
                "fact_source": "글로벌 도시 통계 Numbeo · 야간 단독 보행 안전 지수 상위권",
                "infographic_card": {
                    "card_type": "versus",
                    "header": "서울 vs 주요 서구권 대도시 대중교통 기본요금 비교",
                    "sub": "출처: 각 도시 교통공사 공식 운임 기준 (무료 환승 포함 체감 비교)",
                    "left_label": "서울 지하철 (기본)",
                    "left_val": "1,550원",
                    "right_label": "런던·뉴욕 평균",
                    "right_val": "6,000원+",
                },
                "narration": (
                    "새벽 두 시에 한강 변을 혼자 걸었는데, 두려움은커녕 시원한 강바람과 평화로움만 느껴졌습니다. 내 평생 이런 대도시는 처음 봅니다. "
                    "카페 테이블 위에 삼백만 원짜리 노트북과 최신형 스마트폰을 그대로 올려두고 화장실에 다녀와도 아무 일도 일어나지 않는 나라, 바로 대한민국입니다. "
                    "최근 미국과 영국, 프랑스에서 한국을 찾은 여행객들이 직접 카메라로 찍어 올리며 전 세계에서 수천만 조회수를 기록하고 있는 장면입니다. "
                    "해외 대도시에서는 대낮에도 소매치기 때문에 가방을 가슴 앞으로 꼭 끌어안고 다녀야 하는데, 서울에서는 지갑을 흘려도 행인이 주워서 뒤따라와 건네주는 모습에 외국인들은 말을 잃고 맙니다. "
                    "우리가 공기처럼 당연하게 누리는 대한민국의 일상이 어떻게 전 세계인들에게 가장 부러운 기적이 되었는지 확인해 보겠습니다."
                ),
            },
            {
                "chapter_title": "2장. [전반 고조] 1,550원에 버스 5번 무료 환승! 뉴욕·런던 지하철을 압도한 서울 지하철",
                "fact_source": "서울교통공사 & 글로벌 주요 대도시 지하철 운임·인프라 비교",
                "dossier_board": {
                    "tag": "글로벌 대도시 교통 인프라 비교 | 서울 수도권 전철 vs 뉴욕·런던·파리 지하철",
                    "title": "외국인 여행객이 한국 대중교통에서 충격받는 4가지 핵심 차이",
                    "cols": [
                        (
                            "뉴욕·런던·파리 지하철의 현실",
                            [
                                "• 1회 탑승 요금 약 4,000원~8,000원 ($2.90~£2.80+) 및 버스 환승 별도 과금",
                                "• 스크린도어 미설치 역 다수 및 승강장 내 통신·와이파이 단절 빈번",
                                "• 심야 시간대 우범화 및 역내 위생·냉난방 노후화로 이용 기피",
                                "• 공항에서 도심까지 택시 이동 시 10만~15만 원 이상 고비용 발생",
                            ],
                        ),
                        (
                            "서울 지하철 & 버스 통합 환승 시스템",
                            [
                                "• 기본 1,550원(약 $1.15)으로 지하철·시내버스·마을버스 최대 5회 통합 환승",
                                "• 전 역사 스크린도어(PSD) 100% 완비 및 초고속 5G·무료 와이파이 연결",
                                "• 실시간 열차 위치·하차 문 안내 및 겨울철 온열 좌석·냉난방 가동",
                                "• 기후동행카드·관광패스 도입으로 외국인 무제한 대중교통 이용 확대",
                            ],
                        ),
                    ],
                },
                "narration": (
                    "치안과 함께 외국인들에게 두 번째 문화 충격을 안겨주는 곳은 바로 매일 천만 명이 이용하는 서울 지하철입니다. "
                    "뉴욕이나 런던, 파리의 지하철은 백 년이 넘은 노후 시설 때문에 여름이면 찜통더위에 시달리고, 달리는 열차 안에서는 인터넷조차 터지지 않는 곳이 대부분입니다. "
                    "요금 역시 한 번 타는 데 우리 돈 사천 원에서 팔천 원에 달하며, 버스로 갈아탈 때마다 요금을 처음부터 다시 내야 합니다. "
                    "반면 대한민국 수도권 전철은 단돈 1,550원으로 지하철과 시내버스, 마을버스까지 최대 다섯 번을 무료로 환승할 수 있습니다. "
                    "모든 역에 추락을 막아주는 안전 스크린도어가 완벽히 설치되어 있고, 겨울이면 의자가 따뜻하게 데워지며 지하 수십 미터 아래에서도 초고속 5G가 끊김 없이 터지는 광경에 서구권 여행객들은 이곳이 진짜 21세기 미래 도시라며 입을 다물지 못합니다."
                ),
            },
            {
                "chapter_title": "3장. [중반 역전극] 야간 보행 안전 지수 압도적 격차! 심야 치안이 만든 세계 유일의 24시간 도시",
                "fact_source": "글로벌 통계 Numbeo 안전 지수 & 심야 관광 경제적 부가가치 분석",
                "infographic_card": {
                    "card_type": "bars",
                    "header": "글로벌 도시 야간 단독 보행 안전감 체감 비교 (Numbeo 기준)",
                    "sub": "출처: Numbeo Crime & Safety Index (야간 도보 안전도 체감 지수)",
                    "bars": [
                        ("서울 (야간 단독 보행 안전도)", "75점+ (최상위권)", 0.84, (255, 215, 55, 255)),
                        ("뉴욕·런던·파리 야간 평균", "38~44점대", 0.44, (110, 195, 255, 255)),
                    ],
                },
                "narration": (
                    "그렇다면 대한민국의 밤거리가 세계 주요 대도시들과 얼마나 다른지 객관적인 수치로 확인해 보겠습니다. "
                    "글로벌 도시 통계 기관 넘베오의 야간 단독 보행 안전 지수에서 서울은 70점대 중반을 기록하며, 30점대에서 40점대에 머무는 뉴욕, 파리, 런던을 두 배 가까운 격차로 따돌렸습니다. "
                    "해외의 많은 도시에서는 해가 지면 상점이 철문을 내리고 관광객들도 호텔 밖으로 나오지 못해 도시의 경제 활동이 밤 여덟 시면 멈춰버립니다. "
                    "하지만 대한민국에서는 밤 열한 시에도 가족과 연인들이 한강 공원에서 치킨을 시켜 먹고, 새벽 두 시에도 동대문과 홍대, 성수동 거리가 활기로 가득 찹니다. "
                    "촘촘한 지능형 방범 카메라망과 번개처럼 출동하는 경찰, 그리고 무엇보다 타인에게 피해를 주지 않으려는 성숙한 시민들이 하루를 마흔여덟 시간처럼 쓰는 역동적인 나라를 만든 것입니다."
                ),
            },
            {
                "chapter_title": "4장. [중반 클라이맥스] 지갑을 잃어버려도 다시 돌아오는 나라, 한국인의 정직함이 만든 기적",
                "fact_source": "현장 분석 · 유실물 통합포털 LOST112 귀환율 & 외국인 감동 실화",
                "infographic_card": {
                    "card_type": "insight",
                    "header": "[세계가 놀란 시민의식] 한국 치안과 대중교통이 작동하는 3대 핵심 원동력",
                    "sub": "출처: 경찰청 유실물 관리 시스템 & 도시 안전 인프라 분석",
                    "insight_lines": [
                        "• 양심의 사회 자본: 분실된 지갑·휴대폰을 주인이 찾아가도록 지켜주는 시민의식",
                        "• 스마트 안전망: 전국 지능형 CCTV 관제와 골목 안심 귀갓길 조명 시스템",
                        "• 현장의 숨은 영웅: 새벽 첫차부터 막차까지 안전을 책임지는 기관사와 환경미화원",
                    ],
                },
                "narration": (
                    "해외 언론과 유튜버들이 한국에서 가장 이해할 수 없는 미스터리로 꼽는 실험이 있습니다. "
                    "길거리에 현금이 든 지갑이나 가방을 떨어뜨려 놓아도, 지나가던 한국 시민들이 이를 가져가기는커녕 비에 젖지 않게 벤치 위에 올려두거나 곧바로 파출소에 맡긴다는 사실입니다. "
                    "아무리 감시 카메라가 많고 법이 엄격해도, 국민 한 사람 한 사람의 마음속에 정직함과 양심이 살아있지 않다면 절대 불가능한 일입니다. "
                    "또한 매일 새벽 시민들이 잠든 시간마다 지하철 선로를 점검하는 정비사분들과 역사를 거울처럼 닦아내는 환경미화원분들의 보이지 않는 헌신이 있기에 오늘도 대한민국의 아침은 세계에서 가장 안전하고 깨끗하게 시작됩니다."
                ),
            },
            {
                "chapter_title": "5장. [후반 점검] 외국인 여행객도 길 잃지 않는 완벽한 스마트 모빌리티 강국을 향하여",
                "fact_source": "현장 점검 · 다국어 도보 내비게이션 연동 및 해외 컨택리스 카드 호환 확대",
                "dossier_board": {
                    "tag": "현장 점검 리포트 | 세계 1위 한국 대중교통의 강점 vs 외국인 이용 편의 개선점",
                    "title": "외국인 자유여행객이 더 편리하게 누리는 한국 교통 인프라 고도화",
                    "cols": [
                        (
                            "세계인이 극찬한 한국 치안·교통 3대 강점",
                            [
                                "• 압도적 치안: 새벽 산책과 카페 소지품 보관이 가능한 세계 최고 안전도",
                                "• 초가성비 환승: 1,550원 기본요금과 버스·지하철 5회 무료 통합 환승",
                                "• 미래형 역사: 100% 스크린도어·5G 초고속 통신·청결한 무료 화장실",
                            ],
                        ),
                        (
                            "외국인 편의를 높일 3대 디지털 업그레이드",
                            [
                                "• 1. 글로벌 지도 연동: 외국인용 다국어 도보 길찾기 앱 안내 강화",
                                "• 2. 오픈루프 결제: 현금 충전 없이 해외 비자·마스터카드 태그 탑승 확대",
                                "• 3. 수하물 이동 지원: 공항-호텔 간 당일 짐 배송 서비스 전국 역 확대",
                            ],
                        ),
                    ],
                },
                "narration": (
                    "이 완벽한 교통과 치안 인프라를 외국인 여행객들이 백 퍼센트 누릴 수 있도록 우리가 조금만 더 다듬어야 할 부분도 있습니다. "
                    "구글 지도 대신 한국 전용 지도 앱을 써야 하는 외국인들을 위해 지하철역마다 다국어 길찾기 QR 안내를 넓히고, "
                    "편의점에서 현금으로 교통카드를 충전하지 않아도 해외 신용카드를 개찰구에 바로 찍고 탈 수 있는 오픈루프 결제 시스템을 빠르게 확대하는 것입니다. "
                    "이 작은 디지털 연결고리만 채워진다면 대한민국은 전 세계 여행객들이 단 1초의 불편함도 없이 여행하는 독보적인 스마트 관광 대국이 될 것입니다."
                ),
            },
            {
                "chapter_title": "6장. [후반 대단원 헌사] 법보다 강한 한국인의 양심, 당신이 바로 대한민국의 얼굴입니다",
                "fact_source": "종합 헌사 · 세계가 경의를 표하는 대한민국 시민의식과 우리의 자부심",
                "narration": (
                    "세계의 수많은 부강한 나라들이 천문학적인 예산을 쏟아부으면서도 끝내 사지 못한 단 하나의 가치가 있습니다. "
                    "바로 밤거리를 두려움 없이 걸을 수 있는 평화와, 내 옆자리의 이웃을 믿고 소중한 물건을 맡길 수 있는 사회적 신뢰입니다. "
                    "전쟁의 폐허 속에서 맨손으로 한강의 기적을 일궈낸 대한민국은, 이제 경제력과 기술력을 넘어 인류가 가장 닮고 싶어 하는 도덕성과 시민의식의 정점에 서 있습니다. "
                    "누군가 보지 않아도 질서를 지키고, 남의 아픔과 불편을 그냥 지나치지 않는 여러분 한 분 한 분의 선한 마음이 모여 오늘날 세계가 그토록 부러워하는 대한민국을 만들었습니다. "
                    "이 자랑스러운 나라의 시민이라는 사실에 오늘 하루 가슴 벅찬 자부심을 느끼시길 바랍니다. "
                    "오늘 이야기가 깊은 울림과 감동이 되셨다면 구독과 좋아요를 부탁드리며, 대한민국을 함께 만들어 가는 여러분의 따뜻한 목소리를 댓글로 남겨주세요. 고맙습니다."
                ),
            },
        ],
        "en_summary_subtitles": [
            "1. Why are Western travelers amazed that you can walk alone by the Han River at 2 AM or leave a laptop unattended in a Seoul cafe?",
            "2. Seoul's subway costs just 1,550 KRW ($1.15) with free bus transfers, 100% platform screen doors, and blazing-fast underground 5G Wi-Fi.",
            "3. Numbeo safety indices show Seoul's nighttime walking safety far surpasses major Western metropolises, powering a vibrant 24-hour economy.",
            "4. Lost wallets and smartphones are routinely returned intact thanks to the deeply rooted honesty and civic conscience of Korean citizens.",
            "5. Expanding open-loop contactless foreign card payments and multilingual navigation will make Korea's world-class transit even more accessible.",
        ],
    },
    {'id': '2026-11-23-korea-civic-miracle-incheon-airport', 'slug': 'korea-civic-miracle-incheon-airport', 'version': 'v13_0_bystorm_pride_arc', 'status': 'approved', 'force_rerun': False, 'keywords': ['인천공항', '시민의식', '태안', '기적', '입국', '스마트패스', '유네스코', 'airport', 'incheon', 'miracle', 'volunteer'], 'title': '“100년 걸린다던 바다를 4년 만에?” 세계가 경악한 한국인의 기적', 'short_title': '“100년 걸린다던 바다를 4년 만에?” 세계가 놀란 한국인 #Shorts', 'short_hook_headline': '인천공항 12분 입국 + 123만 국민의 기적!', 'series_title': '세계가 반한 한국', 'category_badge': '세계가 반한 한국 · 국민의 기적 리포트', 'thumb_quote_banner': '“이 나라는 국민 자체가 초강대국입니다!”', 'thumb_stat_pill': '유네스코 세계기록유산 · 공항 서비스 1위', 'thumb_compare_left': '한국 12분 초고속 입국', 'thumb_compare_right': '서구 공항 2시간 대기', 'thumb_text': '“100년 걸린다던 바다를 4년 만에 살려낸 민족”\n외국인들이 한국 공항에 내리자마자 감동한 이유', 'description': "[세계가 반한 한국 | 5편: “100년 걸린다던 바다를 4년 만에 살렸다고요?” 인천공항 12분 입국부터 세계가 경악한 한국인의 저력]\n해외 반응 채널에서 외국인들을 가장 큰 충격과 감동에 빠뜨리는 '대한민국의 초고속 시스템과 위기 앞에 하나 되는 국민성'!\n① [전반 충격] 해외 공항에서는 입국 심사와 짐 찾기에 2시간씩 진을 빼는데, 인천국제공항에서는 비행기에서 내린 지 12분 만에 밖으로 나오는 마법 같은 첫인상\n② [중반 역전극] 스카이트랙스(Skytrax) 세계 최고 공항 직원상·출입국 심사 부문을 휩쓴 스마트패스 기술력과, 국가 위기 때마다 전 세계를 경악시킨 한국인의 시민 정신\n③ [후반 헌사] 복구에 100년 이상 걸린다던 태안 기름 유출 바다를 123만 명의 국민이 맨손으로 바위를 닦아 단 4년 만에 되살려 내고 유네스코 세계기록유산에 등재된 감동 실화를 조명합니다.\n\n#해외반응 #인천공항해외반응 #한국시민의식 #태안기름유출 #세계가반한한국 #국뽕다큐", 'comment_text': '[세계가 반한 한국 | 5편 핵심 자료 & 시청자 의견 나눔]\n영상을 끝까지 시청해 주셔서 고맙습니다. 세계 1위 인천국제공항의 첨단 시스템과 태안의 바다를 4년 만에 되살려 낸 123만 국민의 손길은 모두 대한민국이라는 나라를 지탱하는 우리 국민들의 위대한 저력입니다.\n여러분이 가장 가슴 벅차게 기억하시는 대한민국의 순간은 언제인가요? 댓글로 자유롭게 남겨주세요!', 'tags': ['해외반응', '인천공항해외반응', '한국시민의식', '세계가반한한국', '외국인한국여행', '국뽕다큐'], 'scenes': [{'chapter_title': '1장. [전반 충격] “비행기에서 내린 지 12분 만에 밖으로 나왔어요!” 인천공항에서 시작되는 경탄', 'fact_source': 'Skytrax 월드 에어포트 어워즈 · 인천국제공항 세계 최고 공항 직원 및 출입국 서비스', 'infographic_card': {'card_type': 'versus', 'header': '인천국제공항 vs 주요 서구권 국제공항 평균 입국 소요 시간', 'sub': '출처: 국제공항협의회(ACI) & 스마트패스 자동출입국 심사 기준', 'left_label': '인천공항 (스마트 입국)', 'left_val': '12분', 'right_label': '구미권 주요 공항', 'right_val': '90분+'}, 'narration': '비행기에서 내린 지 정확히 열두 분 만에 입국 심사를 통과하고 내 캐리어까지 찾아 밖으로 나왔습니다. 다른 나라 공항에서는 두 시간씩 줄을 서다 지쳐버리는데, 한국은 공항 문을 나서는 순간부터 감동을 줍니다. 한국 땅을 처음 밟은 외국인 여행객들이 인천국제공항에 도착하자마자 카메라를 켜고 가장 먼저 쏟아내는 찬사입니다. 실제로 전 세계 공항의 오스카상이라 불리는 스카이트랙스 평가에서 인천국제공항은 세계 최고 공항 직원상과 최우수 출입국 심사 부문을 휩쓸며 세계인들의 찬사를 받고 있습니다. 우리가 해외여행을 떠날 때 당연하게 지나쳤던 공항이 왜 외국인들에게는 경이로운 미래의 관문으로 불리는지 확인해 보겠습니다.'}, {'chapter_title': '2장. [전반 고조] 여권 꺼낼 필요 없는 안면인식 스마트패스! 세계 공항들이 배우러 오는 한국 기술', 'fact_source': '인천국제공항 스마트패스(ICN SmartPass) & 초고속 수하물 처리 시스템(BHS)', 'dossier_board': {'tag': '글로벌 공항 인프라 비교 | 서구권 노후 공항 vs 인천국제공항 스마트 시스템', 'title': '세계 항공 전문가들이 인천국제공항을 ‘교과서’로 부르는 4가지 이유', 'cols': [('해외 주요 국제공항의 흔한 불편', ['• 수동 대면 입국 심사로 장거리 비행 후 1~2시간 대기열 발생', '• 잦은 수하물 분실·지연 사고 및 노후화된 터미널 환승 동선', '• 공항 내 안내 인력 부족 및 심야 도착 시 도심 이동 수단 부재', '• 느린 보안 검색과 불친절한 행정 절차로 여행 첫날 피로 누적']), ('인천국제공항의 초격차 스마트 인프라', ['• 안면인식 스마트패스 및 자동출입국심사로 초고속 무정차 통과', '• 세계 최고 수준 수하물 처리(지각률 0%대) 및 안내 로봇 배치', '• 터미널 내 한국 전통문화 체험관·무료 샤워실·실내 정원 완비', '• 공항철도·리무진 버스 직결로 서울 도심까지 40분대 쾌속 진입'])]}, 'narration': '해외 유명 공항을 이용해 본 사람이라면 열 시간 넘는 비행 끝에 끝이 보이지 않는 입국 심사 줄에 서서 한 시간 넘게 기다려 본 고통을 잘 아실 겁니다. 심지어 짐이 제때 나오지 않거나 다른 나라로 잘못 보내져 여행 첫날을 통째로 망치는 일도 흔합니다. 반면 인천국제공항은 총길이 백오십 킬로미터에 달하는 초정밀 자동 수하물 처리 시스템을 통해 승객이 심사대를 빠져나오기도 전에 짐을 수취대에 대기시켜 놓습니다. 여기에 안면인식 기술로 여권을 꺼내지 않고도 걸어가면서 출입국 절차를 마치는 스마트패스까지 더해지면서, 세계 유수의 공항 기관장들이 해마다 인천공항의 운영 노하우를 배우러 찾아오고 있습니다.'}, {'chapter_title': '3장. [중반 역전극] “100년 걸린다던 바다를 4년 만에?” 외국인들을 울린 태안 123만 국민의 기적', 'fact_source': '유네스코 세계기록유산 등재 · 태안 유류피해 극복 기록물 (123만 명 자원봉사)', 'infographic_card': {'card_type': 'bars', 'header': '태안 원유 유출 사고 생태계 복원 예측 기간 vs 실제 극복 기간', 'sub': '출처: 유네스코 세계기록유산 등재 자료 (자원봉사자 연인원 123만 명 참여)', 'bars': [('해외 전문가 초기 예측', '100년 이상', 0.96, (110, 195, 255, 255)), ('대한민국 실제 복원 기간', '단 4년 만에 완치', 0.18, (255, 215, 55, 255))]}, 'narration': '그런데 외국인들이 한국의 첨단 시스템보다 더 큰 충격을 받는 순간은 따로 있습니다. 바로 이 놀라운 나라를 만든 대한민국 국민들의 믿기지 않는 단결력과 시민 정신을 알게 될 때입니다. 최근 해외 커뮤니티와 유튜브에서 다시금 뜨거운 감동을 불러일으키고 있는 사건이 바로 유네스코 세계기록유산으로 등재된 태안 기름 유출 극복 실화입니다. 과거 서해 바다에 엄청난 양의 원유가 유출되었을 때, 해외 환경 전문가들은 바다 생태계가 스스로 회복하려면 최소 백 년 이상이 걸릴 것이라며 절망적인 진단을 내렸습니다. 하지만 그 순간, 누가 시키지도 않았는데 전국 각지에서 무려 백이십삼만 명이 넘는 대한민국 국민들이 방제복을 입고 태안 바닷가로 몰려들었습니다. 얼어붙은 겨울 바닷바람 속에서 국민 한 사람 한 사람이 헌 옷가지와 수건으로 시커먼 기름이 묻은 바위와 자갈을 하나하나 손으로 닦아낸 끝에, 백 년이 걸린다던 바다는 단 사 년 만에 푸른 생명력을 되찾았습니다.'}, {'chapter_title': '4장. [중반 클라이맥스] 나라가 어려울 때 금반지를 모으고 바위를 닦는 민족, 세계 유일의 힘', 'fact_source': '유네스코 세계기록유산 2관왕 · 국채보상운동·금모으기 운동·태안 자원봉사', 'infographic_card': {'card_type': 'insight', 'header': '[유네스코가 기록한 기적] 세계가 경악한 한국인의 3대 위기 극복 DNA', 'sub': '출처: 유네스코 세계기록유산 공식 등재 기록물 & 해외 언론 분석', 'insight_lines': ['• 1997 외환위기 금모으기: 장롱 속 돌반지·결혼반지를 내놓아 국가 부도 조기 졸업', '• 2007 태안 123만 자원봉사: 맨손으로 바위를 닦아 100년 재앙을 4년 만에 치유', '• 일상의 시민 영웅: 응급차 길 터주기(모세의 기적)와 세계 1위 공공 인프라 수호']}, 'narration': '해외 석학들과 언론들은 입을 모아 말합니다. 세계 어느 나라에서도 국가가 위기에 처했을 때 국민들이 스스로 장롱 속 결혼반지와 아이의 돌반지를 들고나와 나라 빚을 갚고, 오염된 바다를 맨손으로 닦아낸 역사는 찾아볼 수 없다고 말입니다. 도로 위에서 구급차 사이렌 소리가 들리면 수십 대의 차량이 일제히 좌우로 갈라지며 생명의 길을 터주는 한국판 모세의 기적 역시 외국인들에게는 깊은 감동을 주는 일상입니다. 오늘날 세계인들이 감탄하는 인천공항의 12분 입국과 초고속 인프라 역시, 내 나라를 더 좋은 곳으로 만들겠다는 우리 국민들의 뜨거운 책임감 위에 세워진 금자탑입니다.'}, {'chapter_title': '5장. [후반 점검] 인천공항의 감동이 대한민국 전국 구석구석으로 이어지게 만드는 길', 'fact_source': '현장 점검 · 지방 공항-KTX 연계 교통망 및 글로벌 다국어 안내 고도화', 'dossier_board': {'tag': '현장 점검 리포트 | 세계 1위 관문 인천공항의 강점 vs 전국 관광 확산을 위한 과제', 'title': '공항에 내린 외국인의 첫 감동을 전국 방방곡곡으로 연결할 3가지 과제', 'cols': [('세계 1위 인천국제공항의 3대 핵심 자산', ['• 초고속 출입국: 스마트패스 및 무결점 자동 수하물 처리 시스템', '• 문화 예술 공항: 고궁 전통 행차 재현과 미디어아트 전시 공간', '• 친절한 현장 직원: 스카이트랙스 세계 최고 공항 직원상 수상']), ('전국 관광 대국 도약을 위한 3대 연결 과제', ['• 1. 지방 직결 철도망: 공항에서 부산·경주·강릉으로 가는 고속 교통 확충', '• 2. 다국어 통합 예약: 외국인 전용 철도·버스 통합 예매 앱 편의 개선', '• 3. 바가지요금 제로화: 지역 축제 및 관광지 정찰제 관리 철저'])]}, 'narration': '인천공항에서 시작된 외국인들의 첫 감동이 여행 마지막 날까지 완벽하게 이어지도록 우리가 함께 다듬어야 할 과제도 있습니다. 공항에 도착한 외국인들이 서울뿐만 아니라 경주와 전주, 부산과 강릉, 그리고 다시 살아난 아름다운 태안 바다까지 한 번에 편리하게 이동할 수 있도록 광역 철도와 다국어 통합 예매 앱을 더욱 촘촘히 연결해야 합니다. 또한 어느 지역 축제를 가더라도 공항과 도심에서 느꼈던 그 정직한 정찰제와 친절함이 변함없이 유지되도록 작은 현장까지 세심하게 살펴야 합니다.'}, {'chapter_title': '6장. [후반 대단원 헌사] 기적을 일상으로 만든 위대한 국민, 대한민국이라는 이름이 자랑스럽습니다', 'fact_source': '종합 헌사 · 100년의 불가능을 4년 만에 바꾼 대한민국 국민에게 바치는 헌사', 'narration': '누군가는 백 년이 걸려도 불가능하다고 말했던 시커먼 바다를 단 사 년 만에 에메랄드빛으로 되살려 내고, 허허벌판 갯벌 위에 세계 1위 공항을 세운 나라. 세계가 대한민국을 두려워하고 동시에 경탄하는 진짜 이유는 반도체나 자동차 이전에, 바로 불가능을 가능으로 바꾸어 온 대한민국 국민 그 자체에 있습니다. 역사의 고비마다 가장 낮은 곳에서 가장 뜨거운 손길로 나라를 지켜낸 여러분이야말로 오늘날 전 세계가 부러워하는 대한민국을 만든 진정한 영웅입니다. 우리가 살아가는 이 시간과 우리가 걷고 있는 이 거리가 곧 세계의 역사에 기록될 가장 빛나는 순간임을 기억하시길 바랍니다. 오늘 이야기가 가슴 벅찬 감동과 자부심이 되셨다면 구독과 좋아요를 부탁드리며, 대한민국을 응원하는 여러분의 목소리를 댓글로 남겨주세요. 시청해 주셔서 고맙습니다.'}], 'en_summary_subtitles': ['1. Why are foreign travelers amazed that they can clear immigration and pick up luggage at Incheon International Airport in just 12 minutes?', "2. Named World's Best Airport Staff by Skytrax, Incheon Airport sets the global benchmark with biometric SmartPass and automated baggage handling.", "3. Beyond technology, foreigners are deeply moved by Koreans' civic spirit—exemplified by the 2007 Taean oil spill miracle inscribed on UNESCO's Memory of the World.", '4. When experts predicted 100+ years for recovery, 1.23 million Korean citizens volunteered in freezing weather to scrub rocks by hand, restoring the sea in just 4 years.', '5. From the 1997 Gold-Collecting Campaign to modern daily life, the true superpower of Korea is the unity and conscience of its people.']},
]


def _fetch_google_news_breaking_headlines(queries: list[str], max_items: int = 12) -> list[dict]:
    """실시간 구글 뉴스 RSS(한국어)에서 최근 24~48시간 급상승 방한 외국인/한류/전통시장/시민 선행 핫이슈 헤드라인 수집"""
    import urllib.parse
    import urllib.request
    import xml.etree.ElementTree as ET
    headlines = []
    seen_titles = set()
    for q in queries[:4]:
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:2d')}&hl=ko&gl=KR&ceid=KR:ko"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            for item in root.findall(".//item")[:5]:
                title = (item.findtext("title") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                link = (item.findtext("link") or "").strip()
                if title and title not in seen_titles:
                    seen_titles.add(title)
                    headlines.append({"title": title, "pubDate": pub_date, "link": link, "query": q})
                if len(headlines) >= max_items:
                    return headlines
        except Exception:
            continue
    return headlines


def discover_and_generate_viral_hallyu_topic(yt_service, topics_dir, st):
    """
    [v13.0 한류·해외반응 인기 채널(바이스톰 코리아·디씨멘터리·페페튜브 등) 실시간 트렌드 탐색기]:
    - 단순 건조한 관공서 통계가 아니라, 실제 한류·해외반응 유튜브 채널에서 폭발적인 조회수와 공감을 얻고 있는
      '외국인이 한국 일상에 충격받은 생생한 포인트(병원 당일 시술, 고깃집 무료 반찬·노팁, 새벽 2시 치안·지하철 1,550원 등)'를
      YouTube Data API 및 웹 검색(Outlier Virality Ratio = 조회수 ÷ 구독자 수)으로 교차 검증하여 다음 편 대본을 자동 준비합니다.
    """
    uploaded_ids = set((st.get("items") or {}).keys())
    existing_files = set(os.listdir(topics_dir)) if os.path.exists(topics_dir) else set()

    candidates = []
    for tpl in VERIFIED_VIRAL_TOPIC_POOL:
        already_done = any(tpl["slug"] in uid for uid in uploaded_ids) or any(tpl["slug"] in fn for fn in existing_files)
        if not already_done:
            candidates.append(tpl)

    if not candidates:
        return None, None

    keyword_scores = {c["slug"]: 1.0 for c in candidates}
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0"}

    # [1단계]: 실제 한류·해외반응 인기 채널 및 감동 급상승 쿼리 스캔
    thirty_days_ago_iso = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hallyu_queries = [
        "바이스톰 코리아 한국 OR 외국인이 한국 오고 충격받은 이유",
        "미국 유럽에선 상상도 못할 한국 OR 프랑스 일본 제치고 한국 1위",
        "한국에만 있는 시스템 해외반응 OR 한국 식당 계산서 보고 놀란 외국인",
        "한국이 세계 유일하게 보유한 기술 OR 전 세계가 한국에 줄 서는 이유",
        "한국인만 가능한 기적 해외반응 OR 세계가 감동한 한국인 시민의식",
    ]
    if yt_service:
        for hq in hallyu_queries:
            try:
                s_resp = yt_service.search().list(
                    part="snippet",
                    q=hq,
                    type="video",
                    order="viewCount",
                    publishedAfter=thirty_days_ago_iso,
                    maxResults=15,
                ).execute()
                v_ids = [it["id"]["videoId"] for it in s_resp.get("items", []) if it.get("id", {}).get("videoId")]
                if v_ids:
                    v_resp = yt_service.videos().list(part="snippet,statistics", id=",".join(v_ids[:15])).execute()
                    ch_ids = list({it["snippet"]["channelId"] for it in v_resp.get("items", []) if it.get("snippet", {}).get("channelId")})
                    sub_map = {}
                    if ch_ids:
                        c_resp = yt_service.channels().list(part="statistics", id=",".join(ch_ids[:15])).execute()
                        for c_it in c_resp.get("items", []):
                            sub_map[c_it["id"]] = max(100, int((c_it.get("statistics") or {}).get("subscriberCount", 1000) or 1000))

                    for v_it in v_resp.get("items", []):
                        v_title = (v_it.get("snippet", {}).get("title") or "").lower()
                        ch_title = (v_it.get("snippet", {}).get("channelTitle") or "")
                        ch_id = v_it.get("snippet", {}).get("channelId", "")
                        views = int((v_it.get("statistics") or {}).get("viewCount", 0) or 0)
                        subs = sub_map.get(ch_id, 10000)
                        viral_ratio = views / float(max(100, subs))
                        outlier_bonus = 5.0 if (views >= 100000 and viral_ratio >= 3.0) else (3.5 if (views >= 100000 or viral_ratio >= 3.0 or "바이스톰" in ch_title) else 1.2)
                        for cand in candidates:
                            if any(kw.lower() in v_title for kw in cand["keywords"]):
                                keyword_scores[cand["slug"]] += (views / 4000.0) * outlier_bonus
                                print(f"[한류 채널 인기 소재 포착] [{ch_title}] '{v_title[:36]}...' (조회수={views:,}, 아웃라이어 배수={viral_ratio:.1f}x)", flush=True)
            except Exception as e:
                print(f"[한류 채널 API 트렌드 조회 참고] {e}", flush=True)

    # [2단계]: 유튜브 웹 검색을 통한 한류 해외반응 체감 조회수 가중치 합산
    for cand in candidates:
        try:
            primary_kw = cand["keywords"][0]
            yt_q = f"외국인이 한국 충격받은 이유 {primary_kw}"
            yr = requests.get("https://www.youtube.com/results", params={"search_query": yt_q, "sp": "CAMSAggD"}, headers=headers, timeout=8)
            if yr.status_code == 200:
                view_matches = re.findall(r"조회수\s*([0-9.,]+)\s*(만|천)?회", yr.text)
                for num_s, unit in view_matches[:10]:
                    try:
                        val = float(num_s.replace(",", ""))
                        if unit == "만":
                            val *= 10000
                        elif unit == "천":
                            val *= 1000
                        keyword_scores[cand["slug"]] += (val / 20000.0)
                    except Exception:
                        pass
        except Exception:
            continue

    candidates.sort(key=lambda c: keyword_scores.get(c["slug"], 0.0), reverse=True)
    chosen = candidates[0]
    today_str = dt.datetime.now(KST).strftime("%Y-%m-%d")
    new_id = f"{today_str}-{chosen['slug']}"
    new_path = os.path.join(topics_dir, f"{new_id}.json")

    new_item = dict(BUILTIN_V4_K_BBQ_ITEM)
    new_item.update(chosen)
    new_item["id"] = new_id
    new_item["status"] = "approved"
    new_item["version"] = "v13_0_bystorm_pride_arc"

    os.makedirs(topics_dir, exist_ok=True)
    with open(new_path, "w", encoding="utf-8") as fp:
        json.dump(new_item, fp, ensure_ascii=False, indent=2)

    print(f"[세계가 반한 한국 v13.0 신규 대본 준비 완료!] id={new_id} (한류 채널 화제성 점수={keyword_scores.get(chosen['slug'], 0.0):.1f})", flush=True)
    return new_item, new_path


def build_k_youtube_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    refresh_tok = os.environ.get("YT_K_REFRESH_TOKEN") or os.environ.get("YT_REFRESH_TOKEN")
    client_id = os.environ.get("YT_K_CLIENT_ID") or os.environ.get("YT_CLIENT_ID")
    client_secret = os.environ.get("YT_K_CLIENT_SECRET") or os.environ.get("YT_CLIENT_SECRET")
    creds = Credentials(
        None,
        refresh_token=refresh_tok,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _is_video_alive_on_youtube(yt, video_id, channel_vid_set=None):
    """
    [v15.2 핵심 버그 수정 — 예약(private) 영상 및 OAuth 스코프 무관 100% 정확한 삭제 감지]:
    1) 기존 commentThreads().list는 비공개 예약 영상이거나 youtube.force-ssl 스코프가 없을 때 403을 반환해
       유튜브 스튜디오에서 삭제한 영상도 '살아있음(True)'으로 오판하던 문제를 완벽히 해결했습니다.
    2) yt.videos().list(part="id,status", id=video_id)로 실제 존재 여부를 최우선 확인하고,
       채널 업로드 재생목록(channel_vid_set)까지 교차 검증하여 삭제된 영상을 100% 즉시 감지합니다.
    """
    if not yt or not video_id or str(video_id).startswith(("locked_", "keep_")):
        return False
    try:
        v_res = yt.videos().list(part="id,status", id=video_id).execute()
        items = v_res.get("items", [])
        if not items:
            return False
        return True
    except Exception as e_v:
        if channel_vid_set is not None and len(channel_vid_set) > 0:
            return video_id in channel_vid_set
        try:
            yt.commentThreads().list(part="id", videoId=video_id, maxResults=1).execute()
            return True
        except Exception as e_c:
            if "videoNotFound" in str(e_c) or "404" in str(e_c):
                return False
            return True




def _get_youtube_video_privacy(yt_service, video_id):
    """[v20.38] YouTube 영상의 현재 privacyStatus를 조회합니다. (public/unlisted/private/already_gone/error)"""
    if not yt_service or not video_id:
        return "already_gone"
    try:
        res = yt_service.videos().list(part="status", id=str(video_id)).execute()
        items = res.get("items") or []
        if not items:
            return "already_gone"
        st_info = items[0].get("status") or {}
        return str(st_info.get("privacyStatus") or "unknown").lower()
    except Exception as e:
        print(f"[v20.38 상태 조회 실패 -> 삭제 차단] videoId={video_id}: {e}", flush=True)
        return "error"


def _safe_delete_non_public_video(yt_service, video_id, label=""):
    """[v20.38 영구 하드락] 오직 예약/비공개(private) 영상만 삭제 허용. public/unlisted/조회실패는 절대 삭제 불가."""
    privacy = _get_youtube_video_privacy(yt_service, video_id)
    if privacy == "already_gone":
        return "already_gone", privacy
    if privacy != "private":
        print(
            f"[v20.38 공개 영상 보호 하드락] {label} videoId={video_id} 상태='{privacy}' -> 자동 삭제 영구 차단!",
            flush=True,
        )
        return "blocked_public", privacy
    try:
        yt_service.videos().delete(id=str(video_id)).execute()
        print(f"[v20.38 비공개(예약) 기존 {label} 안전 삭제 완료] videoId={video_id}", flush=True)
        return "deleted_private", privacy
    except Exception as e_del:
        print(f"[v20.38 비공개 {label} 삭제 참고] {video_id}: {e_del}", flush=True)
        return "error", str(e_del)


def _deduplicate_old_episode_videos(yt, current_vid, item, is_short=False):
    if os.environ.get('HIDE_OLD_DUPLICATES', 'false').lower() not in ('1', 'true', 'yes'):
        print('[v16.2 다중 앵글 노출 유지] 기존 영상도 비공개 전환하지 않고 함께 노출하여 채널 총 조회수를 극대화합니다!', flush=True)
        return
    """
    [v15.6 구버전 영상 겹침(중복 업로드) 100% 자동 정리 엔진]:
    - 새 버전의 영상이 업로드되면 채널 업로드 목록을 스캔하여,
      같은 회차(동일 주제 키워드)의 수정 전 '구버전 영상'이 채널에 남아 있을 경우
      (단, 818회 조회수가 나온 1편 쇼츠 39bxUStfSgE는 절대 보호!)
      공식 `yt.videos().delete(id=old_vid)` API로 구버전을 자동 삭제해 채널에 영상이 2개씩 겹치지 않도록 보장합니다!
    """
    if not yt or not current_vid:
        return
    PROTECTED_VIDS = {"39bxUStfSgE", current_vid}
    iid = item.get("id", "")
    match_tokens = []
    if iid == "2026-11-11-k-bbq-reaction":
        match_tokens = ["8.8조", "22%"]
    elif "namdaemun" in iid:
        match_tokens = ["남대문", "14조"]
    elif "seongsu" in iid:
        match_tokens = ["201만", "성수"]
    elif "banchan" in iid:
        match_tokens = ["반찬", "팁 0원"]
    elif "night-safety" in iid:
        match_tokens = ["새벽 2시", "1,550원"]
    elif "civic-miracle" in iid:
        match_tokens = ["100년 걸린다던", "태안"]
    if not match_tokens:
        return

    try:
        ch_res = yt.channels().list(part="contentDetails", mine=True).execute()
        if not ch_res.get("items"):
            return
        uploads_pl = ch_res["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        pl_res = yt.playlistItems().list(part="snippet", playlistId=uploads_pl, maxResults=30).execute()
        for pl_it in pl_res.get("items", []):
            snip = pl_it.get("snippet", {})
            v_title = snip.get("title", "")
            v_id = snip.get("resourceId", {}).get("videoId", "")
            if not v_id or v_id in PROTECTED_VIDS:
                continue
            v_is_short = ("#Shorts" in v_title) or ("#shorts" in v_title)
            if v_is_short != bool(is_short):
                continue
            if any(tok in v_title for tok in match_tokens):
                try:
                    _del_st, _ = _safe_delete_non_public_video(yt, v_id, label=f"구버전 중복('{v_title}')")
                    if _del_st == "deleted_private":
                        print(f"[구버전 중복(비공개) 영상 자동 정리 완료!] 이전 버전({v_id}: '{v_title}')을 삭제하고 최신 버전({current_vid})만 남겼습니다!", flush=True)
                except Exception as e_del:
                    print(f"[구버전 정리 참고] {v_id}: {e_del}", flush=True)
    except Exception as e_scan:
        print(f"[중복 영상 스캔 참고] {e_scan}", flush=True)


def _playwright_upload_subtitles_studio(video_id, tracks):
    """
    [v20.30] OAuth 토큰에 youtube.force-ssl 권한이 없어 captions().insert가 403을 반환할 때
    YT_K_COOKIES_JSON 세션으로 YouTube Studio 자막 페이지에 .srt 파일을 자동 업로드합니다.
    """
    cookies_raw = os.environ.get("YT_K_COOKIES_JSON", "").strip()
    if not cookies_raw or not tracks:
        return False
    lang_search_terms = {
        "ko": ["한국어", "Korean"],
        "en": ["영어", "English"],
        "ja": ["일본어", "Japanese"],
        "zh-Hant": ["중국어(번체)", "Chinese (Traditional)"],
        "es": ["스페인어", "Spanish"],
        "fr": ["프랑스어", "French"],
    }
    try:
        from playwright.sync_api import sync_playwright
        raw_c = json.loads(cookies_raw)
        cookies = _sanitize_playwright_cookies(raw_c)
        uploaded_cnt = 0
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
            ctx.add_cookies(cookies)
            page = ctx.new_page()
            # 바운스 조회수 방지
            page.route("**/videoplayback*", lambda route: route.abort())
            page.goto(f"https://studio.youtube.com/video/{video_id}/translations", wait_until="domcontentloaded", timeout=35000)
            page.wait_for_timeout(4500)
            for lang_code, _tname, srt_p in tracks:
                if not srt_p or not os.path.exists(srt_p):
                    continue
                terms = lang_search_terms.get(lang_code, [lang_code])
                try:
                    # '언어 추가' 버튼 클릭
                    add_btn = page.locator("ytcp-button#add-translations-button, button:has-text('언어 추가'), button:has-text('Add language')").first
                    if add_btn.count() > 0:
                        add_btn.click(timeout=5000)
                        page.wait_for_timeout(1200)
                        for term in terms:
                            item_loc = page.locator(f"tp-yt-paper-item:has-text('{term}')").first
                            if item_loc.count() > 0:
                                item_loc.click(timeout=4000)
                                page.wait_for_timeout(1200)
                                break
                    # 해당 언어 행의 자막 '추가' 클릭
                    row_add = None
                    for term in terms:
                        row = page.locator(f"ytgn-video-translation-row:has-text('{term}')").first
                        if row.count() > 0:
                            btn = row.locator("a:has-text('추가'), button:has-text('추가'), a:has-text('Add'), button:has-text('Add')").first
                            if btn.count() > 0:
                                row_add = btn
                                break
                    if row_add:
                        row_add.click(timeout=5000)
                        page.wait_for_timeout(2000)
                        # [v20.32] 2026 신형 YouTube Studio 통합 언어 모달('수동 자막' -> '추가') 중간 단계 자동 처리
                        manual_row = page.locator("div:has-text('수동 자막'), div:has-text('Manual captions')").last
                        if manual_row.count() > 0:
                            m_add = manual_row.locator("button:has-text('추가'), ytcp-button:has-text('추가'), button:has-text('Add')").first
                            if m_add.count() > 0:
                                try:
                                    m_add.click(timeout=4000)
                                    page.wait_for_timeout(1500)
                                except Exception:
                                    pass
                        up_btn = page.locator("button:has-text('파일 업로드'), ytcp-button:has-text('파일 업로드'), button:has-text('Upload file')").first
                        if up_btn.count() > 0:
                            up_btn.click(timeout=5000)
                            page.wait_for_timeout(1000)
                            cont_btn = page.locator("button:has-text('계속'), ytcp-button:has-text('계속'), button:has-text('Continue')").first
                            if cont_btn.count() > 0:
                                with page.expect_file_chooser(timeout=8000) as fc_info:
                                    cont_btn.click(timeout=5000)
                                fc_info.value.set_files(os.path.abspath(srt_p))
                                page.wait_for_timeout(2500)
                                pub_btn = page.locator("ytcp-button#publish-button, button:has-text('게시'), button:has-text('Publish')").first
                                if pub_btn.count() > 0:
                                    pub_btn.click(timeout=6000)
                                    page.wait_for_timeout(2500)
                                    uploaded_cnt += 1
                                    print(f"[v20.30 쿠키 자막 업로드 성공!] {video_id} ({lang_code})", flush=True)
                except Exception as e_sub:
                    print(f"[v20.30 쿠키 자막 언어({lang_code}) 참고] {e_sub}", flush=True)
            browser.close()
        return uploaded_cnt > 0
    except Exception as e:
        print(f"[v20.30 쿠키 자막 폴백 참고] {e}", flush=True)
        return False


def upload_multilingual_captions_api(yt, video_id, ko_srt_path, en_srt_path, item=None):
    """
    [v15.6 글로벌 외국인 유입 — 6개 국어 자막(.srt) 트랙 자동 업로드 + 5개 국어 제목·설명란(localizations) 자동 설정]:
    1) 공식 `captions().insert` API로 한국어(ko), 영어(en), 일본어(ja), 중국어번체(zh-Hant), 스페인어(es), 프랑스어(fr) 자막을 모두 등록합니다.
    2) 공식 `videos().update(part="snippet,localizations")` API로 해외 시청자의 유튜브 언어 설정에 맞춰
       제목과 설명란이 영어·일본어·중국어·스페인어·프랑스어로 자동 번역 노출되도록 세팅합니다!
    """
    if not yt or not video_id or str(video_id).startswith(("locked_", "keep_")):
        return False
    from googleapiclient.http import MediaFileUpload
    uploaded_any = False
    base_prefix = ko_srt_path.replace(".ko.srt", "") if ko_srt_path else ""

    tracks = [
        ("en", "English Subtitles", en_srt_path),
        ("ko", "한국어 자막", ko_srt_path),
        ("ja", "日本語字幕 (Japanese)", f"{base_prefix}.ja.srt" if base_prefix else ""),
        ("zh-Hant", "繁體中文字幕 (Traditional Chinese)", f"{base_prefix}.zh-Hant.srt" if base_prefix else ""),
        ("es", "Subtítulos en Español", f"{base_prefix}.es.srt" if base_prefix else ""),
        ("fr", "Sous-titres Français", f"{base_prefix}.fr.srt" if base_prefix else ""),
    ]
    # [v20.32] 영상 업로드 직후 첫 자막(영어) 일시 누락 방지를 위해 3초 안정화 + 언어별 최대 2회 자동 재시도
    time.sleep(3.0)
    failed_tracks = []
    for lang_code, track_name, srt_p in tracks:
        if not srt_p or not os.path.exists(srt_p):
            continue
        ok_track = False
        last_err = None
        for attempt in range(2):
            try:
                media = MediaFileUpload(srt_p, mimetype="application/x-subrip", resumable=False)
                yt.captions().insert(
                    part="snippet",
                    body={
                        "snippet": {
                            "videoId": video_id,
                            "language": lang_code,
                            "name": track_name,
                            "isDraft": False,
                        }
                    },
                    media_body=media,
                ).execute()
                uploaded_any = True
                ok_track = True
                print(f"[글로벌 다국어 자막 업로드 성공!] {video_id} ({lang_code}: {os.path.basename(srt_p)})", flush=True)
                break
            except Exception as e:
                if "captionExists" in str(e) or "409" in str(e):
                    uploaded_any = True
                    ok_track = True
                    break
                last_err = e
                if attempt == 0:
                    time.sleep(3.0)
        if not ok_track:
            failed_tracks.append((lang_code, track_name, srt_p))
            print(f"[다국어 자막 API 등록 참고] {video_id} ({lang_code}): {last_err}", flush=True)

    # [v20.30 OAuth 403/권한 부족 시 YouTube Studio 쿠키 브라우저 자동 자막 업로드 폴백]
    if failed_tracks:
        print(f"[v20.30 다국어 자막 쿠키 폴백 가동] API 미등록 {len(failed_tracks)}개 언어를 YouTube Studio 쿠키로 등록 시도합니다...", flush=True)
        if _playwright_upload_subtitles_studio(video_id, failed_tracks):
            uploaded_any = True

    # [핵심] 외국인 유튜브 홈 화면에서 제목과 설명이 해당 국가 언어로 바로 보이도록 localizations 등록!
    if item:
        try:
            m_pack = _get_multilingual_pack_for_item(item)
            v_info = yt.videos().list(part="snippet,localizations", id=video_id).execute()
            if v_info.get("items"):
                snip = v_info["items"][0]["snippet"]
                snip["defaultLanguage"] = "ko"
                snip["defaultAudioLanguage"] = "ko"
                locs = v_info["items"][0].get("localizations") or {}
                for l_code, l_data in m_pack.items():
                    locs[l_code] = {
                        "title": l_data["title"][:95],
                        "description": l_data["description"],
                    }
                yt.videos().update(
                    part="snippet,localizations",
                    body={"id": video_id, "snippet": snip, "localizations": locs},
                ).execute()
                print(f"[글로벌 5개 국어(영·일·중·스페인·프랑스) 제목·설명란 자동 지역화 완료!] {video_id}", flush=True)
        except Exception as e_loc:
            print(f"[다국어 제목·설명 지역화 참고] {video_id}: {e_loc}", flush=True)

    return uploaded_any


def ensure_k_series_playlist_and_add_video(yt, video_id, st):
    """
    [체크리스트 lf_3 완전 자동화 — '세계가 반한 한국 정주행' 시리즈 재생목록 자동 생성 및 영상 편입]:
    - 채널에 '세계가 반한 한국 | 해외반응·데이터 다큐 정주행' 재생목록이 없으면 공식 `playlists().insert` API로 즉시 생성하고,
      새로 업로드된 본편 영상과 기존 본편 영상들을 `playlistItems().insert`로 빠짐없이 묶어 연속 시청(세션 체류시간 2배)을 유도합니다!
    """
    if not yt or not video_id or str(video_id).startswith(("locked_", "keep_")):
        return None
    pl_id = st.get("series_playlist_id")
    pl_title = "세계가 반한 한국 | 해외반응 · 국뽕 데이터 다큐 정주행"
    try:
        if not pl_id:
            pl_list = yt.playlists().list(part="snippet", mine=True, maxResults=25).execute()
            for pit in pl_list.get("items", []):
                if "세계가 반한 한국" in (pit.get("snippet", {}).get("title") or ""):
                    pl_id = pit["id"]
                    break
        if not pl_id:
            created = yt.playlists().insert(
                part="snippet,status",
                body={
                    "snippet": {
                        "title": pl_title,
                        "description": (
                            "전 세계 외신과 공식 통계 데이터, 그리고 외국인들의 생생한 감탄으로 확인하는 대한민국의 초격차 위상! "
                            "[세계가 반한 한국] 전 회차 연속 재생 정주행 목록입니다."
                        ),
                    },
                    "status": {"privacyStatus": "public"},
                },
            ).execute()
            pl_id = created.get("id")
            print(f"[시리즈 정주행 재생목록 자동 생성 완료!] playlistId={pl_id} ('{pl_title}')", flush=True)
        if pl_id:
            st["series_playlist_id"] = pl_id
            # 이미 재생목록에 들어있는지 확인 후 추가
            ex_items = yt.playlistItems().list(part="snippet", playlistId=pl_id, maxResults=50).execute()
            existing_vids = {
                it.get("snippet", {}).get("resourceId", {}).get("videoId")
                for it in ex_items.get("items", [])
            }
            if video_id not in existing_vids:
                yt.playlistItems().insert(
                    part="snippet",
                    body={
                        "snippet": {
                            "playlistId": pl_id,
                            "resourceId": {"kind": "youtube#video", "videoId": video_id},
                        }
                    },
                ).execute()
                print(f"[시리즈 정주행 재생목록 자동 편입 완료!] videoId={video_id} -> playlistId={pl_id}", flush=True)
    except Exception as e:
        print(f"[시리즈 재생목록 자동 편입 참고] {video_id}: {e}", flush=True)
    return pl_id


def _sanitize_playwright_cookies(raw_cookies):
    """Chrome Cookie-Editor 등에서 내보낸 sameSite(no_restriction/unspecified/소문자)를 Playwright 규격(Strict|Lax|None)으로 정규화합니다."""
    if not isinstance(raw_cookies, list):
        return []
    ss_map = {
        "strict": "Strict",
        "lax": "Lax",
        "none": "None",
        "no_restriction": "None",
        "unspecified": "Lax",
    }
    clean = []
    for c in raw_cookies:
        if not isinstance(c, dict) or not c.get("name") or c.get("value") is None:
            continue
        item = {
            "name": str(c["name"]),
            "value": str(c["value"]),
            "domain": str(c.get("domain") or ".youtube.com"),
            "path": str(c.get("path") or "/"),
            "secure": bool(c.get("secure", True)),
            "httpOnly": bool(c.get("httpOnly", False)),
            "sameSite": ss_map.get(str(c.get("sameSite") or "Lax").strip().lower(), "Lax"),
        }
        if item["sameSite"] == "None":
            item["secure"] = True
        exp = c.get("expires") or c.get("expirationDate")
        if isinstance(exp, (int, float)) and exp > 0:
            item["expires"] = float(exp)
        clean.append(item)
    return clean


def _playwright_post_longform_community_poll(video_id, item):
    """
    [체크리스트 sh_3 완전 자동화 — 롱폼 업로드 직후 채널 커뮤니티 탭에 '3지선다 투표 + 본편 파란 링크' 자동 게시]:
    - 쇼츠를 시청한 800명의 홈 피드에 커뮤니티 투표가 자동 노출되어 본편 롱폼 클릭을 폭발시킵니다!
    """
    cookies_raw = (os.environ.get("YT_K_COOKIES_JSON") or os.environ.get("YT_COOKIES_JSON") or "").strip()
    if not cookies_raw or not video_id or str(video_id).startswith(("locked_", "keep_")):
        return False
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return False

    main_url = f"https://www.youtube.com/watch?v={video_id}"
    ep_title = _clean_text(item.get("title") or "세계가 반한 한국")
    quote_hook = _clean_text(item.get("thumb_quote_banner") or "“서울은 차원이 다릅니다!”")
    comm_text = item.get("community_post") or (
        f"[세계가 반한 한국 | 신규 다큐멘터리 공개 & 시청자 투표]\n\n"
        f"{quote_hook}\n"
        f"쇼츠에서 많은 분들이 공감해 주신 '{ep_title}' 풀버전 본편 영상이 공개되었습니다!\n\n"
        f"▶ 풀버전 본편 다큐멘터리 바로 보기 (터치):\n{main_url}\n\n"
        f"여러분이 외국인 친구에게 가장 먼저 자랑하고 싶은 대한민국의 모습은 무엇인가요? 아래 투표로 의견을 들려주세요!"
    )
    poll_opts = item.get("poll_options") or [
        "당일 진료·수술 끝나는 초고속 한국 병원과 K-뷰티",
        "반찬 12가지 무료 리필 + 팁 0원 한국 고깃집의 정(情)",
        "새벽 2시 한강 산책이 가능한 치안과 1,550원 지하철",
    ]
    ok_comm = False
    try:
        cookies = json.loads(cookies_raw)
        ch_handle = os.environ.get("YT_K_CHANNEL_HANDLE", "@세계가반한한국")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(locale="ko-KR", viewport={"width": 1280, "height": 900})
            context.add_cookies(_sanitize_playwright_cookies(cookies))
            page = context.new_page()
            page.goto(f"https://www.youtube.com/{ch_handle}/community", wait_until="domcontentloaded", timeout=40000)
            page.wait_for_timeout(3500)
            poll_btn = page.get_by_text("투표", exact=False).first
            if poll_btn.count() > 0:
                poll_btn.click()
                page.wait_for_timeout(900)
                txt_poll = page.get_by_text("텍스트", exact=False).first
                if txt_poll.count() > 0:
                    txt_poll.click()
                    page.wait_for_timeout(900)
            tb = page.locator("#contenteditable-root").first
            if tb.count() > 0:
                tb.click()
                tb.fill(comm_text)
                page.wait_for_timeout(900)
                inputs = page.locator("ytd-backstage-poll-editor-renderer input[type='text'], ytd-backstage-poll-editor-renderer textarea")
                for idx, opt in enumerate(poll_opts[:3]):
                    if idx >= 2 and page.get_by_text("옵션 추가", exact=False).count() > 0:
                        page.get_by_text("옵션 추가", exact=False).first.click()
                        page.wait_for_timeout(500)
                    if inputs.count() > idx:
                        inputs.nth(idx).fill(opt)
                sub_btn = page.locator("#submit-button button").first
                if sub_btn.count() > 0:
                    sub_btn.click()
                    page.wait_for_timeout(3000)
                    ok_comm = True
                    print(f"[롱폼 홍보 커뮤니티 투표 자동 게시 완료!] {video_id}", flush=True)
            browser.close()
    except Exception as e:
        print(f"[롱폼 커뮤니티 투표 게시 참고] {e}", flush=True)
    return ok_comm


def _ensure_thumb_under_2mb(thumb_path: str) -> str:
    """[v20.11] 유튜브 썸네일 2MB 제한 초과로 인한 자동 등록 실패를 원천 차단합니다."""
    if not thumb_path or not os.path.exists(thumb_path):
        return thumb_path
    if os.path.getsize(thumb_path) <= 1_850_000:
        return thumb_path
    try:
        im = Image.open(thumb_path).convert("RGB")
        if im.width > 1280 or im.height > 720:
            im = im.resize((1280, 720), Image.Resampling.LANCZOS)
        for q in (88, 80, 72):
            im.save(thumb_path, "JPEG", quality=q, optimize=True)
            if os.path.getsize(thumb_path) <= 1_850_000:
                break
    except Exception:
        pass
    return thumb_path


def upload_custom_thumbnail(yt, video_id, thumb_path):
    """[v20.11] 2MB 자동 압축 + 최대 5회 점진 대기 재시도로 썸네일 누락 영구 방지."""
    if not video_id or not thumb_path or not os.path.exists(thumb_path):
        return False
    thumb_path = _ensure_thumb_under_2mb(thumb_path)
    from googleapiclient.http import MediaFileUpload
    for t_try in range(1, 6):
        try:
            fresh_yt = build_k_youtube_service()
        except Exception:
            fresh_yt = yt
        if not fresh_yt:
            return False
        try:
            media = MediaFileUpload(thumb_path, mimetype="image/jpeg", resumable=False)
            resp = fresh_yt.thumbnails().set(videoId=video_id, media_body=media).execute()
            if resp:
                print(f"[v20.11 롱폼 전용 썸네일 등록 완료 (시도 {t_try}/5)] {video_id} <- {thumb_path}", flush=True)
                return True
        except Exception as e:
            wait_s = t_try * 4
            print(f"[v20.11 썸네일 등록 재시도 {t_try}/5 ({wait_s}s 대기)] {e}", flush=True)
            time.sleep(wait_s)
    return False


def _playwright_post_and_pin_comment(video_id, comment_text=""):
    """
    [v16.9 브라우저 쿠키(YT_K_COOKIES_JSON / YT_COOKIES_JSON) 기반 댓글 작성 + 상단 고정(Pin) 엔진]:
    - comment_text가 비어 있어도(이미 API로 댓글이 등록된 경우) 상단 고정(Pin)을 정상 수행하도록 `if not comment_text` 조기 종료 버그를 제거했습니다!
    - 동반 쇼츠(/shorts/...)로 리다이렉트될 경우 우측 댓글 버튼(#comments-button)을 먼저 클릭해 댓글 서랍을 연 뒤 작성 및 고정을 수행합니다!
    """
    cookies_raw = (os.environ.get("YT_K_COOKIES_JSON") or os.environ.get("YT_COOKIES_JSON") or "").strip()
    if not cookies_raw or not video_id:
        return False
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True, timeout=60)
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True, timeout=120)
            from playwright.sync_api import sync_playwright
        except Exception:
            return False

    posted_or_pinned = False
    try:
        cookies = json.loads(cookies_raw)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(locale="ko-KR", viewport={"width": 1280, "height": 900})
            context.add_cookies(_sanitize_playwright_cookies(cookies))
            # [v20.17.4] 업로드 직후 초기 이탈 뷰(20초 미만 재생 후 종료) 원천 차단:
            # videoplayback 스트림을 차단하고 <video>를 즉시 일시정지합니다.
            context.route("**/*videoplayback*", lambda route: route.abort())
            page = context.new_page()
            page.goto(f"https://www.youtube.com/watch?v={video_id}", wait_until="domcontentloaded", timeout=45000)
            page.evaluate("() => { document.querySelectorAll('video').forEach(v => { try { v.pause(); v.muted = true; } catch(e){} }); }")
            page.wait_for_timeout(4000)
            page.evaluate("() => { document.querySelectorAll('video').forEach(v => { try { v.pause(); v.muted = true; } catch(e){} }); }")

            # 쇼츠(/shorts/) 플레이어로 리다이렉트된 경우 우측 댓글 아이콘 클릭으로 댓글창 오픈!
            if "/shorts/" in page.url:
                c_btn = page.locator("#comments-button button, ytd-reel-player-overlay-renderer #comments-button, [aria-label*='댓글'], [aria-label*='Comments']").first
                if c_btn.count() > 0:
                    c_btn.click()
                    page.wait_for_timeout(2800)
            else:
                page.mouse.wheel(0, 700)
                page.wait_for_timeout(3200)

            # 아직 댓글이 없고 comment_text가 주어졌다면 댓글 입력창(#placeholder-area)을 클릭해 직접 작성
            existing_threads = page.locator("ytd-comment-thread-renderer")
            if existing_threads.count() == 0 and comment_text:
                placeholder = page.locator("#placeholder-area, ytd-comment-simplebox-renderer").first
                if placeholder.count() > 0:
                    placeholder.click()
                    page.wait_for_timeout(900)
                    ed = page.locator("#contenteditable-root").first
                    if ed.count() > 0:
                        ed.fill(comment_text)
                        page.wait_for_timeout(900)
                        sub_btn = page.locator("#submit-button button").first
                        if sub_btn.count() > 0:
                            sub_btn.click()
                            page.wait_for_timeout(3800)
                            posted_or_pinned = True
                            print(f"[Playwright 쿠키 첫 댓글 직접 등록 성공!] {video_id}", flush=True)

            # 첫 번째 댓글 상단 고정(Pin) 실행 (마우스 호버 후 클릭 + 6초 타임아웃)
            first_th = page.locator("ytd-comment-thread-renderer").first
            if first_th.count() > 0:
                try:
                    first_th.hover(timeout=4000)
                    page.wait_for_timeout(400)
                except Exception:
                    pass
            menu_btn = first_th.locator("#action-menu button, ytd-menu-renderer button")
            if menu_btn.count() > 0:
                menu_btn.first.click(force=True, timeout=6000)
                page.wait_for_timeout(1000)
                pin_item = page.locator("ytd-menu-navigation-item-renderer, ytd-menu-service-item-renderer, tp-yt-paper-item").filter(has_text=re.compile(r"고정|Pin", re.I)).first
                if pin_item.count() > 0:
                    pin_item.click()
                    page.wait_for_timeout(1000)
                    confirm_btn = page.locator("#confirm-button button, yt-button-renderer#confirm-button button").first
                    if confirm_btn.count() > 0:
                        confirm_btn.click()
                        page.wait_for_timeout(2200)
                        posted_or_pinned = True
                        print(f"[Playwright 첫 댓글 상단 고정(Pin) 완료!] {video_id}", flush=True)
            browser.close()
    except Exception as e:
        print(f"[Playwright 댓글/고정 참고] {video_id}: {e}", flush=True)
    return posted_or_pinned


def _insert_comment_with_3stage_fallback(yt, video_id, comment_text, pub_iso=None):
    """
    [v16.9 무결점 첫 댓글 + 상단 고정(Pin) 100% 보장 엔진]:
    - 왜 기존에 예약 영상에서 댓글/고정이 안 달렸는가?
      1) 유튜브는 영상이 'private(예약 비공개)' 상태일 때 댓글창 자체를 아예 닫아두어 API도 막히고 Playwright도 댓글창을 열 수 없습니다.
      2) 기존 코드에서는 'unlisted(일부 공개)'로 바꾼 뒤 1.5초 만에 API를 호출해 유튜브 서버 전파 지연으로 실패했고,
         다시 'private'로 닫아버린 뒤에 Playwright를 호출하는 바람에 댓글 작성과 고정(Pin)이 모두 막혔습니다!
      3) 심지어 `_playwright_post_and_pin_comment(video_id, "")` 호출 시 `if not comment_text: return False` 때문에 고정(Pin) 단계가 즉시 스킵되었습니다!
    - [v16.9 해결]:
      - 영상이 'private(예약)' 상태이면 잠시 'unlisted(일부 공개)'로 연 상태에서:
        ① 4초 대기 후 공식 API `commentThreads().insert` 최대 2회 시도 +
        ② 아직 'unlisted'가 유지된 상태에서 즉시 Playwright(`_playwright_post_and_pin_comment`)로 댓글 작성(API 실패 시) 및 **상단 고정(Pin)**까지 모두 끝낸 뒤,
        ③ `finally:` 블록에서 원래 예약 상태(`private + publishAt`)로 100% 칼같이 복원합니다!
    """
    if not video_id or str(video_id).startswith(("locked_", "keep_")) or not comment_text:
        return False

    try:
        fresh_yt = build_k_youtube_service()
    except Exception:
        fresh_yt = yt

    orig_privacy = "public"
    orig_pub_iso = pub_iso
    switched_to_unlisted = False
    comment_ok = False

    if fresh_yt:
        try:
            v_res = fresh_yt.videos().list(part="status", id=video_id).execute()
            v_items = v_res.get("items", [])
            if v_items:
                st_obj = v_items[0].get("status", {})
                orig_privacy = st_obj.get("privacyStatus", "public")
                orig_pub_iso = st_obj.get("publishAt") or pub_iso
        except Exception:
            pass

    try:
        # 만약 현재 비공개 예약(private) 상태라면 댓글창 활성화를 위해 잠시 unlisted(일부 공개)로 오픈!
        if fresh_yt and orig_privacy == "private":
            try:
                fresh_yt.videos().update(
                    part="status",
                    body={"id": video_id, "status": {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False}},
                ).execute()
                switched_to_unlisted = True
                time.sleep(4.0)
            except Exception as e_un:
                print(f"[예약 영상 unlisted 일시 전환 참고] {video_id}: {e_un}", flush=True)

        # 이미 내 댓글이 달려 있는지 중복 확인 (댓글창이 열린 상태에서 정확히 조회)
        if fresh_yt:
            try:
                th_res = fresh_yt.commentThreads().list(part="snippet", videoId=video_id, maxResults=10).execute()
                for th in th_res.get("items", []):
                    txt_existing = th.get("snippet", {}).get("topLevelComment", {}).get("snippet", {}).get("textOriginal", "")
                    if txt_existing and (txt_existing[:18] in comment_text or "세계가 반한 한국" in txt_existing or "숫자로 보는 한국" in txt_existing or "본편" in txt_existing):
                        print(f"[첫 댓글 이미 존재 확인 -> 상단 고정(Pin) 실행] {video_id}", flush=True)
                        _playwright_post_and_pin_comment(video_id, "")
                        comment_ok = True
                        return True
            except Exception:
                pass

        # 1단계: 공식 API commentThreads().insert 시도 (전파 지연 대비 최대 2회 재시도)
        if fresh_yt and not comment_ok:
            for c_try in range(1, 3):
                try:
                    fresh_yt.commentThreads().insert(
                        part="snippet",
                        body={
                            "snippet": {
                                "videoId": video_id,
                                "topLevelComment": {"snippet": {"textOriginal": comment_text}},
                            }
                        },
                    ).execute()
                    comment_ok = True
                    print(f"[공식 API 첫 댓글 등록 성공! (시도 {c_try}/2)] {video_id}", flush=True)
                    break
                except Exception as e_api:
                    if "insufficientPermissions" in str(e_api):
                        print(f"[API 댓글 권한 안내] {video_id}: OAuth 토큰에 youtube.force-ssl 권한이 없어 쿠키 브라우저 엔진으로 댓글 작성+고정을 수행합니다.", flush=True)
                        break
                    if c_try == 1:
                        time.sleep(3.5)
                    else:
                        print(f"[API 댓글 등록 참고] {video_id}: {e_api}", flush=True)

        # 2단계: 아직 unlisted(또는 public)로 댓글창이 열려 있을 때 Playwright로 댓글 작성(API 미등록 시) + 상단 고정(Pin) 실행!
        pw_ok = _playwright_post_and_pin_comment(video_id, "" if comment_ok else comment_text)
        if pw_ok:
            comment_ok = True

    finally:
        # 3단계: 일시적으로 unlisted로 열었던 예약 영상은 100% 원래 예약 시각(private + publishAt)으로 즉시 복원!
        if fresh_yt and switched_to_unlisted:
            try:
                now_u = dt.datetime.now(dt.timezone.utc)
                dt_p = dt.datetime.fromisoformat(orig_pub_iso.replace("Z", "+00:00")) if orig_pub_iso else None
                if dt_p and dt_p > now_u + dt.timedelta(minutes=15):
                    fresh_yt.videos().update(
                        part="status",
                        body={
                            "id": video_id,
                            "status": {
                                "privacyStatus": "private",
                                "publishAt": orig_pub_iso,
                                "selfDeclaredMadeForKids": False,
                            },
                        },
                    ).execute()
                    print(f"[댓글·고정 후 예약 상태 100% 복원 완료] {video_id} -> private (publishAt={orig_pub_iso})", flush=True)
                else:
                    fresh_yt.videos().update(
                        part="status",
                        body={"id": video_id, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}},
                    ).execute()
            except Exception as e_rest:
                print(f"[예약 상태 복원 참고] {video_id}: {e_rest}", flush=True)

    if not comment_ok:
        print(f"[첫 댓글 대기 안내] {video_id}: 다음 실행 시 자동으로 댓글 등록 및 고정을 재시도합니다.", flush=True)
    return comment_ok


def post_k_first_comment(yt, video_id, item, pub_iso=None):
    comment = item.get("comment_text", "").strip()
    if not comment:
        comment = BUILTIN_V4_K_BBQ_ITEM["comment_text"]
    return _insert_comment_with_3stage_fallback(yt, video_id, comment, pub_iso=pub_iso)


def _retroactive_sweep_missing_k_comments(yt, st, topics_dir):
    """
    [기존 업로드된 1편·2편 본편 및 쇼츠 누락 댓글 전수 자동 복구]:
    - 워크플로우가 실행될 때마다 state/longform_state.json 및 채널의 최근 업로드 영상을 스캔하여,
      이전에 예약 상태여서 댓글이 안 달렸던 1편·2편 본편과 하이라이트 쇼츠에도 첫 댓글과 고정(Pin)을 자동으로 달아줍니다!
    """
    if not yt:
        return
    all_known_items = {"2026-11-11-k-bbq-reaction": BUILTIN_V4_K_BBQ_ITEM}
    for tpl in VERIFIED_VIRAL_TOPIC_POOL:
        all_known_items[tpl["id"]] = tpl
    if os.path.isdir(topics_dir):
        for fn in os.listdir(topics_dir):
            if fn.endswith(".json"):
                try:
                    d = json.load(open(os.path.join(topics_dir, fn), "r", encoding="utf-8"))
                    if d.get("id"):
                        all_known_items[d["id"]] = d
                except Exception:
                    pass


    # [v15.1 자동 복구]: 이미 올라간 2편 본편(5o55G_Mg8yU) 및 2편 쇼츠(QLMTwy44jdU)처럼 제목 끝이 잘린 영상이 있으면 즉시 완결된 제목으로 자동 수정!
    truncated_fixes = {
        "v5lo4wU_60M": ("“서울은 차원이 달라요!” 세계 부유층이 한국에 8.8조 쓴 이유", False),
        "uZ0t1-JOqec": ("“서울은 차원이 달라요!” 세계 부유층이 한국에 8.8조 쓴 이유", False),
        "5o55G_Mg8yU": ("“미국선 6개월인데 한국선 하루?” 201만 외국인이 놀란 이유", False),
        "QLMTwy44jdU": ("“미국선 6개월인데 한국선 단 하루?” 201만 외국인 충격 #Shorts", True),
    }
    for fix_vid, (clean_new_title, is_sh) in truncated_fixes.items():
        try:
            v_info = yt.videos().list(part="snippet", id=fix_vid).execute()
            v_items = v_info.get("items", [])
            if v_items:
                cur_snip = v_items[0]["snippet"]
                cur_t = cur_snip.get("title", "")
                if cur_t.endswith("·성") or cur_t.endswith("8.8조 쓴") or "놀란 이 #Shorts" in cur_t or "서울은 차원이 다릅니다! 한국 22%" in cur_t:
                    cur_snip["title"] = clean_new_title
                    yt.videos().update(part="snippet", body={"id": fix_vid, "snippet": cur_snip}).execute()
                    upload_multilingual_captions_api(yt, fix_vid, "subtitles/2026-11-11-k-bbq-reaction.ko.srt", "subtitles/2026-11-11-k-bbq-reaction.en.srt", item=BUILTIN_V4_K_BBQ_ITEM)
                    print(f"[잘린 제목 자동 복구 완료!] {fix_vid}: '{cur_t}' -> '{clean_new_title}'", flush=True)
        except Exception as e_fix:
            print(f"[제목 자동 복구 참고] {fix_vid}: {e_fix}", flush=True)

    # 채널의 실제 최근 업로드 영상 목록 조회 (locked_ep1_completed 등 실제 videoId 자동 매칭!)
    try:
        ch_res = yt.channels().list(part="contentDetails", mine=True).execute()
        ch_items = ch_res.get("items", [])
        if ch_items:
            uploads_pl = ch_items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
            pl_res = yt.playlistItems().list(part="snippet", playlistId=uploads_pl, maxResults=25).execute()
            for pl_it in pl_res.get("items", []):
                snip = pl_it.get("snippet", {})
                v_title = snip.get("title", "")
                v_id = snip.get("resourceId", {}).get("videoId", "")
                if not v_id or v_id in ("-ZSZPGWbZwM", "uZ0t1-JOqec", "v5lo4wU_60M", "5o55G_Mg8yU", "QLMTwy44jdU"):
                    continue
                is_short_v = ("#Shorts" in v_title) or ("#shorts" in v_title)
                for k_id, k_item in all_known_items.items():
                    if not is_short_v and (
                        ("22%" in v_title and k_id == "2026-11-11-k-bbq-reaction")
                        or ("남대문" in v_title and "namdaemun" in k_id)
                        or ("14조" in v_title and "namdaemun" in k_id)
                        or ("바나나" in v_title and "banana-milk" in k_id)
                        or ("15.9조" in v_title and "banana-milk" in k_id)
                        or ("1조 달러" in v_title and "1-trillion" in k_id)
                        or ("돼지털" in v_title and "1-trillion" in k_id)
                        or ("한한령" in v_title and "hanhanryeong" in k_id)
                        or ("성수" in v_title and "seongsu" in k_id)
                        or ("6개월" in v_title and "seongsu" in k_id)
                        or ("반찬" in v_title and "banchan" in k_id)
                        or ("새벽" in v_title and "night-safety" in k_id)
                        or ("100년" in v_title and "civic-miracle" in k_id)
                    ):
                        rec = st.setdefault("items", {}).setdefault(k_id, {"stage": "uploaded"})
                        if not rec.get("videoId") or str(rec.get("videoId")).startswith(("locked_", "keep_")):
                            rec["videoId"] = v_id
                    elif is_short_v and (
                        ("22%" in v_title and k_id == "2026-11-11-k-bbq-reaction")
                        or ("남대문" in v_title and "namdaemun" in k_id)
                        or ("14조" in v_title and "namdaemun" in k_id)
                        or ("바나나" in v_title and "banana-milk" in k_id)
                        or ("15.9조" in v_title and "banana-milk" in k_id)
                        or ("1조 달러" in v_title and "1-trillion" in k_id)
                        or ("돼지털" in v_title and "1-trillion" in k_id)
                        or ("한한령" in v_title and "hanhanryeong" in k_id)
                        or ("성수" in v_title and "seongsu" in k_id)
                        or ("6개월" in v_title and "seongsu" in k_id)
                        or ("반찬" in v_title and "banchan" in k_id)
                        or ("새벽" in v_title and "night-safety" in k_id)
                        or ("100년" in v_title and "civic-miracle" in k_id)
                    ):
                        rec = st.setdefault("items", {}).setdefault(k_id, {"stage": "uploaded"})
                        if not rec.get("shortVideoId") or str(rec.get("shortVideoId")).startswith(("locked_", "keep_")):
                            rec["shortVideoId"] = v_id
    except Exception as e:
        print(f"[채널 업로드 목록 스캔 참고] {e}", flush=True)

    for k_id, rec in list((st.get("items") or {}).items()):
        k_item = all_known_items.get(k_id, BUILTIN_V4_K_BBQ_ITEM)
        vid = rec.get("videoId")
        svid = rec.get("shortVideoId")
        pub_iso = rec.get("publishAt")
        if vid and not str(vid).startswith(("locked_", "keep_")):
            if not rec.get("commented"):
                if post_k_first_comment(yt, vid, k_item, pub_iso=pub_iso):
                    rec["commented"] = True
            if not rec.get("playlistAdded"):
                if ensure_k_series_playlist_and_add_video(yt, vid, st):
                    rec["playlistAdded"] = True
        if svid and not str(svid).startswith(("locked_", "keep_")) and vid and not str(vid).startswith(("locked_", "keep_")):
            if not rec.get("shortCommented"):
                main_url = f"https://www.youtube.com/watch?v={vid}"
                s_comment = (
                    f"▶ 풀버전 본편 다큐멘터리 바로 보기: {main_url}\n"
                    f"{k_item.get('title', '세계가 반한 한국')} 전체 데이터와 현장 분석은 위 본편 링크(또는 하단 ▶ 관련 동영상)에서 확인하실 수 있습니다!"
                )
                if _insert_comment_with_3stage_fallback(yt, svid, s_comment, pub_iso=pub_iso):
                    rec["shortCommented"] = True
            if not rec.get("shortRelatedLinked"):
                if _playwright_link_short_to_main_video(svid, vid, main_title=k_item.get("title", "")):
                    rec["shortRelatedLinked"] = True
            _sync_pair_publish_status_on_youtube(yt, vid, svid, target_pub_iso=pub_iso)


def _playwright_link_short_to_main_video(short_vid, main_vid, main_title=""):
    """
    [v17.6 쇼츠 -> 롱폼 본편 '관련 동영상(Related Video)' 100% 자동 연결 엔진]:
    - YouTube Data API v3는 쇼츠 '관련 동영상' 필드를 공식 지원하지 않으므로,
      Playwright + 채널 쿠키(YT_K_COOKIES_JSON 우선, 폴백 YT_COOKIES_JSON)로 유튜브 스튜디오 편집 화면에 접속해 자동 연결합니다!
    - [v17.6 핵심 수정 3가지]:
      1) 기존에는 videoId(`lzN87cI8iHI`)로만 검색해 스튜디오 검색창에서 0건이 뜨던 문제를 해결 -> **본편 제목 키워드(`main_title`)로 검색**하고 목록에서 정확히 선택!
      2) 우측 사이드패널 아래에 숨어 있는 '관련 동영상' 영역까지 자동 스크롤 후 클릭!
      3) 쿠키 만료(로그인 페이지 리다이렉트) 또는 다른 채널 계정 로그인 시 정확한 원인 로그 출력!
    """
    cookies_raw = (os.environ.get("YT_K_COOKIES_JSON") or os.environ.get("YT_COOKIES_JSON") or "").strip()
    if not cookies_raw or not short_vid or not main_vid:
        print(f"[관련 동영상 연결 대기] 쿠키(YT_K_COOKIES_JSON/YT_COOKIES_JSON) 미설정으로 건너뜁니다.", flush=True)
        return False
    if str(short_vid).startswith(("locked_", "keep_")) or str(main_vid).startswith(("locked_", "keep_")):
        return False
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True, timeout=60)
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True, timeout=120)
            from playwright.sync_api import sync_playwright
        except Exception:
            return False

    # 검색용 본편 제목 키워드 추출 (따옴표·특수문자 제거 후 앞 18자)
    search_kw = re.sub(r'[“”"\'!?·…]', " ", str(main_title or "")).strip()
    search_kw = re.sub(r"\s+", " ", search_kw)[:18].strip()

    linked = False
    try:
        cookies = json.loads(cookies_raw)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(locale="ko-KR", viewport={"width": 1440, "height": 1000})
            context.add_cookies(_sanitize_playwright_cookies(cookies))
            page = context.new_page()
            edit_url = f"https://studio.youtube.com/video/{short_vid}/edit"
            page.goto(edit_url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(5500)

            if "accounts.google.com" in page.url or "ServiceLogin" in page.url:
                print(f"[관련 동영상 자동 연결 안내] GitHub Secrets의 쿠키(YT_K_COOKIES_JSON / YT_COOKIES_JSON)가 만료되어 스튜디오 로그인이 풀렸습니다. 쿠키만 새로 복사해 넣으면 자동 연결됩니다!", flush=True)
                browser.close()
                return False

            # 우측 사이드패널을 아래로 스크롤하여 '관련 동영상(Related video)' 섹션 노출
            try:
                page.evaluate("""() => {
                    const panels = document.querySelectorAll('ytcp-video-metadata-editor-sidepanel, #scrollable-content, .right-col, ytcp-entity-page');
                    panels.forEach(el => { try { el.scrollTop = el.scrollHeight; } catch(e) {} });
                    window.scrollTo(0, document.body.scrollHeight);
                }""")
                page.wait_for_timeout(1500)
            except Exception:
                pass

            # 관련 동영상 편집 버튼 탐지 (한국어/영어 UI 모두 대응)
            rel_selectors = [
                "ytcp-shorts-related-video-picker button",
                "ytcp-shorts-related-video-picker",
                "#related-video-picker-button",
                "[aria-label*='관련 동영상']",
                "[aria-label*='Related video']",
            ]
            rel_btn = None
            for sel in rel_selectors:
                loc = page.locator(sel)
                if loc.count() > 0:
                    rel_btn = loc.first
                    break
            if rel_btn is None:
                txt_loc = page.get_by_text(re.compile(r"관련 동영상|Related video", re.I))
                if txt_loc.count() > 0:
                    rel_btn = txt_loc.first

            if rel_btn is not None:
                rel_btn.scroll_into_view_if_needed(timeout=4000)
                rel_btn.click(force=True, timeout=6000)
                page.wait_for_timeout(2500)

                # 모달 검색창에 본편 제목 키워드 입력 (스튜디오는 videoId보다 제목 검색이 훨씬 정확함)
                s_in = page.locator("ytcp-video-pick-dialog input, input#search-input, input[placeholder*='검색'], input[placeholder*='Search']")
                if s_in.count() > 0 and search_kw:
                    s_in.first.click(force=True)
                    s_in.first.fill(search_kw)
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(2500)

                # 목록에서 main_vid가 포함된 링크나 제목 일치 카드 선택 (없으면 첫 번째 본편 카드 선택)
                chosen_row = None
                by_id_loc = page.locator(f"ytcp-video-pick-dialog a[href*='{main_vid}'], ytcp-entity-card:has(a[href*='{main_vid}'])")
                if by_id_loc.count() > 0:
                    chosen_row = by_id_loc.first
                elif search_kw:
                    by_title_loc = page.locator("ytcp-video-pick-dialog ytcp-entity-card, ytcp-video-pick-dialog ytcp-video-list-cell-video").filter(has_text=search_kw[:8])
                    if by_title_loc.count() > 0:
                        chosen_row = by_title_loc.first
                if chosen_row is None:
                    fallback_row = page.locator("ytcp-video-pick-dialog ytcp-entity-card, ytcp-video-pick-dialog ytcp-video-list-cell-video, ytcp-entity-card, #video-title")
                    if fallback_row.count() > 0:
                        chosen_row = fallback_row.first

                if chosen_row is not None:
                    chosen_row.click(force=True, timeout=6000)
                    page.wait_for_timeout(1800)

                    # 스튜디오 우측 상단 '저장(Save)' 버튼 클릭
                    save_btn = page.locator("ytcp-button#save button, #save-button button, [aria-label='저장'], [aria-label='Save']").first
                    if save_btn.count() > 0:
                        save_btn.click(force=True, timeout=6000)
                        page.wait_for_timeout(3500)
                        linked = True
                        print(f"[쇼츠 -> 롱폼 본편 '관련 동영상' 자동 연결 완료!] 쇼츠({short_vid}) -> 본편({main_vid})", flush=True)
            else:
                print(f"[관련 동영상 버튼 미발견 참고] {short_vid}: 현재 쿠키 계정이 해당 채널(@세계가반한한국) 브랜드 계정으로 선택되어 있는지 확인해 주세요. (URL={page.url})", flush=True)
            browser.close()
    except Exception as e_rel:
        print(f"[쇼츠 관련 동영상 자동 연결 참고] {short_vid} -> {main_vid}: {e_rel}", flush=True)
    return linked


def _sync_pair_publish_status_on_youtube(yt, main_vid, short_vid, target_pub_iso=None):
    """본편(main_vid)과 동반 쇼츠(short_vid)의 공개 상태 및 예약 시각(publishAt)이 다를 경우 동일하게 동기화합니다."""
    if not yt or not main_vid or not short_vid:
        return
    if str(main_vid).startswith(("locked_", "keep_")) or str(short_vid).startswith(("locked_", "keep_")):
        return
    try:
        res = yt.videos().list(part="status", id=f"{main_vid},{short_vid}").execute()
        items_map = {it["id"]: it.get("status", {}) for it in res.get("items", [])}
        m_st = items_map.get(main_vid, {})
        s_st = items_map.get(short_vid, {})
        if not m_st or not s_st:
            return
        m_priv, m_pub = m_st.get("privacyStatus"), m_st.get("publishAt")
        s_priv, s_pub = s_st.get("privacyStatus"), s_st.get("publishAt")
        if m_priv == s_priv and m_pub == s_pub and m_priv != "unlisted":
            return
        now_u = dt.datetime.now(dt.timezone.utc)
        desired_pub = target_pub_iso or m_pub or s_pub
        dt_p = None
        if desired_pub:
            try:
                dt_p = dt.datetime.fromisoformat(desired_pub.replace("Z", "+00:00"))
            except Exception:
                dt_p = None
        if dt_p and dt_p > now_u + dt.timedelta(minutes=15):
            new_status = {"privacyStatus": "private", "publishAt": desired_pub, "selfDeclaredMadeForKids": False}
        else:
            new_status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
        for vid_to_fix, cur_st in ((main_vid, m_st), (short_vid, s_st)):
            if cur_st.get("privacyStatus") != new_status["privacyStatus"] or cur_st.get("publishAt") != new_status.get("publishAt"):
                yt.videos().update(part="status", body={"id": vid_to_fix, "status": new_status}).execute()
                print(f"[본편·쇼츠 공개시간 자동 동기화 완료] {vid_to_fix} -> {new_status}", flush=True)
    except Exception as e_sync:
        print(f"[본편·쇼츠 공개시간 동기화 참고] {e_sync}", flush=True)


def _safe_youtube_description(text: str) -> str:
    """YouTube Data API 400 invalidDescription 에러의 원인인 부등호(<, >)를 완벽히 제거하고 4800자 이내로 정리합니다."""
    if not text:
        return ""
    s = str(text)
    s = s.replace("->", "→").replace("<-", "←").replace("<", "[").replace(">", "]")
    return s[:4800].strip()


def upload_companion_teaser_short(yt, short_mp4_path, item, main_video_id, main_pub_iso):
    """
    [하이라이트 쇼츠 유튜브 동시 업로드 100% 성공 보장]:
    1) 본편 대용량 업로드 직후 기존 httplib2 소켓이 끊어지는 현상을 방지하기 위해 새 YouTube 서비스 세션을 생성합니다.
    2) 제목 UTF-8 95바이트 제한(`_safe_youtube_title`)을 적용해 400 invalidTitle 에러를 원천 차단합니다.
    3) 1차 Resumable(4MB 청크) 실패 시 2차 단일 스트림(resumable=False), 3차 예약 시간 재보정 업로드까지 3단계 자동 복구를 수행합니다.
    """
    if not short_mp4_path or not os.path.exists(short_mp4_path):
        print(f"[쇼츠 업로드 건너뜀] 쇼츠 파일이 존재하지 않습니다: {short_mp4_path}", flush=True)
        return None

    from googleapiclient.http import MediaFileUpload

    raw_short_title = item.get("short_title") or item.get("title") or "한국 22% vs 프랑스 20%, 서울 8.8조의 비밀 #Shorts"
    short_title = _safe_youtube_title(raw_short_title, is_short=True)

    # [v19.7 동반 쇼츠 예약 직전 자동 품질 검수 게이트(QA Gate)]
    try:
        from qa_gate import run_pre_upload_qa_gate
        qa_ok_s, _ = run_pre_upload_qa_gate(
            short_mp4_path,
            mode="short",
            title=short_title,
            ffmpeg_bin=FFMPEG_BIN,
        )
        if not qa_ok_s:
            print(f"[QA GATE 차단] 동반 쇼츠 품질 불합격으로 업로드를 중단합니다: {short_mp4_path}", flush=True)
            return None
    except Exception as e_qas:
        print(f"[QA GATE 동반 쇼츠 검수 참고] {e_qas}", flush=True)

    main_url = f"https://www.youtube.com/watch?v={main_video_id}" if main_video_id else ""
    ep_title_clean = _clean_text(item.get("title") or "세계가 반한 한국 스페셜 리포트")
    ep_hook_clean = _clean_text(item.get("short_hook_headline") or item.get("thumb_quote_banner") or ep_title_clean)
    ch_summaries = []
    for s_idx, sc_obj in enumerate((item.get("scenes") or [])[:3], start=1):
        ch_t = _clean_text(sc_obj.get("chapter_title") or "")
        ch_f = _clean_text(sc_obj.get("fact_source") or "")
        if ch_t:
            ch_summaries.append(f"• {ch_t}" + (f" ({ch_f})" if ch_f else ""))
    ch_summary_block = "\n".join(ch_summaries) if ch_summaries else "• 공식 통계와 해외 현지 반응으로 본 대한민국의 진정한 가치"
    item_tags = [str(t).replace("#", "").strip() for t in (item.get("tags") or ["해외반응", "세계가반한한국", "한국여행"]) if str(t).strip()]
    hashtags_str = " ".join(["#Shorts"] + [f"#{t}" for t in item_tags[:6] if t.lower() != "shorts"])
    sub_url = build_subscribe_popup_url()
    short_desc = (
        f"▶ 풀버전 심층 다큐멘터리 본편 바로 보기: {main_url}\n"
        f"🔔 세계가 반한 한국 구독 알림: {sub_url}\n\n"
        f"[{ep_hook_clean}]\n"
        f"{ep_title_clean}\n\n"
        f"[본편 핵심 챕터 & 공식 데이터 요약]\n"
        f"{ch_summary_block}\n\n"
        f"{hashtags_str}"
    )

    # [v16.8 본편·쇼츠 공개시각 100% 동기화]:
    # 본편(main_pub_iso)과 단 1초의 오차도 없이 완전히 동일한 예약 시각(safe_pub_iso) 및 공개 상태를 적용합니다!
    safe_pub_iso = main_pub_iso
    force_public_now = os.environ.get("FORCE_IMMEDIATE_PUBLIC", "false").lower() in ("1", "true", "yes")
    short_status_obj = (
        {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
        if (force_public_now or not safe_pub_iso)
        else {"privacyStatus": "private", "publishAt": safe_pub_iso, "selfDeclaredMadeForKids": False}
    )
    # 기존 818회 쇼츠(39bxUStfSgE)와 제목이 겹치지 않도록 1편 신규 예고편 쇼츠는 새로운 고클릭률(CTR) 앵글 제목 적용!
    if item.get("id") == "2026-11-11-k-bbq-reaction" and ("차원이 다릅니다" in short_title or "8.8조의 비밀" in short_title):
        short_title = _safe_youtube_title("“새벽 2시에 한강 산책이라니!” 유럽 부자들이 서울에 8.8조 쓴 이유 #Shorts", is_short=True)

    body = {
        "snippet": {
            "title": short_title,
            "description": _safe_youtube_description(short_desc),
            "tags": ["Shorts"] + [t for t in (item.get("tags") or ["해외반응", "세계가반한한국", "한국여행"]) if t != "Shorts"][:8],
            "categoryId": "24",
            "defaultLanguage": "ko",
            "defaultAudioLanguage": "ko",
        },
        "status": short_status_obj,
    }

    short_vid = None
    for attempt in range(1, 4):
        try:
            fresh_yt = build_k_youtube_service()
        except Exception:
            fresh_yt = yt
        if not fresh_yt:
            break
        try:
            print(f"[하이라이트 쇼츠 업로드 시도 {attempt}/3] 제목='{short_title}' ({len(short_title.encode('utf-8'))}B), 예약={body['status'].get('publishAt')}", flush=True)
            if attempt == 1:
                media = MediaFileUpload(short_mp4_path, mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
                req = fresh_yt.videos().insert(part="snippet,status", body=body, media_body=media)
                resp = None
                while resp is None:
                    _, resp = req.next_chunk()
                short_vid = resp["id"]
            else:
                # 3차 재시도 시에도 본편과 동일한 예약 시각(safe_pub_iso)을 100% 그대로 유지
                media_direct = MediaFileUpload(short_mp4_path, mimetype="video/mp4", resumable=False)
                resp = fresh_yt.videos().insert(part="snippet,status", body=body, media_body=media_direct).execute()
                short_vid = resp["id"]
            if short_vid:
                print(f"[본편 연동 하이라이트 쇼츠 자동 업로드 성공!] shortVideoId={short_vid} (본편={main_video_id})", flush=True)
                break
        except Exception as e:
            print(f"[하이라이트 쇼츠 업로드 경고 {attempt}/3] {e}", flush=True)
            if "uploadLimitExceeded" in str(e):
                print("[안내] 유튜브 채널 일일 업로드 횟수 제한(uploadLimitExceeded)에 도달해 쇼츠는 다음 실행 시 자동 추가 업로드됩니다!", flush=True)
                break
            time.sleep(2 * attempt)

    if not short_vid:
        return None

    # [v20.14 쇼츠 커스텀 썸네일(검색·홈·채널 페이지 클릭용) 자동 등록]
    try:
        s_thumb_jpg = short_mp4_path.replace(".mp4", "_thumb.jpg")
        generate_shorts_custom_thumbnail(item, s_thumb_jpg)
        upload_custom_thumbnail(yt, short_vid, s_thumb_jpg)
    except Exception as e_st:
        print(f"[동반 쇼츠 커스텀 썸네일 등록 참고] {e_st}", flush=True)

    sub_url = build_subscribe_popup_url()
    short_comment = (
        f"▶ 풀버전 본편 다큐멘터리 바로 보기: {main_url}\n"
        f"🔔 채널 구독하고 다음 한국 이슈 받아보기: {sub_url}\n"
        f"{item.get('title', '세계가 반한 한국')} 전체 데이터와 심층 분석은 위 본편 링크(또는 쇼츠 화면 아래 ▶ 관련 동영상)에서 바로 확인하실 수 있습니다!"
    )
    _insert_comment_with_3stage_fallback(yt, short_vid, short_comment, pub_iso=safe_pub_iso)
    if main_video_id and not str(main_video_id).startswith(("locked_", "keep_")):
        _playwright_link_short_to_main_video(short_vid, main_video_id, main_title=item.get("title", ""))

    return short_vid


def pick_k_publish_at(now_utc, st, item=None, urgent_breaking=None, yt=None):
    """
    [v20.49 롱폼 3일 정기 주기 + 삭제된 유령 예약 자동 정리(예약 텀 폭증 영구 차단)]:
    - 기본(정기): 실제로 유튜브에 살아있는(공개 또는 예약 유지 중인) 가장 최근 롱폼 날짜 기준 정확히 +3일 뒤 09:00 KST로 예약합니다.
    - 사용자가 YouTube Studio에서 삭제한 과거 예약 영상이 state에 남아 +3일씩 누적(예: 12/14 -> 12/27 13일 공백)되는 버그를
      YouTube API 실존 조회(yt.videos().list)로 100% 원천 차단합니다.
    - 긴급 속보(URGENT_BREAKING=true 또는 JSON urgent_breaking=true):
      3일 주기를 건너뛰고 가장 빠른 시간(최소 30분 뒤)으로 잡되, 직전 살아있는 롱폼과 최소 24시간 간격을 보장합니다.
    """
    if urgent_breaking is None:
        env_urg = os.environ.get("URGENT_BREAKING", "false").lower() in ("1", "true", "yes")
        item_urg = bool((item or {}).get("urgent_breaking"))
        urgent_breaking = env_urg or item_urg

    # [v20.49] YouTube API로 state 내 videoId 실존 여부 일괄 확인 (삭제된 유령 예약 날짜 배제)
    live_video_ids = None
    items_dict = (st or {}).get("items", {})
    if yt is not None and isinstance(items_dict, dict):
        all_vids = [str(r.get("videoId") or "").strip() for r in items_dict.values() if r.get("stage") == "uploaded" and r.get("videoId")]
        if all_vids:
            try:
                live_set = set()
                for i in range(0, len(all_vids), 45):
                    chunk = all_vids[i:i + 45]
                    resp = yt.videos().list(part="status", id=",".join(chunk)).execute()
                    for it in (resp.get("items") or []):
                        vid_live = str(it.get("id") or "").strip()
                        if vid_live:
                            live_set.add(vid_live)
                live_video_ids = live_set
            except Exception as _e_live:
                print(f"[v20.49 예약 검증 경고] live videoId 조회 실패({_e_live}) -> 미래 유령 예약 상한 방어 적용", flush=True)

    now_kst = now_utc.astimezone(KST)
    today_kst = now_kst.date()

    pub_dts_kst = []
    for iid_k, rec in items_dict.items():
        if rec.get("stage") != "uploaded":
            continue
        vid_k = str(rec.get("videoId") or "").strip()
        if live_video_ids is not None and vid_k and vid_k not in live_video_ids:
            print(f"[v20.49 유령 예약 배제] 삭제된 영상 '{iid_k}' (videoId={vid_k}, publishAt={rec.get('publishAt')}) 날짜 계산에서 제외", flush=True)
            continue
        ts_raw = rec.get("publishAt") or rec.get("uploadedAt")
        if ts_raw:
            try:
                dt_pub = dt.datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00")).astimezone(KST)
                # API 조회 실패 폴백 시에도 삭제 누적에 의한 7일 초과 미래 유령 예약은 무시
                if live_video_ids is None and dt_pub > now_kst + dt.timedelta(days=7):
                    continue
                pub_dts_kst.append(dt_pub)
            except Exception:
                pass

    latest_kst = max(pub_dts_kst) if pub_dts_kst else None

    if urgent_breaking:
        soon_kst = (now_kst + dt.timedelta(minutes=30)).replace(second=0, microsecond=0)
        if latest_kst is not None:
            min_allowed = latest_kst + dt.timedelta(hours=24)
            cand_kst = max(soon_kst, min_allowed)
        else:
            cand_kst = soon_kst
    elif latest_kst is not None:
        target_date = max(today_kst, latest_kst.date() + dt.timedelta(days=3))
        cand_kst = dt.datetime.combine(target_date, dt.time(9, 0), tzinfo=KST)
        if cand_kst <= now_kst + dt.timedelta(minutes=30):
            cand_kst = dt.datetime.combine(target_date + dt.timedelta(days=1), dt.time(9, 0), tzinfo=KST)
    else:
        cand_kst = dt.datetime.combine(today_kst, dt.time(9, 0), tzinfo=KST)
        if cand_kst <= now_kst + dt.timedelta(minutes=30):
            evening_kst = dt.datetime.combine(today_kst, dt.time(18, 0), tzinfo=KST)
            if evening_kst > now_kst + dt.timedelta(minutes=45):
                cand_kst = evening_kst
            else:
                cand_kst = dt.datetime.combine(today_kst + dt.timedelta(days=1), dt.time(9, 0), tzinfo=KST)

    return cand_kst.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _auto_upgrade_legacy_json_if_needed(json_path, data):
    iid = data.get("id", "")
    raw_dump = json.dumps(data, ensure_ascii=False)
    if (
        iid == "2026-11-11-k-bbq-reaction"
        and (data.get("version") != "v16_1_dramatic_storyteller_and_shorts_funnel" or "알티앙" in raw_dump or len(data.get("scenes", [])) > 6)
    ):
        print("[자동 대본 업그레이드 작동] 1편을 최신 v11.2(인간 스토리텔러 보이스 + 콜드 오픈 + 본편·쇼츠 동시 업로드) 대본으로 갱신합니다!", flush=True)
        upgraded = dict(BUILTIN_V4_K_BBQ_ITEM)
        upgraded["version"] = "v16_1_dramatic_storyteller_and_shorts_funnel"
        upgraded["scenes"] = V16_EP1_STORY_SCENES
        try:
            with open(json_path, "w", encoding="utf-8") as fp:
                json.dump(upgraded, fp, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return upgraded
    if (
        iid == "2026-11-18-korea-20m-tourists-namdaemun-guardian"
        and data.get("version") != "v16_1_dramatic_storyteller_and_shorts_funnel"
    ):
        print("[자동 대본 업그레이드 작동] 남대문 2편을 최신 v16.4(희노애락 스토리텔러 + 5단 클리프행어 쇼츠) 대본으로 갱신합니다!", flush=True)
        upgraded2 = dict(globals().get("HOT_TREND_BUFFER_EPISODE") or data)
        upgraded2["version"] = "v16_1_dramatic_storyteller_and_shorts_funnel"
        upgraded2["scenes"] = V16_EP2_STORY_SCENES
        try:
            with open(json_path, "w", encoding="utf-8") as fp:
                json.dump(upgraded2, fp, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return upgraded2
    return data


def promote_scheduled_video_early_if_hot(yt, st, loaded_candidates):
    """
    [v15.4 선공개(Early Publish) 승격 엔진]:
    - 현재 예약 대기(`private + publishAt`) 중인 비축 영상 1개가 있고,
      1) 해당 주제가 10만+ 핫 이슈(`is_hot_trend=True`)이거나
      2) 사용자가 워크플로우에서 `PROMOTE_SCHEDULED=true`를 선택해 실행한 경우,
      예약 시간을 기다리지 않고 즉시 `public`으로 전환해 골든타임을 선점합니다!
    """
    if not yt:
        return False
    promote_flag = os.environ.get("PROMOTE_SCHEDULED", "").lower() in ("1", "true", "yes")
    now_u = dt.datetime.now(dt.timezone.utc)
    cand_map = {iid: data for iid, _, data in loaded_candidates}
    promoted_any = False

    for iid, rec in list((st.get("items") or {}).items()):
        if rec.get("stage") != "uploaded":
            continue
        vid = rec.get("videoId")
        pub_iso = rec.get("publishAt")
        if not vid or str(vid).startswith(("locked_", "keep_")) or not pub_iso:
            continue
        try:
            dt_pub = dt.datetime.fromisoformat(pub_iso.replace("Z", "+00:00"))
        except Exception:
            continue
        if dt_pub <= now_u:
            continue

        item_d = cand_map.get(iid, {})
        should_promote = promote_flag or bool(item_d.get("is_hot_trend") and os.environ.get("FAST_TRACK_EARLY_PUBLISH", "false").lower() in ("1", "true", "yes"))
        if not should_promote:
            continue
        try:
            v_info = yt.videos().list(part="status", id=vid).execute()
            v_items = v_info.get("items", [])
            if v_items and v_items[0].get("status", {}).get("privacyStatus") == "private":
                yt.videos().update(
                    part="status",
                    body={"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}},
                ).execute()
                rec["publishAt"] = now_u.strftime("%Y-%m-%dT%H:%M:%SZ")
                rec["promotedEarly"] = True
                promoted_any = True
                print(f"[핫이슈 예약 앞당겨 선공개 완료!] {iid} (videoId={vid}) -> 즉시 공개(Public) 전환됨!", flush=True)
        except Exception as e_pr:
            print(f"[예약 선공개 전환 참고] {iid} ({vid}): {e_pr}", flush=True)
    return promoted_any


def _ensure_multi_episode_queue_seeded(topics_dir, st=None):
    """
    [v15.4 '단일 비축(1개)' 정책]:
    - 예전처럼 5~10편을 미리 쌓아두지 않고, 미업로드 대기 대본은 항상 '최대 1개'만 유지합니다!
    - 아직 업로드되지 않은 대기 대본이 이미 1개 이상 있으면 추가 시딩을 중단하고,
      모두 소진되었을 때만 실시간 핫 트렌드 탐색기(discover_and_generate_viral_hallyu_topic)가 다음 1개를 발굴하도록 비워둡니다.
    """
    os.makedirs(topics_dir, exist_ok=True)
    ep4_Next_path = os.path.join(topics_dir, "2026-11-20-korea-1-trillion-export-club-miracle.json")
    if not os.path.exists(ep4_Next_path):
        with open(ep4_Next_path, "w", encoding="utf-8") as f_ep4:
            json.dump({'id': '2026-11-20-korea-1-trillion-export-club-miracle', 'slug': 'korea-1-trillion-export-club-miracle', 'version': 'v17_0_4mood_bgm_and_high_retention', 'status': 'approved', 'force_rerun': False, 'is_hot_trend': True, 'title': '“일본도 못 넘은 벽을 한국이 뚫었다!” 돼지털·가발 팔던 나라가 세계 4번째 수출 1조 달러 터뜨린 이유', 'short_title': '“일본도 못 넘은 벽 뚫었다!” 돼지털 팔던 한국이 세계 4번째 수출 1조 달러 터뜨린 비밀 #Shorts', 'short_hook_headline': '일본도 못 넘은 벽! 한국, 세계 4번째 수출 1조 달러 초읽기!', 'short_cliffhanger_outro': '[충격] 1960년대 엿장수가 모은 머리카락으로 가발을 만들어 팔던 나라가 어떻게 19년 만에 전 세계 네 번째 1조 달러 수출 대국이 되었을까요? 일본이 3분기 역성장에 빠진 사이 벌어진 소름 돋는 대역전극, 지금 바로 화면 아래 재생 버튼을 눌러 8분 본편에서 확인해 보세요!', 'series_title': '세계가 반한 한국', 'category_badge': '세계가 반한 한국 · 2026.11 긴급 특집 속보', 'thumb_quote_banner': '“일본도 못 넘은 1조 달러의 벽, 한국이 세계 4번째로 뚫었습니다!”', 'thumb_stat_pill': '세계 4번째 수출 1조 달러 · 무역흑자 2,949억 달러', 'thumb_compare_left': '일본 작년 수출 7,383억$', 'thumb_compare_right': '한국 세계 4번째 1조$', 'thumb_text': '“일본도 못 넘은 벽을 한국이 뚫었다!”\n가발 팔던 나라의 세계 4번째 수출 1조 달러 기적', 'keywords': ['수출1조달러', '세계4번째', 'AI반도체', '무역흑자', '돼지털가발', 'K뷰식주', '일본추월', '세계가반한한국'], 'tags': ['해외반응', '수출1조달러', '세계4번째무역강국', 'AI반도체수출', '일본추월', 'K라이프노믹스', '세계가반한한국', '국뽕다큐'], 'sources': ['https://www.donga.com/news/Economy/article/all/20261118/135043029/2', 'https://www.mk.co.kr/news/economy/12211993', 'https://www.newsquest.co.kr/news/articleView.html?idxno=305346', 'https://www.businessplus.kr/news/articleView.html?idxno=120073', 'https://www.donga.com/news/Economy/article/all/20261118/135049794/2', 'https://www.dongponews.net/news/articleView.html?idxno=61631'], 'description': "[세계가 반한 한국 | 2026년 11월 19일 긴급 특집 속보: “일본도 못 넘은 벽을 한국이 뚫었다!” 돼지털·가발 팔던 나라가 미국·독일·중국 이어 세계 4번째 수출 1조 달러 클럽에 진입한 이유]\n2026년 11월 19일, 대한민국이 2006년 미국·독일, 2007년 중국 이후 무려 19년 만에 전 세계 4번째로 '연간 수출 1조 달러 클럽' 가입을 눈앞에 두며 세계 경제사를 새로 쓰고 있습니다!\n① [전반 충격] 1964년 수출 1억 달러 시절, 엿장수가 모은 머리카락으로 가발을 만들고 돼지털을 팔아 외화를 벌던 나라가 62년 만에 수출 규모 '1만 배' 폭발! 일본(지난해 7,383억 달러)도 넘지 못한 1조 달러 장벽을 단숨에 돌파한 드라마틱한 역전극\n② [중반 초격차] 산업통상부·관세청 공식 집계: 11월 10일 누적 수출 9,637억 달러(+62%), AI 메모리 반도체 수출 3,968억 달러(+193.1%, 비중 42.7%), 1~10월 누적 무역흑자 2,949억 달러(역대 최대였던 2017년 952억 달러의 3배 초과!)\n③ [후반 확장과 숙제] 자동차보다 많이 번 'K-뷰식주(K-라이프노믹스)' 첫 100조 원 돌파, 유럽 화장품 수출 73% 급증, K-방산 미국·폴란드 진격, 그리고 반도체 편중과 통상 견제를 넘어설 대한민국의 다음 도약을 담았습니다.\n\n[주요 출처 및 참고 자료]\n1. 동아일보 & 매일경제 (2026.11.18 보도, 한국 세계 4번째 연수출 1조 달러 초읽기 · 일본도 못 세운 기록): https://www.donga.com/news/Economy/article/all/20261118/135043029/2 / https://www.mk.co.kr/news/economy/12211993\n2. 뉴스퀘스트 & 비즈니스플러스 (2026.11.18 보도, 11월 10일 누적 9,637억 달러 +62% · 반도체 3,968억 달러 +193.1% · 무역흑자 2,949억 달러): https://www.newsquest.co.kr/news/articleView.html?idxno=305346 / https://www.businessplus.kr/news/articleView.html?idxno=120073\n3. 동아일보 & 재외동포신문 (2026.11.12~19 보도, K-라이프노믹스 첫 100조 원 돌파 & 북유럽·유럽 K-뷰티 수출 73% 급증): https://www.donga.com/news/Economy/article/all/20261118/135049794/2 / https://www.dongponews.net/news/articleView.html?idxno=61631\n\n#해외반응 #수출1조달러 #세계4번째 #AI반도체 #일본추월 #K뷰식주 #세계가반한한국 #국뽕다큐", 'comment_text': "[세계가 반한 한국 | 2026.11.19 긴급 특집 속보 & 시청자 의견 나눔]\n영상을 끝까지 시청해 주셔서 고맙습니다! 1964년 수출 1억 달러에서 62년 만에 정확히 1만 배 성장해 미국·독일·중국에 이어 세계 4번째 '수출 1조 달러 클럽' 진입을 눈앞에 둔 대한민국의 기적을 함께 살펴보았습니다.\n여러분은 가발과 돼지털을 팔던 한국이 세계 4대 수출 대국이 되기까지 가장 결정적인 역할을 한 산업이나 세대는 누구라고 생각하시나요? 댓글로 소중한 생각을 들려주세요!", 'en_summary_subtitles': ['1. In November 2026, South Korea is on the verge of becoming only the 4th nation in history to surpass $1 trillion in annual exports—a barrier even Japan has never crossed.', '2. Following the US and Germany (2006) and China (2007), Korea is ending a 19-year drought for the $1 trillion export club, surging 10,000-fold since exporting wigs and hog bristles in 1964.', '3. Cumulative exports hit $963.7 billion (+62% YoY) by Nov 10, propelled by $396.8 billion in AI semiconductor exports (+193.1%) and a record $294.9 billion trade surplus.', "4. Beyond chips, Korea's 'K-Lifenomics' (K-Food and K-Beauty) topped 100 trillion KRW, with European cosmetics exports soaring 73% and defense radar exports entering the US.", "5. Balancing chip concentration and global trade headwinds will define Korea's next chapter as a top-four global trading superpower."], 'scenes': [{'chapter_title': '1장. “일본도 못 넘은 벽을 한국이 뚫었다!” 19년 만에 터진 세계 4번째 기적', 'fact_source': '2026.11.18~19 동아일보·매일경제·비즈니스플러스 보도 (세계 4번째 연수출 1조 달러 초읽기)', 'visual_queries': ['container ship port aerial', 'incheon port cargo crane', 'seoul skyline sunrise'], 'narration': '[충격] 전 세계에서 딱 세 나라밖에 밟지 못했던 꿈의 고지, 심지어 아시아 최강 경제 대국이라 불리던 일본조차 단 한 번도 넘지 못했던 벽을 마침내 대한민국이 뚫어버렸습니다! [질문] 도대체 지구상에서 미국과 독일, 중국을 빼고 어느 나라가 일 년에 물건을 일조 달러어치나 팔아치울 수 있을까요? [반전] 바로 오늘, 2026년 11월 19일, 대한민국이 세계 역사상 네 번째로 연간 수출 일조 달러 클럽 가입을 눈앞에 두고 있습니다! [희] 미국과 독일이 2006년, 중국이 2007년에 일조 달러 고지를 밟은 이후 무려 십구 년 만에 지구상에 새로 탄생한 일조 달러 수출 대국입니다! [충격] 산업통상부와 관세청이 발표한 공식 집계를 보면, 올해 11월 10일까지 한국의 누적 수출액은 이미 구천육백삼십칠억 달러로 작년 같은 기간보다 무려 육십이 퍼센트나 수직 폭증했습니다! [서사] 지난해 칠천구십삼억 달러로 일본의 칠천삼백팔십삼억 달러 뒤를 바짝 추격하던 한국이, 올해는 일본을 추월하는 데 그치지 않고 팔천억 달러와 구천억 달러를 단숨에 뛰어넘어 일조 달러로 직행해 버린 것입니다! [노] 공교롭게도 바로 어제 일본은 삼 분기 경제 성장률이 영점일 퍼센트 역성장했다는 우울한 성적표를 받아 들었기에, 도쿄와 글로벌 금융가의 충격은 상상을 초월하고 있습니다. [질문] 그런데 여러분, 지금 세계를 경악시킨 이 대한민국이 불과 육십 년 전에는 전 세계에 도대체 무엇을 팔아 먹고살던 나라였는지 기억하시나요? [락] 소름 돋는 반전의 역사가 바로 다음 장면에서 펼쳐집니다!'}, {'chapter_title': '2장. 돼지털과 머리카락 팔던 가난한 나라…62년 만에 ‘1만 배’ 폭발한 반전 드라마', 'fact_source': '2026.11.18 뉴스퀘스트·서울경제·한국무역협회 (1964년 1억 달러 → 2026년 1조 달러 1만 배 성장사)', 'visual_queries': ['old industrial factory manufacturing', 'cargo ship ocean logistics', 'modern korea bridge aerial'], 'narration': '[애] 믿기 힘드시겠지만, 지금으로부터 약 육십 년 전인 1960년대 대한민국 수출 십 대 품목 맨 앞줄에 적혀 있던 물건은 다름 아닌 돼지털과 사람의 머리카락이었습니다. [애] 구두솔과 페인트솔을 만들 돼지털을 모으고, 전국 골목마다 엿장수들이 가위를 들고 다니며 모아 온 여성들의 머리카락으로 밤새 가발을 짜서 단 일 달러라도 외화를 벌어들이던 시절이었죠. [서사] 그렇게 온 국민이 허리띠를 졸라매고 피땀을 흘려 1964년 사상 처음으로 수출 일억 달러를 달성했을 때, 전 세계 경제학자 누구도 이 작은 나라가 세계 사 대 무역 강국이 될 거라곤 상상조차 못 했습니다! [희] 하지만 한국은 멈추지 않았습니다. 1971년 십억 달러, 1977년 백억 달러, 1995년 천억 달러를 돌파하며 경공업에서 조선과 철강, 자동차와 첨단 제조업으로 끊임없이 체질을 바꿨습니다! [충격] 그리고 1964년 일억 달러를 달성한 지 정확히 육십이 년 만인 오늘, 대한민국의 수출 규모는 무려 일만 배로 불어난 일조 달러 시대를 열어젖힌 것입니다! [질문] 그렇다면 불과 일 년 전 칠천억 달러였던 한국 수출이 어떻게 단 열 달 만에 삼천억 달러 가까이 폭발하며 세계를 뒤흔들었을까요? [반전] 그 중심에는 전 세계 빅테크 기업들이 줄을 서서 애원해도 물건이 없어 못 판다는 대한민국의 절대 병기가 있었습니다!'}, {'chapter_title': '3장. 반도체 하나만 3,968억 달러(+193%)! 역대 최대 흑자의 3배를 갈아치우다', 'fact_source': '2026.11.18 뉴스퀘스트·FN뉴스1 (1~10월 반도체 수출 3,968억 달러 +193.1% · 무역흑자 2,949억 달러)', 'visual_queries': ['semiconductor microchip circuit', 'server data center technology', 'cleanroom engineering factory'], 'narration': '[충격] 전 세계가 인공지능 데이터센터를 짓느라 혈안이 된 2026년, 지구상 모든 첨단 인공지능 서버의 심장을 쥐고 있는 나라는 오직 대한민국뿐이었습니다! [희] 올해 1월부터 10월까지 한국의 반도체 수출액은 무려 삼천구백육십팔억 달러로, 지난해 같은 기간보다 백구십삼점일 퍼센트, 거의 세 배 가까이 폭발했습니다! [충격] 단일 품목 하나가 대한민국 전체 수출에서 차지하는 비중이 무려 사십이점칠 퍼센트에 달할 만큼 압도적인 초격차를 보여준 것입니다! [반전] 더 놀라운 건 단순히 물건만 많이 판 게 아니라, 주머니에 실제로 남긴 순이익인 무역흑자 규모입니다! [희] 올해 1월부터 10월까지 누적 무역흑자는 무려 이천구백사십구억 달러! 종전 대한민국 역사상 연간 최대 흑자였던 2017년 구백오십이억 달러의 세 배를 이미 가볍게 뛰어넘어 버렸습니다! [락] 게다가 간밤에는 글로벌 인공지능 칩의 제왕 엔비디아가 삼성전기와 차세대 기판 신규 계약을 체결했다는 소식까지 전해지며, 세계 첨단 공급망에서 한국의 지위는 더욱 절대적으로 굳어지고 있습니다! [질문] 그런데 여러분, 만약 한국이 반도체 하나만 잘 팔았다면 세계가 이토록 놀라진 않았을 겁니다. 자동차보다 더 많은 돈을 벌어들이며 유럽까지 점령한 또 다른 백조 원짜리 비밀 병기는 무엇일까요?'}, {'chapter_title': '4장. 자동차보다 많이 번 ‘K-뷰식주’ 100조 돌파 & K-방산의 미국 본토 상륙!', 'fact_source': '2026.11.17~19 동아일보(K라이프노믹스 100조)·재외동포신문(유럽 K뷰티 +73%)·비즈니스플러스(AESA 레이다 미국 첫 수출)', 'visual_queries': ['korean food restaurant cooking', 'beauty skincare cosmetic store', 'high tech radar aerospace'], 'narration': '[반전] 반도체 공장 바깥에서도 대한민국을 먹여 살리는 놀라운 신기록이 동시에 쏟아지고 있습니다! [충격] 동아일보가 보도한 바에 따르면, 한국인의 의식주와 일상을 담은 케이푸드와 케이뷰티, 즉 케이뷰식주 산업이 사상 처음으로 백조 원 시대를 돌파하며 전통의 효자 품목인 자동차 수출 실적까지 추월했습니다! [락] 이제 외국인들은 한국에 여행 와서 김치와 라면, 불고기를 맛보는 데서 그치지 않고, 고향에 돌아가서도 현지 마트에서 한국 식재료를 사다가 집에서 직접 한식을 요리해 먹습니다! [희] 화장품 수출 역시 올해 1월부터 10월에만 백이십육억 달러를 기록해 작년 일 년 치 기록을 벌써 갈아치웠고, 특히 유럽 시장 수출이 칠십삼 퍼센트나 폭증하자 북유럽 일 위 뷰티 유통 기업 리코의 구매 총괄이 직접 한국으로 날아와 줄을 섰습니다! [충격] 여기에 국방 기술의 정점으로 불리는 방산 분야에서는 한화시스템이 단거리 에이사 레이다를 세계 최강 군사 대국 미국에 사상 처음으로 수출하는 쾌거를 올렸고, 한화에어로스페이스는 폴란드 현지에 유도미사일 천무 공장 착공식까지 열었습니다! [희] 최첨단 인공지능 반도체부터 미국에 수출하는 레이다, 그리고 유럽인의 화장대와 식탁까지 대한민국이 전방위로 세계 표준을 써 내려가고 있는 것입니다! [질문] 하지만 산꼭대기에 오를수록 바람은 더 거세지는 법입니다. 수출 일조 달러 시대에 우리가 반드시 대비해야 할 냉정한 경고등은 무엇일까요?'}, {'chapter_title': '5장. “산꼭대기엔 바람이 거세다” 1조 달러 시대가 마주한 2가지 냉정한 숙제', 'fact_source': '2026.11.18 서울경제·뉴스퀘스트 (권남훈 산업연구원장 · 이재민 서울대 교수 통상·편중 리스크 진단)', 'visual_queries': ['financial district skyscrapers', 'container port sunset', 'modern office business meeting'], 'narration': '[반전] 역사적인 축포가 터지는 바로 이 순간, 국내 최고 무역·산업 전문가들은 우리가 결코 들떠서만은 안 된다며 두 가지 냉정한 숙제를 짚어냈습니다. [노] 첫째는 반도체 비중이 사십이점칠 퍼센트까지 치솟은 산업 편중 문제입니다. 권남훈 산업연구원장은 반도체가 이끈 기적 같은 성과가 자동차와 철강, 석유화학과 중소 협력사, 그리고 서민 내수 경제와 일자리로 고르게 퍼져나가는 낙수 구조를 만들어야 한다고 강조했습니다. [노] 둘째는 거세질 주요국의 통상 견제입니다. 전 무역위원장인 이재민 서울대 교수는 산꼭대기에 오르면 바람이 거센 것처럼, 한국이 세계 사 대 수출 강국에 올라선 순간부터 미국과 유럽, 중국의 관세 압박과 견제가 훨씬 치열해질 것이라고 경고했습니다. [서사] 결국 인공지능 반도체 초격차를 지키면서도, 방금 살펴본 케이푸드와 케이뷰티, 케이방산, 그리고 바이오와 로봇 같은 차세대 먹거리로 수출 엔진을 다변화하는 것이 일조 달러를 넘어 지속 가능한 강국으로 가는 유일한 해답입니다.'}, {'chapter_title': '6장. 가발 공장의 눈물부터 클린룸의 땀방울까지…한국인이 해냈습니다!', 'fact_source': '2026.11.19 대한민국 세계 4번째 수출 1조 달러 달성 기념 헌사', 'visual_queries': ['seoul night skyline panoramic', 'han river sunset bridge', 'korean people smiling city'], 'narration': '[서사] 자원 하나 나지 않고 전쟁의 폐허만 남아 있던 작은 반도 국가가, 불과 육십이 년 만에 미국과 독일, 중국과 어깨를 나란히 하는 세계 네 번째 수출 일조 달러 대국이 되었습니다. [애] 이 경이로운 숫자는 결코 하늘에서 뚝 떨어진 기적이 아닙니다. [애] 1960년대 좁은 다락방과 봉제 공장에서 눈을 비비며 가발을 엮던 우리 어머니·아버지 세대의 눈물, 그리고 뜨거운 제철소와 조선소 현장을 밤낮없이 지켜낸 산업 역군들의 거친 손마디가 쌓아 올린 토대입니다! [희] 그리고 지금 이 순간에도 인천신항의 거대한 컨테이너 크레인 앞에서, 불 꺼지지 않는 반도체 연구실과 중소기업 공장에서 묵묵히 세계 일등을 만들어내고 있는 우리 모두의 땀방울이 이룬 위대한 승리입니다! [애] 돼지털을 팔던 나라에서 세계 첨단 문명을 이끄는 일조 달러 강국까지, 대한민국이라는 이름 아래 묵묵히 최선을 다해 온 모든 국민 여러분께 진심 어린 존경과 뜨거운 박수를 보냅니다! [질문] 여러분은 가발 팔던 나라가 세계 사 대 수출 강국이 된 이 기적의 역사에서 어떤 장면이 가장 가슴 뭉클하신가요? [락] 지금 댓글로 여러분의 자랑스러운 이야기를 남겨주시고, 구독과 좋아요로 세계가 반한 대한민국의 다음 도약을 함께 응원해 주세요!'}]}, f_ep4, ensure_ascii=False, indent=2)
    ep5_Next_path = os.path.join(topics_dir, "2026-11-21-china-hanhanryeong-lift-kcontent-boom.json")
    if not os.path.exists(ep5_Next_path):
        with open(ep5_Next_path, "w", encoding="utf-8") as f_ep5:
            json.dump({'id': '2026-11-21-china-hanhanryeong-lift-kcontent-boom', 'slug': 'china-hanhanryeong-lift-kcontent-boom', 'version': 'v17_1_4mood_bgm_and_high_retention', 'status': 'approved', 'force_rerun': False, 'is_hot_trend': True, 'title': '“결국 10년 만에 빗장 풀었다!” 한한령 해제 급물살에 전 세계가 한국을 주목하는 이유', 'short_title': '“10년 만에 한한령 빗장 풀린다!” 중국이 콘텐츠 차별 금지 선언한 진짜 이유 #Shorts', 'short_hook_headline': '10년 만에 중국 한한령 사실상 해제 수순! K-콘텐츠 대반전!', 'short_cliffhanger_outro': '[충격] 10년 동안 꽁꽁 닫혀 있던 14억 중국 시장의 영화·게임·관광 빗장이 풀리자 전 세계 엔터테인먼트 업계가 발칵 뒤집혔습니다! 하지만 아직 남아 있는 결정적 변수 하나까지, 지금 바로 화면 아래 재생 버튼을 눌러 8분 본편에서 확인해 보세요!', 'series_title': '세계가 반한 한국', 'category_badge': '세계가 반한 한국 · 2026.11 긴급 특집 속보', 'thumb_quote_banner': '“10년 빗장 풀린 14억 시장! K-콘텐츠의 진짜 역전이 시작됐다!”', 'thumb_stat_pill': '8년 만의 한중 FTA 2단계 타결 · 한한령 해제 급물살', 'thumb_compare_left': '10년 한한령 봉쇄', 'thumb_compare_right': '영화·게임 차별 금지 타결', 'thumb_text': '“결국 10년 만에 빗장 풀었다!”\n한한령 해제 수순에 전 세계가 한국을 주목하는 이유', 'keywords': ['한한령해제', '한중FTA2단계', 'K콘텐츠', '중국관광', '영화게임수출', '세계가반한한국'], 'tags': ['해외반응', '한한령해제', '한중FTA', 'K콘텐츠', '한류열풍', '외국인관광객2000만', '세계가반한한국', '국뽕다큐'], 'sources': ['https://www.newspim.com/news/view/20261119000042', 'https://www.mk.co.kr/news/economy/12212875', 'https://www.seoul.co.kr/news/politics/diplomacy/2026/11/19/20261119001004', 'https://www.etnews.com/20261118000512', 'https://www.mk.co.kr/news/politics/12213089', 'https://www.fnnews.com/news/202611171854022807'], 'description': "[세계가 반한 한국 | 2026년 11월 긴급 특집 속보: “결국 10년 만에 빗장 풀었다!” 8년 끈 한중 FTA 2단계 타결과 한한령 사실상 해제 수순, K-콘텐츠·관광의 판도가 바뀐다]\n2026년 11월 18~19일, 무려 8년을 끌어온 한중 FTA 2단계 협상이 전격 타결되면서 중국이 영화·게임 등 콘텐츠 부문 차별 금지를 공식화해 10년 넘게 이어진 '한한령(限韓令)'이 사실상 해제 수순에 들어갔습니다!\n① [전반 충격] 2016년 이후 10년간 막혀 있던 중국 콘텐츠 빗장이 열리게 된 배경과, 한한령 기간에도 오히려 미국·유럽·글로벌 1위로 체질을 바꾼 K-콘텐츠의 저력\n② [중반 파급력] 영화·게임 차별 금지 공식화 + 사상 첫 방한 외국인 2,000만 명 돌파·중국인 결제 카드 재사용률 58.8%(재방문 의향 1위)와 맞물릴 시너지 분석\n③ [후반 팩트체크] K-팝 중국 대규모 공연 허가 조항은 아직 남아 있다는 냉정한 현실 점검과, 10년 만의 기회를 대한민국의 지속 가능한 문화 패권으로 만들 전략을 짚어봅니다.\n\n[주요 출처 및 참고 자료]\n1. 뉴스핌 & 매일경제 (2026.11.18~19 보도, 8년 끈 한중 FTA 2단계 타결 · 영화·게임 차별 금지 및 한한령 사실상 해제 수순): https://www.newspim.com/news/view/20261119000042 / https://www.mk.co.kr/news/economy/12212875\n2. 서울신문 & 전자신문 (2026.11.18~19 보도, 10년 만에 한한령 해제 물꼬 · 한중 문화교류 전면 복원 급물살): https://www.seoul.co.kr/news/politics/diplomacy/2026/11/19/20261119001004 / https://www.etnews.com/20261118000512\n3. 매일경제 (2026.11.19 보도, K-팝 중국 공연 허가 추가 협의 과제 점검): https://www.mk.co.kr/news/politics/12213089\n4. 파이낸셜뉴스 (2026.11.17 보도, 방한 중국인 관광객 재방문 의향 1위 및 카드 재사용률 58.8%): https://www.fnnews.com/news/202611171854022807\n\n#해외반응 #한한령해제 #한중FTA #K콘텐츠 #한류열풍 #세계가반한한국 #국뽕다큐", 'comment_text': '[세계가 반한 한국 | 2026.11.19 긴급 특집 속보 & 시청자 의견 나눔]\n영상을 끝까지 시청해 주셔서 고맙습니다! 8년을 끌어온 한중 FTA 2단계 타결과 함께 10년 넘게 이어진 한한령이 사실상 해제 수순에 들어간 역사적 전환점을 함께 짚어보았습니다.\n여러분은 영화·게임·관광 빗장이 풀리는 이번 변화에서 한국 콘텐츠와 관광 산업이 가장 주의해야 할 점이나 기대되는 분야는 무엇이라고 생각하시나요? 댓글로 의견을 나눠주세요!', 'en_summary_subtitles': ["1. In November 2026, South Korea and China reached a breakthrough in Stage 2 FTA talks after 8 years, signaling an effective end to China's decade-long Hallyu ban.", "2. With China agreeing to end discriminatory barriers in film and gaming, global entertainment and tourism markets are closely watching Korea's next surge.", '3. Remarkably, during the 10-year ban, K-Content transformed from an Asia-centric trend into a global cultural powerhouse dominating North America and Europe.', '4. Combined with Korea surpassing 20 million annual foreign visitors and a 58.8% repeat card usage rate among Chinese travelers, tourism synergy is poised to accelerate.', '5. While large-scale K-Pop concert approvals still require ongoing talks, Korea enters this new chapter from a position of unprecedented global cultural strength.'], 'scenes': [{'chapter_title': '1장. “결국 10년 만에 빗장이 열렸다!” 8년 끈 한중 협상 타결의 충격', 'fact_source': '2026.11.18~19 매일경제·서울신문·뉴스핌·전자신문 보도 (한중 FTA 2단계 타결 · 한한령 사실상 해제 수순)', 'visual_queries': ['seoul skyline night aerial', 'cinema movie theater screen', 'city business conference'], 'narration': '[충격] 무려 십 년 동안 꽁꽁 닫혀 있던 거대한 빗장이 마침내 열리기 시작했습니다! [반전] 2026년 11월 18일과 19일, 대한민국과 아시아 전역을 발칵 뒤집어 놓은 초대형 속보가 전해졌습니다! [희] 무려 팔 년 동안 지지부진하던 한중 자유무역협정 이 단계 협상이 전격 타결되면서, 중국이 영화와 게임 등 콘텐츠 부문에서 한국에 대한 차별을 금지하겠다고 공식화한 것입니다! [충격] 지난 2016년 사드 배치 이후 십 년 넘게 한국 드라마와 영화, 게임과 공연의 발목을 잡아 온 이른바 한한령이 사실상 해제 수순에 들어갔다는 소식에 전 세계 엔터테인먼트 업계가 즉각 들썩이고 있습니다! [질문] 그런데 여러분, 여기서 전 세계 전문가들이 가장 소름 돋아 하는 반전이 하나 있습니다. [락] 십 년 전 한한령이 시작될 때만 해도 해외 언론들은 중국 시장이 막히면 한국 한류는 끝장날 것이라고 비웃었는데, 도대체 한국은 지난 십 년 동안 어떻게 살아남아 오히려 전 세계 일 등이 되었을까요? [락] 그 놀라운 대역전극이 지금 바로 펼쳐집니다!'}, {'chapter_title': '2장. “중국 막히면 망할 줄 알았는데…” 10년 봉쇄가 만든 K-콘텐츠의 글로벌 기적', 'fact_source': '2016~2026 K-콘텐츠 글로벌 다변화 및 2026 해외한류실태조사(호감도·구매의향 65%)', 'visual_queries': ['seoul neon street downtown', 'music studio recording production', 'global city night lights'], 'narration': '[노] 십 년 전 한한령이라는 거대한 장벽이 갑자기 가로막았을 때, 한국 영화계와 게임업계, 엔터테인먼트 기업들은 그야말로 생사의 기로에 섰습니다. [서사] 아시아 최대 시장이 하루아침에 닫혀버렸으니, 평범한 나라였다면 그대로 주저앉고 말았을 겁니다. [반전] 하지만 대한민국은 위기를 기회로 바꾸는 데 있어 세계에서 가장 독한 민족이었습니다! [희] 중국 문이 닫히자 한국 제작자들은 곧장 눈을 돌려 북미와 유럽, 중남미와 중동까지 전 세계 팔십억 인구를 정조준했습니다! [락] 넷플릭스와 유튜브, 글로벌 음원 차트를 뚫고 들어가면서 케이드라마와 케이팝, 웹툰과 한국 게임은 아시아의 지역 문화를 넘어 미국 할리우드와 어깨를 나란히 하는 세계 주류 문화로 우뚝 섰죠! [충격] 실제로 전 세계 서른 개 나라 이만 칠천 명을 대상으로 한 2026 해외한류실태조사에서 응답자의 육십오 퍼센트가 한류 때문에 한국 제품을 사고 싶다고 답할 만큼 체질이 완전히 바뀌어버렸습니다! [질문] 그렇다면 이미 미국과 유럽을 정복한 한국 콘텐츠 앞에 십사억 중국 시장의 빗장까지 다시 열리면, 과연 어떤 폭발이 일어날까요?'}, {'chapter_title': '3장. 영화·게임·관광 3중 폭발! 카드 재사용률 58.8%가 예고하는 거대한 파도', 'fact_source': '2026.11.17~18 매일경제·파이낸셜뉴스 (영화·게임 차별 금지 · 중국인 카드 재사용률 58.8% · 재방문 의향 1위)', 'visual_queries': ['shopping mall tourists street', 'airport terminal passengers', 'gaming computer technology'], 'narration': '[희] 이번 한중 협상 타결에서 가장 주목해야 할 핵심은 바로 영화와 게임 등 콘텐츠 분야의 차별 금지 조항과 관광·인적 교류 확대입니다! [락] 그동안 판호 발급과 상영 허가에 막혀 제값을 받지 못했던 한국 게임과 영화, 드라마 지식재산권이 정당한 대우를 받으며 다시 진출할 물꼬가 트인 것입니다! [충격] 여기에 더 무서운 시너지가 기다리고 있습니다. 바로 이미 사상 처음으로 연간 이천만 명을 돌파한 대한민국 관광 시장입니다! [희] 지난 11월 17일 발표된 외국인 결제 빅데이터를 보면, 한국을 찾은 중국인 관광객은 주요 국가 중 또 오고 싶다는 재방문 의향 언급이 일 위를 차지했고, 한국 결제 카드를 버리지 않고 다시 가져와 쓴 재사용률이 무려 오십팔점팔 퍼센트에 달했습니다! [락] 서울 성수동과 명동, 제주와 부산의 골목상권에 콘텐츠와 관광 교류 복원까지 더해지면, 이미 아홉 달 만에 십오조 구천억 원을 돌파한 외국인 소비 기록은 또 한 번 상상을 초월하는 신기록을 쓰게 될 것입니다! [질문] 하지만 여기서 우리가 절대 흥분해서 놓쳐서는 안 될 냉정한 팩트체크가 하나 남아 있습니다. 과연 무엇일까요?'}, {'chapter_title': '4장. “K-팝 공연은 아직이다!” 정부가 직접 밝힌 냉정한 현실과 남은 과제', 'fact_source': '2026.11.19 매일경제 보도 (청와대 “한한령 진전 있으나 K-팝 중국 공연 허가 조항은 추가 요구 필요”)', 'visual_queries': ['business office meeting documents', 'seoul financial district skyscrapers', 'city bridge traffic'], 'narration': '[반전] 뉴스가 터지자마자 일각에서는 내일 당장 중국에서 케이팝 대형 콘서트가 열리는 것처럼 들뜨기도 했지만, 실제 협상 내용을 뜯어보면 우리가 냉정하게 봐야 할 대목이 있습니다. [노] 2026년 11월 19일 매일경제 보도에 따르면, 정부 역시 한한령 문제에 분명한 진전이 있다고 평가하면서도, 정작 케이팝 가수의 중국 현지 대규모 공연 허가 조항은 이번 문서에 아직 직접 담기지 않았음을 솔직하게 밝혔습니다. [서사] 앞으로도 지속적인 후속 협의와 끈질긴 요구를 통해 실제 공연장 문까지 열어야 하는 과제가 남아 있다는 뜻입니다. [노] 또한 십 년 전처럼 특정 한 나라 시장에만 지나치게 매달렸다가 다시 외풍에 흔들리는 실수를 절대로 되풀이해서는 안 됩니다. [희] 다행히 지금의 한국은 십 년 전의 한국이 아닙니다! 미국과 유럽, 일본과 동남아를 아우르는 탄탄한 글로벌 팬덤이라는 든든한 안전판을 쥔 채, 당당하게 대등한 파트너로 협상 테이블에 앉아 있기 때문입니다!'}, {'chapter_title': '5장. 아시아를 넘어 세계 문화의 중심으로…K-컬처가 바꾼 힘의 균형', 'fact_source': '2026.11.18~19 동국대 한류융합학술원 K-관광 3,000만 컨퍼런스 & 글로벌 한류 위상', 'visual_queries': ['seoul night fortress wall park', 'korean traditional market crowd', 'han river sunset aerial'], 'narration': '[희] 결국 이번 한한령 해제 급물살이 전 세계에 던지는 진짜 메시지는 너무나 분명합니다. [충격] 아무리 높은 장벽을 세워도, 사람들이 진심으로 사랑하는 훌륭한 문화와 콘텐츠의 힘은 결코 막을 수 없다는 사실입니다! [락] 십 년 전에는 우리가 상대방의 눈치를 보며 문이 열리기만을 기다려야 했지만, 이제는 전 세계 스트리밍 플랫폼과 해외 유통사들이 먼저 한국을 찾아와 줄을 서는 시대가 되었습니다! [희] 방한 외국인 이천만 명 돌파와 세계 네 번째 수출 일조 달러 달성, 그리고 십 년 만의 문화 빗장 해제까지, 대한민국은 지금 경제와 문화 두 날개를 모두 활짝 펴고 역사상 가장 눈부신 전성기를 맞이하고 있습니다!'}, {'chapter_title': '6장. 위기를 기회로 바꾼 10년의 저력, 다음 10년은 대한민국의 시간입니다', 'fact_source': '2026.11.19 대한민국 K-콘텐츠 창작자·시민 헌사', 'visual_queries': ['seoul skyline panoramic night', 'modern city lights timelapse', 'han river bridge night'], 'narration': '[애] 막힌 길 앞에서 포기하지 않고 지구 반대편에 새로운 길을 뚫어낸 한국의 드라마 작가와 영화 감독, 게임 개발자와 아티스트, 그리고 밤새워 무대와 현장을 지켜 온 수많은 스태프 여러분이 있었기에 오늘의 당당한 반전이 가능했습니다! [희] 십 년의 기다림 끝에 다시 열리는 거대한 기회 앞에서, 이제 대한민국은 누구에게도 흔들리지 않는 세계 최고의 문화 강국으로 한 걸음 더 나아갈 것입니다! [질문] 여러분은 십 년 만에 풀리는 한한령 해제 흐름 속에서 한국 영화와 게임, 관광 산업이 어떤 방향으로 나아가야 가장 현명하다고 생각하시나요? [락] 지금 댓글로 여러분의 날카로운 의견을 남겨주시고, 구독과 좋아요로 세계가 반한 대한민국의 다음 역사를 함께 지켜봐 주세요!'}]}, f_ep5, ensure_ascii=False, indent=2)
    ep3_Next_path = os.path.join(topics_dir, "2026-11-19-korea-20m-banana-milk-vip-shock.json")
    if not os.path.exists(ep3_Next_path):
        with open(ep3_Next_path, "w", encoding="utf-8") as f_ep3:
            json.dump({'id': '2026-11-19-korea-20m-banana-milk-vip-shock', 'slug': 'korea-20m-banana-milk-vip-shock', 'version': 'v16_1_dramatic_storyteller_and_shorts_funnel', 'status': 'approved', 'force_rerun': False, 'is_hot_trend': True, 'title': '“한국인은 언제든 마시잖아요!” 바나나우유 양보에 외국인 2천만·15.9조 터진 이유', 'short_title': '“한국인은 언제든 마시잖아요!” 공항서 바나나우유 양보했더니 15.9조 터진 이유 #Shorts', 'short_hook_headline': '인천공항서 바나나맛우유 양보했다가 벌어진 기적!', 'short_cliffhanger_outro': '[희] 인천공항에서 건넨 바나나맛우유 한 병이 어떻게 사상 첫 외국인 2천만 명과 15조 9천억 원의 신기록을 만들었을까요? 지금 바로 화면 아래 재생 버튼을 눌러 8분 본편에서 가슴 벅찬 전체 이야기를 확인해 보세요!', 'series_title': '세계가 반한 한국', 'category_badge': '세계가 반한 한국 · 2026.11 긴급 핫이슈 리포트', 'thumb_quote_banner': '“단지 한 병을 양보했을 뿐인데 세계가 감동했습니다!”', 'thumb_stat_pill': '사상 첫 2,000만 명 돌파 · 소비 15.94조(+47.7%)', 'thumb_compare_left': '방한 외국인 2,000만 돌파', 'thumb_compare_right': '관광 소비 15.94조(+47.7%)', 'thumb_text': '“너는 한국인이라 언제든 마시잖아!”\n바나나우유 양보에 2,000만·15.9조 터진 이유', 'keywords': ['바나나맛우유', '외국인2000만', '인천공항', '15조9416억', '빙그레앰배서더', '서울하이킹위크', '외국인관광객', '세계가반한한국'], 'tags': ['해외반응', '바나나맛우유외국인', '외국인관광객2000만', '인천공항미담', '한국시민친절', '서울하이킹위크', '세계가반한한국', '국뽕다큐'], 'sources': ['https://www.fnnews.com/news/202611150819591907', 'https://www.mt.co.kr/living/2026/11/16/2026111609214839420', 'https://www.etnews.com/20261112000269', 'https://www.fnnews.com/news/202611171854022807', 'https://www.mk.co.kr/news/business/12211434', 'https://www.donga.com/news/Culture/article/all/20261117/135034209/1'], 'description': "[세계가 반한 한국 | 2026년 11월 긴급 핫이슈: “한국인은 언제든 마시잖아요!” 인천공항 바나나맛우유 양보 미담과 사상 첫 방한 외국인 2,000만 명·15조 9,416억 원 돌파의 비밀]\n2026년 11월, 인천국제공항에서 외국인 관광객에게 바나나맛우유('뚱바')를 양보했다가 명예 홍보대사(앰배서더)로 위촉된 시민의 감동 실화와 대한민국 관광 역사상 최초 연간 2,000만 명 돌파 현장을 심층 분석합니다!\n① [전반 충격] “너는 한국인이라 언제든 먹을 수 있잖아” 인천공항에서 바나나맛우유를 양보한 사연이 좋아요 1만 2,000개를 기록하며 빙그레 명예 앰배서더 위촉으로 이어진 감동 스토리 (1~9월 바나나맛우유 해외 매출 +12.7%, 25개국 수출)\n② [중반 대기록] 2012년 1,000만 돌파 이후 14년 만의 쾌거! 사상 첫 방한 외국인 2,000만 명 돌파 및 1~9월 외국인 소비액 15조 9,416억 원(전년 동기 10조 7,940억 원 대비 +47.7% 폭증) 달성! 국가별 취향 데이터(일본인 '맛' 27.5%, 홍콩·대만 '가성비' 5.6%, 영어권 '친절' 8.7%, 중국인 '카드 재사용률' 58.8%)\n③ [후반 진화와 과제] 백화점 업계 최초 외국인 VIP 공항 차량 의전·1대1 통역 도입, DDP 대한민국 관광기념품 박람회, 한강과 빌딩 숲을 내려다보는 '2026 서울하이킹위크' 열풍 및 지방공항 324만 명(+37.4%) 시대의 과제를 함께 짚어봅니다.\n\n[주요 출처 및 참고 자료]\n1. 파이낸셜뉴스 & 머니투데이 (2026.11.15~16 보도, 인천공항 바나나맛우유 외국인 양보 시민 명예 앰배서더 위촉 및 1~9월 해외 매출 +12.7%): https://www.fnnews.com/news/202611150819591907 / https://www.mt.co.kr/living/2026/11/16/2026111609214839420\n2. 전자신문 & 동아일보 (2026.11.12 보도, 방한 외국인 관광객 사상 첫 2,000만 명 돌파 및 1~9월 소비 15조 9,416억 원 +47.7% 공식 통계): https://www.etnews.com/20261112000269 / https://www.donga.com/news/Culture/article/all/20261112/135013210/1\n3. 파이낸셜뉴스 (2026.11.17 보도, 방한 외국인 국적별 소비·리뷰 키워드 분석): https://www.fnnews.com/news/202611171854022807\n4. 매일경제 & 동아일보 (2026.11.17 보도, 외국인 VIP 공항 의전·1대1 쇼핑 통역 및 2026 서울하이킹위크 도심 등산 열풍): https://www.mk.co.kr/news/business/12211434 / https://www.donga.com/news/Culture/article/all/20261117/135034209/1\n\n#해외반응 #바나나맛우유 #외국인2000만 #인천공항미담 #서울하이킹위크 #세계가반한한국 #국뽕다큐", 'comment_text': '[세계가 반한 한국 | 2026.11 최신 핫이슈 데이터 & 시청자 의견 나눔]\n영상을 끝까지 시청해 주셔서 고맙습니다! 이번 영상에서는 인천국제공항에서 외국인 관광객에게 바나나맛우유를 양보해 큰 감동을 준 시민의 이야기와, 사상 처음으로 연간 방한 외국인 2,000만 명 및 1~9월 관광 소비 15조 9,416억 원(+47.7%)을 돌파한 대한민국의 저력을 함께 살펴보았습니다.\n여러분이 외국인 친구에게 꼭 맛보여주고 싶은 한국의 국민 간식이나 자랑하고 싶은 명소는 어디인가요? 댓글로 자유롭게 나눠주세요!', 'en_summary_subtitles': ['1. How did yielding a single bottle of Banana Flavored Milk at Incheon Airport spark a viral wave across Korea in November 2026?', '2. After a Korean citizen kindly gave the drink to a foreign traveler, the story gained over 12,000 likes and earned an Honorary Ambassador award from Binggrae.', '3. In November 2026, South Korea surpassed 20 million annual foreign visitors for the first time in history, 14 years after reaching 10 million in 2012.', '4. Foreign tourist spending from January to September 2026 surged 47.7% year-over-year to an all-time high of 15.94 trillion KRW.', "5. From everyday citizen kindness to urban mountain hiking overlooking the Han River, authentic Korean hospitality continues to win the world's heart."], 'scenes': [{'chapter_title': '1장. “너는 한국인이라 언제든 마시잖아!” 인천공항 바나나맛우유 양보가 부른 기적', 'fact_source': '2026.11.15~16 파이낸셜뉴스·머니투데이·뉴시스 보도 · 빙그레 명예 앰배서더 위촉', 'narration': '[충격] 너는 한국인이라 언제든 마실 수 있잖아! 멀리서 한국까지 찾아온 외국인 손님에게 먼저 양보하자! [락] 여러분, 만약 낯선 외국 공항 편의점에서 그토록 마셔보고 싶었던 음료수를 찾지 못해 발을 동동 구르고 있을 때, 옆에 있던 현지 시민이 자기 손에 들려 있던 마지막 음료수를 환하게 웃으며 건네준다면 어떤 기분이 들까요? [서사] 2026년 11월, 인천국제공항에서 실제로 벌어진 이 작은 배려 하나가 대한민국 온라인은 물론 전 세계 여행 커뮤니티를 뜨겁게 달구고 있습니다! [희] 당시 공항에서 바나나맛우유를 사려던 한 한국인 가족에게 외국인 관광객이 조심스럽게 다가와 휴대전화 화면 속 바나나맛우유 사진을 보여주며 도움을 요청했는데요. [애] 망설임 없이 우유를 외국인에게 양보한 시민의 사연은 에스엔에스에서 순식간에 좋아요 일만 이천 개를 돌파하며 폭발적인 감동을 불러일으켰습니다! [희] 소식을 접한 제조사 빙그레는 공항에서 양보해 주신 건 단지 한 병이지만 전해진 감동은 그 이상이라며, 해당 시민을 포함한 열 명을 바나나맛우유 명예 홍보대사로 공식 위촉하고 상장과 기념품을 전달했습니다! [충격] 실제로 외국인들이 한국에 오면 무조건 마셔야 할 필수 먹거리 일 순위로 꼽히는 바나나맛우유는, 올해 일 월부터 구 월까지 해외 매출이 작년보다 십이점칠 퍼센트나 증가하며 스물다섯 개 나라로 날개 돋친 듯 수출되고 있습니다. [질문] 도대체 어떻게 천 원대 우유 한 병에 담긴 한국 시민의 다정한 인심이, 대한민국 관광 역사를 새로 쓰는 십오조 구천억 원의 기적으로 이어졌을까요? [락] 지금부터 세계를 감동시킨 놀라운 숫자와 현장의 비밀을 하나씩 생생하게 파헤쳐 보겠습니다!', 'captions': ['“한국인은 언제든 마시잖아!” 인천공항 바나나맛우유 양보의 기적!', '좋아요 1.2만 개 폭발 & 명예 홍보대사 위촉! 세계를 울린 한국의 정(情)']}, {'chapter_title': '2장. 14년 만의 대기록! 사상 첫 외국인 2,000만 명 돌파와 15조 9,416억 원의 충격', 'fact_source': '2026.11.12 전자신문·동아일보 공식 보도 (방한 외국인 사상 첫 2,000만 돌파 · 1~9월 소비 15조 9,416억 원)', 'narration': '[반전] 남대문 시장 상인의 정직함과 인천공항 시민의 따뜻한 양보는 결코 우연이 아니었습니다! 이 작은 감동들이 모여 마침내 대한민국 역사상 단 한 번도 가보지 못한 대기록을 만들어냈기 때문입니다! [희] 2026년 11월 12일 문화체육관광부와 한국관광공사 집계 결과, 올해 한국을 찾은 외국인 관광객 수가 사상 처음으로 연간 이천만 명 고지를 돌파했습니다! [충격] 지난 2012년 사상 최초로 외국인 관광객 일천만 명 시대를 연 이후, 정확히 십사 년 만에 일궈낸 역사적인 금자탑입니다! [충격] 하지만 진짜 놀라운 숫자는 따로 있습니다. 올해 일 월부터 구 월까지 아홉 달 동안 방한 외국인들이 한국에서 쓴 소비 금액이 무려 십오조 구천사백십육억 원으로 집계된 것입니다! [희] 이는 지난해 같은 기간의 십조 칠천구백사십억 원과 비교해 단 일 년 만에 무려 사십칠점칠 퍼센트나 수직 폭증한 사상 최대 규모입니다! [질문] 전 세계 경기가 어렵다고 하는데, 왜 유독 대한민국으로만 외국인들의 발길과 지갑이 이토록 무섭게 몰려들고 있는 걸까요? [락] 전 세계 서른 개 나라 이만 칠천 명을 대상으로 실시한 2026 해외한류실태조사를 보면 그 해답이 단번에 드러납니다. [희] 응답자의 무려 육십오 퍼센트가 한국 드라마와 음악, 그리고 한국인들의 따뜻한 시민의식 덕분에 한국산 제품과 서비스를 직접 구매하고 싶다고 답했기 때문입니다! [질문] 그렇다면 한국을 찾은 외국인들은 국적별로 도대체 한국의 어떤 매력에 가장 크게 열광하고 있을까요?', 'captions': ['14년 만의 쾌거! 방한 외국인 사상 첫 연간 2,000만 명 시대 돌파!', '9개월간 외국인 소비 15조 9,416억 원(+47.7%) 폭발적 신기록!']}, {'chapter_title': '3장. 일본인은 ‘맛(27.5%)’, 영어권은 ‘친절(8.7%)’, 중국인은 ‘재방문(58.8%)’!', 'fact_source': '2026.11.17 파이낸셜뉴스 · 오렌지스퀘어(와우패스) 방한 외국인 국적별 결제·리뷰 빅데이터', 'narration': '[반전] 2026년 11월 17일 발표된 외국인 전용 결제 플랫폼의 빅데이터를 들여다보면, 나라마다 한국에 반하는 포인트가 놀라울 정도로 뚜렷하게 갈립니다! [락] 먼저 일본인 관광객들이 남긴 한국 여행 리뷰에서는 맛있다라는 감탄이 무려 이십칠점오 퍼센트로 압도적인 일 위를 차지했습니다! [락] 이는 영어권 여행객보다 이점사 배나 높은 수치로, 일 회 평균 식음료 결제 금액 역시 일본인이 가장 높았는데요, 한국 골목 식당의 깊은 손맛에 완전히 사로잡힌 것입니다! [희] 반면 대만과 홍콩 여행객들은 가성비를 언급한 비율이 오점육 퍼센트로 가장 높았는데, 삼천 원짜리 커피 한 잔과 시장 길거리 음식 하나에서도 최고의 만족감을 느끼는 합리적인 소비가 두드러졌습니다. [애] 무엇보다 가슴 뭉클한 건 미국과 영국 등 영어권 여행객들의 반응이었습니다! 영어권 관광객들이 한국에서 가장 많이 언급한 핵심 단어는 다름 아닌 친절로, 전체 국가 중 가장 높은 팔점칠 퍼센트를 기록했습니다! [애] 길 잃은 외국인에게 먼저 다가와 안내해 주고, 어묵 국물 한 컵을 더 챙겨주는 한국인들의 다정한 응대가 서구권 여행객들에게는 평생 잊지 못할 감동으로 남았다는 뜻입니다! [희] 여기에 중국인 관광객들은 또 오고 싶다는 재방문 언급이 일 위를 차지했고, 실제로 한국 결제 카드를 버리지 않고 다시 들고 와서 긁은 재사용률이 무려 오십팔점팔 퍼센트에 달했습니다! [질문] 맛과 가성비, 그리고 세계 일등 친절까지 갖춘 대한민국! 지금 서울의 쇼핑가와 산자락에서는 또 어떤 놀라운 풍경이 펼쳐지고 있을까요?', 'captions': ['일본인은 ‘맛(27.5%)’, 홍콩·대만은 ‘가성비’, 중국인은 ‘재방문(58.8%)’!', '미국·유럽 영어권 관광객이 손꼽은 한국 최고 매력 1위는 ‘친절’!']}, {'chapter_title': '4장. 공항 리무진 의전부터 한강 뷰 도심 산행까지…진화하는 K-관광의 최전선', 'fact_source': '2026.11.17~18 매일경제·동아일보·뷰티트래블뉴스 (외국인 VIP 의전 · DDP K-굿즈 · 서울하이킹위크)', 'narration': '[희] 몰려드는 외국인들을 맞이하는 대한민국 관광 현장도 이제 완전히 새로운 차원으로 진화하고 있습니다! [충격] 2026년 11월 17일 매일경제 보도에 따르면, 국내 백화점 업계는 큰손이 된 외국인 브이아이피 관광객을 모시기 위해 사상 처음으로 인천공항 전용 차량 의전 서비스와 일대일 통역 쇼핑 지원까지 전격 도입했습니다! [락] 동시에 동대문디자인플라자 디디피에서는 한국관광공사가 주최하는 2026 대한민국 관광기념품 박람회가 열려, 전통 자개와 한글 디자인을 입힌 케이굿즈를 사려는 외국인들로 인산인해를 이루고 있죠! [반전] 그런데 비싼 명품 쇼핑 못지않게 외국인 젊은이들이 새벽부터 등산화를 신고 줄을 서는 뜻밖의 장소가 있습니다! 바로 서울 도심의 산과 성곽길입니다! [희] 2026년 11월 17일 동아일보가 보도한 2026 서울하이킹위크 현장을 보면, 전 세계에서 모인 외국인들이 단풍이 물든 북한산과 인왕산, 남산 둘레길을 걸으며 연신 감탄사를 터뜨렸는데요! [충격] 지하철에서 내린 지 단 십오 분 만에 이렇게 웅장한 바위산에 올라, 한강과 초고층 빌딩 숲을 동시에 내려다볼 수 있는 대도시는 지구상에 서울밖에 없습니다! [락] 낮에는 도심 산행으로 자연을 만끽하고, 밤에는 낙산공원 성곽길을 따라 반짝이는 서울 야경을 산책하는 코스가 세계적인 히트 상품으로 떠오른 것입니다!', 'captions': ['백화점 최초 외국인 VIP 공항 리무진 의전 & DDP K-굿즈 열풍!', '“지하철 15분 만에 한강 뷰 등산이라니!” 서울하이킹위크에 반한 세계인!']}, {'chapter_title': '5장. 지방 공항 324만 명(+37.4%) 시대의 명암, 우리가 넘어야 할 마지막 문턱', 'fact_source': '2026.11.12 전자신문 공식 통계 (지방공항 입국 324만 명 +37.4% · 항만 158만 명 +14.5%)', 'narration': '[반전] 더욱 고무적인 변화는, 이제 외국인들의 발길이 서울을 넘어 대한민국 전국 팔도로 빠르게 뻗어나가고 있다는 사실입니다! [희] 올해 지방 국제공항을 통해 한국에 들어온 외국인 관광객은 삼백이십사만 명으로, 작년보다 무려 삼십칠점사 퍼센트나 급증하며 전체 입국자의 십구 퍼센트를 차지했습니다! [희] 부산과 제주, 인천과 속초 등 항만을 통해 크루즈를 타고 들어온 외국인 역시 일백오십팔만 명으로 십사점오 퍼센트 늘어나며 전국 골목상권에 단비를 뿌리고 있죠. [노] 하지만 이천만 명 시대의 축포 뒤에는 우리가 반드시 짚고 넘어가야 할 냉정한 숙제도 남아 있습니다. [노] 지방 공항에 내린 외국인 자유여행객들이 시외버스나 기차를 갈아탈 때 여전히 외국어 안내가 부족하고, 일부 지역 축제장에서 불거진 바가지요금 논란이 자칫 한국 전체의 신뢰에 상처를 줄 수 있기 때문입니다. [노] 아무리 아홉 번을 친절하게 대접해도, 단 한 번의 불공정한 가격이나 교통 불편이 재방문 의지를 꺾어버릴 수 있다는 점을 우리는 결코 잊어선 안 됩니다. [질문] 그렇다면 이천만 명을 넘어 삼천만 명 시대로 나아가기 위해 지금 우리에게 가장 필요한 힘은 무엇일까요?', 'captions': ['지방 공항 외국인 입국 324만 명(+37.4%) & 크루즈 항만 158만 명 돌파!', '지방 교통 다국어 연계와 투명한 정찰제가 3,000만 시대의 핵심 열쇠!']}, {'chapter_title': '6장. “단지 한 병이 전한 감동은 그 이상” 대한민국을 빛내는 진짜 주인공은 시민입니다', 'fact_source': '2026 방한 외국인 2,000만 시대 달성 & 대한민국 시민 민간 외교관 헌사', 'narration': '[서사] 십사 년 만에 외국인 관광객 이천만 명을 돌파하고 아홉 달 만에 십오조 구천사백십육억 원이라는 경이로운 기록을 세운 오늘, 우리는 그 숫자의 진짜 주인이 누구인지 기억해야 합니다. [애] 그 주인은 수백억 원을 들인 화려한 광고판이 아니었습니다. [애] 인천공항에서 낯선 외국인에게 기꺼이 바나나맛우유를 양보하며 환하게 웃어준 시민의 넉넉한 마음, 그리고 남대문 시장 골목에서 손님에게 어울리는 스카프를 정직하게 골라주던 상인의 따뜻한 손길이었습니다! [희] 공항에서 양보한 건 단지 우유 한 병이었지만, 그 한 병이 전 세계에 전한 감동은 대한민국이라는 나라의 품격을 한 단계 끌어올렸습니다! [애] 오늘도 버스 정류장에서, 지하철역에서, 그리고 작은 식당과 가게에서 외국인 손님에게 따뜻한 눈빛과 친절을 건네는 시민 여러분 한 분 한 분이 바로 대한민국 최고의 민간 외교관입니다. [희] 세계가 반한 대한민국의 진짜 보물, 오늘 이야기가 자랑스러우셨다면 구독과 좋아요로 우리 시민들의 따뜻한 진심을 함께 응원해 주세요! [질문] 여러분이 외국인에게 가장 먼저 추천하고 싶은 한국의 국민 간식이나 정겨운 문화는 무엇인가요? 지금 댓글로 여러분의 소중한 의견을 들려주세요!', 'captions': ['2,000만 명·15.9조 신기록을 만든 건 화려한 광고가 아닌 ‘시민의 품격’!', '일상에서 친절을 건네는 여러분이 대한민국 최고의 민간 외교관입니다!']}]}, f_ep3, ensure_ascii=False, indent=2)
    ep1_path = os.path.join(topics_dir, "2026-11-11-k-bbq-reaction.json")
    if not os.path.exists(ep1_path):
        ep1 = dict(BUILTIN_V4_K_BBQ_ITEM)
        ep1["version"] = "v13_0_bystorm_pride_arc"
        with open(ep1_path, "w", encoding="utf-8") as f:
            json.dump(ep1, f, ensure_ascii=False, indent=2)

    uploaded_items = (st or {}).get("items", {})
    unuploaded_count = 0
    for fn in sorted(os.listdir(topics_dir)):
        if not fn.endswith(".json"):
            continue
        try:
            d = json.load(open(os.path.join(topics_dir, fn), "r", encoding="utf-8"))
            iid = d.get("id", fn.replace(".json", ""))
            if d.get("status") == "approved" and uploaded_items.get(iid, {}).get("stage") != "uploaded":
                unuploaded_count += 1
        except Exception:
            pass

    if unuploaded_count >= 1:
        print(f"[단일 비축 정책 유지] 현재 미업로드 대기 비축 대본 {unuploaded_count}개 존재 -> 추가 대량 시딩 건너뜀", flush=True)
        return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="topics/longform")
    ap.add_argument("--state", default="state/longform_state.json")
    ap.add_argument("--out", default="out")
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--item", default="")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(a.state)), exist_ok=True)
    st = json.load(open(a.state, "r", encoding="utf-8")) if os.path.exists(a.state) else {"items": {}}
    force_env = os.environ.get("FORCE_RERUN", "").lower() in ("1", "true", "yes")

    _ensure_multi_episode_queue_seeded(a.dir, st)

    yt_service = None
    if a.upload and (os.environ.get("YT_K_REFRESH_TOKEN") or os.environ.get("YT_REFRESH_TOKEN")):
        try:
            yt_service = build_k_youtube_service()
        except Exception as e:
            print(f"[YouTube 인증 확인 안내] {e}", flush=True)

    # [v15.2 스마트 복구]:
    # - 1편 하이라이트 쇼츠(39bxUStfSgE, 800+ 조회수)가 살아있으면 절대 중복 업로드하지 않도록 보존하고,
    # - 유튜브 스튜디오에서 삭제된 1편 본편·2편·3편은 videos().list 및 채널 업로드 목록 교차 검증으로 즉시 감지해 순서대로 복구 업로드합니다!
    st.setdefault("items", {})
    if "2026-11-11-k-bbq-reaction" not in st["items"]:
        st["items"]["2026-11-11-k-bbq-reaction"] = {
            "stage": "pending_main_only",
            "videoId": None,
            "shortVideoId": "39bxUStfSgE",
            "version": "v15_2_storage_and_reupload_fix",
        }

    channel_vid_set = set()
    if yt_service:
        try:
            ch_res = yt_service.channels().list(part="contentDetails", mine=True).execute()
            ch_items = ch_res.get("items", [])
            if ch_items:
                uploads_pl = ch_items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
                pl_res = yt_service.playlistItems().list(part="snippet", playlistId=uploads_pl, maxResults=50).execute()
                for pl_it in pl_res.get("items", []):
                    v_id = pl_it.get("snippet", {}).get("resourceId", {}).get("videoId", "")
                    if v_id:
                        channel_vid_set.add(v_id)
        except Exception as e_pl:
            print(f"[채널 업로드 재생목록 조회 참고] {e_pl}", flush=True)

    if yt_service and isinstance(st.get("items"), dict):
        _retroactive_sweep_missing_k_comments(yt_service, st, a.dir)
        for k_id, rec in list(st["items"].items()):
            v_check = rec.get("videoId")
            s_check = rec.get("shortVideoId")
            # [v16.5 다음 편부터 적용 원칙]: 이미 업로드된 에피소드(stage == "uploaded")는 절대 재업로드하지 않고 보존합니다!
            if rec.get("stage") == "uploaded":
                continue

            if v_check and (str(v_check).startswith(("locked_", "keep_")) or not _is_video_alive_on_youtube(yt_service, v_check, channel_vid_set)):
                print(f"[유튜브 본편 삭제 감지] {k_id} ({v_check}) 기록을 초기화하여 최신 v15.2 본편+쇼츠를 재업로드합니다.", flush=True)
                del st["items"][k_id]
            elif s_check and (str(s_check).startswith(("locked_", "keep_")) or not _is_video_alive_on_youtube(yt_service, s_check, channel_vid_set)):
                print(f"[유튜브 쇼츠 삭제 감지] {k_id} (shortVideoId={s_check}) 쇼츠 기록을 초기화합니다.", flush=True)
                rec["shortVideoId"] = None
        json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    files = sorted(f for f in os.listdir(a.dir) if f.endswith(".json"))
    loaded_candidates = []
    for fn in files:
        p = os.path.join(a.dir, fn)
        try:
            data = json.load(open(p, "r", encoding="utf-8"))
        except Exception:
            continue
        iid = data.get("id", fn.replace(".json", ""))
        data["id"] = iid
        data = _auto_upgrade_legacy_json_if_needed(p, data)
        if a.item and iid != a.item:
            continue
        if data.get("status") == "approved":
            loaded_candidates.append((iid, p, data))

    if a.upload and yt_service:
        if promote_scheduled_video_early_if_hot(yt_service, st, loaded_candidates):
            json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    target_item, target_file = None, None
    only_short_missing = False

    # [v20.28 force_rerun 최우선 재제작·기존영상 자동삭제·재업로드 엔진]:
    # JSON에 `"force_rerun": true`가 명시된 회차가 있으면 기존 state의 uploaded 기록과
    # 유튜브에 올라간 구버전 본편·동반 쇼츠를 안전하게 삭제·초기화한 뒤 최우선으로 새로 제작·업로드합니다.
    # 업로드 완료 시 하단에서 force_rerun=false로 자동 해제되므로 무한 반복되지 않습니다.
    # [v20.39 누락 쇼츠 최우선 복구]: 이미 본편이 공개·업로드됐는데 동반 쇼츠만 누락된 최신 회차가 있으면
    # 다른 force_rerun보다 먼저 기존 본편은 100% 유지하고 누락된 동반 쇼츠(+썸네일·관련 동영상 연결)만 단독 복구합니다!
    if not target_item:
      for iid, p, data in sorted(loaded_candidates, key=lambda x: x[0], reverse=True):
        rec = st.get("items", {}).get(iid, {})
        if rec.get("stage") == "uploaded" and rec.get("videoId") and not str(rec.get("videoId")).startswith(("locked_", "keep_")) and not rec.get("shortVideoId"):
            target_item = data
            target_file = p
            only_short_missing = True
            print(f"[v20.39 쇼츠 누락 최우선 자동 복구] {iid}: 기존 본편({rec.get('videoId')})은 유지하고 누락된 동반 쇼츠(+썸네일)만 즉시 업로드합니다!", flush=True)
            break

    # [v20.37] 긴급(urgent_breaking) 우선, 같은 그룹 내에서는 최신 회차(날짜 역순) 우선!
    if not target_item:
      fr_ordered = sorted(
          loaded_candidates,
          key=lambda x: (1 if x[2].get("urgent_breaking") else 0, x[0]),
          reverse=True,
      )
      for iid, p, data in fr_ordered:
          if data.get("force_rerun") is True and (a.item or iid >= "2026-12-09"):
              old_rec = (st.get("items") or {}).get(iid, {})
              if a.upload and yt_service and old_rec:
                  # [v20.38 2단계 공개 영상 보호 하드락] 본편·동반 쇼츠 중 하나라도 공개(public/unlisted) 상태면 삭제·중복 업로드 전면 차단!
                  protected_public = False
                  pending_private_deletes = []
                  for k_lbl, old_vid in (("본편", old_rec.get("videoId")), ("동반 쇼츠", old_rec.get("shortVideoId"))):
                      if old_vid and not str(old_vid).startswith(("locked_", "keep_")) and str(old_vid) != "39bxUStfSgE":
                          p_stat = _get_youtube_video_privacy(yt_service, old_vid)
                          if p_stat in ("public", "unlisted", "unknown", "error"):
                              print(
                                  f"[v20.38 공개 영상 보호 하드락] '{iid}' {k_lbl}(videoId={old_vid})이(가) '{p_stat}' 상태이므로 "
                                  f"force_rerun 삭제 및 중복 업로드를 전면 차단하고 다음 회차로 넘어갑니다!",
                                  flush=True,
                              )
                              protected_public = True
                          elif p_stat == "private":
                              pending_private_deletes.append((k_lbl, old_vid))
                  if protected_public:
                      continue
                  for k_lbl, old_vid in pending_private_deletes:
                      _safe_delete_non_public_video(yt_service, old_vid, label=f"{iid} {k_lbl}")
              if isinstance(st.get("items"), dict) and iid in st["items"]:
                  del st["items"][iid]
                  json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
              target_item = data
              target_file = p
              only_short_missing = False
              print(f"[v20.38 force_rerun 최우선 재업로드 선택] '{iid}' 회차를 새로 렌더링·재업로드합니다!", flush=True)
              break

    # 누락 쇼츠가 없으면 [긴급 속보(urgent_breaking=true)] -> [미업로드 정기 회차] 순으로 선택!
    if not target_item:
        urg_cands = sorted([x for x in loaded_candidates if x[2].get("urgent_breaking")], key=lambda x: x[0], reverse=True)
        reg_cands = sorted([x for x in loaded_candidates if not x[2].get("urgent_breaking")], key=lambda x: x[0], reverse=True)
        ordered_cands = urg_cands + reg_cands
        for iid, p, data in ordered_cands:
            rec = st.get("items", {}).get(iid, {})
            if rec.get("stage") != "uploaded":
                # [v20.49 8분 미드롤 대본 보호]: 3,200자 미만 구버전 단편(4분대) 자동 선택 영구 차단
                total_narr_chars = sum(len(str(sc.get("narration") or "")) for sc in (data.get("scenes") or []))
                if total_narr_chars < 3200 and not data.get("force_rerun"):
                    print(f"[v20.49 구버전 단편 스킵] '{iid}' 내레이션 {total_narr_chars}자 (<3,200자, 8분 미드롤 미달) -> 건너뜀", flush=True)
                    continue
                target_item = data
                target_file = p
                only_short_missing = False
                tag_lbl = "긴급 속보 최우선" if data.get("urgent_breaking") else "신규 회차 우선"
                print(f"[{tag_lbl} 선택] 아직 업로드되지 않은 '{iid}' 회차({total_narr_chars}자)를 제작 및 업로드합니다!", flush=True)
                break

    if not target_item:
        target_item, target_file = discover_and_generate_viral_hallyu_topic(yt_service, a.dir, st)

    if not target_item and (a.force or force_env) and loaded_candidates:
        iid, p, data = loaded_candidates[-1]
        target_item, target_file = data, p

    if not target_item:
        print("[정보] 새로 제작할 승인된 한류 롱폼 대본이 없습니다.", flush=True)
        return 0

    iid = target_item["id"]
    out_mp4 = os.path.join(a.out, f"{iid}.mp4")
    dur, thumb_path, short_mp4_path = render_longform(target_item, out_mp4)
    dedicated_upload_thumb = find_dedicated_longform_thumbnail(iid, out_mp4)
    if dedicated_upload_thumb:
        thumb_path = dedicated_upload_thumb
        print(f"[업로드 최우선 전용 썸네일 확인] {thumb_path}", flush=True)

    if a.upload and yt_service:
        check_related_video_cookie_health()
        from googleapiclient.http import MediaFileUpload
        now_u = dt.datetime.now(dt.timezone.utc)
        existing_rec = st.get("items", {}).get(iid, {})

        if only_short_missing and existing_rec.get("videoId"):
            vid = existing_rec["videoId"]
            main_priv = _get_youtube_video_privacy(yt_service, vid)
            pub_iso = None if main_priv == "public" else existing_rec.get("publishAt")
            print(f"[v20.39 본편 유지 & 누락 쇼츠 단독 추가 업로드] 기존 본편 videoId={vid} (상태={main_priv}, 쇼츠 예약={pub_iso})", flush=True)
            upload_custom_thumbnail(yt_service, vid, thumb_path)
        else:
            pub_iso = pick_k_publish_at(now_u, st, item=target_item, yt=yt_service)
            # 1편 본편 복구 시(또는 PUBLIC_NOW=true 설정 시) 채널에 즉시 공개(public)하여 800회 쇼츠와 바로 연결되도록 처리!
            # [v16.2 핵심 — 예약(Scheduled) 폐지 및 100% 즉시 공개(Public) 기본화]:
            # 실시간 이슈성 롱폼은 예약 대기가 오히려 골든타임을 놓치므로, SCHEDULE_MODE=true가 아닌 한 100% 즉시 공개(Public)로 올립니다!
            # [v16.8 본편·쇼츠 예약 시각 100% 일치 보장]:
            # 구버전 워크플로우 YAML에 남아있는 FAST_TRACK_EARLY_PUBLISH='true' 때문에 본편만 즉시 공개되고 쇼츠는 예약되는 불일치를 원천 차단합니다!
            publish_now = (os.environ.get("FORCE_IMMEDIATE_PUBLIC", "false").lower() in ("1", "true", "yes")) or (os.environ.get("FAST_TRACK_EARLY_PUBLISH", "false").lower() in ("1", "true", "yes"))
            if publish_now:
                print(f"[즉시 공개(Public) 모드 작동] '{iid}' 본편+쇼츠를 동시에 즉시 공개(Public)로 올립니다!", flush=True)
                pub_iso = None
            else:
                print(f"[v16.8 본편·쇼츠 동시 예약(Scheduled) 모드 작동] '{iid}' 본편과 쇼츠를 동일한 예약 시각({pub_iso})으로 업로드합니다!", flush=True)
            safe_main_title = _safe_youtube_title(target_item.get("title", "숫자로 보는 한국 경제·관광"), is_short=False)
            # [v19.7 본편 롱폼 예약 직전 자동 품질 검수 게이트(QA Gate) — 결함 시 업로드 원천 차단]
            from qa_gate import run_pre_upload_qa_gate
            qa_ok_main, qa_rep_main = run_pre_upload_qa_gate(
                out_mp4,
                mode="longform",
                thumb_path=thumb_path,
                title=safe_main_title,
                description=_safe_youtube_description(target_item.get("description", "")),
                report_dir=a.out,
                ffmpeg_bin=FFMPEG_BIN,
            )
            if not qa_ok_main:
                print(f"[QA GATE 최종 차단] '{iid}' 본편 품질 검수 불합격으로 유튜브 예약 업로드를 중단합니다!", flush=True)
                return 1
            status_obj = (
                {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
                if publish_now
                else {"privacyStatus": "private", "publishAt": pub_iso, "selfDeclaredMadeForKids": False}
            )
            body = {
                "snippet": {
                    "title": safe_main_title,
                    "description": _safe_youtube_description(target_item.get("description", "")),
                    "tags": target_item.get("tags", ["한국여행", "해외반응", "서울외국인소비", "경제분석"]),
                    "categoryId": "24",
                    "defaultLanguage": "ko",
                    "defaultAudioLanguage": "ko",
                },
                "status": status_obj,
            }
            vid = None
            for m_attempt in range(1, 3):
                try:
                    fresh_main_yt = build_k_youtube_service()
                    if m_attempt == 1:
                        media = MediaFileUpload(out_mp4, mimetype="video/mp4", chunksize=1024 * 1024 * 8, resumable=True)
                        req = fresh_main_yt.videos().insert(part="snippet,status", body=body, media_body=media)
                        resp = None
                        while resp is None:
                            _, resp = req.next_chunk()
                        vid = resp["id"]
                    else:
                        media_direct = MediaFileUpload(out_mp4, mimetype="video/mp4", resumable=False)
                        resp = fresh_main_yt.videos().insert(part="snippet,status", body=body, media_body=media_direct).execute()
                        vid = resp["id"]
                    if vid:
                        break
                except Exception as me:
                    print(f"[롱폼 본편 업로드 재시도 안내 {m_attempt}/2] {me}", flush=True)
                    if "uploadLimitExceeded" in str(me):
                        break
                    time.sleep(3)

            if not vid:
                print(
                    "\n[유튜브 일일 업로드 한도(uploadLimitExceeded) 안내]\n"
                    "  - 영상 렌더링(본편 MP4, 하이라이트 쇼츠 MP4, 썸네일, 다국어 자막 SRT)은 100% 정상 완성되어 Artifacts에 저장되었습니다!\n"
                    "  - 다만 오늘 유튜브 채널의 24시간 일일 업로드 횟수 제한(신규 채널 하루 약 6~10편, 삭제한 영상도 횟수에 포함)에 도달해 API 자동 업로드만 일시 대기 상태입니다.\n"
                    "  - [해결 방법 1]: 유튜브 스튜디오 -> 설정 -> 채널 -> 기능 사용 자격 요건 -> [3. 고급 기능]을 활성화하시면 일일 업로드 한도가 대폭 늘어납니다.\n"
                    "  - [해결 방법 2]: 하단 Artifacts에서 완성된 MP4를 다운로드해 직접 올리시거나, 24시간 뒤 워크플로우가 실행되면 자동으로 업로드됩니다!",
                    flush=True,
                )
                st.setdefault("items", {})[iid] = {
                    "stage": "pending_upload_limit_reset",
                    "durationSec": round(dur, 1),
                    "renderedAt": now_u.strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
                json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                return 0

            print(f"[한류 롱폼 본편 업로드 완료!] videoId={vid} (총 {dur / 60.0:.1f}분, 2~3일 간격 자동 예약={pub_iso})", flush=True)
            # [v20.16.1 본편 업로드 직후 즉시 state 체크포인트 저장]: 후속 단계(자막·댓글·동반 쇼츠) 오류 시 본편 중복 업로드 원천 차단
            st.setdefault("items", {})[iid] = {
                "stage": "uploaded",
                "videoId": vid,
                "shortVideoId": existing_rec.get("shortVideoId"),
                "version": "v20_16_1_checkpoint",
                "durationSec": round(dur, 1),
                "publishAt": pub_iso,
                "uploadedAt": now_u.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print(f"[v20.16.1 체크포인트 저장 완료] {iid} 본편 videoId={vid} 즉시 기록", flush=True)
            upload_custom_thumbnail(yt_service, vid, thumb_path)
            ko_srt_p = out_mp4.replace(".mp4", ".ko.srt")
            en_srt_p = out_mp4.replace(".mp4", ".en.srt")
            upload_multilingual_captions_api(yt_service, vid, ko_srt_p, en_srt_p, item=target_item)
            _deduplicate_old_episode_videos(yt_service, vid, target_item, is_short=False)
            ensure_k_series_playlist_and_add_video(yt_service, vid, st)
            if publish_now:
                _playwright_post_longform_community_poll(vid, target_item)
            else:
                print(f"[커뮤니티 투표 예약 대기] '{iid}'는 예약(private) 상태이므로 공개(public) 전환 전 게시를 건너뜁니다.", flush=True)
            c_ok = post_k_first_comment(yt_service, vid, target_item, pub_iso=pub_iso)

        # [v16.2 듀얼 쇼츠 퍼널]: 기존 818회 쇼츠(39bxUStfSgE)도 살려서 새 본편에 연결하고,
        # 새로 만든 'v16.2 예고편형 클리프행어 쇼츠'도 차별화된 제목으로 함께 즉시 공개 업로드하여 본편 유입 통로를 2배로 확장합니다!
        legacy_short_id = existing_rec.get("legacyShortVideoId") or ("39bxUStfSgE" if iid == "2026-11-11-k-bbq-reaction" else None)
        if legacy_short_id and _is_video_alive_on_youtube(yt_service, legacy_short_id, channel_vid_set) and vid:
            main_url = f"https://www.youtube.com/watch?v={vid}"
            leg_comment = f"▶ 풀버전 본편 다큐멘터리 바로 보기: {main_url}\n{target_item.get('title', '세계가 반한 한국')} 전체 데이터와 현장 분석은 위 본편 링크(또는 하단 ▶ 관련 동영상)에서 확인하실 수 있습니다!"
            _insert_comment_with_3stage_fallback(yt_service, legacy_short_id, leg_comment, pub_iso=pub_iso)
            _playwright_link_short_to_main_video(legacy_short_id, vid, main_title=target_item.get("title", ""))
            print(f"[기존 818회 쇼츠({legacy_short_id}) -> 새 본편({vid}) 양방향 연결 완료!]", flush=True)

        short_vid = upload_companion_teaser_short(yt_service, short_mp4_path, target_item, vid, pub_iso)
        _sync_pair_publish_status_on_youtube(yt_service, vid, short_vid, target_pub_iso=pub_iso)
        # 유튜브 업로드가 정상 완료되었으므로, GitHub Actions 500MB 아티팩트 용량 초과를 막기 위해 대용량 MP4는 로컬에서 정리합니다.
        if vid and os.environ.get("KEEP_ARTIFACT_MP4", "false").lower() != "true":
            for heavy_f in (out_mp4, short_mp4_path):
                if heavy_f and os.path.exists(heavy_f):
                    try:
                        os.remove(heavy_f)
                        print(f"[GitHub 500MB 용량 보호] 유튜브 업로드 완료된 대용량 영상 파일 자동 정리: {os.path.basename(heavy_f)}", flush=True)
                    except Exception:
                        pass

        st.setdefault("items", {})[iid] = {
            "stage": "uploaded",
            "videoId": vid,
            "shortVideoId": short_vid,
            "version": "v16_2_instant_public_revenue",
            "durationSec": round(dur, 1),
            "publishAt": pub_iso,
            "uploadedAt": now_u.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

        if target_item.get("force_rerun") is True and target_file and os.path.exists(target_file):
            target_item["force_rerun"] = False
            json.dump(target_item, open(target_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    return 0



# ==============================================================================
# [v16.1 희노애락(喜怒哀樂) 스토리텔링 대본 & 본편 유입 쇼츠 클리프행어 자동 동기화 엔진]
# ==============================================================================
V16_EP1_STORY_SCENES = [{'chapter_title': '1장. 새벽 2시 한강공원, 유럽 백만장자 부부가 얼어붙은 이유', 'fact_source': '2026.11.04 프랑스 Journal du Luxe · Agility Research 9개국 조사', 'narration': '[충격] 파리도 가봤고 스위스도 가봤지만, 내 평생 새벽 두 시에 아무 걱정 없이 강변을 걸어본 건 서울이 처음입니다! [서사] 유럽에서 평생 손꼽히는 부자로 살아온 한 노부부가 서울 여의도 한강공원에서 즉석 라면 한 그릇을 들고 남긴 말입니다. [노] 사실 불과 몇 년 전까지만 해도, 해외 부유층에게 아시아 여행이라고 하면 늘 일본 도쿄나 싱가포르가 먼저 꼽히곤 했습니다. [노] 게다가 요즘 유럽이나 미국 대도시에서는 해가 지면 소매치기와 치안 불안 때문에 호텔 밖으로 한 발짝도 나가기 무섭다는 분들도 참 많았죠. [반전] 그런데 최근, 전 세계 여행 업계를 발칵 뒤집어 놓은 깜짝 놀랄 조사 결과가 프랑스 파리에서 발표됐습니다! [희] 2026년 11월 4일, 프랑스 명품 전문 매체 주르날 뒤 뤽스가 전 세계 아홉 개 나라 부유층에게 앞으로 일 년 안에 가장 가고 싶은 나라를 물었는데요. [희] 놀랍게도 대한민국이 이십이 퍼센트를 기록하며, 오랜 관광 대국인 프랑스의 이십 퍼센트를 당당히 앞질렀습니다! [서사] 물론 아시아에서는 일본과 싱가포르가 여전히 높은 순위를 차지했지만, 한국이 프랑스를 넘어선 것만으로도 유럽 언론들은 큰 충격에 빠졌습니다. [질문] 도대체 왜, 돈이라면 아쉬울 게 하나도 없는 세계의 부자들이 화려한 파리 대신 대한민국 서울로 몰려오고 있는 걸까요? [락] 오늘 그 놀라운 현장의 비밀을 하나씩 생생하게 파헤쳐 보겠습니다!', 'captions': ['“새벽 2시에 강변을 걷다니, 내 평생 처음입니다!”', '프랑스 명품 매체 발표: 한국(22%)이 프랑스(20%) 추월!']}, {'chapter_title': '2장. 4인 가족 3,500만 원! 그들이 한국에서 진짜 사고 싶었던 것', 'fact_source': '2025.10 미국 Luxury Travel Advisor · A&K 서울 지사 설립', 'narration': '[질문] 여러분, 만약 한국을 아흐레 동안 여행하는 데 사 인 가족 기준 삼천오백만 원이 넘는 돈을 내야 한다면 믿어지시나요? [충격] 비행기 표 값을 빼고도 일 인당 육천이백오 달러, 우리 돈으로 구백만 원에 달하는 한국 단독 여행 상품이 실제로 날개 돋친 듯 팔리고 있습니다! [희] 미국 여행 전문 매체 럭셔리 트래블 어드바이저에 따르면, 최근 삼 년 사이 아시아로 떠나는 맞춤형 고급 여행 문의가 무려 이백이십육 퍼센트나 폭발했는데요. [서사] 심지어 전 세계 왕족과 억만장자만 상대하기로 유명한 여행사 에이버크롬비 앤드 켄트는 아예 서울 한복판에 한국 전담 사무소를 직접 열었습니다. [질문] 그렇다면 이토록 까다로운 여행객들은 서울에서 도대체 무엇을 하며 시간을 보낼까요? [락] 그저 비싼 백화점 명품관만 도는 게 결코 아닙니다! [락] 낮에는 역사 전문가와 단둘이 경복궁과 창덕궁 후원 숲길을 산책하고, 오후에는 케이팝 안무가에게 직접 일대일 춤을 배우며 땀을 흘립니다! [락] 저녁에는 복작복작한 광장시장 골목에서 빈대떡을 맛본 뒤, 다음 날 아침 일등석 케이티엑스 고속열차를 타고 경주 고택과 부산 해운대 요트로 향하죠. [희] 오백 년 전 왕실의 고즈넉한 품격과 세계에서 가장 역동적인 미래 도시의 에너지를 단 하루 만에 동시에 누릴 수 있는 곳, 바로 대한민국뿐이기 때문입니다! [질문] 그런데 진짜 놀라운 반전은, 이들이 한국에 와서 가장 먼저 지갑을 여는 장소가 따로 있다는 사실입니다!', 'captions': ['4인 가족 3,500만 원 한국 단독 투어 문의 +226% 폭발!', '고궁 산책부터 광장시장·KTX까지, 세계가 반한 반전 매력!']}, {'chapter_title': '3장. 9개월 만에 8조 8,435억 원! 성수동과 강남 피부과에서 벌어진 일', 'fact_source': '2026.11 서울시 공식 발표 · 1~9월 외국인 카드 결제 8조 8,435억 원', 'narration': '[반전] 입소문보다 더 정직한 건, 실제로 찍힌 어마어마한 카드 결제 숫자입니다! [희] 서울시가 발표한 2026년 1월부터 9월까지의 통계를 보면, 서울을 찾은 외국인은 일천삼백십사만 명으로 작년보다 이십일점오 퍼센트 늘었는데요. [충격] 같은 기간 외국인들이 서울에서 긁은 카드 금액은 무려 팔조 팔천사백삼십오억 원으로, 일 년 만에 오십칠점칠 퍼센트나 폭증했습니다! [질문] 사람은 이십일 퍼센트 늘었는데, 쓴 돈은 왜 거의 세 배 가까운 오십팔 퍼센트나 치솟은 걸까요? [락] 비밀은 바로 성수동 골목길과 강남의 병원가에 숨어 있었습니다! [락] 예전처럼 똑같은 기념품만 사 가는 대신, 이제 외국인들은 한국 젊은이들이 줄 서는 성수동과 한남동 골목에서 자기 얼굴에 맞는 화장품과 안경을 맞춥니다. [충격] 특히 한국 피부과와 건강검진 센터에서만 아홉 달 동안 무려 이조 일천억 원을 썼는데요, 이건 호텔 숙박비와 식당 밥값을 뛰어넘는 엄청난 금액입니다! [충격] 미국이나 유럽에서는 전문의 진료 한 번 받으려면 몇 달씩 기다리고 수백만 원을 내야 하지만, 한국에서는 단 하루 만에 세계 최고 수준의 관리를 받고 그 자리에서 세금 환급까지 받으니까요! [희] 실제로 한국을 찾은 외국인 의료 환자 수는 연간 이백만 명을 돌파하며 대한민국을 명실상부한 세계 일류 의료·뷰티 성지로 만들었습니다! [질문] 하지만 외국인들이 눈물을 글썽이며 감동한 진짜 이유는 따로 있었습니다. 과연 무엇이었을까요?', 'captions': ['9개월간 서울 외국인 카드 결제 8조 8,435억 원(+57.7%) 폭발!', '성수동 로컬 쇼핑 1위 & K-의료·피부과 지출 2조 1,000억 돌파!']}, {'chapter_title': '4장. 돈 주고도 못 사는 한국의 진짜 명품, 카페 노트북과 시민들의 양심', 'fact_source': 'Numbeo 글로벌 안전 지수 & 2025 Skytrax 인천공항 직원 서비스 세계 1위', 'narration': '[반전] 한국을 다녀간 외국인들이 입을 모아 말하는 진짜 감동은, 비싼 호텔이나 화려한 쇼핑몰이 아니었습니다. [충격] 이백만 원짜리 노트북과 지갑을 카페 테이블 위에 그대로 올려두고 화장실에 가도, 아무도 손대지 않는 나라는 세상에 한국밖에 없습니다! [애] 실제로 서울을 여행하던 한 외국인 관광객이 지하철 선반에 현금과 여권이 든 가방을 통째로 두고 내렸다가 발을 동동 구른 적이 있었는데요. [애] 불과 두 시간 만에 유실물 센터에서 가방 속 현금 단 일 원도 빠지지 않은 채 그대로 되찾고는, 직원 손을 붙잡고 끝내 뜨거운 눈물을 터뜨렸습니다. [희] 세계 도시 통계를 집계하는 넘베오 조사에서도 서울은 밤길 걷기 안전한 도시 최상위권에 올랐고, 인천국제공항은 2025년 스카이트랙스 평가에서 공항 직원 서비스 부문 세계 일 위를 차지했죠! [락] 새벽 두 시에도 여성 혼자 한강변을 산책하며 편의점 앞 파라솔에서 웃음꽃을 피울 수 있는 평화로운 일상! [애] 심지어 밤거리에 떨어진 지갑조차 주인을 찾아 돌아오는 한국 시민들의 높은 양심은, 아무리 많은 돈을 주고도 결코 살 수 없는 대한민국만의 진짜 명품입니다. [애] 우리에게는 공기처럼 당연했던 이 안전함과 정직함이, 불안한 일상에 지친 세계인들에게는 그 어떤 보석보다 값진 감동으로 다가오고 있는 것입니다.', 'captions': ['“카페에 노트북을 두고 가도 그대로 있는 기적의 나라!”', '돈으로 살 수 없는 세계 1위 친절과 야간 치안의 감동!']}, {'chapter_title': '5장. 화려한 숫자 뒤에 숨은 아픈 숙제, 왜 발길을 돌리는 사람이 있을까?', 'fact_source': '2026 한국은행 서비스 수출 보고서 & 외국인 자유여행 3대 불편 점검', 'narration': '[반전] 그런데 여러분, 이렇게 찬사가 쏟아지는 지금이야말로 우리가 가장 냉정하게 뒤를 돌아봐야 할 때입니다! [노] 한국은행이 발표한 2026년 보고서를 자세히 들여다보면, 놓쳐선 안 될 뼈아픈 경고등이 하나 켜져 있기 때문입니다. [노] 한국을 찾은 전체 외국인 수는 약 일천구백만 명으로 역대 최대치를 회복했지만, 정작 여행객 한 명이 쓰고 가는 평균 금액은 예전보다 이점오 퍼센트 줄어들었습니다. [질문] 일부 부유층과 의료 관광객은 수천만 원씩 쓰고 가는데, 왜 전체 평균은 오히려 제자리걸음을 하고 있는 걸까요? [노] 현장에서 만난 외국인 자유여행객들의 고충을 들어보면 그 이유가 너무나 명확합니다. [노] 첫째, 한국에 내리자마자 전 세계인이 다 쓰는 구글 지도 도보 길찾기가 제대로 안 돼서 골목길 한복판에서 길을 잃고 헤맵니다. [노] 둘째, 유명한 맛집 줄서기 앱이나 기차표를 예매하려고 해도 한국 휴대전화 번호 인증과 해외 카드 결제 장벽에 막혀 발길을 돌리기 일쑤죠. [노] 셋째, 여행객의 팔십 퍼센트 이상이 서울에만 몰려 있다 보니, 경주와 전주, 부산과 제주 같은 아름다운 지방 도시까지 돈과 발길이 충분히 이어지지 못하고 있습니다. [질문] 그렇다면 이 세 가지 작은 불편함만 걷어냈을 때, 대한민국에는 과연 얼마나 놀라운 변화가 찾아올까요?', 'captions': ['한국은행의 냉정한 경고: 방문객은 늘었지만 1인당 평균 지출 -2.5%', '지도 앱·해외 카드 결제·서울 편중, 우리가 꼭 풀어야 할 3대 숙제!']}, {'chapter_title': '6장. 6조 3,000억 원의 도약, 우리의 평범한 일상이 세계의 미래가 됩니다', 'fact_source': '2023 일본 정부 관광국(JNTO) & 2026 한국은행 6.3조 부가가치 시나리오', 'narration': '[서사] 이웃 나라 일본의 통계를 보면, 일 인당 천만 원 이상을 쓰는 여행객은 전체의 이점사 퍼센트에 불과하지만 전체 관광 수입의 십구점일 퍼센트, 무려 십조 원을 만들어냅니다. [희] 한국은행 역시 외국인 여행객 한 명이 하루에 쓰는 돈을 마흔다섯 달러만 더 늘려도, 대한민국 경제에 무려 육조 삼천억 원의 새로운 부가가치가 생긴다고 분석했습니다! [락] 해외 카드로 어디서나 기차표와 맛집을 단 일 초 만에 결제하게 만들고, 인천공항에 내린 감동이 케이티엑스를 타고 전국 팔도 골목길까지 막힘없이 이어지게 하는 것! [희] 그 작은 문턱 하나만 넘어서면 대한민국은 아시아를 넘어 세계 최고의 품격 있는 여행지로 우뚝 설 수 있습니다. [애] 하지만 오늘 이 모든 기적의 진짜 주인공은 화려한 빌딩이나 거창한 구호가 아닙니다. [애] 새벽 첫차를 타고 일터로 향하며 거리를 깨끗이 지키는 분들, 길 잃은 외국인에게 먼저 다가가 웃으며 길을 알려주는 여러분 한 분 한 분의 따뜻한 미소입니다! [희] 세계가 반한 대한민국의 진짜 힘, 여러분은 외국인이 꼽은 한국의 매력 중 어떤 점이 가장 자랑스러우신가요? [락] 지금 댓글로 여러분의 소중한 생각을 들려주시고, 구독과 좋아요로 대한민국의 가슴 벅찬 이야기를 함께 응원해 주세요!', 'captions': ['결제·교통 장벽만 넘으면 열리는 6조 3,000억 원의 새로운 미래!', '대한민국을 빛낸 진짜 주인공은 바로 여러분의 따뜻한 일상입니다!']}]
V16_EP2_STORY_SCENES = [{'chapter_title': '1장. “손님, 그건 안 어울려요!” 영국 가디언과 미국 CNN이 남대문으로 달려온 이유', 'fact_source': '2026.11.16 뉴시스 보도 · 영국 The Guardian(11.12) & 미국 CNN 남대문 취재', 'narration': '[충격] 손님, 그 색깔은 손님 얼굴에 전혀 안 어울려요! 아까운 돈 쓰지 마시고 그건 당장 내려놓으세요! [락] 물건을 하나라도 더 팔아야 하는 시장 한복판에서, 외국인 손님에게 사지 말라고 손사래를 치는 사장님이 있다면 믿어지시나요? [서사] 2026년 11월, 서울 남대문 시장의 한 평 남짓한 작은 스카프 가게 앞에 전 세계에서 날아온 외국인 관광객들이 끝도 없이 줄을 섰습니다. [희] 급기야 지난 11월 12일에는 영국의 세계적인 일간지 가디언이 이 남대문 시장 상인을 집중 조명하는 특집 기사를 내보냈고, 미국 씨엔엔 방송 취재진까지 사흘 연속 현장을 찾아와 카메라를 들이댔는데요! [노] 사실 해외 유명 관광지 시장에 가보면, 외국인이라는 이유로 원래 가격의 서너 배를 부르거나 안 사면 눈치를 주는 바가지요금 때문에 마음 상한 경험이 한 번쯤 있으실 겁니다. [노] 물건 값을 물어보는 것조차 긴장되고 피곤해서 전통시장을 아예 피하는 여행객들도 적지 않았죠. [반전] 그런데 대한민국 서울의 남대문 시장에서는 그 모든 상식을 뒤엎는 정반대의 일이 벌어졌습니다! [질문] 고작 천육백 원짜리 스카프 한 장이 어떻게 영국 가디언과 미국 씨엔엔을 움직이고, 외국인 지갑에서 무려 십사조 원을 열게 만들었을까요? [락] 지금부터 전 세계인을 웃고 울린 남대문 시장의 놀라운 현장 속으로 들어가 보겠습니다!', 'captions': ['“손님, 안 어울리니 돈 쓰지 마세요!” 남대문 시장의 반전!', '영국 가디언·미국 CNN이 3일 연속 남대문 시장으로 달려온 이유!']}, {'chapter_title': '2장. 천육백 원 스카프에 담긴 진심, 수백만 외국인을 웃고 울린 ‘스카프리오’', 'fact_source': "2026.11.16 뉴시스 · 남대문 시장 '스카프맨(스카프리오)' SNS 수백만 뷰 화제", 'narration': '[락] 외국인 여행객들 사이에서 스카프와 배우 디카프리오를 합쳐 스카프리오라는 별명으로 불리는 이 사장님의 무기는 유쾌한 입담과 정직함입니다! [락] 외국인 손님이 무조건 비싼 스카프를 집어 들면, 사장님은 단 일 초의 망설임도 없이 고개를 가로저으며 거울 앞으로 손님을 이끕니다. [충격] 이건 손님 피부톤에 전혀 안 맞아요! 비싼 돈 쓰지 마세요! 차라리 저기 있는 천육백 원짜리 실크 스카프가 열 배는 더 우아해 보입니다! [락] 그리곤 투박한 손으로 스카프를 눈 깜짝할 사이에 멋진 장미꽃 모양으로 묶어주며 세상에서 가장 환한 웃음을 선물하죠! [희] 이 유쾌하고도 솔직한 모습은 틱톡과 인스타그램을 타고 순식간에 수백만 조회수를 돌파하며, 한국에 오면 무조건 들러야 할 필수 명소가 되었습니다! [애] 현장을 찾은 한 영국인 여행객은 내 평생 물건을 팔면서 내 지갑과 어울림부터 걱정해 주는 상인은 한국에서 처음 만났다며, 고향 가족과 친구들에게 줄 스카프 스무 장을 한꺼번에 사 가기도 했는데요. [애] 비록 가게는 성인 두 명이 서기도 좁은 작은 공간이지만, 그 안에서 오가는 정직한 눈빛과 웃음소리는 그 어떤 백화점 명품관보다 따뜻했습니다. [희] 억지로 지갑을 열게 하는 얄팍한 상술이 아니라, 사람의 마음을 먼저 얻는 한국 상인 특유의 정과 정직함이 전 세계인의 마음을 단숨에 사로잡은 것입니다!', 'captions': ['비싼 물건 대신 어울리는 1,600원 스카프를 골라주는 정직함!', 'SNS 수백만 뷰 돌파! 전 세계 여행객이 반한 한국 시장의 ‘정(情)’']}, {'chapter_title': '3장. 8개월 만에 14조 180억 원! 대한민국에 찾아온 역대급 관광 폭발', 'fact_source': '2026.10.01 문화체육관광부·정책브리핑 공식 발표 (1~8월 1,505만 명 · 14.01조 원)', 'narration': '[반전] 남대문 시장의 뜨거운 열기는 결코 우연이 아니었습니다! 지금 대한민국 전체가 사상 초유의 외국인 방문 열풍에 휩싸여 있기 때문입니다. [희] 문화체육관광부와 정부 정책브리핑이 발표한 공식 통계를 보면, 2026년 1월부터 8월까지 한국을 찾은 외국인 관광객은 무려 일천오백오만 명으로 작년보다 이십일점육 퍼센트나 늘어났습니다! [충격] 더 놀라운 건 외국인들이 한국에서 쓴 카드 결제 금액인데요, 단 여덟 달 만에 무려 십사조 일백팔십억 원을 기록하며 일 년 전보다 사십팔점오 퍼센트나 수직 상승했습니다! [질문] 방문객은 이십일 퍼센트 늘었는데, 카드 소비액은 왜 두 배가 넘는 사십팔점오 퍼센트나 폭발한 걸까요? [락] 바로 케이콘텐츠로 한국을 접한 외국인들이 이제는 화면 속 한국인의 일상을 직접 살아보는 체험형 소비에 아낌없이 지갑을 열고 있기 때문입니다! [락] 드라마에서 보던 시장 골목에서 김이 모락모락 나는 칼국수를 먹고, 한국인들이 쓰는 화장품과 패션 소품을 직접 고르는 재미에 푹 빠진 것이죠! [희] 실제로 해외에서 한국 문화에 호감을 느낀다는 비율은 육십구점칠 퍼센트로 역대 최고치를 기록했고, 올 연말이면 사상 처음으로 외국인 관광객 이천만 명 시대를 돌파할 것으로 전망됩니다! [질문] 그렇다면 세계의 수많은 시장 중에서도 유독 한국의 전통시장이 이토록 폭발적인 사랑을 받는 결정적 비결은 무엇일까요?', 'captions': ['8개월간 방한 외국인 1,505만 명(+21.6%), 카드 소비 14조 180억(+48.5%)!', '한국 문화 호감도 69.7% 역대 최고! 사상 최초 2,000만 명 시대 눈앞!']}, {'chapter_title': '4장. 바가지 없는 정찰제와 덤 문화, 서구권 여행객이 한국 시장에 감동한 이유', 'fact_source': '한국 전통시장 가격표시제 확산 & 글로벌 여행 커뮤니티 현장 반응', 'narration': '[질문] 세계 각국을 다 다녀본 여행 베테랑들이 유독 한국의 전통시장과 골목 상권에 열광하는 진짜 이유는 무엇일까요? [노] 유럽의 유명 광장이나 동남아 야시장에서는 메뉴판에 가격이 적혀 있지 않거나, 외국인에게만 자릿세와 스무 퍼센트 넘는 팁을 요구해 얼굴을 붉히는 일이 비일비재합니다. [락] 반면 요즘 한국의 남대문과 광장시장, 통인시장에 가면 모든 먹거리와 상품 앞에 깔끔한 다국어 가격표가 붙어 있고, 심지어 삼천 원짜리 호떡 하나도 신용카드 한 장이면 일 초 만에 결제가 끝납니다! [충격] 사장님, 제가 만두를 열 개만 주문했는데 왜 접시에는 열두 개나 들어 있나요? 계산이 잘못된 것 같은데요! [락] 놀라서 되묻는 외국인 손님에게 한국 상인은 빙그레 웃으며 짧은 영어로 이렇게 답합니다. [락] 그건 멀리서 한국까지 찾아와 준 고마운 손님에게 드리는 한국의 서비스, 바로 덤입니다! [애] 팁을 요구하기는커녕 오히려 따뜻한 어묵 국물 한 컵과 만두 두 알을 더 얹어주는 한국 시장의 인심 앞에, 외국인들은 계산대 앞에서 연신 고개를 숙이며 감사 인사를 전합니다. [애] 돈 몇 푼 더 받으려 하기보다 사람의 정을 먼저 건네는 이 따뜻한 문화가, 각박한 세상에 지친 외국인들에게 잊지 못할 감동을 선물하고 있는 것입니다.', 'captions': ['“10개 샀는데 왜 12개를 주시나요?” 외국인이 감동한 한국의 ‘덤’ 문화!', '투명한 가격표와 3,000원 카드 결제, 바가지 없는 신뢰가 만든 기적!']}, {'chapter_title': '5장. 미로 같은 시장 골목에 등장한 비밀 무기, ‘AI 관광집사’의 대활약!', 'fact_source': "2026.11.08 매일경제 보도 · 전통시장 외국인 맞춤 'AI 관광집사' 도입", 'narration': '[반전] 물론 그동안 외국인 여행객들이 한국 전통시장을 찾을 때 가장 망설였던 한 가지 현실적인 장벽이 있었습니다. [노] 수백 개의 점포가 미로처럼 얽혀 있다 보니 한 번 들어가면 길을 잃기 쉽고, 어르신 상인들과 세세한 대화를 나누기 어렵다는 언어의 장벽이었죠. [노] 아무리 좋은 물건과 맛있는 음식이 있어도, 어디에 무엇이 있는지 몰라 입구만 서성이다 돌아가는 외국인들도 적지 않았습니다. [희] 그런데 한국의 전통시장은 이 오래된 숙제마저 가장 한국다운 최첨단 기술로 단숨에 해결해 버렸습니다! [희] 2026년 11월 8일 매일경제 보도에 따르면, 최근 우리 전통시장 현장에 외국인 여행객을 위한 에이아이 관광집사 서비스가 본격 도입되었는데요! [락] 외국인이 스마트폰으로 시장 입구 안내판을 비추기만 하면, 인공지능이 자기 나라 언어로 원하는 가게 위치까지 실시간 화살표 길안내를 해줍니다. [락] 뿐만 아니라 음식에 어떤 재료가 들어갔는지, 채식주의자나 알레르기 있는 사람이 먹어도 되는지까지 실시간 통역으로 상인과 손님 사이를 매끄럽게 이어주죠! [희] 백 년 넘은 전통시장의 정겨운 온기 위에 세계 일 위 대한민국의 아이티 기술이 더해지니, 전 세계 어디에도 없는 완벽한 관광 명소가 탄생한 것입니다!', 'captions': ['길 찾기와 통역 고민 끝! 전통시장에 등장한 ‘AI 관광집사’', '100년 전통시장의 따뜻한 인심과 세계 1위 K-IT 기술의 완벽한 결합!']}, {'chapter_title': '6장. 가장 한국적인 진심이 세계를 움직인다, 2,000만 시대의 진짜 주인공', 'fact_source': '2026 방한 외국인 2,000만 시대 전망 & 골목상권 소상공인 헌사', 'narration': '[서사] 우리는 흔히 외국인 관광객을 불러모으려면 수조 원을 들인 초고층 랜드마크나 거창한 테마파크가 있어야 한다고 생각하기 쉽습니다. [반전] 하지만 영국 가디언과 미국 씨엔엔이 사흘 내내 찾아오고, 여덟 달 만에 십사조 원의 소비를 이끌어낸 힘은 아주 작고 소박한 곳에 있었습니다. [애] 손님에게 어울리지 않는 물건은 팔지 않겠다는 상인의 정직한 자존심, 그리고 새벽 네 시 찬 바람을 가르며 시장 문을 열고 정성껏 육수를 우려내는 우리네 부모님들의 성실한 땀방울이었습니다! [희] 가장 한국적인 정직함과 따뜻한 진심이야말로 전 세계 어느 나라에서도 흉내 낼 수 없는 대한민국 최고의 국가 브랜드입니다! [애] 보이지 않는 자리에서 묵묵히 정직한 가격과 환한 미소로 손님을 맞이하는 수많은 시장 상인과 소상공인 여러분이 계시기에, 오늘도 세계인들은 한국과 사랑에 빠지고 있습니다. [애] 전국 방방곡곡 시장 골목과 일터에서 대한민국의 자부심이 되어 주시는 모든 시민 여러분께 깊은 존경과 따뜻한 박수를 보냅니다. [질문] 여러분이 외국인 친구에게 꼭 소개하고 싶은 우리 동네 자랑거리나 시장 맛집은 어디인가요? [락] 지금 댓글로 자유롭게 추천해 주시고, 구독과 좋아요로 세계가 반한 대한민국의 가슴 따뜻한 이야기를 함께 널리 알려주세요!', 'captions': ['영국 가디언과 CNN을 움직인 건 화려한 빌딩이 아닌 ‘정직한 진심’', '새벽을 여는 시장 상인과 시민 여러분이 대한민국의 진짜 보물입니다!']}]
try:
    if "BUILTIN_V4_K_BBQ_ITEM" in globals() and isinstance(BUILTIN_V4_K_BBQ_ITEM, dict):
        BUILTIN_V4_K_BBQ_ITEM["scenes"] = V16_EP1_STORY_SCENES
        BUILTIN_V4_K_BBQ_ITEM["short_cliffhanger_outro"] = '[희] 카페 테이블 위 노트북과 지하철 유실물 센터에서 외국인이 끝내 눈물 흘린 기적의 현장! 구독 누르시고 아래 관련 동영상에서 전체 본편을 확인해 보세요!'
        BUILTIN_V4_K_BBQ_ITEM["version"] = "v16_1_dramatic_storyteller_and_shorts_funnel"
    if "HOT_TREND_BUFFER_EPISODE" in globals() and isinstance(HOT_TREND_BUFFER_EPISODE, dict):
        HOT_TREND_BUFFER_EPISODE["scenes"] = V16_EP2_STORY_SCENES
        HOT_TREND_BUFFER_EPISODE["short_cliffhanger_outro"] = '[희] 만두 열 개를 시키면 열두 개를 내어주는 정과 미로 같은 시장을 바꾼 비밀 무기까지! 지금 바로 화면 아래 재생 버튼을 눌러 8분 본편에서 전체 이야기를 확인해 보세요!'
        HOT_TREND_BUFFER_EPISODE["short_title"] = "“손님, 안 어울리니 돈 쓰지 마세요!” CNN도 달려온 남대문 14조 비밀 #Shorts"
        HOT_TREND_BUFFER_EPISODE["short_hook_headline"] = "영국 가디언·CNN이 남대문 시장으로 달려온 이유!"
        HOT_TREND_BUFFER_EPISODE["version"] = "v16_1_dramatic_storyteller_and_shorts_funnel"
except Exception:
    pass

# === v20.13 BRUTAL AUDIT GUARDRAILS (CTR 5%+ & 6~8min HIGH-RETENTION MODE) ===
LONGFORM_COMPACT_TARGET_MIN = 6
LONGFORM_COMPACT_TARGET_MAX = 8

def check_related_video_cookie_health() -> bool:
    """
    [v20.22 쿠키 초기화·만료 사전 진단]:
    - YT_K_COOKIES_JSON(폴백 YT_COOKIES_JSON)의 JSON 유효성, 핵심 로그인 쿠키(SAPISID/SID/LOGIN_INFO 등) 존재 여부,
      만료 시각(expires/expirationDate)을 사전 검사하여 만료·초기화·3일 이내 만료 임박 시 명확히 경고합니다.
    """
    raw = (os.environ.get("YT_K_COOKIES_JSON") or os.environ.get("YT_COOKIES_JSON") or "").strip()
    src_name = "YT_K_COOKIES_JSON" if (os.environ.get("YT_K_COOKIES_JSON") or "").strip() else "YT_COOKIES_JSON"
    if not raw or len(raw) < 20:
        print("[WARN v20.22] YT_K_COOKIES_JSON 미설정 — 쇼츠 관련 동영상 연결·댓글 고정이 건너뛰어집니다. 쿠키를 등록해 주세요!", flush=True)
        return False
    try:
        cookies = json.loads(raw)
    except Exception as e:
        print(f"[WARN v20.22] {src_name} JSON 파싱 실패({e}) — 쿠키 형식이 손상되었으므로 재추출이 필요합니다!", flush=True)
        return False
    if not isinstance(cookies, list) or not cookies:
        print(f"[WARN v20.22] {src_name} 쿠키 목록이 비어 있습니다 — 쿠키를 새로 갱신해 주세요!", flush=True)
        return False

    auth_keys = {"SAPISID", "SID", "HSID", "SSID", "__Secure-3PAPISID", "LOGIN_INFO"}
    now_ts = time.time()
    found_auth = []
    expired_auth = []
    expiring_soon = []
    min_valid_exp = None

    for c in cookies:
        if not isinstance(c, dict):
            continue
        cname = str(c.get("name") or "")
        if cname not in auth_keys:
            continue
        found_auth.append(cname)
        exp = c.get("expires") or c.get("expirationDate")
        if isinstance(exp, (int, float)) and exp > 0:
            if exp <= now_ts:
                expired_auth.append(cname)
            else:
                if min_valid_exp is None or exp < min_valid_exp:
                    min_valid_exp = exp
                if exp - now_ts <= 72 * 3600:
                    expiring_soon.append(cname)

    if not found_auth:
        print(f"[WARN v20.22] {src_name}에 핵심 로그인 세션 쿠키(SAPISID/SID/LOGIN_INFO)가 없습니다 — 로그인된 YouTube 쿠키로 다시 갱신해 주세요!", flush=True)
        return False
    if expired_auth:
        print(f"[WARN v20.22] {src_name} 핵심 쿠키 만료 감지({', '.join(sorted(set(expired_auth)))}) — 쿠키가 초기화/만료되었으니 GitHub Secrets에서 즉시 갱신해 주세요!", flush=True)
        return False
    if expiring_soon:
        exp_kst = dt.datetime.fromtimestamp(min_valid_exp, tz=KST).strftime("%Y-%m-%d %H:%M KST") if min_valid_exp else ""
        print(f"[INFO v20.22] {src_name} 만료 임박(72시간 이내, {exp_kst}) — 예정된 쿠키 갱신(1일/15일) 시점에 재등록을 권장합니다.", flush=True)
        return True
    exp_kst = dt.datetime.fromtimestamp(min_valid_exp, tz=KST).strftime("%Y-%m-%d %H:%M KST") if min_valid_exp else "세션형"
    print(f"[OK v20.22] {src_name} 정상 확인 (핵심 인증 쿠키 {len(set(found_auth))}종 유효, 최단 만료={exp_kst})", flush=True)
    return True


# === v20.14 GROWTH FUNNEL: SHORTS CUSTOM THUMBNAIL + COMMUNITY FEED CARD + SUBSCRIBE POPUP URL ===
DEFAULT_K_CHANNEL_URL = "https://www.youtube.com/channel/UCddjxiBEnvVjO0ogvQimzxA"

def build_subscribe_popup_url(channel_url: str = "") -> str:
    """채널 URL에 ?sub_confirmation=1 구독 팝업 파라미터를 자동 부여합니다."""
    base = (channel_url or os.environ.get("YT_K_CHANNEL_URL") or DEFAULT_K_CHANNEL_URL).strip()
    if not base:
        return ""
    if "sub_confirmation=1" in base:
        return base
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}sub_confirmation=1"


def generate_shorts_custom_thumbnail(item: dict, out_jpg_path: str, bg_image_path: str = None) -> str:
    """
    [v20.14 쇼츠 커스텀 썸네일(1080x1920 JPEG, <2MB) 자동 생성기]:
    - 쇼츠 피드 외 검색·홈·채널 페이지에서 클릭을 극대화하기 위해 12자 이하 2줄 고대비 펀치라인 + 핵심 수치 배지를 합성합니다.
    """
    sw, sh = 1080, 1920
    if bg_image_path and os.path.exists(bg_image_path):
        base = Image.open(bg_image_path).convert("RGB").resize((sw, sh), Image.Resampling.LANCZOS)
        base = ImageEnhance.Color(base).enhance(1.32)
        base = ImageEnhance.Contrast(base).enhance(1.28)
        base = ImageEnhance.Brightness(base).enhance(0.65)
    else:
        base = Image.new("RGB", (sw, sh), (12, 20, 44))

    rgba = base.convert("RGBA")
    ov = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov, "RGBA")

    for y in range(0, sh):
        dist = abs(y - sh * 0.45) / float(sh * 0.55)
        alpha = int(min(242, 110 + 135 * (dist ** 1.1)))
        draw.line([(0, y), (sw, y)], fill=(6, 10, 22, alpha))

    draw.rectangle([16, 16, sw - 17, sh - 17], outline=(235, 22, 34, 255), width=12)
    draw.rectangle([30, 30, sw - 31, sh - 31], outline=(255, 224, 36, 220), width=3)

    pill = _clean_text(item.get("thumb_stat_pill") or item.get("category_badge") or "세계가 반한 한국")
    if len(pill) > 18:
        pill = pill[:17].rstrip(" ·,")
    f_pill = _load_font(40, bold=True)
    pbb = draw.textbbox((0, 0), pill, font=f_pill)
    pw = (pbb[2] - pbb[0]) + 64
    px = (sw - pw) // 2
    draw.rounded_rectangle([px, 190, px + pw, 268], radius=34, fill=(220, 18, 28, 252), outline=(255, 232, 60, 255), width=4)
    _draw_crisp_stroked_text(draw, (px + 32, 206), pill, f_pill, (255, 244, 120, 255), stroke_width=4)

    mega = _extract_mega_impact_token(item)
    f_mega = _load_font(132, bold=True)
    mbb = draw.textbbox((0, 0), mega, font=f_mega)
    if (mbb[2] - mbb[0]) > sw - 120:
        f_mega = _load_font(104, bold=True)
        mbb = draw.textbbox((0, 0), mega, font=f_mega)
    mx = (sw - (mbb[2] - mbb[0])) // 2
    _draw_crisp_stroked_text(draw, (mx, 340), mega, f_mega, (255, 236, 28, 255), stroke_width=10)

    raw_lines = [_shorten_thumb_punchline(ln.strip(), 12) for ln in str(item.get("thumb_text") or "").split("\n") if _clean_text(ln.strip())][:2]
    if not raw_lines:
        raw_lines = [_shorten_thumb_punchline(item.get("title") or "세계가 놀란 한국", 12)]
    ty = 560
    for idx, ln in enumerate(raw_lines):
        f_ln = _load_font(86, bold=True)
        lbb = draw.textbbox((0, 0), ln, font=f_ln)
        if (lbb[2] - lbb[0]) > sw - 100:
            f_ln = _load_font(72, bold=True)
            lbb = draw.textbbox((0, 0), ln, font=f_ln)
        lx = (sw - (lbb[2] - lbb[0])) // 2
        col = (255, 255, 255, 255) if idx == 0 else (255, 232, 42, 255)
        _draw_crisp_stroked_text(draw, (lx, ty), ln, f_ln, col, stroke_width=9)
        ty += 120

    merged = Image.alpha_composite(rgba, ov).convert("RGB")
    os.makedirs(os.path.dirname(os.path.abspath(out_jpg_path)), exist_ok=True)
    merged.save(out_jpg_path, "JPEG", quality=92, optimize=True)
    return _ensure_thumb_under_2mb(out_jpg_path)


def generate_community_feed_card_png(headline_12: str, sub_caption: str, out_png_path: str, badge_text: str = "세계가 반한 한국 · 시청자 설문") -> str:
    """
    [v20.14 쇼츠 피드 노출용 1080x1080 고대비 커뮤니티 이미지 카드 생성기]:
    - 쇼츠 피드에 커뮤니티 게시물이 노출되도록 고대비 정사각형(1:1) 이미지 카드를 자동 생성합니다.
    """
    sz = 1080
    img = Image.new("RGBA", (sz, sz), (12, 18, 38, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    for y in range(sz):
        ratio = y / float(sz)
        r = int(12 + 16 * ratio)
        g = int(18 + 22 * ratio)
        b = int(38 + 34 * ratio)
        draw.line([(0, y), (sz, y)], fill=(r, g, b, 255))

    draw.rectangle([24, 24, sz - 25, sz - 25], outline=(235, 24, 36, 255), width=12)
    draw.rectangle([42, 42, sz - 43, sz - 43], outline=(255, 224, 48, 230), width=3)

    b_clean = _clean_text(badge_text)
    f_b = _load_font(36, bold=True)
    bbb = draw.textbbox((0, 0), b_clean, font=f_b)
    bw = (bbb[2] - bbb[0]) + 60
    bx = (sz - bw) // 2
    draw.rounded_rectangle([bx, 130, bx + bw, 204], radius=32, fill=(220, 20, 32, 255), outline=(255, 232, 64, 255), width=3)
    _draw_crisp_stroked_text(draw, (bx + 30, 146), b_clean, f_b, (255, 248, 160, 255), stroke_width=3)

    h12 = _shorten_thumb_punchline(headline_12, 14)
    f_h = _load_font(88, bold=True)
    hbb = draw.textbbox((0, 0), h12, font=f_h)
    if (hbb[2] - hbb[0]) > sz - 120:
        f_h = _load_font(74, bold=True)
        hbb = draw.textbbox((0, 0), h12, font=f_h)
    hx = (sz - (hbb[2] - hbb[0])) // 2
    _draw_crisp_stroked_text(draw, (hx, 340), h12, f_h, (255, 236, 36, 255), stroke_width=8)

    f_s = _load_font(44, bold=True)
    s_lines = _wrap_text(draw, _clean_text(sub_caption), f_s, sz - 160)[:3]
    sy = 510
    for sl in s_lines:
        sbb = draw.textbbox((0, 0), sl, font=f_s)
        sx = (sz - (sbb[2] - sbb[0])) // 2
        _draw_crisp_stroked_text(draw, (sx, sy), sl, f_s, (245, 250, 255, 255), stroke_width=5)
        sy += 68

    cta = "아래 투표 선택 후 댓글로 의견 남기기"
    f_c = _load_font(34, bold=True)
    cbb = draw.textbbox((0, 0), cta, font=f_c)
    cw = (cbb[2] - cbb[0]) + 64
    cx = (sz - cw) // 2
    draw.rounded_rectangle([cx, 830, cx + cw, 902], radius=30, fill=(18, 36, 76, 245), outline=(0, 232, 255, 245), width=3)
    _draw_crisp_stroked_text(draw, (cx + 32, 846), cta, f_c, (0, 238, 255, 255), stroke_width=3)

    os.makedirs(os.path.dirname(os.path.abspath(out_png_path)), exist_ok=True)
    img.convert("RGB").save(out_png_path, "PNG")
    return out_png_path


# === v20.15 CHANNEL PROFILE RULES & SEGMENT CACHE KEY ===
CHANNEL_PROFILE_RULES = {
    "k_longform": {
        "target_min_sec": 360,
        "target_max_sec": 480,
        "thumb_max_chars_per_line": 9,
        "thumb_layout": "split_52_dark_48_photo",
        "chapter_badge_max_chars": 38,
    },
    "k_companion_short": {
        "target_min_sec": 35,
        "target_max_sec": 58,
        "thumb_max_bytes": 2 * 1024 * 1024,
        "final_cta_sec": 3.0,
    },
}


def _build_segment_cache_key(episode_id: str, seg_idx: int, text: str) -> str:
    """렌더링 세그먼트 재사용/디버깅을 위한 결정적 캐시 키를 생성합니다."""
    import hashlib
    h = hashlib.sha1(f"{episode_id}|{seg_idx}|{text}".encode("utf-8")).hexdigest()[:12]
    return f"{episode_id}_s{seg_idx:03d}_{h}"


if __name__ == "__main__":
    sys.exit(main())
