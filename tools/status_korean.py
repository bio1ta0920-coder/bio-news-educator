"""임상·허가 기록의 '그때 상태'를 한국어로 바꾼다.

as_of.status_then 안의 영어 낱말(PHASE2, RECRUITING …)을 학생이 바로 읽을 수 있는
한국어로 바꿔 다시 적는다. 다른 값은 건드리지 않는다.
"""
from __future__ import annotations

import json
from pathlib import Path

GEN = Path("source_first_out/regenerated")

PHASE = {
    "EARLY_PHASE1": "초기 1상",
    "PHASE1": "1상",
    "PHASE2": "2상",
    "PHASE3": "3상",
    "PHASE4": "4상",
    "NA": "단계 구분 없음",
}

STATUS = {
    "NOT_YET_RECRUITING": "모집 전",
    "RECRUITING": "참가자 모집 중",
    "ENROLLING_BY_INVITATION": "초청받은 사람만 참가",
    "ACTIVE_NOT_RECRUITING": "진행 중(모집은 끝)",
    "COMPLETED": "끝남",
    "SUSPENDED": "잠시 멈춤",
    "TERMINATED": "중간에 그침",
    "WITHDRAWN": "시작 전에 거둠",
    "UNKNOWN": "알 수 없음",
    "AVAILABLE": "쓸 수 있음",
    "NO_LONGER_AVAILABLE": "더는 쓸 수 없음",
    "TEMPORARILY_NOT_AVAILABLE": "잠시 쓸 수 없음",
    "APPROVED_FOR_MARKETING": "판매 허가됨",
    "WITHHELD": "공개 보류",
}


def ko_phases(raw: str) -> str:
    parts = [x.strip() for x in raw.split(",") if x.strip()]
    nums = []
    other = []
    for p in parts:
        ko = PHASE.get(p.upper())
        if ko and ko.endswith("상") and ko[:-1].isdigit():
            nums.append(ko[:-1])
        else:
            other.append(ko or p)
    out = []
    if nums:
        out.append("·".join(nums) + "상")
    out += other
    return ", ".join(out)


def ko_status(raw: str) -> str:
    return STATUS.get(raw.strip().upper(), raw.strip())


def ko(status_then: str) -> str:
    bits = []
    for part in status_then.split(" · "):
        if part.startswith("단계 "):
            bits.append("임상 단계 " + ko_phases(part[3:]))
        elif part.startswith("상태 "):
            bits.append("진행 상태 " + ko_status(part[3:]))
        else:
            bits.append(part)
    return " · ".join(bits)


def main() -> None:
    changed = 0
    for p in sorted(GEN.glob("*.json")):
        if p.name.endswith(".draft.json"):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        ao = d.get("as_of") or {}
        old = ao.get("status_then") or ""
        if not old:
            continue
        new = ko(old)
        if new == old:
            continue
        ao["status_then"] = new
        d["as_of"] = ao
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        changed += 1
    print(f"'그때 상태'를 한국어로 바꾼 글 {changed}편")


if __name__ == "__main__":
    main()
