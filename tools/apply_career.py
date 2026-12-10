"""다시 쓴 진로 칸을 글에 넣는다.

    python tools/apply_career.py

`source_first_out/cache/career/<번호>.json` 에 있는 `career_exploration` 한 칸만
같은 번호의 `.draft.json` 에 넣는다(다른 칸은 건드리지 않는다).
넣은 뒤에는 rebuild_archive.py finalize 로 다시 검사해야 `.json` 이 갱신된다.
"""
import json
from pathlib import Path

CARE = Path("source_first_out/cache/career")
GEN = Path("source_first_out/regenerated")
NEED = {"job", "description", "works_with"}

done, skipped = [], []
for src in sorted(CARE.glob("*.json")):
    ID = src.stem
    draft = GEN / f"{ID}.draft.json"
    if not draft.exists():
        skipped.append(f"{ID}: 초안 없음")
        continue
    new = json.loads(src.read_text(encoding="utf-8"))
    jobs = new.get("related_jobs") or []
    if not (4 <= len(jobs) <= 6) or not all(NEED <= set(j) for j in jobs):
        skipped.append(f"{ID}: 직업 칸 모양이 맞지 않음")
        continue
    if not new.get("teamwork") or not new.get("university_departments"):
        skipped.append(f"{ID}: teamwork 또는 university_departments 비어 있음")
        continue
    d = json.loads(draft.read_text(encoding="utf-8"))
    d["career_exploration"] = {"related_jobs": jobs, "teamwork": new["teamwork"],
                               "university_departments": new["university_departments"]}
    draft.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    done.append(ID)

print(json.dumps({"넣음": done, "건너뜀": skipped}, ensure_ascii=False, indent=1))
