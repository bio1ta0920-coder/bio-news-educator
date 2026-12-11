"""뿌리 표(roots_944.jsonl)를 캐시된 뿌리 자료에 맞춘다 (2026-12-11).

공개본 번호를 뒤늦게 찾아 본문·이용 조건이 바뀐 글이 있는데, 표는 그대로여서
글 종류(풀이·소재·카드)가 옛 상태로 남아 있었다.
"""
import json
from pathlib import Path

import source_first as sf

ROOTS = Path("source_first_out/roots_944.jsonl")


def main():
    rows = [json.loads(l) for l in ROOTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    changed, newly_writable, deeper = 0, [], []
    for r in rows:
        p = Path(f"source_first_out/cache/roots/{r['id']}.json")
        if not p.exists():
            continue
        root = json.loads(p.read_text(encoding="utf-8"))
        kind, why = sf.decide_kind(root)
        old_kind = r.get("kind")
        if kind == old_kind and bool(root.get("text")) == r.get("has_text") and root.get("rights_status", "") == r.get("rights_status", ""):
            continue
        if old_kind == "소식 카드" and kind != "소식 카드":
            newly_writable.append(r["id"])
        if bool(root.get("text")) and not r.get("has_text"):
            deeper.append(r["id"])
        r.update({"rights_status": root.get("rights_status", ""), "verified_by": root.get("verified_by", ""),
                  "license": root.get("license", ""), "rights_evidence": root.get("evidence", []),
                  "has_text": bool(root.get("text")), "has_abstract": bool(root.get("abstract")),
                  "kind": kind, "kind_reason": why})
        changed += 1
    ROOTS.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"표를 고친 글 {changed}편")
    print(f"새로 글로 낼 수 있게 된 글 {len(newly_writable)}편: {','.join(newly_writable)}")
    print(f"본문이 새로 생겨 더 깊게 쓸 수 있는 글 {len(deeper)}편")
    Path("source_first_out/newly_writable.json").write_text(json.dumps(newly_writable, ensure_ascii=False), encoding="utf-8")
    Path("source_first_out/have_text_now.json").write_text(json.dumps(deeper, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
