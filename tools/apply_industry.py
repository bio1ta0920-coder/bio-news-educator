"""하위 에이전트가 쓴 기업 생태계를 초안에 붙인다.

    python tools/apply_industry.py            # cache/industry/*.json 을 모두 붙임
    python tools/apply_industry.py 2026-06-01-3 ...

`source_first_out/cache/industry/<번호>.json` 의 `industry_map` 한 칸만 가져와
`source_first_out/regenerated/<번호>.draft.json` 에 넣는다.
붙인 뒤 `python rebuild_archive.py finalize --ids sample` 로 검사한다.
"""
import json
import sys
from pathlib import Path

OUT = Path("source_first_out")
GEN = OUT / "regenerated"
SRC = OUT / "cache" / "industry"
KEYS = ("who_made_it", "ecosystem", "money_and_scale", "national_programs", "organizations")


def check(m):
    """붙여도 되는지 본다. 안 되면 까닭을 돌려준다."""
    if not isinstance(m, dict):
        return "꼴이 다름"
    missing = [k for k in ("who_made_it", "ecosystem") if not str(m.get(k, "")).strip()]
    if missing:
        return "빈 칸: " + ", ".join(missing)
    if len(str(m["ecosystem"])) < 120:
        return "맞물리는 자리 설명이 너무 짧음 (%d자)" % len(str(m["ecosystem"]))
    return ""


def main(ids):
    paths = [SRC / f"{i}.json" for i in ids] if ids else sorted(SRC.glob("*.json"))
    done, skipped = [], []
    for sp in paths:
        i = sp.stem
        dp = GEN / f"{i}.draft.json"
        if not sp.exists() or not dp.exists():
            skipped.append((i, "파일 없음"))
            continue
        m = json.loads(sp.read_text(encoding="utf-8")).get("industry_map")
        why = check(m)
        if why:
            skipped.append((i, why))
            continue
        draft = json.loads(dp.read_text(encoding="utf-8"))
        # organizations 는 목록이다. str() 로 싸면 "[\'이름\']" 같은 글자가 되어 꼬리표가 비어 버린다.
        built = {k: str(m.get(k, "")).strip() for k in KEYS if k != "organizations"}
        built["organizations"] = [str(o).strip() for o in (m.get("organizations") or []) if str(o).strip()]
        draft["industry_map"] = built
        dp.write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
        done.append((i, len(str(m["ecosystem"])), bool(str(m.get("national_programs", "")).strip())))
    print(f"붙임 {len(done)}편")
    for i, n, nat in done:
        print(f"  {i}  맞물리는 자리 {n}자{'  · 국책 사업 있음' if nat else ''}")
    if skipped:
        print(f"건너뜀 {len(skipped)}편")
        for i, why in skipped:
            print(f"  {i}  — {why}")


if __name__ == "__main__":
    main(sys.argv[1:])
