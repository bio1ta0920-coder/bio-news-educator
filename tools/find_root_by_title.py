"""기사에 논문 링크가 없을 때, 기사에 적힌 단서로 논문을 찾아본다 (시험용).

    python tools/find_root_by_title.py --n 30

왜 필요한가: 944편 가운데 526편이 '뿌리 자료를 찾지 못함'으로 소식 카드가 됐다.
논문이 없어서가 아니라 **기사에 논문 주소(DOI)가 안 적혀 있어서**였다.
그래서 기사에 남은 다른 단서 — 학술지 이름과 영문 낱말 — 로 크로스레프를 뒤져 본다.

지키는 선
- 기사 쪽은 `purpose="pointer"`로만 연다. 본문은 저장하지 않고 인공지능에도 넣지 않는다.
  메모리에서 **학술지 이름과 영문 낱말만** 뽑고 바로 버린다.
- 찾은 논문은 평소와 같은 이용 조건 검사(`check_paper`)를 거친다.
- 인공지능은 쓰지 않는다(이 세션에 열쇠가 없다).

결과: source_first_out/root_retry.jsonl, root_retry.md
"""
import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import source_first as sf  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

OUT = Path("source_first_out")

# 기사에 한글로 적히는 학술지 이름 → 크로스레프가 아는 이름
JOURNALS = {
    "네이처 커뮤니케이션스": "Nature Communications", "네이처 메디신": "Nature Medicine",
    "네이처 제네틱스": "Nature Genetics", "네이처 바이오테크놀로지": "Nature Biotechnology",
    "네이처": "Nature", "사이언스 어드밴스": "Science Advances", "사이언스": "Science",
    "셀 리포트": "Cell Reports", "셀 메타볼리즘": "Cell Metabolism", "셀": "Cell",
    "랜싯": "The Lancet", "뉴잉글랜드 저널 오브 메디신": "New England Journal of Medicine",
    "미국국립과학원회보": "Proceedings of the National Academy of Sciences",
    "국제학술지 피엔에이에스": "Proceedings of the National Academy of Sciences",
    "이라이프": "eLife", "플로스 원": "PLOS ONE", "지놈 바이올로지": "Genome Biology",
    "임뮤니티": "Immunity", "뉴런": "Neuron", "커런트 바이올로지": "Current Biology",
    "네이처 뉴로사이언스": "Nature Neuroscience", "네이처 이뮤놀로지": "Nature Immunology",
}
# 영문 낱말에서 걸러 낼 흔한 말 (기사 틀·언론사·웹 부스러기)
STOP = set("""the and for with from this that are was were has have been will not you your our their its
news com http https www co kr org net html php jsp amp copyright all rights reserved reporter
email mail press release photo image video more view list top home page site search menu login
january february march april may june july august september october november december
new study research team university hospital professor doctor science journal international
yonhap newsis newswire dongascience hankyung chosun joongang donga seoul korea korean""".split())
WORD = re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")


def clues(url: str) -> dict:
    """기사 쪽에서 단서만 뽑는다. 본문은 돌려주지 않는다."""
    try:
        resp = sf._get(url, "pointer", timeout=20)
        if resp.status_code != 200:
            return {"error": "HTTP %s" % resp.status_code}
        text = BeautifulSoup(resp.text, "lxml").get_text(" ")
    except Exception as e:  # noqa: BLE001
        return {"error": type(e).__name__}
    journals = [en for ko, en in JOURNALS.items() if ko in text]
    for en in set(JOURNALS.values()):
        if re.search(r"\b" + re.escape(en) + r"\b", text) and en not in journals:
            journals.append(en)
    counts = Counter(w for w in WORD.findall(text) if w.lower() not in STOP and len(w) > 3)
    # 과학 낱말로 보이는 것을 앞에 둔다: 가운데 대문자·숫자·붙임표가 든 말(CAR-T, p53, mRNA),
    # 그다음 긴 말. 자주 나오는 말은 대개 누리집 틀이라 횟수로 고르지 않는다.
    def looks_science(w: str) -> bool:
        return bool(re.search(r"[A-Z]", w[1:]) or re.search(r"\d", w) or "-" in w)
    cand = [w for w in counts if 3 < len(w) < 24]
    words = sorted(cand, key=lambda w: (not looks_science(w), -len(w)))[:8]
    return {"journals": journals[:2], "words": words,
            "science_words": [w for w in words if looks_science(w)]}


def search(words, journals, date: str, rows: int = 5) -> list:
    """크로스레프에서 후보 논문을 찾는다."""
    if not words:
        return []
    y, m, d = (int(x) for x in date.split("-"))
    frm = f"{y - 1 if m <= 4 else y}-{(m - 4) % 12 or 12:02d}-01"
    q = "+".join(words[:8])
    url = ("https://api.crossref.org/works?rows=%d&select=DOI,title,container-title,issued,author"
           "&query.bibliographic=%s&filter=from-pub-date:%s,until-pub-date:%s"
           % (rows, q, frm, date))
    if journals:
        url += "&query.container-title=" + journals[0].replace(" ", "+")
    try:
        items = sf._get(url, "registry", timeout=25).json()["message"]["items"]
    except Exception:  # noqa: BLE001
        return []
    return items


