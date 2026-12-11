"""국내 기관 발표 소식의 '그 논문'을 영문 검색어로 찾아 본다 (2026-12-11).

까닭: 버려진 540건 가운데 134건은 「기관발표」 — 생명연·화학연·대학이 자기 연구 성과를 알린 소식이다.
그 소식의 참된 원자료는 보도자료가 아니라 **그 논문**이다. 제목에 DOI가 없어 못 찾았을 뿐이다.

어떻게: Crossref 서지 검색에 영문 검색어(industry_terms.json)를 넣고, **소식 날짜 앞뒤로만** 찾는다.
논문은 소식보다 먼저 나오므로 [소식일-150일, 소식일+15일] 사이만 본다.

조심할 것: 엉뚱한 논문이 붙는 사고가 이 자료에서 가장 컸던 문제다. 그래서 이 도구는
**붙이지 않는다.** 후보를 `source_first_out/industry_paper_candidates.json` 에 적어 두고,
사람(또는 글 쓰는 쪽)이 제목을 견주어 맞다고 본 것만 뿌리로 올린다.
"""
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_first as sf  # noqa: E402

OUT = Path("source_first_out")
UA = {"User-Agent": "ribosome-paper/1.0 (educational material collector)"}
STOP = {"the", "and", "for", "with", "study", "research", "korea", "korean", "university", "institute"}


def tokens(words) -> set:
    out = set()
    for w in words:
        for t in re.split(r"[^A-Za-z0-9]+", w.lower()):
            if len(t) >= 4 and t not in STOP:
                out.add(t)
    return out


def crossref_search(query: str, lo: str, hi: str) -> list:
    r = requests.get("https://api.crossref.org/works", headers=UA, timeout=30, params={
        "query.bibliographic": query, "rows": 5,
        "filter": f"from-pub-date:{lo},until-pub-date:{hi},type:journal-article",
        "select": "DOI,title,container-title,issued,author,type",
    })
    if r.status_code != 200:
        return []
    return r.json().get("message", {}).get("items", [])


def main(pause: float = 0.6):
    terms = json.loads((OUT / "industry_terms.json").read_text(encoding="utf-8"))
    rows = {json.loads(l)["id"]: json.loads(l)
            for l in (OUT / "roots_944.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    cand, miss = [], []
    todo = [(i, v) for i, v in terms.items()
            if v.get("type") in ("기관발표", "동향") and i in rows
            and rows[i].get("kind") == "소식 카드" and not (rows[i].get("root_doi") or "").strip()
            and not (OUT / "cache" / "roots" / f"{i}.json").exists()]
    print(f"찾아볼 소식 {len(todo)}건", flush=True)

    for k, (rid, info) in enumerate(todo, 1):
        want = tokens(info.get("en") or [])
        if len(want) < 2:
            miss.append({"id": rid, "why": "영문 검색어가 모자람"})
            continue
        d = date.fromisoformat(rows[rid]["date"])
        lo, hi = (d - timedelta(days=150)).isoformat(), (d + timedelta(days=15)).isoformat()
        try:
            items = crossref_search(" ".join(info["en"][:4]), lo, hi)
        except Exception as e:  # noqa: BLE001
            miss.append({"id": rid, "why": f"조회 실패 {e}"[:70]})
            time.sleep(pause)
            continue
        # 엉뚱한 논문이 붙는 사고를 막으려고 문을 좁게 둔다:
        # 검색어의 절반 이상이 논문 제목에 들어 있고, 맞은 낱말이 셋 이상이어야 후보로 본다.
        picked = []
        for it in items:
            title = " ".join(it.get("title") or [])
            hit = want & tokens([title])
            if len(hit) >= 3 and len(hit) / len(want) >= 0.5:
                picked.append({
                    "doi": it.get("DOI", ""), "paper_title": title,
                    "journal": " ".join(it.get("container-title") or []),
                    "published": "-".join(str(x) for x in (it.get("issued", {}).get("date-parts") or [[""]])[0]),
                    "matched_words": sorted(hit), "score": len(hit),
                    "ratio": round(len(hit) / len(want), 2)})
        picked.sort(key=lambda c: -c["score"])
        if picked:
            cand.append({"id": rid, "press_title": rows[rid]["press_title"],
                         "press_date": rows[rid]["date"], "en": info.get("en") or [],
                         "sure": info.get("sure", ""), "후보": picked[:2]})
        else:
            miss.append({"id": rid, "why": "닮은 논문 없음"})
        if k % 25 == 0:
            print(f"  {k}/{len(todo)} 후보 {len(cand)}", flush=True)
        time.sleep(pause)

    (OUT / "industry_paper_candidates.json").write_text(
        json.dumps({"안내": "아직 뿌리로 붙이지 않았다. 제목을 견주어 맞다고 본 것만 올린다.",
                    "candidates": cand, "miss": miss}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"후보를 찾은 소식 {len(cand)}건 / 못 찾음 {len(miss)}건")


if __name__ == "__main__":
    main()
