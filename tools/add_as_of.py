"""글마다 "언제 기준의 글인가"를 박아 둔다 (2026-12-11, 살구쌤 지시).

까닭: 글을 쓴 때는 임상 3상이었는데 지금은 허가가 났을 수 있다. 소식 날짜만 보이면
학생이 지금 상황으로 잘못 읽는다. 그리고 옆에 붙을 대화 도움이가 "지금은 어떻게 됐나요?"에
답하려면 **다시 찾아볼 수 있는 번호**(임상시험 등록번호·논문 DOI·보도자료 주소)가 있어야 한다.

넣는 칸 `as_of`:
  made_on            글을 만든 날
  source_published   원자료가 나온 날(등록·게재·발표)
  source_checked_on  원자료를 확인한 날
  status_then        그때 원자료에 적혀 있던 상태(임상 단계·모집 상태 등)
  lookup             다시 찾아볼 열쇠 {"종류": "번호"} — 대화 도움이가 쓸 것
  안내               학생에게 보일 한 줄
"""
import json
import re
import subprocess
from pathlib import Path

from status_korean import ko_phases, ko_status

OUT = Path("source_first_out")
GEN = OUT / "regenerated"
CACHE = OUT / "cache" / "roots"
NOTE = "이 글은 {made}에 만들었습니다. 원자료는 {src} 기준이라, 그 뒤로 상황이 바뀌었을 수 있습니다."


def made_on(path: Path) -> str:
    """글 파일이 처음 깃에 들어온 날. 없으면 파일이 바뀐 날."""
    try:
        out = subprocess.run(
            ["git", "log", "--diff-filter=A", "--format=%ad", "--date=short", "--", str(path)],
            capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
        if out:
            return out[-1]
    except Exception:  # noqa: BLE001
        pass
    import datetime
    return datetime.date.fromtimestamp(path.stat().st_mtime).isoformat()


def lookup_of(root: dict, att: dict) -> dict:
    out = {}
    rec = root.get("record") or {}
    nct = rec.get("nct") or ""
    if not nct:
        m = re.search(r"(NCT\d{8})", att.get("url", "") + " " + root.get("landing_url", ""))
        nct = m.group(1) if m else ""
    if nct:
        out["임상시험 등록번호"] = nct
    if att.get("doi"):
        out["논문 DOI"] = att["doi"]
    if rec.get("application_number"):
        out["미국 허가 신청번호"] = rec["application_number"]
    if not out and att.get("url"):
        out["원자료 주소"] = att["url"]
    return out


def status_of(root: dict) -> str:
    rec = root.get("record") or {}
    bits = []
    if rec.get("phases"):
        raw = ", ".join(rec["phases"]) if isinstance(rec["phases"], list) else str(rec["phases"])
        bits.append("임상 단계 " + ko_phases(raw))
    if rec.get("status"):
        bits.append("진행 상태 " + ko_status(str(rec["status"])))
    if rec.get("primary_completion"):
        bits.append("주요 완료 예정 " + str(rec["primary_completion"]))
    return " · ".join(bits)


def main():
    done = 0
    for p in sorted(GEN.glob("*.json")):
        if p.name.endswith(".draft.json"):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("kind") not in ("풀이 글", "소재 글", "산업 소식"):
            continue
        att = d.get("attribution") or {}
        rp = CACHE / f"{d['id']}.json"
        root = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
        src = att.get("published") or root.get("published") or att.get("checked_on") or ""
        d["as_of"] = {
            "made_on": made_on(p),
            "source_published": src,
            "source_checked_on": att.get("checked_on") or root.get("checked_on", ""),
            "status_then": status_of(root),
            "lookup": lookup_of(root, att),
            "안내": NOTE.format(made=made_on(p), src=src or "확인한 날"),
        }
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
    print(f"'언제 기준의 글인가'를 박은 글 {done}편")


if __name__ == "__main__":
    main()
