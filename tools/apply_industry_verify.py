"""산업 소식에 붙은 원자료가 그 소식과 맞는지 가려낸 결과를 적용한다 (2026-12-11).

- 맞음: 그대로 「산업 소식」
- 의심: 「산업 소식」으로 두지만 언론 링크를 떼기로 표시한다(글은 공식 기록 기준으로 정확하고,
        그 기록이 그 소식과 같은 일인지만 확신이 없으므로 링크로 학생을 헷갈리게 하지 않는다)
- 어긋남: 「소식 카드」로 되돌리고, 잘못 붙은 원자료는 지우지 않고 roots_rejected/ 로 옮긴다
"""
import glob
import json
import shutil
from pathlib import Path

OUT = Path("source_first_out")
CACHE = OUT / "cache" / "roots"
REJECT = OUT / "cache" / "roots_rejected"


def main():
    verdicts = {}
    for p in sorted(glob.glob("source_first_out/industry/verify_result_*.json")):
        for row in json.loads(Path(p).read_text(encoding="utf-8")):
            verdicts[row["id"]] = row

    path = OUT / "roots_944.jsonl"
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    keep, doubt, drop, nojudge = [], [], [], []
    REJECT.mkdir(parents=True, exist_ok=True)

    for r in rows:
        if r.get("kind") != "산업 소식":
            continue
        v = verdicts.get(r["id"])
        if not v:
            nojudge.append(r["id"])
            continue
        if v["verdict"] == "어긋남":
            if (CACHE / f"{r['id']}.json").exists():
                shutil.move(str(CACHE / f"{r['id']}.json"), str(REJECT / f"{r['id']}.json"))
            r.update({"kind": "소식 카드",
                      "kind_reason": "공식 기록을 찾았지만 그 소식과 어긋남 — " + v.get("why", ""),
                      "root_url": "", "root_title": "", "root_publisher": "", "rights_status": "",
                      "verified_by": "", "license": "", "rights_evidence": [],
                      "has_text": False, "has_abstract": False})
            drop.append({"id": r["id"], "why": v.get("why", "")})
        else:
            r["root_match"] = v["verdict"]
            r["root_match_why"] = v.get("why", "")
            (keep if v["verdict"] == "맞음" else doubt).append(r["id"])

    path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    (OUT / "industry_verified.json").write_text(json.dumps(
        {"맞음": keep, "의심": doubt, "어긋나 되돌림": drop, "판정 없음": nojudge},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"맞음 {len(keep)} · 의심 {len(doubt)} · 어긋나 되돌림 {len(drop)} · 판정 없음 {len(nojudge)}")

    # 쓸 글 묶음 (의심은 언론 링크를 떼고 쓴다)
    todo = sorted(keep + doubt)
    size = 5
    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]
    (OUT / "chunks_industry.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"쓸 글 {len(todo)}편 · 묶음 {len(chunks)}개")


if __name__ == "__main__":
    main()
