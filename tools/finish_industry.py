"""산업 소식 글을 다 쓴 뒤 마무리하는 세 가지 (2026-12-11).

1. 같은 공식 기록을 돌려 쓴 글은 한 편만 남기고 나머지는 빼 둔다(지우지 않음).
   - 셋 다 '의심'인 묶음(모더나 mRNA-1083 같은 경우)은 **한 편도 남기지 않는다.**
     어느 소식의 근거인지 가릴 수 없는 기록이기 때문이다.
   - '맞음'이 하나 있으면 그것만 남긴다. 둘 다 '맞음'이면 날짜가 앞선 것을 남긴다.
2. '의심'으로 판정된 글은 「언론 보도」 링크를 떼고, 못 미더운 점을 글에 적어 둔다.
3. 표의 종류를 글 파일에도 맞춘다.
"""
import json
from collections import defaultdict
from pathlib import Path

OUT = Path("source_first_out")
GEN = OUT / "regenerated"
DOUBT_LINE = ("이 글의 원자료는 공식 기록이지만, 그 기록이 같은 날 전해진 소식과 "
              "똑같은 연구·거래를 가리키는지는 확인하지 못했습니다. "
              "글에 적힌 것은 모두 기록에 있는 내용입니다.")


def load(rid):
    p = GEN / f"{rid}.json"
    return (p, json.loads(p.read_text(encoding="utf-8"))) if p.exists() else (p, None)


def save(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    rows = [json.loads(l) for l in (OUT / "roots_944.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ind = [r for r in rows if r.get("kind") == "산업 소식"]
    by_root = defaultdict(list)
    for r in ind:
        by_root[r["root_url"]].append(r)

    held, doubted = [], []
    for url, group in by_root.items():
        if len(group) < 2:
            continue
        sure = [r for r in group if r.get("root_match") == "맞음"]
        keep = min(sure, key=lambda r: r["date"])["id"] if sure else None
        for r in group:
            if r["id"] == keep:
                continue
            p, d = load(r["id"])
            if d is None:
                continue
            why = ("한 공식 기록이 여러 소식에 붙었고, 어느 소식의 근거인지 가릴 수 없음"
                   if keep is None else f"같은 공식 기록으로 쓴 글이 이미 있음({keep})")
            d.update({"publish": False, "hold_reason": why, "held_on": "2026-12-11"})
            save(p, d)
            held.append({"id": r["id"], "why": why, "root": url})

    for r in ind:
        if r.get("root_match") != "의심":
            continue
        p, d = load(r["id"])
        if d is None:
            continue
        if d.get("press"):
            d["press_removed"] = d.pop("press")
            d["press_removed_reason"] = "원자료가 이 소식과 같은 일인지 확인되지 않아 링크를 뗌"
            d["press_removed_on"] = "2026-12-11"
        fc = d.setdefault("fact_check", {})
        unc = fc.setdefault("uncertain_claims", [])
        if isinstance(unc, list) and DOUBT_LINE not in unc:
            unc.append(DOUBT_LINE)
        d["root_match"] = "의심"
        d["root_match_why"] = r.get("root_match_why", "")
        save(p, d)
        doubted.append(r["id"])

    (OUT / "industry_finished.json").write_text(json.dumps(
        {"빼 둔 글": held, "못 미더운 점을 적은 글": doubted}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"같은 기록이 겹쳐 빼 둔 글 {len(held)}편 · 못 미더운 점을 적은 글 {len(doubted)}편")
    for h in held:
        print(f"  {h['id']} — {h['why']}")


if __name__ == "__main__":
    main()
