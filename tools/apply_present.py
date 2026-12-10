"""하위 에이전트가 다시 쓴 「발표를 준비한다면」을 초안에 붙인다.

    python tools/apply_present.py            # cache/present/*.json 모두
"""
import json
import sys
from pathlib import Path

OUT, GEN = Path("source_first_out"), Path("source_first_out/regenerated")
SRC = OUT / "cache" / "present"
BAD = ("짚어 주", "활용하면", "다루면 좋", "수업에서", "학생들이", "단원에서")


def main(ids):
    paths = [SRC / f"{i}.json" for i in ids] if ids else sorted(SRC.glob("*.json"))
    done, skipped = [], []
    for sp in paths:
        i, dp = sp.stem, GEN / f"{sp.stem}.draft.json"
        if not sp.exists() or not dp.exists():
            skipped.append((i, "파일 없음")); continue
        note = str(json.loads(sp.read_text(encoding="utf-8")).get("teacher_note", "")).strip()
        bad = [w for w in BAD if w in note]
        if len(note) < 150:
            skipped.append((i, f"너무 짧음 {len(note)}자")); continue
        if bad:
            skipped.append((i, "교사 말투: " + ", ".join(bad))); continue
        d = json.loads(dp.read_text(encoding="utf-8"))
        d["teacher_note"] = note
        dp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        done.append((i, len(note)))
    print(f"붙임 {len(done)}편")
    for i, n in done:
        print(f"  {i}  {n}자")
    if skipped:
        print(f"건너뜀 {len(skipped)}편")
        for i, w in skipped:
            print(f"  {i}  — {w}")


if __name__ == "__main__":
    main(sys.argv[1:])