def score(item, words, journals, date) -> int:
    """후보가 그 기사의 논문일 법한 정도. 4점부터 찾았다고 본다."""
    title = " ".join(item.get("title") or []).lower()
    container = " ".join(item.get("container-title") or []).lower()
    s = 0
    if journals and journals[0].lower() in container:
        s += 4
    s += min(5, sum(1 for w in words[:8] if w.lower() in title))
    try:
        parts = (item.get("issued") or {}).get("date-parts") or [[]]
        y = parts[0][0]
        if y and abs(int(date[:4]) - int(y)) <= 1:
            s += 1
    except Exception:  # noqa: BLE001
        pass
    return s


def main(n: int, pause: float) -> None:
    rows = [json.loads(l) for l in open(OUT / "roots_944.jsonl", encoding="utf-8")]
    lost = [r for r in rows if r["kind"] == sf.KIND_CARD and "찾지 못함" in r["kind_reason"]]
    # 두 갈래를 섞어 뽑는다: 연구 소식을 전하는 곳(논문이 있을 법함)과
    # 기업·산업 소식을 전하는 곳(애초에 논문이 없을 수 있음). 어느 쪽이 얼마나 건져지는지 보려고.
    sci = [r for r in lost if r["press_source"] in
           {"Nature", "한겨레과학", "ScienceDaily-건강", "ScienceDaily-생물", "ScienceDaily-생화학"}]
    biz = [r for r in lost if r not in sci]
    take = lambda xs, k: xs[:: max(1, len(xs) // k)][:k] if xs else []
    todo = take(sci, (n * 2) // 3) + take(biz, n - (n * 2) // 3)
    out, lines = [], ["# 제목·단서로 논문 찾기 — %d편 시험" % len(todo), ""]
    for k, r in enumerate(todo, 1):
        c = clues(r["press_url"])
        best, bs = None, 0
        if not c.get("error"):
            for it in search(c["words"], c["journals"], r["date"]):
                sc = score(it, c["words"], c["journals"], r["date"])
                if sc > bs:
                    best, bs = it, sc
        rec = {"id": r["id"], "source": r["press_source"],
               "press_title": r["press_title"], "clue_journals": c.get("journals", []),
               "clue_words": c.get("words", [])[:8], "error": c.get("error", ""),
               "best_doi": (best or {}).get("DOI", ""), "best_title": " ".join((best or {}).get("title") or []),
               "best_journal": " ".join((best or {}).get("container-title") or []), "score": bs}
        if bs >= 4 and rec["best_doi"]:
            try:
                paper = sf.check_paper(rec["best_doi"], fetch_page=True)
                rec["rights_status"] = paper["rights_status"]
                rec["has_text"] = bool(paper.get("text"))
                rec["has_abstract"] = bool(paper.get("abstract"))
            except Exception as e:  # noqa: BLE001
                rec["rights_status"] = "오류: " + type(e).__name__
        out.append(rec)
        print(f"[{k}/{len(todo)}] {r['id']} 점수 {bs} {rec['best_doi'] or '—'}")
        time.sleep(pause)

    found = [x for x in out if x["score"] >= 4]
    usable = [x for x in found if x.get("rights_status") == "verified" or x.get("has_abstract")]
    import collections as _c
    by = _c.Counter((x.get("source",""), x["score"] >= 4) for x in out)
    lines += ["## 출처별", ""] + [f"- {src}: 찾음 {by[(src,True)]} / 전체 {by[(src,True)]+by[(src,False)]}"
                                 for src in sorted({x.get("source","") for x in out})] + [""]
    lines += [f"- 시험한 글: {len(out)}편", f"- 논문 후보를 찾은 글: {len(found)}편",
              f"- 그중 이용 조건까지 통과(풀이 글·소재 글이 될 수 있는 것): {len(usable)}편", ""]
    for x in out:
        lines += [f"## {x['id']} (점수 {x['score']}) — {x.get('source','')}", f"- 기사: {x['press_title']}",
                  f"- 단서: 학술지 {x['clue_journals'] or '—'} / 낱말 {', '.join(x['clue_words']) or '—'}",
                  f"- 찾은 논문: {x['best_title'] or '—'} ({x['best_journal'] or '—'})",
                  f"- DOI: {x['best_doi'] or '—'} · 이용 조건: {x.get('rights_status', '—')}", ""]
    (OUT / "root_retry.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out), encoding="utf-8")
    (OUT / "root_retry.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n찾음 {len(found)}/{len(out)}편 · 쓸 수 있는 것 {len(usable)}편 → {OUT / 'root_retry.md'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--pause", type=float, default=1.0)
    a = ap.parse_args()
    main(a.n, a.pause)
