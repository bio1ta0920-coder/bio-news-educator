"""글 전체를 한 쪽에서 볼 수 있게 만든다 (2026-12-11).

`rebuild_archive.py view` 는 살구쌤 확인용 20편만 그린다.
386편이 다 나왔으니 전체를 보는 쪽도 필요해서, 같은 그리기 코드를 그대로 쓰고
볼 글 목록만 전체로 바꿔 `source_first_out/all.html` 로 저장한다.
sample_20.html 은 건드리지 않는다(다 끝나면 되돌려 놓는다).
"""
import json
from pathlib import Path

import rebuild_archive as ra

OUT = Path("source_first_out")


def main():
    rows = [json.loads(l) for l in (OUT / "roots_944.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    def shown(rid):
        p = OUT / "regenerated" / f"{rid}.json"
        if not p.exists():
            return False
        return json.loads(p.read_text(encoding="utf-8")).get("publish", True)   # 뺀 글 제외

    ids = sorted(r["id"] for r in rows if r.get("kind") in ("풀이 글", "소재 글", "산업 소식") and shown(r["id"]))
    print(f"볼 글 {len(ids)}편")

    full = OUT / "all_ids.json"
    full.write_text(json.dumps(ids, ensure_ascii=False), encoding="utf-8")

    sample_html = OUT / "sample_20.html"
    keep = sample_html.read_text(encoding="utf-8") if sample_html.exists() else None

    ra.SAMPLE = full          # 그리기 코드가 읽는 목록만 바꾼다
    ra.cmd_view()

    made = sample_html.read_text(encoding="utf-8")
    made = made.replace("리보솜 페이퍼 새 양식 시험", "리보솜 페이퍼 원자료 중심 글 전체")
    (OUT / "all.html").write_text(made, encoding="utf-8")
    if keep is not None:
        sample_html.write_text(keep, encoding="utf-8")   # 20편 쪽은 그대로 되돌림
    print(OUT / "all.html", f"{len(made)//1024}KB")


if __name__ == "__main__":
    main()
