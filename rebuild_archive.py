"""기존 글(docs/data/2026-MM-DD.json, 944편)을 원자료 중심으로 다시 만든다. 기존 docs/ 는 읽기만 한다.

  python rebuild_archive.py roots              # 1) 글마다 뿌리 자료·이용 조건·글 종류 (인공지능 키 없이)
  python rebuild_archive.py sample             # 2) 시험 20편 고르기 (분야·출처·종류가 섞이게)
  python rebuild_archive.py generate --ids sample   # 3) 시험 20편 생성 (ANTHROPIC_API_KEY 필요)
  python rebuild_archive.py generate --ids all      # 4) 전체 생성 (Founder 확인 뒤)
  python rebuild_archive.py review             # 5) "왜 눈여겨볼까" 확인용 목록
  python rebuild_archive.py finalize --ids a,b # 세션이 직접 쓴 초안(regenerated/<번호>.draft.json)을 검사해 완성본으로
  python rebuild_archive.py view               # 살구쌤 확인용 sample_20.html (카드 → 펼친 모습, 옛 글 나란히)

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
from curation import group_of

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
    import hashlib  # 날짜·출처가 고루 섞인 순서로 돌려, 앞부분만으로도 시험 20편을 고를 수 있게
    todo = sorted((r for r in archive_rows() if r["id"] not in done),
                  key=lambda r: hashlib.md5(r["id"].encode()).hexdigest())[: limit or None]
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
    kinds = (sf.KIND_EXPLAINED, sf.KIND_TOPIC) if not sf.PUBLISH_CARDS \
        else (sf.KIND_EXPLAINED, sf.KIND_TOPIC, sf.KIND_CARD)
    by_kind = {k: [r for r in recs if r["kind"] == k] for k in kinds}
    quota = ({sf.KIND_EXPLAINED: n // 2, sf.KIND_TOPIC: n - n // 2} if not sf.PUBLISH_CARDS
             else {sf.KIND_EXPLAINED: 8, sf.KIND_TOPIC: 8, sf.KIND_CARD: 4})
    picked, fields, sources, months = [], Counter(), Counter(), Counter()
    for kind, q in quota.items():
        pool = sorted(by_kind[kind], key=lambda r: r["id"])
        while q and pool:
            best = min(pool, key=lambda r: (fields[r["bio_field"]] + sources[r["press_source"]] + months[r["date"][:7]], r["id"]))
            pool.remove(best)
            picked.append(best["id"])
            fields[best["bio_field"]] += 1
            sources[best["press_source"]] += 1
            months[best["date"][:7]] += 1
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
    from processor import generate_source_first_content, make_card_text
    recs = {r["id"]: r for r in load_roots()}
    rows = {r["id"]: r for r in archive_rows()}
    ids = json.loads(SAMPLE.read_text()) if ids_arg == "sample" else list(recs) if ids_arg == "all" else ids_arg.split(",")
    if not sf.PUBLISH_CARDS:          # 뿌리 없는 소식은 글로 만들지 않는다
        before = len(ids)
        ids = [i for i in ids if (recs.get(i) or {}).get("kind") != sf.KIND_CARD]
        print(f"뿌리 없는 소식 {before - len(ids)}편은 건너뜁니다 (글로 내보내지 않음)")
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
                content = sf.card_record(item, root, "생성 또는 검사 실패: " + content.get("_error", ""), *make_card_text(item))
        if content is None:
            content = sf.card_record(item, root, rec["kind_reason"], *make_card_text(item))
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
    files = [p for p in sorted(GEN.glob("*.json")) if not p.name.endswith(".draft.json")] if GEN.exists() else []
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


def cmd_finalize(ids_arg: str) -> None:
    """API 없이 세션이 쓴 글을 자동 생성과 같은 규칙으로 검사한다(Founder 결정 2026-12-10 ⑩).
    검사: 새 양식 검사기, 새 제목, 원자료와 겹침. 통과하면 attribution·kind를 붙여 <번호>.json으로 쓴다."""
    from content_validation import validate_source_lesson
    from tagging import attach_tags
    recs = {r["id"]: r for r in load_roots()}
    rows = {r["id"]: r for r in archive_rows()}
    ids = json.loads(SAMPLE.read_text()) if ids_arg == "sample" else ids_arg.split(",")
    if not sf.PUBLISH_CARDS:
        ids = [i for i in ids if (recs.get(i) or {}).get("kind") != sf.KIND_CARD]
    ok, bad = [], []
    for i in ids:
        draft_path = GEN / f"{i}.draft.json"
        if not draft_path.exists():
            continue
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
        rec, item = recs[i], rows[i]
        root = json.loads((CACHE / f"{i}.json").read_text()) if (CACHE / f"{i}.json").exists() else None
        try:
            if rec["kind"] == sf.KIND_CARD:
                card = sf.card_record(item, root, rec["kind_reason"], draft["title"], fact=draft.get("fact"))
                ov = sf.overlap_report([draft.get("fact", "")], [item["title"]])
                if draft.get("fact") and ov["longest_run"] >= 20:
                    raise ValueError("카드 사실 문장이 기사 제목을 옮겼습니다: %s" % ov)
                from content_validation import _same_title
                if _same_title(card["title"], item["title"]):
                    raise ValueError("카드 제목을 새로 짓지 않았습니다")
                content = card
            else:
                validate_source_lesson(draft, press_title=item["title"], root_title=(root or {}).get("title", ""))
                ov = sf.overlap_report(sf.lesson_texts(draft), processor_src(root))
                if not ov["passed"]:
                    raise ValueError("겹침 검사 실패: %s" % ov)
                content = dict(draft, kind=rec["kind"], overlap=ov, attribution=sf.attribution(root, rec["kind"]),
                               press={"title": item["title"], "url": item["url"], "source": item["source"]})
                attach_tags(content)
            content.update({"id": i, "date": rec["date"], "bio_field": content.get("bio_field") or rec["bio_field"],
                            "written_by": "session (API 없이, 자동 생성과 같은 지침)"})
            (GEN / f"{i}.json").write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
            ok.append(i)
        except Exception as e:  # noqa: BLE001
            bad.append((i, str(e)[:300]))
    print(json.dumps({"ok": ok, "failed": bad}, ensure_ascii=False, indent=1))


def processor_src(root):
    root = root or {}
    return [root.get("text", ""), root.get("abstract", ""), root.get("title", "")]


def cmd_view() -> None:
    import html
    E = html.escape
    old = {}
    for path in sorted(Path("docs/data").glob("????-??-??.json")):
        for r in json.loads(path.read_text(encoding="utf-8")):
            old[r["id"]] = r
    ids = json.loads(SAMPLE.read_text()) if SAMPLE.exists() else []
    parts = []
    for i in ids:
        p = GEN / f"{i}.json"
        if not p.exists():
            continue
        c = json.loads(p.read_text(encoding="utf-8"))
        o = old.get(i, {})
        att = c.get("attribution") or {}
        body = ""
        if c.get("kind") != sf.KIND_CARD:
            qs = "".join(f"<li><b>{E(q)}</b><br><span class=why>왜 좋은 질문? {E(d.get('why_good',''))}</span>"
                         f"<br><span class=weak>흔한 덜 좋은 질문: {E(d.get('weak_version',''))}</span></li>"
                         for q, d in zip(c.get("inquiry_questions", []), c.get("question_design", [])))
            facts = "".join(f"<li>{E(x)}</li>" for x in (c.get("fact_check") or {}).get("verified_claims", []))
            concepts = "".join(f"<li><b>{E(k.get('term',''))}</b> — {E(k.get('definition',''))}</li>" for k in c.get("key_concepts", []))
            story = "".join(f"<p>{E(x)}</p>" for x in str(c.get("science_story", "")).split("\n") if x.strip())
            body = (f"<p class=why2><b>왜 눈여겨볼까</b> {E(c.get('why_it_matters',''))}</p>"
                    f"<details open><summary>과학 이야기</summary>{story}</details>"
                    f"<details><summary>기업 생태계 — 어디서 일하게 되나</summary>"
                    f"<p>{E((c.get('industry_map') or {}).get('who_made_it',''))}</p>"
                    f"<p>{E((c.get('industry_map') or {}).get('ecosystem',''))}</p>"
                    f"<p>{E((c.get('industry_map') or {}).get('money_and_scale',''))}</p>"
                    + (f"<p class=src>일반 지식으로 덧붙인 이름: "
                       f"{E(' · '.join((c.get('industry_map') or {}).get('names_from_general_knowledge') or []))}"
                       f" — {E((c.get('industry_map') or {}).get('names_note',''))}</p>"
                       if (c.get('industry_map') or {}).get('names_from_general_knowledge') else "")
                    + "</details>"
                    f"<details><summary>펼쳐 보기 (교과 연결·탐구 질문)</summary>"
                    f"<p><b>교과</b> {E((c.get('achievement_standards') or {}).get('primary_subject',''))}</p>"
                    f"<p><b>사실 확인</b></p><ul>{facts}</ul><p><b>핵심 개념</b></p><ul>{concepts}</ul>"
                    f"<p><b>탐구 질문</b></p><ol>{qs}</ol>"
                    f"<p><b>윤리 질문</b> {E((c.get('ethical_issues') or {}).get('discussion_question',''))}</p></details>")
            rel = c.get("related_by_root") or {}
            if rel.get("글"):
                links = " · ".join(f"{E(o['id'])} 「{E(o['title'])}」" for o in rel["글"])
                body += (f"<p class=src>같은 논문을 다룬 다른 글: {links}<br>"
                         f"{E(rel.get('안내',''))}</p>")
            ao = c.get("as_of") or {}
            if ao.get("안내"):
                keys = " · ".join(f"{E(k)} {E(v)}" for k, v in (ao.get("lookup") or {}).items())
                body += (f"<p class=src>{E(ao['안내'])}"
                         + (f"<br>그때 원자료에 적힌 상태: {E(ao.get('status_then',''))}" if ao.get("status_then") else "")
                         + (f"<br>다시 찾아볼 때: {keys}" if keys else "") + "</p>")
            src = (f"<p class=src>원자료: {E(att.get('journal_or_publisher',''))} 「{E(att.get('title',''))}」 "
                   f"<a href='{E(att.get('url',''))}'>원자료 읽으러 가기</a><br>이용 조건: {E(att.get('license',''))}<br>{E(att.get('notice',''))}</p>")
        else:
            src = "".join(f"<p class=src><a href='{E(l['url'])}'>{E(l['label'])}</a></p>" for l in c.get("links", []))
            src += f"<p class=src>카드가 된 까닭: {E(c.get('reason',''))}</p>"
        oldq = "".join(f"<li>{E(q)}</li>" for q in (o.get("inquiry_questions") or [])[:5]) if isinstance(o.get("inquiry_questions"), list) else E(str(o.get("inquiry_questions", ""))[:600])
        parts.append(f"""<section><div class=new><span class=tag>{E(c.get('kind',''))}</span> <span class=meta>{E(i)} · {E(group_of(c.get('bio_field','')))} ▸ {E(c.get('bio_field',''))}</span>
