import os
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

# ── API 키 ──────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
GOOGLE_SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
GOOGLE_DRIVE_FOLDER_ID = os.getenv("GOOGLE_DRIVE_FOLDER_ID")

# ── 모델 설정 ────────────────────────────────────────────────────────────────
# 2026-12-10 Founder 결정: 고르기는 소넷, 쓰기는 오푸스, 노력 단계는 둘 다 높음
MODEL_FILTER = os.getenv("BIO_FILTER_MODEL", "claude-sonnet-5-5")   # 고르기(관련성·분야)
MODEL_CONTENT = os.getenv("BIO_CONTENT_MODEL", "claude-opus-5-5")   # 쓰기(풀이 글·소재 글)
MODEL_EFFORT = os.getenv("BIO_MODEL_EFFORT", "high")   # output_config.effort — 두 호출 모두

# ── 스크래핑 설정 ────────────────────────────────────────────────────────────
MAX_ARTICLES_TO_FETCH = 80    # RSS에서 수집할 최대 기사 수
MAX_ARTICLES_TO_PROCESS = 5   # 하루 최대 게시 수. 품질 미달이면 억지로 채우지 않음
UNDERSERVED_PRIORITY_SLOTS = 2  # 부족 분야의 적격 기사 우선 자리, 나머지는 교육적 적합성순
MAX_GENERATION_ATTEMPTS = 10  # 실패 후보를 대체하되 생성 비용을 제한
RELEVANCE_THRESHOLD = 6       # 관련성 점수 임계값 (0~10)

# ── RSS 피드 목록 ────────────────────────────────────────────────────────────
RSS_FEEDS = [
    # 국내 과학 뉴스
    {"url": "https://www.dongascience.com/news/rss", "lang": "ko", "name": "동아사이언스"},
    {"url": "https://www.sciencetimes.or.kr/?feed=rss2", "lang": "ko", "name": "사이언스타임즈"},
    {"url": "https://science.ytn.co.kr/rss/news.xml", "lang": "ko", "name": "YTN사이언스"},
    {"url": "https://www.hani.co.kr/rss/science/", "lang": "ko", "name": "한겨레과학"},

    # 국내 생명공학 전문 (RSS)
    # BioIN-동향: 산업 동향 보고서라 원자료(논문·보도자료)가 없다. 944편 시험에서 73편 중 1편만 글이 됐다.
    # (Founder 결정 2026-12-11로 뺌)
    {"url": "https://www.bioin.or.kr/rss/rssKnow.xml", "lang": "ko", "name": "BioIN-지식"},
    {"url": "https://www.bioin.or.kr/rss/rssNews.xml", "lang": "ko", "name": "BioIN-뉴스"},
    {"url": "https://www.ibric.org/bric/rss/bio-news.do", "lang": "ko", "name": "BRIC-뉴스"},
    {"url": "https://www.ibric.org/bric/rss/bio-report.do", "lang": "ko", "name": "BRIC-리포트"},
    {"url": "https://www.ibric.org/bric/rss/hbs.do", "lang": "ko", "name": "BRIC-한빛사논문"},

    # 해외 저명 사이트 (RSS)
    {"url": "https://www.sciencedaily.com/rss/health_medicine/genetics.xml", "lang": "en", "name": "ScienceDaily-유전"},
    {"url": "https://www.sciencedaily.com/rss/plants_animals/biology.xml", "lang": "en", "name": "ScienceDaily-생물"},
    {"url": "https://www.sciencedaily.com/rss/health_medicine.xml", "lang": "en", "name": "ScienceDaily-건강"},
    {"url": "https://www.sciencedaily.com/rss/matter_energy/biochemistry.xml", "lang": "en", "name": "ScienceDaily-생화학"},
    {"url": "https://feeds.nature.com/nature/rss/current", "lang": "en", "name": "Nature"},
    {"url": "https://www.science.org/action/showFeed?type=axatoc&feed=rss&jc=science", "lang": "en", "name": "Science"},
    {"url": "https://www.the-scientist.com/rss", "lang": "en", "name": "The Scientist"},
    {"url": "https://www.eurekalert.org/rss.xml", "lang": "en", "name": "EurekAlert"},
    {"url": "https://www.newscientist.com/subject/biology/feed/", "lang": "en", "name": "New Scientist"},
]

# ── RSS 없는 사이트 직접 스크래핑 설정 ──────────────────────────────────────
# list_url: 기사 목록 페이지, article_url_pattern: 개별 기사 URL 패턴
# 바이오스펙테이터는 뺐다 (Founder 결정 2026-12-11): 기업 계약·투자 소식이라 원자료가 없다.
# 944편 시험에서 81편 가운데 글이 된 것은 1편뿐이었다.
# 정책브리핑 보도자료 — 기사가 아니라 **원자료 그 자체**다('가' 등급, 공공누리).
# 뿌리를 찾을 필요가 없어 바로 풀이 글이 된다. 의료정책·규제 분야가 여기서 나온다
# (Founder 결정 2026-12-11). 생명과학과 닿는 낱말로 찾아 가져온다.
_KOREA_PRESS = "https://www.korea.kr/briefing/pressReleaseList.do?srchWord="
URL_SCRAPERS = [
    *({"name": f"정책브리핑-{word}", "lang": "ko", "list_url": _KOREA_PRESS + quote(word),
       "base_url": "https://www.korea.kr", "article_link_pattern": "pressReleaseView.do",
       "paid_marker": None, "type": "korea_press"}
      for word in ("유전자", "감염병", "백신", "임상시험", "세포치료", "의약품 허가",
                   "바이오헬스", "신약개발", "바이오산업", "연구개발 투자")),
    {
        "name": "한국바이오협회",
        "lang": "ko",
        "list_url": "https://koreabio.org/board/board.php?bo_table=membernews",
        "base_url": "https://koreabio.org",
        "article_link_pattern": "/board/board.php",
        "paid_marker": None,
        "type": "koreabio",
    },
]

# 중복 기사 추적 파일
SEEN_ARTICLES_FILE = "paper_seen.json"  # 나침반용 목록(seen_articles.json)과 따로 둔다
