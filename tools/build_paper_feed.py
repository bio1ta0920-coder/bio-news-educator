"""리보솜 페이퍼가 읽는 새 글 묶음(paper_feed/data/<날짜>.json)을 만든다 (2026-12-17).

새 글(원자료에서 쓴 글)을 옛 글(docs/data, 언론 기사 요약)과 다른 자리에 둔다.
  · docs/ 는 건드리지 않는다: 매일 자동 생성과 나침반이 그대로 쓴다.
  · docs/ 밖이라 깃허브 페이지로 공개되지 않는다.
  · 사이트가 이 자리만 읽으면 옛 글은 지우지 않아도 보이지 않는다. 되돌릴 때는 읽는 자리만 바꾼다.

쓰는 법: python3 tools/build_paper_feed.py <source_first_out/archive/data 폴더>
글자는 바꾸지 않는다. 내부 점검용 칸만 빼고, 이용 조건을 읽기 쉬운 말(rights_label)로 하나 더한다.
"""
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "paper_feed" / "data"
KINDS = {"풀이 글", "소재 글", "산업 소식"}
# 학생 화면에 쓰지 않는 점검용·교사용 칸
DROP = {"overlap", "written_by", "bio_field_was", "press_removed", "press_removed_reason",
        "press_removed_on", "root_match_why", "teacher_note"}
CC_BY = re.compile(r"creativecommons\.org/licenses/by/4\.0|공개본 조건: cc by(?![-\w])", re.I)


def rights_label(item):
    """화면에 적는 이용 조건. 근거가 없으면 만들지 않고 멈춘다."""
    att = item["attribution"]
    lic, proof = att.get("license") or "", " ".join(att.get("rights_evidence") or [])
    if item["kind"] == "풀이 글":
        if CC_BY.search(lic) or CC_BY.search(proof):
            return "CC BY (저작자 표시)"
        if "공공누리 제1유형" in lic:
            return "공공누리 제1유형 (출처표시)"
        raise ValueError(f"{item['id']}: 풀이 글인데 이용 조건 근거가 없음")
    if item["kind"] == "소재 글":
        return "서지 정보와 초록의 사실만 참고"
    if "공공누리 제1유형" in lic:
        return "공공누리 제1유형 (출처표시)"
    if "미국" in lic:
        return "미국 정부 공개 기록"
    raise ValueError(f"{item['id']}: 산업 소식인데 이용 조건 근거가 없음")


def convert(item):
    if item.get("kind") not in KINDS:
        raise ValueError(f"{item.get('id')}: 모르는 글 종류 {item.get('kind')}")
    if not (item.get("overlap") or {}).get("passed"):
        raise ValueError(f"{item['id']}: 문장 겹침 검사를 통과하지 않음")
    if not str(item.get("url") or "").startswith("https://"):
        raise ValueError(f"{item['id']}: 원자료 주소 없음")
    out = {k: v for k, v in item.items() if k not in DROP}
    att = {k: v for k, v in item["attribution"].items() if k not in ("rights_evidence", "notice")}
    for key in ("title", "journal_or_publisher"):
        att[key] = html.unescape(att.get(key) or "")
    att["rights_label"] = rights_label(item)
    out["attribution"] = att
    out["source"] = html.unescape(item.get("source") or "")
    return out


def main(src):
    files = sorted(Path(src).glob("????-??-??.json"))
    if not files:
        raise SystemExit("새 글 묶음을 찾지 못했습니다.")
    built, seen, kinds = {}, set(), Counter()
    for f in files:
        rows = [convert(x) for x in json.loads(f.read_text(encoding="utf-8"))]
        for r in rows:
            if r["id"] in seen or r["id"][:10] != f.stem:
                raise ValueError(f"{r['id']}: 번호가 겹치거나 날짜와 다름")
            seen.add(r["id"])
            kinds[r["kind"]] += 1
        built[f.name] = rows
    OUT.mkdir(parents=True, exist_ok=True)   # 모두 통과한 뒤에만 쓴다
    for name, rows in built.items():
        (OUT / name).write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"글 {len(seen)}편 · 날짜 파일 {len(built)}개 · {dict(kinds)}")


if __name__ == "__main__":
    main(sys.argv[1])
