"""같은 논문으로 쓴 글들을 서로 잇는다 (2026-12-11).

까닭: 언론 기사가 논문 여러 편을 가리킬 때 같은 논문이 서로 다른 날짜의 소식에 걸려,
같은 뿌리 논문으로 쓴 글이 62편(논문 30개) 생겼다. 글은 각도를 달리해 썼으니 지우지 않고,
"같은 논문을 다룬 다른 글"로 서로 이어 준다(살구쌤 선택: 가 3).

각 글에 `related_by_root` 를 넣는다: [{id, date, title, bio_field}]
"""
import json
from collections import defaultdict
from pathlib import Path

OUT = Path("source_first_out")
GEN = OUT / "regenerated"


def main():
    rows = [json.loads(l) for l in (OUT / "roots_944.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    by_doi = defaultdict(list)
    for r in rows:
        doi = (r.get("root_doi") or "").strip().lower()
        if doi and r.get("kind") in ("풀이 글", "소재 글") and (GEN / f"{r['id']}.json").exists():
            by_doi[doi].append(r["id"])

    dups = {doi: sorted(ids) for doi, ids in by_doi.items() if len(ids) > 1}
    meta = {}
    for ids in dups.values():
        for i in ids:
            d = json.loads((GEN / f"{i}.json").read_text(encoding="utf-8"))
            meta[i] = {"id": i, "date": d.get("date", ""), "title": d.get("title", ""),
                       "bio_field": d.get("bio_field", "")}

    changed = 0
    for doi, ids in dups.items():
        for i in ids:
            p = GEN / f"{i}.json"
            d = json.loads(p.read_text(encoding="utf-8"))
            others = [meta[j] for j in ids if j != i]
            d["related_by_root"] = {
                "같은_원자료": doi,
                "안내": "같은 논문을 다른 각도로 다룬 글입니다. 함께 읽으면 한 연구를 두 눈으로 봅니다.",
                "글": others,
            }
            p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            changed += 1

    (OUT / "duplicate_roots.json").write_text(json.dumps(dups, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"같은 논문 {len(dups)}개 · 서로 이은 글 {changed}편")
    for doi, ids in sorted(dups.items(), key=lambda kv: -len(kv[1]))[:3]:
        print("  ", len(ids), doi, ids)


if __name__ == "__main__":
    main()
