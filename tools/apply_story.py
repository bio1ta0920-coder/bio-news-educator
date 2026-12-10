"""하위 에이전트가 쓴 과학 이야기를 초안에 붙인다.

    python tools/apply_story.py            # cache/story/*.json 을 모두 붙임
    python tools/apply_story.py 2026-06-01-3 ...

`source_first_out/cache/story/<번호>.json` 의 `science_story` 한 칸만 가져와
`source_first_out/regenerated/<번호>.draft.json` 에 넣는다. 다른 칸은 건드리지 않는다.
붙인 뒤에는 `python rebuild_archive.py finalize --ids sample` 로 검사한다.
"""
import json
import sys
from pathlib import Path

OUT = Path("source_first_out")
GEN = OUT / "regenerated"
STORY = OUT / "cache" / "story"
MIN_LEN = 200


def check(text):
    """붙여도 되는 글인지 본다. 안 되면 까닭을 돌려준다."""
    if not isinstance(text, str) or not text.strip():
        return "비어 있음"
    if len(text) < MIN_LEN:
        return f"너무 짧음 ({len(text)}자)"
    if len([x for x in text.split("\n") if x.strip()]) < 2:
        return "문단이 하나뿐"
    return ""


def main(ids):
    paths = [STORY / f"{i}.json" for i in ids] if ids else sorted(STORY.glob("*.json"))
    done, skipped = [], []
    for sp in paths:
        i = sp.stem
        dp = GEN / f"{i}.draft.json"
        if not sp.exists() or not dp.exists():
            skipped.append((i, "파일 없음"))
            continue
        story = json.loads(sp.read_text(encoding="utf-8")).get("science_story", "")
        why = check(story)
        if why:
            skipped.append((i, why))
            continue
        draft = json.loads(dp.read_text(encoding="utf-8"))
        draft["science_story"] = story.strip()
        dp.write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
        done.append((i, len(story)))
    print(f"붙임 {len(done)}편")
    for i, n in done:
        print(f"  {i}  {n}자")
    if skipped:
        print(f"건너뜀 {len(skipped)}편")
        for i, why in skipped:
            print(f"  {i}  — {why}")


if __name__ == "__main__":
    main(sys.argv[1:])
