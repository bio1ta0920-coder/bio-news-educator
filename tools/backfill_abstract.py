"""뿌리 논문은 찾았는데 초록이 비어 버려진 글을 살린다 (2026-12-11).

Crossref에 초록을 안 싣는 학술지(Nature 계열이 특히 그렇다)가 많아서,
뿌리 논문을 제대로 찾아 놓고도 초록이 없어 「소식 카드」로 버려진 글이 125편 있었다.
초록은 다른 곳에도 있다. 아래 순서로 찾아 본다.

  1) Europe PMC — 수집 때 500을 내고 실패한 경우가 있어 다시 물어본다
  2) 펍메드(NCBI) — DOI로 번호를 찾아 초록을 받는다. Nature 논문도 거의 다 있다
  3) OpenAlex — 위 둘이 없을 때. 낱말 자리 목록을 글로 되돌린다

초록만 채우고, 글 종류는 손대지 않는다(그건 tools/sync_roots.py가 한다).
이용 조건(rights_status)도 손대지 않는다 — 초록만으로 쓰는 「소재 글」이 된다.
"""
import json
import sys
import time
from pathlib import Path

import source_first as sf

ROOTS = Path("source_first_out/roots_944.jsonl")
CACHE = Path("source_first_out/cache/roots")
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def _from_europepmc(doi: str) -> str:
    rec = sf.europepmc_record(doi)
    return (rec or {}).get("abstract", "") or ""


def _from_pubmed(doi: str) -> str:
    """DOI → 펍메드 번호 → 초록."""
    from urllib.parse import quote
    try:
        r = sf._get(f"{EUTILS}/esearch.fcgi?db=pubmed&retmode=json&term={quote(doi)}[DOI]", "registry")
        if r.status_code != 200:
            return ""
        ids = r.json().get("esearchresult", {}).get("idlist", [])
    except Exception:  # noqa: BLE001
        return ""
    if not ids:
        return ""
    time.sleep(0.4)  # NCBI 예절: 초당 3번 아래로
    try:
        r = sf._get(f"{EUTILS}/efetch.fcgi?db=pubmed&retmode=xml&id={ids[0]}", "registry")
        if r.status_code != 200:
            return ""
    except Exception:  # noqa: BLE001
        return ""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(r.text, "lxml-xml")
    parts = []
    for node in soup.find_all("AbstractText"):
        label = (node.get("Label") or "").strip()
        body = node.get_text(" ", strip=True)
        if not body:
            continue
        parts.append(f"{label}: {body}" if label else body)
    return "\n".join(parts)


def _from_openalex(doi: str) -> str:
    """낱말마다 '몇 번째 자리에 있었나'만 들어 있어 되살려 붙인다."""
    try:
        r = sf._get(f"https://api.openalex.org/works/doi:{doi}", "registry")
        if r.status_code != 200:
            return ""
        inv = r.json().get("abstract_inverted_index") or {}
    except Exception:  # noqa: BLE001
        return ""
    if not inv:
        return ""
    slots = {}
    for word, places in inv.items():
        for p in places:
            slots[p] = word
    return " ".join(slots[k] for k in sorted(slots))


def main():
    only = sys.argv[1:] or None
    rows = [json.loads(l) for l in ROOTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [r for r in rows
            if r.get("kind") == "소식 카드" and r.get("root_doi")
            and (not only or r["id"] in only)]
    print(f"살려 볼 글 {len(todo)}편")
    got, empty, missing = [], [], []
    for i, r in enumerate(todo, 1):
        p = CACHE / f"{r['id']}.json"
        if not p.exists():
            missing.append(r["id"])
            continue
        root = json.loads(p.read_text(encoding="utf-8"))
        if root.get("abstract"):
            continue
        doi = root.get("doi") or r["root_doi"]
        text, where = "", ""
        for name, fn in (("유럽PMC", _from_europepmc), ("펍메드", _from_pubmed), ("오픈알렉스", _from_openalex)):
            text = fn(doi)
            if text and len(text) > 120:
                where = name
                break
            text = ""
            time.sleep(0.3)
        if text:
            root["abstract"] = text
            root["abstract_from"] = where
            root["abstract_added_on"] = "2026-12-11"
            p.write_text(json.dumps(root, ensure_ascii=False, indent=1), encoding="utf-8")
            got.append(r["id"])
            print(f"  [{i}/{len(todo)}] {r['id']} ← {where} ({len(text)}자)")
        else:
            empty.append(r["id"])
            print(f"  [{i}/{len(todo)}] {r['id']} 초록 못 찾음")
        time.sleep(0.4)
    print(f"\n초록 채움 {len(got)}편 / 못 찾음 {len(empty)}편 / 캐시 없음 {len(missing)}편")
    Path("source_first_out/abstract_filled.json").write_text(
        json.dumps({"filled": got, "empty": empty, "no_cache": missing}, ensure_ascii=False), encoding="utf-8")
    print("다음: tools/sync_roots.py 를 돌려 표를 맞춘다")


if __name__ == "__main__":
    main()
