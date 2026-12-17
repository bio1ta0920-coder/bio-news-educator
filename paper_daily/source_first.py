"""원자료 중심 글 만들기 (2026-12-10 결정).

흐름: 소식 알아채기(제목·주소) → 뿌리 자료 찾기 → 이용 조건 검사 → 글 종류 정하기
→ (풀이 글·소재 글만) 인공지능 생성 → 원자료와 겹침 검사 → 표시.

지키는 것
- '나' 출처(언론 기사)는 제목·주소·날짜만 쓴다. 본문을 저장하거나 인공지능에 넣지 않는다.
  뿌리를 찾으려고 '나' 쪽을 열 때는 find_pointers()만 쓰고, 이 함수는 DOI와
  '가' 출처 주소만 돌려준다. 쪽의 글은 함수 밖으로 나가지 않는다.
- 이용 조건 검사는 표시를 확인할 뿐 법적 판단이 아니다.
"""
from __future__ import annotations

import html as html_lib
import json
import re
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse, urljoin, quote

import requests
from bs4 import BeautifulSoup

POLICY_PATH = Path(__file__).with_name("source_policy.json")
POLICY = json.loads(POLICY_PATH.read_text(encoding="utf-8"))

GRADE_A, GRADE_B, GRADE_C = "가", "나", "다"
KIND_EXPLAINED = "풀이 글"
KIND_TOPIC = "소재 글"
KIND_CARD = "소식 카드"
# 2026-12-11 Founder 지시로 늘린 종류. 뿌리 논문이 없는 기업·산업 소식을,
# 당사자·규제기관이 스스로 낸 공식 기록(임상시험 등록·허가 기록·공공 보도자료)을 원자료로 삼아 쓴다.
KIND_INDUSTRY = "산업 소식"

# 뿌리를 못 찾은 소식은 글로 내보내지 않는다 (Founder 결정 2026-12-11).
# 제목과 링크만 남은 글은 읽을 것이 없어 아카이브를 묽게 만든다.
# 갈래 판정(decide_kind)은 그대로 두어 "왜 못 썼는지"는 기록에 남긴다.
PUBLISH_CARDS = False

USER_AGENT = "Salgu-Education/1.0 (+source-first)"
REWRITE_NOTICE = "원자료를 한국어로 풀어 쓴 글입니다. 질문과 교과 연결은 살구쌤이 따로 덧붙였습니다."

# 시험과 점검을 위해 나간 요청을 모두 적는다: (목적, 주소)
REQUEST_LOG: list[tuple[str, str]] = []

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>()\[\]{},;]+)", re.I)


