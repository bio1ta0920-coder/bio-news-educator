"""공식 기록을 찾은 소식을 표에서 「산업 소식」으로 올린다 (2026-12-11).

tools/industry_source.py 가 찾아 둔 원자료(source_kind 가 있는 캐시)를 보고
roots_944.jsonl 의 kind 를 「소식 카드」 → 「산업 소식」으로 바꾼다.
"""
import json
from pathlib import Path

OUT = Path("source_first_out")
CACHE = OUT / "cache" / "roots"
INDUSTRY_KINDS = {"임상시험 등록 기록", "미국 식품의약국 허가 기록", "정부·공공기관 보도자료"}


def main():
    path = OUT / "roots_944.jsonl"
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    changed, by_kind = [], {}
    for r in rows:
        if r.get("kind") != "소식 카드" or (r.get("root_doi") or "").strip():
            continue
        p = CACHE / f"{r['id']}.json"
        if not p.exists():
            continue
        root = json.loads(p.read_text(encoding="utf-8"))
        sk = root.get("source_kind")
        if sk not in INDUSTRY_KINDS:
            continue
        r.update({
            "kind": "산업 소식",
            "kind_reason": f"원자료를 공식 기록으로 넓혀 살림 — {sk}",
            "root_url": root.get("landing_url") or root.get("url", ""),
            "root_title": root.get("title", ""),
            "root_publisher": root.get("publisher", ""),
            "rights_status": root.get("rights_status", ""),
            "verified_by": root.get("verified_by", ""),
            "license": root.get("license", ""),
            "rights_evidence": root.get("evidence", []),
            "has_text": bool(root.get("text")),
            "has_abstract": bool(root.get("abstract")),
            "checked_on": root.get("checked_on", ""),
        })
        changed.append(r["id"])
        by_kind[sk] = by_kind.get(sk, 0) + 1

    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    (OUT / "industry_marked.json").write_text(
        json.dumps({"ids": changed, "종류별": by_kind}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("「산업 소식」으로 올린 소식", len(changed))
    for k, v in by_kind.items():
        print(f"  {v:3} {k}")


if __name__ == "__main__":
    main()
