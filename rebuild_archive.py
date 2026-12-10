"""기존 글(docs/data/2026-MM-DD.json, 944편)을 원자료 중심으로 다시 만든다. 기존 docs/ 는 읽기만 한다.

  python rebuild_archive.py roots              # 1) 글마다 뿌리 자료·이용 조건·글 종류 (인공지능 키 없이)
  python rebuild_archive.py sample             # 2) 시험 20편 고르기 (분야·출처·종류가 섞이게)
  python rebuild_archive.py generate --ids sample   # 3) 시험 20편 생성 (ANTHROPIC_API_KEY 필요)
  python rebuild_archive.py generate --ids all      # 4) 전체 생성 (Founder 확인 뒤)
  python rebuild_archive.py review             # 5) "왜 눈여겨볼까" 확인용 목록

결과는 source_first_out/ 에 둔다. 원자료 글·초록 캐시는 source_first_out/cache/ (커밋하지 않음).
언론 기사 쪽은 find_pointers()로 가리킴 정보(DOI·보도자료 주소)만 얻고, 본문은 저장하지도 인공지능에 넣지도 않는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

import source_first as sf
from pipeline import locate

OUT = Path("source_first_out")
ROOTS = OUT / "roots_944.jsonl"
CACHE = OUT / "cache" / "roots"
SAMPLE = OUT / "sample_20.json"
GEN = OUT / "regenerated"


def archive_rows() -> list[dict]:
    rows = []
    for path in sorted(Path("docs/data").glob("????-??-??.json")):
        for r in json.loads(path.read_text(encoding="utf-8")):
            rows.append({"id": r["id"], "date": r.get("date"), "title": r.get("title", ""), "url": r.get("url", ""),
                         "source": r.get("source", ""), "published_date": r.get("date"),
                         "bio_field": r.get("bio_field_norm") or r.get("bio_field", "")})
    return rows


def _row_record(item: dict, located: dict) -> dict:
    root = located["root"] or {}
    return {
        "id": item["id"], "date": item["date"], "bio_field": item["bio_field"],
        "press_source": item["source"], "press_url": item["url"], "press_title": item["title"],
        "pointer_how": located["pointers"].get("how", ""),
        "pointers": {"dois": located["pointers"].get("dois", []), "press_urls": located["pointers"].get("press_urls", [])},
        "root_url": root.get("landing_url") or root.get("url", ""),
        "root_doi": root.get("doi", ""), "root_title": root.get("title", ""),
        "root_publisher": root.get("journal") or root.get("publisher", ""),
        "rights_status": root.get("rights_status", ""), "verified_by": root.get("verified_by", ""),
        "license": root.get("license", ""), "rights_evidence": root.get("evidence", []),
        "has_text": bool(root.get("text")), "has_abstract": bool(root.get("abstract")),
        "kind": located["kind"], "kind_reason": located["kind_reason"], "checked_on": root.get("checked_on", ""),
    }


def cmd_roots(workers: int, limit: int | None) -> None:
    OUT.mkdir(exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    done = set()
    if ROOTS.exists():
        done = {json.loads(l)["id"] for l in ROOTS.read_text(encoding="utf-8").splitlines() if l.strip()}
    todo = [r for r in archive_rows() if r["id"] not in done][: limit or None]
    print(f"뿌리 찾기: 남은 {len(todo)}편 (이미 {len(done)}편)")
    lock = Lock()

    def work(item):
        try:
            located = locate(item)
        except Exception as e:  # noqa: BLE001 — 한 편이 실패해도 계속
            located = {"pointers": {"how": "오류: " + type(e).__name__}, "root": None,
                       "kind": sf.KIND_CARD, "kind_reason": "뿌리 찾기 오류"}
        rec = _row_record(item, located)
        if located["root"]:
            (CACHE / f"{item['id']}.json").write_text(json.dumps(located["root"], ensure_ascii=False), encoding="utf-8")
        with lock, ROOTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        time.sleep(0.3)
        return rec

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, fut in enumerate(as_completed([pool.submit(work, it) for it in todo]), 1):
            rec = fut.result()
            if i % 25 == 0:
                print(f"  {i}/{len(todo)} … 마지막: {rec['id']} → {rec['kind']}", flush=True)
    write_roots_table()


def load_roots() -> list[dict]:
    recs = {}
    for l in ROOTS.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            recs[r["id"]] = r
    return sorted(recs.values(), key=lambda r: (r["date"], int(r["id"].rsplit("-", 1)[1])))


def write_roots_table() -> None:
    recs = load_roots()
    with (OUT / "roots_944.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["글 번호", "분야", "언론 출처", "글 종류", "뿌리 자료 주소", "뿌리 자료 제목", "이용 조건 판정", "이용 조건 근거", "종류 까닭", "가리킴 찾은 방법"])
        for r in recs:
            w.writerow([r["id"], r["bio_field"], r["press_source"], r["kind"], r["root_url"], r["root_title"],
                        r["rights_status"], " / ".join(r["rights_evidence"]), r["kind_reason"], r["pointer_how"]])
    kinds = Counter(r["kind"] for r in recs)
    print("글 종류:", dict(kinds), "합계", len(recs))


def cmd_sample(n: int = 20) -> None:
    """종류별로 고르게, 그 안에서 분야·출처가 겹치지 않게."""
    recs = load_roots()
    by_kind = {k: [r for r in recs if r["kind"] == k] for k in (sf.KIND_EXPLAINED, sf.KIND_TOPIC, sf.KIND_CARD)}
    quota = {sf.KIND_EXPLAINED: 8, sf.KIND_TOPIC: 8, sf.KIND_CARD: 4}
    picked, fields, sources = [], Counter(), Counter()
    for kind, q in quota.items():
        pool = sorted(by_kind[kind], key=lambda r: r["id"])
        while q and pool:
            best = min(pool, key=lambda r: (fields[r["bio_field"]], sources[r["press_source"]], r["id"]))
            pool.remove(best)
            picked.append(best["id"])
            fields[best["bio_field"]] += 1
            sources[best["press_source"]] += 1
            q -= 1
    while len(picked) < n:  # 모자란 종류는 다른 종류로 채운다
        rest = [r for r in recs if r["id"] not in picked and r["kind"] != sf.KIND_CARD] or [r for r in recs if r["id"] not in picked]
        if not rest:
            break
        picked.append(min(rest, key=lambda r: (fields[r["bio_field"]], r["id"]))["id"])
    SAMPLE.write_text(json.dumps(picked, ensure_ascii=False, indent=1), encoding="utf-8")
    print("시험 20편:", picked)


def cmd_generate(ids_arg: str, workers: int) -> None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY가 없어 생성 앞에서 멈춥니다. (값은 출력하지 않습니다)")
        sys.exit(2)
    from processor import generate_source_first_content, make_card_title
    recs = {r["id"]: r for r in load_roots()}
    rows = {r["id"]: r for r in archive_rows()}
    ids = json.loads(SAMPLE.read_text()) if ids_arg == "sample" else list(recs) if ids_arg == "all" else ids_arg.split(",")
    GEN.mkdir(parents=True, exist_ok=True)

    def work(i):
        path = GEN / f"{i}.json"
        if path.exists():
            return i, json.loads(path.read_text())
        rec, item = recs[i], rows[i]
        root = json.loads((CACHE / f"{i}.json").read_text()) if (CACHE / f"{i}.json").exists() else None
        content = None
        if rec["kind"] in (sf.KIND_EXPLAINED, sf.KIND_TOPIC) and root:
            content = generate_source_first_content(item, root, rec["kind"])
            if not content.get("title"):
                content = sf.card_record(item, root, "생성 또는 검사 실패: " + content.get("_error", ""), make_card_title(item))
        if content is None:
            content = sf.card_record(item, root, rec["kind_reason"], make_card_title(item))
        content.update({"id": i, "date": rec["date"], "bio_field": content.get("bio_field") or rec["bio_field"]})
        path.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
        return i, content

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = dict(f.result() for f in as_completed([pool.submit(work, i) for i in ids]))
    report_generation(results)


def report_generation(results: dict) -> None:
    kinds = Counter(c.get("kind") for c in results.values())
    usage = [c.get("usage") or {} for c in results.values() if c.get("usage")]
    tin = sum((u.get("input_tokens") or 0) for u in usage)
    tout = sum((u.get("output_tokens") or 0) for u in usage)
    failed = [(i, c.get("reason")) for i, c in results.items() if c.get("kind") == sf.KIND_CARD and "실패" in (c.get("reason") or "")]
    summary = {"count": len(results), "kinds": dict(kinds), "input_tokens": tin, "output_tokens": tout,
               "generated_with_usage": len(usage), "failed_to_card": failed,
               "overlap": {i: c.get("overlap") for i, c in results.items() if c.get("overlap")}}
    (OUT / "generation_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "overlap"}, ensure_ascii=False, indent=1))


def cmd_review() -> None:
    """Founder 확인용: 제목 · 무슨 소식인가 · 왜 눈여겨볼까 · 원자료."""
    lines = ["# \"왜 눈여겨볼까\" 확인 목록", "",
             "지침: processor.py의 WHY_IT_MATTERS_GUIDE. 카드 = 제목 + 무슨 소식인가. 고칠 글은 번호와 함께 알려 주세요.", ""]
    files = sorted(GEN.glob("*.json")) if GEN.exists() else []
    for p in files:
        c = json.loads(p.read_text(encoding="utf-8"))
        if c.get("kind") == sf.KIND_CARD:
            continue
        att = c.get("attribution", {})
        lines += [f"## {c.get('id')} · {c.get('kind')} · {c.get('bio_field')}", f"- 제목: {c.get('title')}",
                  f"- 무슨 소식인가: {c.get('what_happened')}", f"- **왜 눈여겨볼까: {c.get('why_it_matters')}**",
                  f"- 원자료: {att.get('journal_or_publisher')} 「{att.get('title')}」 {att.get('url')}", ""]
    if not files:
        lines.append("(아직 생성된 글이 없습니다 — 인공지능 키가 없어 생성 전 단계에서 멈춤)")
    (OUT / "why_it_matters_review.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"확인 목록: {OUT / 'why_it_matters_review.md'} ({len(files)}편 중 카드 제외)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["roots", "table", "sample", "generate", "review"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids", default="sample")
    a = ap.parse_args()
    {"roots": lambda: cmd_roots(a.workers, a.limit), "table": write_roots_table, "sample": cmd_sample,
     "generate": lambda: cmd_generate(a.ids, a.workers), "review": cmd_review}[a.cmd]()