# ── 등급 ──────────────────────────────────────────────────────────────────────
def host_of(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def _host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def grade_a_rule(url: str) -> dict | None:
    host = host_of(url)
    for rule in POLICY["grade_a"]:
        if _host_matches(host, rule["host"]):
            return rule
    return None


def grade_of(url: str, title: str = "") -> str:
    """주소의 등급. 등록되지 않은 곳은 '다'."""
    host = host_of(url)
    for rule in POLICY.get("grade_c", []):
        if _host_matches(host, rule["host"]) and rule.get("when_title_contains", "\0") in (title or ""):
            return GRADE_C
    if grade_a_rule(url):
        return GRADE_A
    if any(_host_matches(host, d) for d in POLICY["grade_b"]):
        return GRADE_B
    return POLICY.get("default_grade", GRADE_C)


def feed_grade(feed_name: str) -> str:
    return POLICY.get("feeds", {}).get(feed_name, POLICY.get("default_grade", GRADE_C))


def headline_only(entry: dict) -> dict:
    """'나' 출처 소식에서 남기는 것은 제목·주소·날짜·출처 이름뿐이다."""
    return {
        "title": entry.get("title", ""),
        "url": entry.get("url", ""),
        "published_date": entry.get("published_date"),
        "source": entry.get("source", ""),
        "lang": entry.get("lang", "ko"),
        "source_grade": GRADE_B,
    }


# ── 요청 문지기 ────────────────────────────────────────────────────────────────
def _get(url: str, purpose: str, *, allow_redirects: bool = True, timeout: int = 20):
    """모든 바깥 요청은 여기를 지난다.

    purpose
      pointer : '나' 쪽에서 DOI·보도자료 주소만 찾는다 (find_pointers 전용)
      root    : '가' 원자료 쪽 (보도자료·논문 쪽) — 본문·표시 확인
      registry: DOI 등록처·공개 저장소의 서지 정보 (Crossref, Europe PMC)
    """
    grade = grade_of(url)
    if purpose == "root" and grade == GRADE_B and not _is_paper_page_request(url):
        raise PermissionError("'나' 출처 본문 요청 금지: " + url)
    if purpose not in {"pointer", "root", "registry"}:
        raise PermissionError("알 수 없는 요청 목적: " + purpose)
    REQUEST_LOG.append((purpose, url))
    return requests.get(url, timeout=timeout, allow_redirects=allow_redirects,
                        headers={"User-Agent": USER_AGENT,
                                 "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8"})


import threading

_LOCAL = threading.local()  # 여러 갈래로 동시에 돌 때 서로의 허락 목록을 건드리지 않게


def _paper_allow() -> set:
    if not hasattr(_LOCAL, "allow"):
        _LOCAL.allow = set()
    return _LOCAL.allow


def _is_paper_page_request(url: str) -> bool:
    # DOI를 풀어 도착한 논문 쪽은 이용 조건 표시를 보러 간다(nature.com 같은 혼합 호스트).
    return url in _paper_allow()


# ── 뿌리 찾기 ──────────────────────────────────────────────────────────────────
def clean_doi(raw: str) -> str:
    doi = raw.strip().rstrip(".,;:)]}>\"'")
    doi = re.sub(r"(\.full|\.pdf|/full|/abstract|/pdf|\.abstract)$", "", doi, flags=re.I)
    return doi.lower()


def doi_from_url(url: str) -> str | None:
    """주소 자체가 논문을 가리키면 DOI를 돌려준다."""
    host = host_of(url)
    path = urlparse(url).path
    if host == "doi.org" or host == "dx.doi.org":
        return clean_doi(path.lstrip("/")) or None
    for rule in POLICY.get("paper_url_patterns", []):
        if _host_matches(host, rule["host"]):
            m = re.match(rule["regex"], path)
            if m:
                return clean_doi(rule["doi_prefix"] + m.group(1))
    m = re.search(r"/doi/(?:full/|abs/|pdf/)?(10\.\d{4,9}/[^?#]+)", path)
    if m and grade_of(url) != GRADE_B:
        return clean_doi(m.group(1))
    return None


def _is_document_url(url: str) -> bool:
    """기관 첫 화면·메뉴 링크(꼬리말의 '보건복지부' 같은)는 보도자료가 아니다. 글 번호가 있는 주소만."""
    p = urlparse(url)
    return bool(p.query) or bool(re.search(r"/\d{3,}|view|detail|newsId|seq=|nttId", p.path, re.I))


def extract_pointers_from_html(html: str, base_url: str) -> dict:
    """쪽에서 가리킴 정보만 뽑는다: DOI, '가' 출처 주소. 글은 돌려주지 않는다."""
    soup = BeautifulSoup(html, "lxml")
    dois, press = [], []
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"])
        d = doi_from_url(href)
        if d:
            dois.append(d)
        elif grade_of(href) == GRADE_A and grade_a_rule(href)["kind"] == "gov_press" and _is_document_url(href):
            press.append(href.split("#")[0])
    for m in DOI_RE.finditer(soup.get_text(" ")):
        dois.append(clean_doi(m.group(1)))
    for meta in soup.find_all("meta"):
        name = (meta.get("name") or meta.get("property") or "").lower()
        if name in {"citation_doi", "dc.identifier", "prism.doi"}:
            m = DOI_RE.search(meta.get("content", ""))
            if m:
                dois.append(clean_doi(m.group(1)))
    uniq = lambda xs: list(dict.fromkeys(x for x in xs if x))
    return {"dois": uniq(dois)[:5], "press_urls": uniq(press)[:5]}


def find_pointers(url: str) -> dict:
    """'나' 쪽을 열어 가리킴 정보만 얻는다. 실패하면 빈 결과."""
    try:
        resp = _get(url, "pointer")
        if resp.status_code != 200:
            return {"dois": [], "press_urls": [], "error": "HTTP %s" % resp.status_code}
        return extract_pointers_from_html(resp.text, resp.url)
    except Exception as e:  # noqa: BLE001 — 뿌리 못 찾음으로 처리
        return {"dois": [], "press_urls": [], "error": type(e).__name__}


# ── 논문: 서지 정보와 이용 조건 ────────────────────────────────────────────────
def _strip_jats(text: str) -> str:
    text = re.sub(r"<jats:title>.*?</jats:title>", " ", text or "", flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def license_allowed(url: str) -> bool:
    u = (url or "").lower().replace("https://", "").replace("http://", "").rstrip("/")
    u = re.sub(r"/legalcode.*$", "", u)
    if re.search(r"/by-(nc|nd|sa)", u):
        return False
    return any(u == ok or u.startswith(ok + "/") for ok in POLICY["paper_licenses_allowed"])


def _license_applies_now(lic: dict) -> bool:
    if lic.get("content-version", "unspecified") not in {"vor", "unspecified"}:
        return False
    parts = ((lic.get("start") or {}).get("date-parts") or [[None]])[0]
    if parts and parts[0]:
        start = date(*(list(parts) + [1, 1])[:3])
        if start > date.today():
            return False
    return True


def crossref_record(doi: str) -> dict | None:
    try:
        resp = _get("https://api.crossref.org/works/" + quote(doi, safe="/"), "registry")
        if resp.status_code != 200:
            return None
        m = resp.json()["message"]
    except Exception:  # noqa: BLE001
        return None
    authors = []
    for a in m.get("author", [])[:12]:
        name = " ".join(x for x in (a.get("given"), a.get("family")) if x) or a.get("name", "")
        if name:
            authors.append(name)
    parts = (m.get("published") or m.get("issued") or {}).get("date-parts", [[None]])[0]
    return {
        "doi": doi,
        "type": m.get("type", ""),
        "title": _strip_jats((m.get("title") or [""])[0]),
        "authors": authors,
        "journal": (m.get("container-title") or [""])[0],
        "published": "-".join("%02d" % p if i else str(p) for i, p in enumerate(parts) if p),
        "licenses": [lic.get("URL", "") for lic in m.get("license", [])],
        # 출판본(vor)·구분 없음에 붙은 조건 가운데 이미 시작된 것만 본다.
        # 저자 원고(am)나 엠바고 뒤에 시작되는 CC BY는 지금 이 출판본의 조건이 아니다.
        "vor_licenses": [lic.get("URL", "") for lic in m.get("license", []) if _license_applies_now(lic)],
        "license_detail": ["%s (%s, 시작 %s)" % (lic.get("URL", ""), lic.get("content-version", "?"),
                                                "-".join(str(x) for x in ((lic.get("start") or {}).get("date-parts") or [[""]])[0]))
                           for lic in m.get("license", [])],
        "abstract": _strip_jats(m.get("abstract", "")),
        "landing_url": "https://doi.org/" + doi,
    }


def europepmc_record(doi: str) -> dict | None:
    for attempt in range(3):  # Europe PMC가 가끔 500을 낸다(2026-12-10 실측) → 다시 시도
        rec = _europepmc_once(doi)
        if rec != "retry":
            return rec
        time.sleep(1.5 * (attempt + 1))
    return None


def _europepmc_once(doi: str):
    try:
        resp = _get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=core&query="
                    + quote('DOI:"%s"' % doi), "registry")
        if resp.status_code >= 500:
            return "retry"
        if resp.status_code != 200:
            return None
        results = resp.json().get("resultList", {}).get("result", [])
    except Exception:  # noqa: BLE001
        return None
    if not results:
        return None
    r = results[0]
    lic = (r.get("license") or "").lower().strip()
    return {
        "license": lic,
        "is_open_access": r.get("isOpenAccess") == "Y",
        "abstract": _strip_jats(r.get("abstractText", "")),
        "pmcid": r.get("pmcid", ""),
    }


def europepmc_fulltext(pmcid: str, limit: int = 24000) -> str:
    """이용 조건이 확인된(CC BY) 공개본의 본문 글. 그림·표·참고문헌은 빼고 글만."""
    if not pmcid:
        return ""
    try:
        resp = _get("https://www.ebi.ac.uk/europepmc/webservices/rest/%s/fullTextXML" % pmcid, "registry", timeout=60)
        if resp.status_code != 200:
            return ""
    except Exception:  # noqa: BLE001
        return ""
    soup = BeautifulSoup(resp.text, "lxml-xml")
    money = _funding_text(soup)   # 자르기 전에 연구비·감사의 말을 따로 챙긴다
    for t in soup.find_all(["fig", "table-wrap", "ref-list", "supplementary-material", "back"]):
        t.decompose()
    body = soup.find("body")
    text = body.get_text("\n", strip=True) if body else ""
    text = re.sub(r"\n{2,}", "\n", text)[:limit]
    if money:
        # 누가 돈을 댔는지는 학생에게 산업을 보여 주는 자리다. 본문 길이 제한에 밀려
        # 잘려 나가지 않게 따로 붙인다 (같은 CC BY 공개본 안의 글).
        text += "\n\n[연구비·감사의 말]\n" + money
    return text


def _funding_text(soup, limit: int = 1500) -> str:
    """공개본에서 연구비 출처와 감사의 말만 모은다. 본문을 자를 때 함께 잘리지 않게."""
    parts = []
    for tag in soup.find_all(["funding-statement", "award-group", "funding-source", "ack"]):
        t = tag.get_text(" ", strip=True)
        if t:
            parts.append(t)
    for sec in soup.find_all("sec"):
        title = (sec.find("title").get_text(" ", strip=True).lower() if sec.find("title") else "")
        if any(w in title for w in ("funding", "acknowledg", "financial support", "competing interest",
                                    "conflict of interest")):
            t = sec.get_text(" ", strip=True)
            if t:
                parts.append(t)
    seen, out = set(), []
    for t in parts:
        key = t[:60]
        if key not in seen:
            seen.add(key)
            out.append(t)
    return re.sub(r"\s{2,}", " ", "\n".join(out))[:limit]


def page_license_markers(html: str) -> list[str]:
    """논문 쪽에서 '이 문서 자신'의 이용 조건을 가리키는 기계 표시만 읽는다.
    참고문헌 속 CC 링크를 문서의 조건으로 오인하지 않는다."""
    soup = BeautifulSoup(html, "lxml")
    found = []
    for meta in soup.find_all("meta"):
        name = (meta.get("name") or meta.get("property") or "").lower()
        if name in {"dc.rights", "dcterms.license", "citation_license", "dc.license", "og:license"}:
            found += re.findall(r"https?://creativecommons\.org/[^\s\"'<>]+", meta.get("content", ""))
    for link in soup.select('a[rel~="license"], link[rel~="license"]'):
        found.append(link.get("href", ""))
    for tag in soup.select('script[type="application/ld+json"]'):
        found += re.findall(r'"license"\s*:\s*"(https?://creativecommons\.org/[^"]+)"', tag.get_text())
    return [f for f in found if "creativecommons.org" in f]


def paper_page_check(doi: str) -> dict:
    url = "https://doi.org/" + doi
    try:
        for _ in range(6):
            resp = _get(url, "root" if grade_of(url) != GRADE_B else "root", allow_redirects=False)
            if resp.status_code in (301, 302, 303, 307, 308):
                url = urljoin(url, resp.headers.get("Location", ""))
                _paper_allow().add(url)
                continue
            break
        if resp.status_code != 200:
            return {"status": "page_unreachable", "detail": "HTTP %s" % resp.status_code, "url": url}
        markers = page_license_markers(resp.text)
        return {"status": "page_checked", "markers": markers, "url": url}
    except Exception as e:  # noqa: BLE001
        return {"status": "page_unreachable", "detail": type(e).__name__, "url": url}
    finally:
        _paper_allow().clear()


def check_paper(doi: str, *, fetch_page: bool = True) -> dict:
    """논문 뿌리의 이용 조건을 판정한다.

    rights_status
      verified       : 논문 쪽 또는 공개 저장소에 CC BY·CC0 표시 → 풀이 글 가능
      registry_only  : 등록처(Crossref)에만 CC BY 표시, 쪽 확인 못 함 → 소재 글
      not_allowed    : NC·ND·SA 또는 조건 표시 없음 → 소재 글(초록 있을 때) / 소식 카드
      unknown        : 서지 정보조차 못 얻음 → 소식 카드
    """
    today = date.today().isoformat()
    cr = crossref_record(doi)
    if not cr:
        return {"doi": doi, "rights_status": "unknown", "evidence": ["Crossref 조회 실패"], "checked_on": today}
    evidence, verified_by = [], None
    allowed_registry = [u for u in cr["vor_licenses"] if license_allowed(u)]
    if cr["licenses"]:
        evidence.append("Crossref 등록 조건: " + "; ".join(cr["license_detail"]))
    else:
        evidence.append("Crossref 등록 조건 없음")
    epmc = europepmc_record(doi)
    if epmc and epmc["license"]:
        evidence.append("Europe PMC 공개본 조건: " + epmc["license"])
        if epmc["license"] in {"cc by", "cc0"} and epmc["is_open_access"]:
            verified_by = "Europe PMC 공개본 (%s)" % (epmc["pmcid"] or doi)
    page = None
    if fetch_page and not verified_by:
        page = paper_page_check(doi)
        if page["status"] == "page_checked":
            ok = [m for m in page["markers"] if license_allowed(m)]
            bad = [m for m in page["markers"] if not license_allowed(m)]
            evidence.append("논문 쪽 표시: " + (", ".join(page["markers"]) or "없음"))
            if ok and not bad:
                verified_by = "논문 쪽 표시 (%s)" % page["url"]
        else:
            evidence.append("논문 쪽 접속 실패: " + page.get("detail", ""))
    if not verified_by and allowed_registry and not any(
            not license_allowed(u) and "creativecommons" in u for u in cr["vor_licenses"]):
        # Founder 결정(2026-12-10 (a)): 논문 쪽을 못 열어도 등록처에 CC BY·CC0만 적혀 있으면 통과.
        verified_by = "Crossref 등록 조건 (%s)" % ", ".join(sorted(set(allowed_registry)))
    if verified_by:
        status = "verified"
    elif allowed_registry and not any(not license_allowed(u) and "creativecommons" in u for u in cr["vor_licenses"]):
        status = "registry_only"
    else:
        status = "not_allowed"
    abstract = cr["abstract"] or (epmc or {}).get("abstract", "")
    return {
        "doi": doi, "rights_status": status, "verified_by": verified_by,
        "evidence": evidence, "checked_on": today,
        "title": cr["title"], "authors": cr["authors"], "journal": cr["journal"],
        "published": cr["published"], "type": cr["type"], "landing_url": cr["landing_url"],
        "license": next(iter(allowed_registry), (cr["licenses"] or [""])[0]),
        "pmcid": (epmc or {}).get("pmcid", ""),
        "abstract": abstract,
    }


# ── 공공 자료: 공공누리 ────────────────────────────────────────────────────────
def kogl_type(html: str) -> dict:
    """쪽의 공공누리 표시를 읽는다. '이 자료는 … 공공누리 제N유형' 문구와 유형 그림만 센다.
    '공공누리가 부착되지 않은 자료는…' 같은 안내 문구는 세지 않는다."""
    soup = BeautifulSoup(html, "lxml")
    types = set()
    for img in soup.find_all("img"):
        src, alt = img.get("src", ""), img.get("alt", "")
        m = re.search(r"open_?type_?0?([1-4])", src, re.I) or (
            "공공누리" in alt and re.search(r"([1-4])\s*유형", alt))
        if m:
            types.add(int(m.group(1)))
    text = soup.get_text(" ", strip=True)
    for m in re.finditer(r"이 자료는[^.。]{0,40}?공공누리\s*제?\s*([1-4])\s*유형", text):
        types.add(int(m.group(1)))
    text_only = bool(re.search(r"텍스트에 한하여\s*공공누리", text))
    return {"types": sorted(types), "text_only": text_only}


def gov_page_url(url: str) -> str:
    # korea.kr 데스크톱 쪽은 글을 문서 보기 틀에 숨긴다. 휴대폰 쪽은 같은 글과 표시를 그대로 보인다.
    p = urlparse(url)
    if host_of(url) == "korea.kr":
        return p._replace(netloc="m.korea.kr").geturl()
    return url


def extract_gov_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "img", "figure", "table", "iframe", "noscript", "nav", "header", "footer"]):
        t.decompose()
    node = None
    for sel in (".view_cont", ".article_body", ".board_view", ".bbs_view", ".view_con", "article", "main"):
        node = soup.select_one(sel)
        if node and len(node.get_text(strip=True)) > 200:
            break
        node = None
    text = (node or soup).get_text("\n", strip=True)
    lines = []
    for ln in (x.strip() for x in text.split("\n")):
        # 본문 뒤의 이용 조건 안내·저작권법 조문·댓글 규칙은 원자료 본문이 아니다.
        if re.match(r"^(“?이 자료는|저작권정책|<자료출처|공공누리 유형안내|이전다음기사)", ln):
            break
        if len(ln) > 1:
            lines.append(ln)
    return "\n".join(lines)[:8000]


