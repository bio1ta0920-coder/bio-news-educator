"""산업 소식의 원자료를 찾아 온다 (2026-12-11, Founder 지시로 원자료 범위를 넓힘).

까닭: 모은 944건 가운데 540건은 뿌리 논문이 없어 버려졌다. 거의 다 기업·산업 소식이다.
살구쌤이 "어떤 회사가 있고 돈이 얼마나 오가는지 알게 하라"고 하신 바로 그 몫이다.
논문이 없을 뿐, 그 소식에도 **당사자나 규제기관이 스스로 낸 공식 기록**이 있다.

쓰는 공개 자료 (열쇠값 없이 누구나 쓸 수 있는 것만):
  1. ClinicalTrials.gov API v2 — 임상시험 등록 기록. 의뢰 회사·단계·참여자 수·협력 기관·등록번호.
  2. openFDA drugsfda — 미국 허가 기록. 신청 회사·허가 종류·날짜.
  3. 대한민국 정책브리핑(korea.kr) 보도자료 — 국내 허가·정책·출연연 발표. 공공누리 제1유형.
금융감독원 전자공시(DART)는 열쇠값이 필요해 쓰지 않는다.

쓰는 법:
  python tools/industry_source.py gov            # 한국어 제목으로 정책브리핑 찾기(열쇠값 불필요)
  python tools/industry_source.py trials         # industry_terms.json 의 영문 검색어로 임상 기록 찾기
  python tools/industry_source.py fda            # 같은 파일로 미국 허가 기록 찾기
결과는 source_first_out/cache/roots/<번호>.json 에 쌓고, 표(roots_944.jsonl)는 따로 고친다.
"""
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_first as sf  # noqa: E402

OUT = Path("source_first_out")
CACHE = OUT / "cache" / "roots"
TODAY = "2026-12-11"
UA = {"User-Agent": "ribosome-paper/1.0 (educational material collector)"}  # 아스키만 (헤더 제약)

CT_FIELDS = ("NCTId,BriefTitle,OfficialTitle,LeadSponsorName,LeadSponsorClass,CollaboratorName,Phase,"
             "EnrollmentCount,OverallStatus,StartDate,PrimaryCompletionDate,Condition,InterventionName,"
             "BriefSummary,LocationCountry,StudyType,PrimaryOutcomeMeasure")