<h2>{E(c.get('title',''))}</h2><p>{E(c.get('what_happened',''))}</p><p class=btn>👍 좋아요 · 👎 싫어요</p>{body}{src}</div>
<div class=old><span class=tag2>옛 글</span><h3>{E(o.get('title',''))}</h3><p>{E(str(o.get('summary',''))[:500])}</p><ul>{oldq}</ul><p class=src>{E(o.get('source',''))}</p></div></section>""")
    page = f"""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>리보솜 페이퍼 새 양식 시험 20편</title>
<style>body{{font-family:-apple-system,'Apple SD Gothic Neo',sans-serif;max-width:1200px;margin:0 auto;padding:16px;background:#fafaf7;color:#222;line-height:1.6}}
section{{display:grid;grid-template-columns:3fr 2fr;gap:16px;margin:24px 0;border-top:2px solid #ddd;padding-top:16px}}
@media(max-width:800px){{section{{grid-template-columns:1fr}}}}.new{{background:#fff;border:1px solid #cfe3cf;border-radius:10px;padding:14px}}
.old{{background:#f1f1f1;border-radius:10px;padding:14px;font-size:.9em;color:#555}}.tag{{background:#2e7d32;color:#fff;padding:2px 8px;border-radius:8px;font-size:.8em}}
.tag2{{background:#888;color:#fff;padding:2px 8px;border-radius:8px;font-size:.8em}}.meta{{color:#777;font-size:.85em}}h2{{margin:.4em 0;font-size:1.25em}}
.why2{{background:#fff8e1;padding:8px;border-radius:6px}}.why{{color:#2e7d32}}.weak{{color:#999;text-decoration:line-through}}.src{{font-size:.85em;color:#666}}.btn{{color:#999}}svg{{max-width:100%;height:auto}}.cmwrap{{overflow-x:auto;padding-bottom:4px}}</style>
<h1>리보솜 페이퍼 새 양식 시험 {len(parts)}편</h1><p>왼쪽: 새 글(카드 → 펼친 모습). 오른쪽: 같은 소식의 옛 글. 고칠 점은 글 번호와 함께 알려 주세요.</p>{''.join(parts)}</html>"""
    (OUT / "sample_20.html").write_text(page, encoding="utf-8")
    print(OUT / "sample_20.html", len(parts), "편")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["roots", "table", "sample", "generate", "review", "finalize", "view"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids", default="sample")
    a = ap.parse_args()
    {"roots": lambda: cmd_roots(a.workers, a.limit), "table": write_roots_table, "sample": cmd_sample,
     "generate": lambda: cmd_generate(a.ids, a.workers), "review": cmd_review,
     "finalize": lambda: cmd_finalize(a.ids), "view": cmd_view}[a.cmd]()