def check_gov_press(url: str) -> dict:
    today = date.today().isoformat()
    target = gov_page_url(url)
    try:
        resp = _get(target, "root")
    except PermissionError:
        raise
    except Exception as e:  # noqa: BLE001
        return {"url": url, "rights_status": "unknown", "evidence": ["접속 실패: " + type(e).__name__], "checked_on": today}
    if resp.status_code != 200:
        return {"url": url, "rights_status": "unknown", "evidence": ["접속 실패: HTTP %s" % resp.status_code], "checked_on": today}
    k = kogl_type(resp.text)
    soup = BeautifulSoup(resp.text, "lxml")
    og = soup.find("meta", property="og:title")
    title = (og.get("content", "") if og else (soup.title.get_text(strip=True) if soup.title else "")).strip()
    rule = grade_a_rule(url) or {}
    evidence = ["쪽의 공공누리 유형: " + (", ".join("제%d유형" % t for t in k["types"]) or "표시 없음")]
    if k["text_only"]:
        evidence.append("'텍스트에 한하여' 문구 있음 → 글만 사용")
    status = "verified" if k["types"] == [1] else "not_allowed"
    return {
        "url": url, "checked_url": target, "rights_status": status, "evidence": evidence,
        "checked_on": today, "title": title, "publisher": rule.get("publisher", host_of(url)),
        "license": "공공누리 제1유형(출처표시)" + (" — 텍스트 한정" if k["text_only"] else "") if status == "verified" else "",
        "text": extract_gov_text(resp.text) if status == "verified" else "",
    }


