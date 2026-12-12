"""언론 쪽 참고문헌 '순서'로 다시 본 뿌리 바로잡기 (2026-12-12).

`fix_root.py`(2026-12-11)와 하는 일은 같고, 고칠 목록만 다르다. 이미 돌린 도구는
그대로 두려고 파일을 새로 만든다.

까닭: 언론 기사가 논문을 여럿 가리킬 때 기계가 **이용 조건 검사를 통과하는 첫 논문**을
뿌리로 골랐다. 원논문이 조건에 걸리면 배경으로 인용된 논문이 뿌리로 붙는다.
28편을 모두 다시 열어 쪽에 적힌 순서대로 짝을 맞춘 결과가 `PAIR-CHECK-20261212.md`다.

뿌리를 바꾼 글은 반드시 다시 써야 한다:
  python rebuild_archive.py generate --ids "<번호,번호,…>"
"""
import json
from pathlib import Path

import source_first as sf
from pipeline import with_open_fulltext

ROOTS = Path("source_first_out/roots_944.jsonl")
CACHE = Path("source_first_out/cache/roots")

# 번호 → (바른 DOI, 왜 바꾸나)
FIX = {
    # 프리프린트가 뿌리로 붙어 있었다. 정식 게재본으로 바꾼다.
    "2026-08-07-4": ("10.1126/science.aec2657",
                     "뿌리가 프리프린트였음 — 정식 게재본(Science 2026-08-06)으로"),
    "2026-11-17-3": ("10.1073/pnas.2624837123",
                     "뿌리가 프리프린트였음 — 정식 게재본(PNAS 2026-11-16)으로"),
    # 엉뚱한 논문이 붙어 링크를 떼어 둔 글 — 진짜 원논문을 찾았다.
    "2026-11-02-3": ("10.1038/s41586-026-11190-3",
                     "곁칸에서 긁힌 논문이 붙어 있었음 — 참고문헌 첫째가 원논문"),
    "2026-10-10-3": ("10.1016/j.xcrm.2026.103090",
                     "곁칸에서 긁힌 논문이 붙어 있었음 — 참고문헌 첫째가 원논문"),
    "2026-10-29-5": ("10.1126/scitranslmed.aei5117",
                     "곁칸에서 긁힌 논문이 붙어 있었음 — 참고문헌 첫째가 원논문"),
    "2026-11-27-5": ("10.1126/science.aei5852",
                     "곁칸에서 긁힌 논문이 붙어 있었음 — 참고문헌 첫째가 원논문"),
    "2026-12-07-5": ("10.1056/nejmoa2513525",
                     "엉뚱한 논문이 붙어 있었음 — 기사 <참고 자료>의 첫째가 원논문"),
}

# 해 보았다가 되돌린 글
#   2026-11-05-3 — 참고문헌 첫째(NEJM 서신 10.1056/nejmc2606815)가 소식의 원논문이 맞지만,
#   이용 조건이 막히고 **초록도 없다**. 바꿔 끼우면 쓸 거리가 서지 정보뿐이라 소식 카드로
#   떨어져 글이 사라진다. 지금 붙어 있는 뿌리(Nature, CRISPR 상동재조합)는 그 소식과는
#   다르지만 제대로 된 논문이고 글도 그 논문을 보고 바르게 썼다. 언론 링크는 이미 떼어 두었다.
#   그래서 바꾸지 않고 그대로 둔다 — 좋은 글을 없애면서까지 바꿀 까닭이 없다.


def main():
    rows = [json.loads(l) for l in ROOTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_id = {r["id"]: r for r in rows}
    changed = []
    for pid, (doi, why) in FIX.items():
        row = by_id.get(pid)
        if row is None:
            print(f"  {pid}: 기록 없음 — 건너뜀")
            continue
        root = sf.resolve_root({"dois": [doi], "press_urls": []})
        if not root:
            print(f"  {pid}: 새 논문 정보를 못 받음 ({doi}) — 그대로 둠")
            continue
        root = with_open_fulltext(root)
        kind, kind_why = sf.decide_kind(root)
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / f"{pid}.json").write_text(
            json.dumps(root, ensure_ascii=False, indent=1), encoding="utf-8")
        row.update({
            "root_url": root.get("landing_url") or root.get("url", ""),
            "root_doi": root.get("doi", ""), "root_title": root.get("title", ""),
            "root_publisher": root.get("journal") or root.get("publisher", ""),
            "rights_status": root.get("rights_status", ""), "verified_by": root.get("verified_by", ""),
            "license": root.get("license", ""), "rights_evidence": root.get("evidence", []),
            "has_text": bool(root.get("text")), "has_abstract": bool(root.get("abstract")),
            "kind": kind, "kind_reason": kind_why, "checked_on": root.get("checked_on", ""),
            "root_fixed_on": "2026-12-12", "root_fixed_from": why,
        })
        changed.append(pid)
        print(f"  {pid}: {kind} / {root.get('rights_status','')} / "
              f"본문 {'있음' if root.get('text') else '없음'} / "
              f"초록 {'있음' if root.get('abstract') else '없음'} / {root.get('title','')[:60]}")
    ROOTS.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                     encoding="utf-8")
    print(f"\n뿌리 바꾼 글 {len(changed)}편")
    print("다시 쓰기:  python rebuild_archive.py generate --ids \"" + ",".join(changed) + "\"")


if __name__ == "__main__":
    main()
