"""한 편의 새 글과 옛 글을 좌우로 놓고 보는 파일을 만든다.

    python tools/make_compare.py 2026-06-01-3
    → source_first_out/compare_2026-06-01-3.html (왼쪽 새 글, 오른쪽 옛 글)

칸마다 생김새가 달라서(어떤 칸은 문장 하나, 어떤 칸은 목록, 어떤 칸은 묶음)
모두 사람이 읽는 꼴로 풀어 쓴다. 자료 구조가 그대로 보이면 안 된다.
"""
import html
import json
import sys
from pathlib import Path


E = html.escape


# ---------- 작은 그리기 도구 ----------
def p(text):
    text = "" if text is None else str(text)
    return "".join(f"<p>{E(t)}</p>" for t in text.split("\n") if t.strip())


def ul(items):
    """문자열 하나면 문단으로, 목록이면 목록으로. 묶음(dict)은 '이름 — 설명'으로."""
    if not items:
        return ""
    if isinstance(items, str):
        return p(items)
    if isinstance(items, dict):
        items = [f"{k}: {v}" for k, v in items.items()]
    out = []
    for x in items:
        if isinstance(x, dict):
            head = x.get("job") or x.get("term") or x.get("subject") or x.get("stance") or ""
            tail = (x.get("description") or x.get("definition") or x.get("reasoning")
                    or x.get("connection") or "")
            course = x.get("course")
            if course:
                head = f"{head} · {course}"
            x = f"<b>{E(str(head))}</b> — {E(str(tail))}" if head else E(json.dumps(x, ensure_ascii=False))
            out.append(f"<li>{x}</li>")
        elif str(x).strip():
            out.append(f"<li>{E(str(x))}</li>")
    return "<ul>" + "".join(out) + "</ul>" if out else ""


def block(label, body):
    return f"<h4>{E(label)}</h4>{body}" if body else ""


def folded(label, body, hint=""):
    """제목만 보이고 눌러야 펼쳐지는 칸. 글이 길어 학생이 지치지 않게."""
    if not body:
        return ""
    tail = f" <span class=hint>{E(hint)}</span>" if hint else ""
    return f"<details class=fold><summary><b>{E(label)}</b>{tail}</summary>{body}</details>"


def pre(text):
    return f"<pre>{E(str(text))}</pre>" if text else ""


def sub(label, body):
    return f"<div class=sub><span class=lab>{E(label)}</span>{body}</div>" if body else ""


def chips(items, name_key, body_keys):
    """단어만 먼저 보이고, 누르면 설명이 펼쳐지는 꼴. 지면을 적게 쓴다."""
    out = []
    for x in items or []:
        if not isinstance(x, dict):
            continue
        body = "".join(sub(lab, p(x[k])) if lab else p(x[k])
                       for k, lab in body_keys if x.get(k))
        out.append(f"<details class=chip><summary>{E(str(x.get(name_key,'')))}</summary>"
                   f"<div class=chipbody>{body}</div></details>")
    return f"<div class=chips>{''.join(out)}</div>" if out else ""


