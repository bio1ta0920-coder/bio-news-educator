"""큰 갈래·분야별로 글이 몇 편인지 본다 — 학생 레포트 묶음을 뽑을 때 쓴다.

  python tools/field_report.py          # 큰 갈래 7개
  python tools/field_report.py --sub    # 분야 26개까지
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

from curation import FIELD_GROUPS, group_of

GEN = Path("source_first_out/regenerated")
KINDS = ("소재 글", "풀이 글", "산업 소식")


def load():
    out = []
    for p in sorted(GEN.glob("*.json")):
        if p.name.endswith(".draft.json"):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("publish", True) and d.get("kind") in KINDS:
            out.append(d)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub", action="store_true", help="분야까지 펼쳐 본다")
    a = ap.parse_args()
    rows = load()
    by_group = collections.Counter(group_of(d.get("bio_field", "")) for d in rows)
    print(f"낼 수 있는 글 {len(rows)}편 · 큰 갈래 {len(FIELD_GROUPS)}개")
    print(f"{'큰 갈래':<18}{'모두':>5}" + "".join(f"{k:>8}" for k in KINDS))
    for g in list(FIELD_GROUPS) + ["아직 갈래 없음"]:
        n = by_group.get(g, 0)
        if not n:
            continue
        sel = [d for d in rows if group_of(d.get("bio_field", "")) == g]
        kc = collections.Counter(d["kind"] for d in sel)
        print(f"{g:<18}{n:>5}" + "".join(f"{kc[k]:>8}" for k in KINDS))
        if a.sub:
            sub = collections.Counter(d.get("bio_field", "") for d in sel)
            for f, v in sub.most_common():
                print(f"   ▸ {f:<20}{v:>3}")


if __name__ == "__main__":
    main()