# ── 글 종류 정하기 ──────────────────────────────────────────────────────────────
def decide_kind(root: dict | None) -> tuple[str, str]:
    """(글 종류, 까닭)"""
    if not root:
        return KIND_CARD, "뿌리 자료를 찾지 못함"
    status = root.get("rights_status")
    if status == "verified" and (root.get("text") or root.get("abstract")):
        return KIND_EXPLAINED, "이용 조건 확인됨: " + (root.get("verified_by") or root.get("license", ""))
    if root.get("doi") and root.get("abstract") and root.get("type") in {"journal-article", "posted-content", "proceedings-article"}:
        why = {"registry_only": "등록처에만 CC BY 표시, 쪽 확인 못 함",
               "not_allowed": "이용 조건이 풀이를 허락하지 않거나 표시 없음",
               "verified": "조건 확인됐지만 원문 글 없음"}.get(status, "이용 조건 미확인")
        return KIND_TOPIC, why + " → 서지 정보·초록에서 사실만"
    if status == "verified":
        return KIND_CARD, "조건은 확인됐지만 쓸 글이 없음"
    return KIND_CARD, "이용 조건 미확인이고 초록도 없음"


# ── 겹침 검사 ──────────────────────────────────────────────────────────────────
# 선의 근거 (2026-12-10 시험, SOURCE_FIRST.md):
#  - 복지부 보도자료로 사람이 풀어 쓴 새 양식 글: 가장 긴 연속 일치 10자, 조각 비율 0.0
#  - 원자료 한 문장을 그대로 넣은 글: 94자 / 1.0,  120자를 옮긴 글: 82자 / 1.0
#  - 긴 질환 이름(예: '호모시스틴뇨증거대적혈모구빈혈cble형' 20자)은 그대로 써야 하므로 그보다 넉넉한 30자.
OVERLAP_MAX_RUN = 30      # 공백·문장부호를 뺀 연속 일치 글자 수 상한 (칸마다)
OVERLAP_SHINGLE = 12      # 비율을 잴 조각 길이
OVERLAP_MAX_RATIO = 0.15  # 만든 글 전체 조각 가운데 원자료에도 있는 조각의 비율 상한