# ---------- 새 글 ----------
def render_new(ID, c):
    att = c.get("attribution") or {}
    fc = c.get("fact_check") or {}
    ach = c.get("achievement_standards") or {}
    eth = c.get("ethical_issues") or {}
    car = c.get("career_exploration") or {}
    tip = c.get("student_record_tip") or {}
    ind = c.get("industry_map") or {}
    chk = c.get("student_checklist") or {}

    qs = ""
    answers = {a.get("q_index"): a for a in c.get("inquiry_answers", []) if isinstance(a, dict)}
    for n, q in enumerate(c.get("inquiry_questions", [])):
        d = c.get("question_design", [])[n] if n < len(c.get("question_design", [])) else {}
        a = answers.get(n, {})
        qs += (f"<li><b>{E(q)}</b>"
               + sub("왜 좋은 질문?", p(d.get("why_good", "")))
               + sub("흔한 덜 좋은 질문", p(d.get("weak_version", "")))
               + sub("어떻게 풀어 갈까", p(a.get("approach", "")))
               + sub("필요한 것", p(a.get("needs", "")))
               + sub("더 나아가면", p(a.get("extend", "")))
               + "</li>")

    ev = att.get("rights_evidence", "")
    ev = ev if isinstance(ev, str) else " / ".join(map(str, ev))

    return (
        f"<p class=meta><span class=tag>{E(c.get('kind',''))}</span> {E(ID)} · {E(c.get('bio_field',''))}</p>"
        f"<h2>{E(c.get('title',''))}</h2>"
        f"<p class=lead>{E(c.get('what_happened',''))}</p>"
        f"<p class=why2><b>왜 눈여겨볼까</b> {E(c.get('why_it_matters',''))}</p>"
        + block("과학 이야기", p(c.get("science_story", "")))
        + block("원자료", f"<p class=src>{E(att.get('journal_or_publisher',''))} 「{E(att.get('title',''))}」"
                          f"<br>저자: {E(', '.join((att.get('authors') or [])[:6]))}"
                          f"<br>발표: {E(str(att.get('published','')))} · "
                          f"<a href='{E(att.get('url',''))}'>원자료 읽으러 가기</a>"
                          f"<br>이용 조건: {E(att.get('license',''))}"
                          f"<br>근거: {E(ev)}<br>{E(att.get('notice',''))}</p>")
        + block("사실 확인 (근거를 밝힌 것)", ul(fc.get("verified_claims")))
        + block("확실하지 않은 것", ul(fc.get("uncertain_claims")))
        + block("원문에서 확인할 점", ul(fc.get("requires_verification")))
        + block("교과 연결", p(ach.get("primary_subject", "")) + ul(ach.get("standards"))
                + sub("다른 교과", ul(ach.get("cross_subject"))))
        + block("핵심 개념 — 눌러서 뜻 보기",
                chips(c.get("key_concepts"), "term", [("definition", "")]))
        + block("탐구 질문", f"<ol class=q>{qs}</ol>")
        + block("윤리 쟁점", p(eth.get("main_issue", "")) + ul(eth.get("perspectives"))
                + sub("토론 질문", p(eth.get("discussion_question", ""))))
        + block("진로 — 눌러서 펼쳐 보세요",
                chips(car.get("related_jobs"), "job",
                      [("description", ""), ("works_with", "함께 일하는 사람")])
                + sub("어떻게 맞물리나", p(car.get("teamwork", "")))
                + sub("관련 학과", p(car.get("university_departments", ""))))
        + folded("기업 생태계 — 어디서 일하게 되나", 
                sub("누가 했나", p(ind.get("who_made_it", "")))
                + sub("맞물리는 자리", p(ind.get("ecosystem", "")))
                + (sub("돈과 규모", p(ind.get("money_and_scale", ""))) if ind.get("money_and_scale") else "")
                + (sub("국책 사업", p(ind.get("national_programs", ""))) if ind.get("national_programs") else ""),
                hint="눌러서 펼쳐 보기")
        + block("더 공부할 것", ul(c.get("related_study_topics")))
        + block("학생부 쓰기 팁", sub("방향", p(tip.get("angle", "")))
                + sub("더 깊이 가려면", ul(tip.get("deepening_ideas")))
                + sub("예시 문장", p(tip.get("sample_reflection", ""))))
        + block("이 내용으로 발표를 준비한다면", ul(c.get("teacher_note")))
        + block("확인 목록", sub("꼭 기억할 것", ul(chk.get("key_points")))
                + sub("헷갈리기 쉬운 것", ul(chk.get("common_misconceptions")))
                + sub("스스로 확인", p(chk.get("self_check", ""))))
    )


# ---------- 옛 글 ----------
def render_old(o):
    fc = o.get("fact_check") or {}
    cur = o.get("curriculum") or {}
    eth = o.get("ethics") or {}
    ind = o.get("industry") or {}
    car = o.get("career") or {}
    tip = o.get("student_record_tip") or {}
    chk = o.get("checklist") or {}
    return (
        f"<p class=meta><span class=tag2>옛 글</span> {E(o.get('bio_field',''))} · {E(o.get('source',''))}</p>"
        f"<h2>{E(o.get('title',''))}</h2>"
        f"<p class=src>기사: <a href='{E(o.get('url',''))}'>{E(o.get('url',''))}</a></p>"
        + block("요약 (article_summary)", p(o.get("summary", "")))
        + block("기업 (industry)", sub("개요", p((o.get("industry") or {}).get("overview", "")))
                + sub("회사", p((o.get("industry") or {}).get("companies", "")))
                + sub("시장", p((o.get("industry") or {}).get("market_insight", ""))))
        + block("과학 이야기 (historical_story)", p(o.get("historical_story", "")))
        + block("사실 확인", ul(fc.get("verified")) + ul(fc.get("uncertain")))
        + block("교과 연결", p(cur.get("primary_subject", "")) + ul(cur.get("standards")))
        + block("핵심 개념", ul(o.get("key_concepts")))
        + block("탐구 질문", ul(o.get("inquiry_questions")))
        + block("윤리 쟁점", p(eth.get("main_issue", "")) + ul(eth.get("perspectives"))
                + sub("토론 질문", p(eth.get("discussion_question", ""))))
        + block("산업 연결", p(ind.get("overview", "")))
        + block("진로", ul(car.get("jobs")))
        + block("앞으로 전망", p(o.get("future_prospects", "")))
        + block("역사 이야기", p(o.get("historical_story", "")))
        + block("더 공부할 것", p(o.get("related_study_topics", "")))
        + block("학생부 쓰기 팁", sub("방향", p(tip.get("angle", "")))
                + sub("더 깊이 가려면", ul(tip.get("deepening_ideas"))))
        + block("개념 지도", pre(o.get("concept_map", "")))
        + block("발표 준비 (teacher_note)", p(o.get("teacher_note", "")))
        + block("확인 목록", ul(chk.get("key_points")))
    )


