"""원자료에 없는 회사·기관 이름을 '일반 지식으로 덧붙인 이름'으로 밝혀 둔다 (2026-12-11).

까닭: 살구쌤이 "어떤 회사가 있는지 알게 하라"고 하셨으니 널리 알려진 회사 이름
(염기 해독 장비 회사, 단일세포 시약 회사 같은 것)은 글에 있는 쪽이 좋다.
다만 그것이 **원자료에 적혀 있는 것처럼 읽히면 안 된다.**

그래서 지우거나 고쳐 쓰지 않고, 글마다 어느 이름이 원자료에서 확인되지 않았는지
`industry_map.names_from_general_knowledge` 에 적어 둔다. 화면 쪽에서 그대로 밝힐 수 있다.
(scan_company_names.py 가 만든 company_name_scan.json 을 쓴다.)
"""
import json
from pathlib import Path

OUT = Path("source_first_out")
GEN = OUT / "regenerated"
NOTE = "원자료에 적혀 있지 않고, 널리 알려진 사실로 덧붙인 이름입니다."


def main():
    scan = json.loads((OUT / "company_name_scan.json").read_text(encoding="utf-8"))
    done = 0
    for row in scan["글"]:
        p = GEN / f"{row['id']}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        im = d.get("industry_map")
        if not isinstance(im, dict):
            continue
        im["names_from_general_knowledge"] = row["names"]
        im["names_note"] = NOTE
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
    print(f"'일반 지식으로 덧붙인 이름'을 밝힌 글 {done}편")


if __name__ == "__main__":
    main()