def _norm(text: str) -> str:
    return re.sub(r"[\W_]+", "", (text or "").lower())


def longest_common_run(a: str, b: str) -> int:
    """a의 연속 부분 문자열 가운데 b에도 있는 가장 긴 길이 (이분 탐색 + 조각 집합)."""
    if not a or not b:
        return 0
    lo, hi = 0, min(len(a), len(b))
    while lo < hi:
        mid = (lo + hi + 1) // 2
        grams = {b[i:i + mid] for i in range(len(b) - mid + 1)}
        if any(a[i:i + mid] in grams for i in range(len(a) - mid + 1)):
            lo = mid
        else:
            hi = mid - 1
    return lo


def overlap_report(output_texts: list[str], source_texts: list[str]) -> dict:
    """칸마다 가장 긴 연속 일치를 재고, 글 전체에서 원자료와 같은 조각의 비율을 잰다."""
    src = _norm(" ".join(t for t in source_texts if t))
    grams = {src[i:i + OVERLAP_SHINGLE] for i in range(max(0, len(src) - OVERLAP_SHINGLE + 1))}
    worst_run, worst_text, hit, total = 0, "", 0, 0
    for text in output_texts:
        out = _norm(text)
        run = longest_common_run(out, src)
        if run > worst_run:
            worst_run, worst_text = run, text[:80]
        pieces = [out[j:j + OVERLAP_SHINGLE] for j in range(max(0, len(out) - OVERLAP_SHINGLE + 1))]
        hit += sum(p in grams for p in pieces)
        total += len(pieces)
    ratio = hit / total if total else 0.0
    passed = worst_run < OVERLAP_MAX_RUN and ratio <= OVERLAP_MAX_RATIO
    return {"passed": passed, "longest_run": worst_run, "shingle_ratio": round(ratio, 3), "worst_field_start": worst_text,
            "limits": {"max_run": OVERLAP_MAX_RUN, "shingle": OVERLAP_SHINGLE, "max_ratio": OVERLAP_MAX_RATIO}}


