"""이용 조건이 확인된 공개본의 본문을 뿌리 자료에 채워 넣는다.

뿌리를 모을 때 본문을 받아 두지 않아, '풀이 글'인데도 초록만으로 쓰이고 있었다.
공개본 번호(pmcid)가 있으면 Europe PMC에서 본문(+연구비·감사의 말)을 받아 `text` 칸에 넣는다.

    python tools/backfill_text.py           # 본문 없는 verified 전부
    python tools/backfill_text.py 2026-07-06-2 ...
"""
import json
import sys
import time
from pathlib import Path

import source_first as sf

ROOTS = Path("source_first_out/cache/roots")


def main(ids):
    paths = [ROOTS / f"{i}.json" for i in ids] if ids else sorted(ROOTS.glob("*.json"))
    todo = []
    for p in paths:
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("rights_status") != "verified" or (d.get("text") or "").strip():
            continue
        todo.append((p, d))
    print(f"본문 없는 '가' 등급 뿌리 {len(todo)}건", flush=True)
    got = nopmc = empty = 0
    for p, d in todo:
        pmcid = (d.get("pmcid") or "").strip()
        if not pmcid:
            nopmc += 1
            continue
        try:
            text = sf.europepmc_fulltext(pmcid)
        except Exception as e:  # noqa: BLE001
            print(f"  {p.stem} 오류 {type(e).__name__}", flush=True)
            text = ""
        if text.strip():
            d["text"] = text
            d["text_from"] = f"Europe PMC {pmcid}"
            p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            got += 1
            if got % 10 == 0:
                print(f"  …{got}건 채움", flush=True)
        else:
            empty += 1
        time.sleep(0.3)
    print(f"채움 {got}건 / 공개본 번호 없음 {nopmc}건 / 받아도 비어 있음 {empty}건", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
