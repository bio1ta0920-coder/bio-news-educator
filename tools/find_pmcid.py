"""DOI로 공개본 번호(PMC)를 찾아 뿌리 자료에 채운다.

뿌리를 모을 때 공개본 번호를 못 받은 논문이 많아, 본문을 받아올 수 없었다.
Europe PMC 검색으로 DOI → PMC 번호를 찾고, 열려 있으면 본문까지 받는다.
"""
import json
import time
from pathlib import Path

import source_first as sf

ROOTS = Path("source_first_out/cache/roots")
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def pmcid_of(doi: str) -> str:
    url = f'{API}?query=DOI:"{doi}"&format=json&pageSize=1'
    try:
        r = sf._get(url, "registry", timeout=30)
        if r.status_code != 200:
            return ""
        hits = (r.json().get("resultList") or {}).get("result") or []
        return (hits[0].get("pmcid") or "") if hits else ""
    except Exception:  # noqa: BLE001
        return ""


def main():
    todo = []
    for p in sorted(ROOTS.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if (d.get("text") or "").strip() or (d.get("pmcid") or "").strip():
            continue
        if d.get("doi"):
            todo.append((p, d))
    print(f"공개본 번호 없는 뿌리 {len(todo)}건", flush=True)
    found = got = 0
    for p, d in todo:
        pmcid = pmcid_of(d["doi"])
        if not pmcid:
            time.sleep(0.2)
            continue
        found += 1
        d["pmcid"] = pmcid
        text = ""
        if d.get("rights_status") == "verified":
            try:
                text = sf.europepmc_fulltext(pmcid)
            except Exception:  # noqa: BLE001
                text = ""
        if text.strip():
            d["text"] = text
            d["text_from"] = f"Europe PMC {pmcid} (번호 뒤늦게 찾음)"
            got += 1
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        if found % 10 == 0:
            print(f"  …번호 {found}건, 본문 {got}건", flush=True)
        time.sleep(0.3)
    print(f"번호 찾음 {found}건 / 본문까지 채움 {got}건", flush=True)


if __name__ == "__main__":
    main()