def lesson_texts(content: dict) -> list[str]:
    """겹침 검사 대상: 학생이 읽는 서술 칸 전부(질문 포함)."""
    out = []

    def walk(v):
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in {"attribution", "root", "article_url", "source_url", "kind", "bio_field"}:
                    walk(x)
    walk(content)
    return out


# ── 소식 카드와 표시 ───────────────────────────────────────────────────────────
def news_card(item: dict, root: dict | None = None, reason: str = "", fact: str | None = None) -> dict:
    """사실 한두 줄과 주소만. 언론 기사 제목·첫 문장은 옮기지 않는다(출처 표시용 press_title에만 둔다).
    fact: 기사 '제목'만 보고 새로 쓴 사실 한 문장(없으면 출처·날짜만 적는다)."""
    when = item.get("published_date") or item.get("date") or "날짜 미상"
    lines = [fact.strip()] if fact and fact.strip() else []
    lines.append("출처: %s (%s). 자세한 내용은 기사 원문에서 확인하세요." % (item.get("source") or "언론", when))
    title = (root or {}).get("title", "")
    if title and len(title) > 8 and ">" not in title:
        who = root.get("journal") or root.get("publisher") or ""
        lines.append("뿌리 자료: %s「%s」" % ((who + " ") if who else "", title))
    card = {
        "kind": KIND_CARD,
        "facts": lines,
        "links": [{"label": "기사 원문", "url": item.get("url", "")}],
        "reason": reason,
    }
    if root and (root.get("landing_url") or root.get("url")):
        card["links"].insert(0, {"label": "원자료", "url": root.get("landing_url") or root.get("url")})
    return card