def rootless() -> list:
    rows = [json.loads(l) for l in (OUT / "roots_944.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if r.get("kind") == "소식 카드" and not (r.get("root_doi") or "").strip()]


def save(rid: str, root: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / f"{rid}.json").write_text(json.dumps(root, ensure_ascii=False, indent=1), encoding="utf-8")


# ── 1. 임상시험 등록 기록 ────────────────────────────────────────────────
def ct_search(term: str) -> list:
    r = requests.get("https://clinicaltrials.gov/api/v2/studies", headers=UA, timeout=25,
                     params={"query.term": term, "pageSize": 5, "fields": CT_FIELDS})
    r.raise_for_status()
    return r.json().get("studies", [])


def ct_flatten(study: dict) -> dict:
    p = study.get("protocolSection", {})
    ident, status = p.get("identificationModule", {}), p.get("statusModule", {})
    spon, design = p.get("sponsorCollaboratorsModule", {}), p.get("designModule", {})
    desc, cond = p.get("descriptionModule", {}), p.get("conditionsModule", {})
    arms, loc = p.get("armsInterventionsModule", {}), p.get("contactsLocationsModule", {})
    out = p.get("outcomesModule", {})
    return {
        "nct": ident.get("nctId", ""),
        "title": ident.get("officialTitle") or ident.get("briefTitle", ""),
        "brief": ident.get("briefTitle", ""),
        "sponsor": (spon.get("leadSponsor") or {}).get("name", ""),
        "sponsor_class": (spon.get("leadSponsor") or {}).get("class", ""),
        "collaborators": [c.get("name", "") for c in (spon.get("collaborators") or [])],
        "phases": design.get("phases") or [],
        "study_type": design.get("studyType", ""),
        "enrollment": (design.get("enrollmentInfo") or {}).get("count"),
        "status": status.get("overallStatus", ""),
        "start": (status.get("startDateStruct") or {}).get("date", ""),
        "primary_completion": (status.get("primaryCompletionDateStruct") or {}).get("date", ""),
        "conditions": cond.get("conditions") or [],
        "interventions": [i.get("name", "") for i in (arms.get("interventions") or [])],
        "countries": sorted({l.get("country", "") for l in (loc.get("locations") or []) if l.get("country")}),
        "outcomes": [o.get("measure", "") for o in (out.get("primaryOutcomes") or [])][:3],
        "summary": (desc.get("briefSummary") or "")[:4000],
    }


def ct_as_root(rec: dict) -> dict:
    """임상 기록을 글 쓰는 쪽이 읽는 '원자료' 꼴로 바꾼다."""
    lines = [
        f"등록번호: {rec['nct']}",
        f"시험 제목: {rec['title']}",
        f"의뢰(주관): {rec['sponsor']} ({rec['sponsor_class']})",
        f"협력 기관: {', '.join(rec['collaborators']) or '등록 기록에 없음'}",
        f"단계: {', '.join(rec['phases']) or rec['study_type']}",
        f"참여자 수(계획): {rec['enrollment'] if rec['enrollment'] is not None else '등록 기록에 없음'}",
        f"상태: {rec['status']} | 시작: {rec['start']} | 주요 완료 예정: {rec['primary_completion']}",
        f"대상 질환: {', '.join(rec['conditions'])}",
        f"쓰는 것(중재): {', '.join(rec['interventions'])}",
        f"참여 나라: {', '.join(rec['countries']) or '등록 기록에 없음'}",
        f"주요 평가 지표: {' / '.join(rec['outcomes']) or '등록 기록에 없음'}",
        "",
        "[시험 요지 — 등록 기록에 적힌 설명]",
        rec["summary"],
    ]
    return {
        "source_kind": "임상시험 등록 기록",
        "title": rec["title"],
        "publisher": "ClinicalTrials.gov (미국 국립의학도서관)",
        "journal": "ClinicalTrials.gov 등록 기록",
        "published": rec["start"][:7] if rec["start"] else "",
        "landing_url": f"https://clinicaltrials.gov/study/{rec['nct']}",
        "doi": "",
        "license": "미국 국립의학도서관이 공개한 등록 기록 — 누구나 볼 수 있고 인용할 수 있음",
        "rights_status": "verified",
        "verified_by": "ClinicalTrials.gov API v2 공개 기록",
        "evidence": [f"https://clinicaltrials.gov/study/{rec['nct']}"],
        "checked_on": TODAY,
        "authors": [rec["sponsor"]] + rec["collaborators"][:4],
        "abstract": "\n".join(lines),
        "record": rec,
    }


# ── 2. 미국 허가 기록 ────────────────────────────────────────────────────
def fda_search(name: str) -> dict | None:
    for field in ("openfda.brand_name", "openfda.generic_name"):
        r = requests.get("https://api.fda.gov/drug/drugsfda.json", headers=UA, timeout=25,
                         params={"search": f'{field}:"{name}"', "limit": 1})
        if r.status_code == 200 and r.json().get("results"):
            return r.json()["results"][0]
        time.sleep(0.3)
    return None


def fda_as_root(res: dict, name: str) -> dict:
    subs = res.get("submissions") or []
    first = subs[0] if subs else {}
    prods = res.get("products") or []
    of = res.get("openfda") or {}
    lines = [
        f"신청 번호: {res.get('application_number','')}",
        f"신청 회사: {res.get('sponsor_name','')}",
        f"상품 이름: {', '.join(sorted({p.get('brand_name','') for p in prods if p.get('brand_name')}))}",
        f"성분 이름: {', '.join(sorted({p.get('active_ingredients',[{}])[0].get('name','') for p in prods if p.get('active_ingredients')}))}",
        f"제형·투여: {', '.join(sorted({(p.get('dosage_form','')+' / '+p.get('route','')) for p in prods}))}",
        f"가장 이른 신청: {first.get('submission_type','')} {first.get('submission_number','')} "
        f"{first.get('submission_status','')} {first.get('submission_status_date','')}",
        f"신청 기록 수: {len(subs)}건",
        f"제조·판매 상태: {', '.join(sorted({p.get('marketing_status','') for p in prods}))}",
        f"약효 분류(등록된 것): {', '.join((of.get('pharm_class_epc') or [])[:3]) or '등록 기록에 없음'}",
    ]
    app = res.get("application_number", "")
    return {
        "source_kind": "미국 식품의약국 허가 기록",
        "title": f"{name} — 미국 식품의약국 허가 기록 ({app})",
        "publisher": "미국 식품의약국(FDA) openFDA 공개 자료",
        "journal": "openFDA drugsfda",
        "published": (first.get("submission_status_date") or "")[:6],
        "landing_url": f"https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo={app.replace('NDA','').replace('BLA','').replace('ANDA','')}",
        "doi": "",
        "license": "미국 정부가 공개한 자료 — 누구나 쓸 수 있음(openFDA 이용 조건)",
        "rights_status": "verified",
        "verified_by": "openFDA drugsfda 공개 기록",
        "evidence": ["https://open.fda.gov/license/"],
        "checked_on": TODAY,
        "authors": [res.get("sponsor_name", "")],
        "abstract": "\n".join(lines),
        "record": res,
    }


# ── 3. 정책브리핑 보도자료 ───────────────────────────────────────────────
STOP = {"연구", "개발", "기술", "국내", "세계", "최초", "성공", "확인", "규명", "발표", "추진", "지원",
        "가능", "통해", "위한", "대한", "이용", "활용", "새로운", "우리", "관련", "등", "및", "제", "호"}


def ko_keywords(title: str) -> list:
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", title)
    words = [w for w in re.split(r"[^가-힣A-Za-z0-9]+", t) if len(w) >= 2 and w not in STOP]
    return words[:4]


def bigrams(t: str) -> set:
    t = re.sub(r"\s+", "", t)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def similarity(a: str, b: str) -> float:
    x, y = bigrams(a), bigrams(b)
    return len(x & y) / max(1, min(len(x), len(y)))


def gov_search(words: list) -> list:
    base = "https://www.korea.kr/briefing/pressReleaseList.do?srchWord="
    out = []
    for q in (" ".join(words[:2]), words[0] if words else ""):
        if not q:
            continue
        try:
            r = requests.get(base + quote(q), headers=UA, timeout=25)
            soup = BeautifulSoup(r.text, "lxml")
        except Exception:  # noqa: BLE001
            continue
        for a in soup.find_all("a", href=True):
            if "pressReleaseView" not in a["href"]:
                continue
            title = a.get_text(" ", strip=True)
            if title:
                out.append({"title": title, "url": urljoin("https://www.korea.kr/", a["href"])})
        if out:
            break
        time.sleep(0.4)
    return out[:30]


def cmd_gov(min_sim: float = 0.42, pause: float = 0.8) -> None:
    rows = rootless()
    found, miss = [], []
    for k, r in enumerate(rows, 1):
        if (CACHE / f"{r['id']}.json").exists():
            continue
        best, bs = None, 0.0
        for c in gov_search(ko_keywords(r["press_title"])):
            s = similarity(r["press_title"], c["title"])
            if s > bs:
                best, bs = c, s
        if best and bs >= min_sim:
            got = sf.check_gov_press(best["url"])
            if got and got.get("rights_status") == "verified" and len(got.get("text") or "") > 300:
                got.update({"source_kind": "정부·공공기관 보도자료", "checked_on": TODAY,
                            "matched_similarity": round(bs, 3), "matched_title": best["title"]})
                save(r["id"], got)
                found.append({"id": r["id"], "sim": round(bs, 3), "title": best["title"]})
            else:
                miss.append({"id": r["id"], "why": "본문·이용조건 확인 실패", "sim": round(bs, 3)})
        else:
            miss.append({"id": r["id"], "why": "닮은 보도자료 없음", "sim": round(bs, 3)})
        if k % 25 == 0:
            print(f"  {k}/{len(rows)} 찾음 {len(found)}", flush=True)
        time.sleep(pause)
    (OUT / "industry_gov_found.json").write_text(
        json.dumps({"found": found, "miss": miss}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"정책브리핑으로 찾은 원자료 {len(found)}건 / 못 찾음 {len(miss)}건")


def _terms() -> dict:
    p = OUT / "industry_terms.json"
    if not p.exists():
        print("먼저 source_first_out/industry_terms.json 을 만들어야 합니다 (영문 검색어).")
        sys.exit(1)
    return json.loads(p.read_text(encoding="utf-8"))


def cmd_trials(pause: float = 0.5) -> None:
    terms, found, miss = _terms(), [], []
    rows = {r["id"]: r for r in rootless()}
    for rid, info in terms.items():
        if rid not in rows or (CACHE / f"{rid}.json").exists():
            continue
        if info.get("type") not in ("임상", "허가", "거래"):
            continue
        hit = None
        for t in (info.get("en") or [])[:3]:
            try:
                studies = ct_search(t)
            except Exception as e:  # noqa: BLE001
                miss.append({"id": rid, "why": f"조회 실패 {e}"[:80]}); break
            best, bs = None, 0.0
            for s in studies:
                rec = ct_flatten(s)
                hay = " ".join([rec["title"], rec["sponsor"], " ".join(rec["interventions"]),
                                " ".join(rec["conditions"])]).lower()
                score = sum(1 for w in (info.get("en") or []) if w.lower() in hay)
                if score > bs:
                    best, bs = rec, score
            time.sleep(pause)
            if best and bs >= 2:
                hit = best
                break
        if hit:
            save(rid, ct_as_root(hit))
            found.append({"id": rid, "nct": hit["nct"], "sponsor": hit["sponsor"]})
        else:
            miss.append({"id": rid, "why": "맞는 임상 기록 없음"})
    (OUT / "industry_trials_found.json").write_text(
        json.dumps({"found": found, "miss": miss}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"임상 기록으로 찾은 원자료 {len(found)}건 / 못 찾음 {len(miss)}건")


def cmd_fda(pause: float = 0.4) -> None:
    terms, found, miss = _terms(), [], []
    rows = {r["id"]: r for r in rootless()}
    for rid, info in terms.items():
        if rid not in rows or (CACHE / f"{rid}.json").exists() or info.get("type") != "허가":
            continue
        hit = None
        for name in (info.get("drugs") or info.get("en") or [])[:3]:
            try:
                res = fda_search(name)
            except Exception:  # noqa: BLE001
                res = None
            time.sleep(pause)
            if res:
                hit = (res, name)
                break
        if hit:
            save(rid, fda_as_root(*hit))
            found.append({"id": rid, "app": hit[0].get("application_number", "")})
        else:
            miss.append({"id": rid, "why": "맞는 허가 기록 없음"})
    (OUT / "industry_fda_found.json").write_text(
        json.dumps({"found": found, "miss": miss}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"미국 허가 기록으로 찾은 원자료 {len(found)}건 / 못 찾음 {len(miss)}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gov"
    {"gov": cmd_gov, "trials": cmd_trials, "fda": cmd_fda}[cmd]()