STYLE = """
*{box-sizing:border-box}
body{font-family:-apple-system,'Apple SD Gothic Neo',sans-serif;margin:0;background:#f3f3ef;color:#222;line-height:1.65}
header{padding:10px 16px;background:#fff;border-bottom:1px solid #ddd;position:sticky;top:0;z-index:5}
header h1{margin:0;font-size:1.05em} header p{margin:2px 0 0;font-size:.85em;color:#777}
.wrap{display:flex;gap:10px;padding:10px;align-items:flex-start}
.col{flex:1 1 0;min-width:0;border-radius:10px;padding:12px;overflow-wrap:break-word;font-size:.92em}
.new{background:#fff;border:2px solid #9ccc9c}
.old{background:#ececec;border:2px solid #ccc;color:#555}
.colhead{font-weight:700;font-size:.9em;margin:-4px 0 8px}
h2{font-size:1.3em;margin:.3em 0}
h4{margin:1.2em 0 .2em;font-size:.95em;color:#2e7d32;border-top:1px dashed #ccc;padding-top:.6em}
.old h4{color:#777}
.lead{font-size:1.02em}
.why2{background:#fff8e1;padding:10px;border-radius:8px}
.meta{color:#777;font-size:.85em;margin:0}
.tag{background:#2e7d32;color:#fff;padding:2px 8px;border-radius:8px;font-size:.85em}
.tag2{background:#888;color:#fff;padding:2px 8px;border-radius:8px;font-size:.85em}
.src{font-size:.85em;color:#666}
ul,ol{padding-left:1.2em;margin:.3em 0} li{margin:.3em 0}
.q>li{margin:1em 0}
.sub{margin:.35em 0}
.lab{display:inline-block;background:#eef3ee;color:#2e7d32;border-radius:5px;padding:0 6px;font-size:.82em;margin-right:4px}
.old .lab{background:#e0e0e0;color:#666}
.sub p{display:inline;margin:0} .sub ul{margin:.2em 0}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:.4em 0}
.chip{flex:0 0 auto}
.chip>summary{list-style:none;cursor:pointer;background:#eef5ee;border:1px solid #cfe0cf;color:#2e7d32;
  border-radius:999px;padding:3px 12px;font-size:.92em;white-space:nowrap}
.chip>summary::-webkit-details-marker{display:none}
.fold{margin:14px 0;border:1px solid #cfd8dc;border-radius:8px;background:#fafafa}
.fold>summary{cursor:pointer;padding:10px 12px;color:#004d40}
.fold[open]>summary{border-bottom:1px solid #cfd8dc}
.fold>*:not(summary){padding:0 12px 10px}
.hint{color:#78909c;font-size:12px;font-weight:400}
.chip>summary::after{content:' +';color:#9ab79a}
.chip[open]{flex:1 1 100%}
.chip[open]>summary{border-radius:10px 10px 0 0;background:#2e7d32;color:#fff;border-color:#2e7d32}
.chip[open]>summary::after{content:' −';color:#cfe0cf}
.chipbody{border:1px solid #cfe0cf;border-top:none;border-radius:0 0 10px 10px;padding:8px 12px;background:#fbfdfb}
pre{white-space:pre-wrap;background:#fafafa;padding:8px;border-radius:6px;font-size:.85em;font-family:inherit}
.old pre{background:#e3e3e3}
.plain>summary{cursor:pointer;color:#888;font-size:.85em;margin-top:.3em}
svg{max-width:100%;height:auto}.cmwrap{overflow-x:auto;padding-bottom:4px}
"""


def main(ID):
    day = ID.rsplit("-", 1)[0]
    new = json.loads(Path(f"source_first_out/regenerated/{ID}.json").read_text(encoding="utf-8"))
    old = [r for r in json.loads(Path(f"docs/data/{day}.json").read_text(encoding="utf-8"))
           if r["id"] == ID][0]
    page = (f"<!doctype html><html lang=ko><meta charset=utf-8>"
            f"<meta name=viewport content=\"width=device-width,initial-scale=1\">"
            f"<title>{E(ID)} 새 글 · 옛 글 나란히 보기</title><style>{STYLE}</style>"
            f"<header><h1>{E(ID)} — 왼쪽: 새 글(후) · 오른쪽: 옛 글(전)</h1>"
            f"<p>같은 소식입니다. 새 글은 원자료(논문·보도자료)를 근거로, 옛 글은 언론 기사 본문을 근거로 썼습니다.</p></header>"
            f"<div class=wrap><div class=\"col new\"><div class=colhead>후 — 새 양식</div>{render_new(ID, new)}</div>"
            f"<div class=\"col old\"><div class=colhead>전 — 옛 양식</div>{render_old(old)}</div></div></html>")
    out = Path(f"source_first_out/compare_{ID}.html")
    out.write_text(page, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2026-06-01-3")