def attribution(root: dict, kind: str) -> dict:
    return {
        "kind": kind,
        "title": root.get("title", ""),
        "authors": root.get("authors") or [root.get("publisher", "")],
        "journal_or_publisher": root.get("journal") or root.get("publisher", ""),
        "published": root.get("published", ""),
        "url": root.get("landing_url") or root.get("url", ""),
        "doi": root.get("doi", ""),
        "license": root.get("license", "") if kind in (KIND_EXPLAINED, KIND_INDUSTRY)
        else "이용 조건 미확인 — 서지 정보와 초록의 사실만 사용",
        "rights_evidence": root.get("evidence", []),
        "checked_on": root.get("checked_on", ""),
        "notice": REWRITE_NOTICE,
    }


def published_after(root: dict, news_date: str | None) -> bool:
    """뿌리 논문이 소식보다 늦게 나왔으면 그 소식의 원논문일 수 없다(곁칸의 '관련 논문'을 긁은 것).
    시차를 하루 봐주고, '2026-12'처럼 일이 없는 날짜는 적힌 만큼만 견준다."""
    when = root.get("published") or ""
    if not when or not news_date:
        return False
    limit = (date.fromisoformat(news_date) + timedelta(days=1)).isoformat()
    return when > limit[:len(when)]


def resolve_root(pointers: dict, *, fetch_page: bool = True, pause: float = 0.0,
                 news_date: str | None = None) -> dict | None:
    """가리킴 정보에서 뿌리 하나를 고른다. 공공 보도자료(제1유형)를 먼저, 그다음 논문.

    논문은 쪽에 적힌 순서의 첫 편만 본다(2026-12-12 결정). 첫 편이 이용 조건에 걸려도 둘째로
    내려가지 않는다 — 배경으로 인용된 논문이 뿌리로 붙기 때문이다. 그 글은 소재 글이 된다."""
    best = None
    for url in pointers.get("press_urls", [])[:3]:
        r = check_gov_press(url)
        if r["rights_status"] == "verified":
            return r
        best = best or r
        time.sleep(pause)
    for doi in pointers.get("dois", [])[:3]:
        r = check_paper(doi, fetch_page=fetch_page)
        time.sleep(pause)
        if published_after(r, news_date):
            continue  # 소식보다 늦게 나온 논문은 건너뛴다
        return r
    return best


# ── 소식 카드 제목 ─────────────────────────────────────────────────────────────
def card_title_fallback(item: dict, root: dict | None = None) -> str:
    """인공지능 없이 만드는 카드 제목. 언론사 제목을 그대로 쓰지 않는다."""
    field = item.get("bio_field") or "생명과학"
    if root and root.get("journal"):
        return "%s 소식 — %s에 실린 연구" % (field, root["journal"])
    if root and root.get("publisher"):
        return "%s 소식 — %s 발표" % (field, root["publisher"])
    return "%s 소식 — %s 보도" % (field, item.get("source") or "언론")


