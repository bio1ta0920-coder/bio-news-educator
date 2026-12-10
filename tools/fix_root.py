"""뿌리가 엉뚱하게 붙은 글의 뿌리를 바꾼다 (2026-12-11).

언론 쪽에서 가리킴 DOI를 여럿 찾았을 때 첫째를 기계적으로 골라, 그 소식과
상관없는 논문이 붙은 글이 있었다. 검사로 찾은 '더 맞는 논문'으로 바꿔 끼운다.
뿌리를 바꾼 글은 다시 써야 한다.
"""
import json
import sys
from pathlib import Path

import source_first as sf
from pipeline import with_open_fulltext

ROOTS = Path("source_first_out/roots_944.jsonl")
CACHE = Path("source_first_out/cache/roots")

FIX = {
    "2026-06-05-2": "10.64898/2026.05.30.728989",
    "2026-06-19-2": "10.1038/s41586-026-10643-z",
    "2026-07-21-4": "10.1126/science.aed6123",
    "2026-07-25-2": "10.1038/s41591-026-04527-y",
    "2026-08-01-3": "10.1038/s41586-026-10842-8",
    "2026-08-04-2": "10.1126/scitranslmed.adv0628",
    "2026-08-24-5": "10.1038/s41467-025-67429-6",
    "2026-08-30-4": "10.1093/gerona/glaf279",
    "2026-09-17-5": "10.1038/s43587-026-01207-x",
    "2026-09-22-1": "10.1038/s41551-026-01802-8",
    "2026-10-19-5": "10.1176/appi.ajp.20250449",
    "2026-11-04-4": "10.1038/s41586-026-10375-0",
    "2026-11-09-2": "10.1038/s41586-026-11198-9",
    "2026-11-13-2": "10.1371/journal.pbio.3004065",
    "2026-11-14-1": "10.1038/s41586-026-11285-x",
    "2026-11-14-5": "10.1038/s41586-026-11265-1",
    "2026-11-15-3": "10.1016/j.immuni.2026.10.013",
    "2026-11-15-4": "10.1016/j.cell.2026.10.039",
    "2026-12-03-2": "10.1080/10937404.2023.2213903",
    "2026-12-04-4": "10.1056/nejmoa2608669",
    "2026-12-08-3": "10.1056/nejmoa2605555",
}


def main():
    rows = [json.loads(l) for l in ROOTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_id = {r["id"]: r for r in rows}
    changed = 0
    for pid, doi in FIX.items():
        row = by_id.get(pid)
        if row is None:
            print(f"  {pid}: 기록 없음 — 건너뜀")
            continue
        root = sf.resolve_root({"dois": [doi], "press_urls": []})
        if not root:
            print(f"  {pid}: 새 논문 정보를 못 받음 ({doi}) — 그대로 둠")
            continue
        root = with_open_fulltext(root)
        kind, why = sf.decide_kind(root)
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / f"{pid}.json").write_text(json.dumps(root, ensure_ascii=False, indent=1), encoding="utf-8")
        row.update({
            "root_url": root.get("landing_url") or root.get("url", ""),
            "root_doi": root.get("doi", ""), "root_title": root.get("title", ""),
            "root_publisher": root.get("journal") or root.get("publisher", ""),
            "rights_status": root.get("rights_status", ""), "verified_by": root.get("verified_by", ""),
            "license": root.get("license", ""), "rights_evidence": root.get("evidence", []),
            "has_text": bool(root.get("text")), "has_abstract": bool(root.get("abstract")),
            "kind": kind, "kind_reason": why, "checked_on": root.get("checked_on", ""),
            "root_fixed_on": "2026-12-11", "root_fixed_from": "가리킴 첫째 DOI가 엉뚱한 논문이었음",
        })
        changed += 1
        print(f"  {pid}: {kind} / {root.get('rights_status','')} / 본문 {'있음' if root.get('text') else '없음'} / {root.get('title','')[:70]}")
    ROOTS.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"뿌리 바꾼 글 {changed}편")


if __name__ == "__main__":
    main()