def card_record(item: dict, root: dict | None, reason: str, new_title: str | None = None, fact: str | None = None) -> dict:
    """소식 카드를 풀이 글·소재 글과 같은 칸 이름으로 만든다(카드 = title + what_happened)."""
    card = news_card(item, root, reason, fact)
    card["title"] = new_title or card_title_fallback(item, root)
    card["what_happened"] = " ".join(card.pop("facts"))
    card["why_it_matters"] = ""
    card["press_title"] = item.get("title", "")
    if root and root.get("rights_status"):
        card["attribution"] = {
            "kind": KIND_CARD, "title": root.get("title", ""),
            "url": root.get("landing_url") or root.get("url", ""), "doi": root.get("doi", ""),
            "license": "", "rights_evidence": root.get("evidence", []),
            "checked_on": root.get("checked_on", ""), "notice": "",
        }
    return card


# ── 고르기: 기본 5편 + 꼭 잡을 소식, 최대 8편, 분야 고르게 ───────────────────
DAILY_BASE = 5
DAILY_MAX = 8
MUST_CATCH_SCORE = 9      # 중요도·쓰임새 점수(관련성 필터 0~10)가 이 이상이면 꼭 잡는다
MUST_CATCH_COVERAGE = 2   # 서로 다른 출처 이 수 이상이 같은 소식을 다루면 꼭 잡는다


def _title_tokens(title: str) -> set[str]:
    words = re.findall(r"[0-9A-Za-z가-힣]{2,}", (title or "").lower())
    stop = {"the", "and", "for", "with", "from", "that", "this", "new", "study", "연구", "개발", "발표"}
    return {w for w in words if w not in stop}


def coverage_counts(entries: list[dict], threshold: float = 0.5) -> dict[str, int]:
    """같은 소식을 다룬 서로 다른 출처 수 (같은 DOI, 또는 제목 낱말 겹침)."""
    out = {}
    for e in entries:
        te, sources = _title_tokens(e.get("title", "")), {e.get("source")}
        for o in entries:
            if o is e or o.get("source") in sources:
                continue
            if e.get("doi") and e.get("doi") == o.get("doi"):
                sources.add(o.get("source"))
                continue
            to = _title_tokens(o.get("title", ""))
            if te and to and len(te & to) / len(te | to) >= threshold:
                sources.add(o.get("source"))
        out[e["url"]] = len(sources)
    return out


def must_catch_reason(entry: dict) -> str:
    reasons = []
    if entry.get("coverage", 1) >= MUST_CATCH_COVERAGE:
        reasons.append("여러 곳에서 다룸(%d곳)" % entry["coverage"])
    if entry.get("relevance_score", 0) >= MUST_CATCH_SCORE:
        reasons.append("중요도·쓰임새 높음(%d점)" % entry["relevance_score"])
    return ", ".join(reasons)


def select_daily(candidates: list[dict], archive_counts: dict, base: int = DAILY_BASE, maximum: int = DAILY_MAX) -> list[dict]:
    """기본 base편은 분야가 겹치지 않게(누적이 적은 분야 먼저, 같으면 점수순) 고르고,
    꼭 잡을 소식은 base와 상관없이 더해 최대 maximum편까지 싣는다. 각 항목에 고른 까닭을 남긴다."""
    pool = sorted(candidates, key=lambda a: (-a.get("relevance_score", 0), a["url"]))
    picked, fields = [], set()
    for a in sorted(pool, key=lambda a: (archive_counts.get(a.get("bio_field"), 0), -a.get("relevance_score", 0), a["url"])):
        if len(picked) >= base:
            break
        if a.get("bio_field") not in fields:
            picked.append(dict(a, selected_because="분야 고르게(%s)" % a.get("bio_field")))
            fields.add(a.get("bio_field"))
    for a in pool:  # 분야가 모자라 base를 못 채우면 점수순으로 채운다
        if len(picked) >= base:
            break
        if all(p["url"] != a["url"] for p in picked):
            picked.append(dict(a, selected_because="점수순 보충"))
    for a in pool:
        if len(picked) >= maximum:
            break
        why = must_catch_reason(a)
        if not why:
            continue
        hit = next((p for p in picked if p["url"] == a["url"]), None)
        if hit:
            hit["must_catch"] = why
        else:
            picked.append(dict(a, selected_because="꼭 잡을 소식", must_catch=why))
    return picked
