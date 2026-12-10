import html, json, sys
from pathlib import Path

E = html.escape
ID = sys.argv[1] if len(sys.argv) > 1 else "2026-06-01-3"
DAY = ID.rsplit("-", 1)[0]

new = json.loads(Path(f"source_first_out/regenerated/{ID}.json").read_text(encoding="utf-8"))
old = [r for r in json.loads(Path(f"docs/data/{DAY}.json").read_text(encoding="utf-8")) if r["id"] == ID][0]


def block(label, body):
    return f"<h4>{E(label)}</h4>{body}" if body else ""


def p(text):
    return f"<p>{E(str(text))}</p>" if text else ""


def ul(items):
    if items is None:
        return ""
    if isinstance(items, str):          # 문장 하나로 온 칸은 목록으로 쪼개지 않는다
        return p(items)
    items = [x for x in items if x]
    return "<ul>" + "".join(f"<li>{E(str(x))}</li>" for x in items) + "</ul>" if items else ""


def pre(text):
    return f"<pre>{E(str(text))}</pre>" if text else ""


# ---------- 새 글 ----------
qs = ""
for q, d, a in zip(new.get("inquiry_questions", []), new.get("question_design", []), new.get("inquiry_answers", [])):
    qs += (f"<li><b>{E(q)}</b>"
           f"<div class=why>왜 좋은 질문? {E(d.get('why_good',''))}</div>"
           f"<div class=weak>흔한 덜 좋은 질문: {E(d.get('weak_version',''))}</div>"
           f"<div class=ans>길잡이: {E(str(a)[:400])}</div></li>")
fc = new.get("fact_check") or {}
att = new.get("attribution") or {}
ach = new.get("achievement_standards") or {}
eth = new.get("ethical_issues") or {}
chk = new.get("student_checklist") or {}
newhtml = (
    f"<p class=meta><span class=tag>{E(new.get('kind',''))}</span> {E(ID)} · {E(new.get('bio_field',''))}</p>"
    f"<h2>{E(new.get('title',''))}</h2>"
    f"<p class=lead>{E(new.get('what_happened',''))}</p>"
    f"<p class=why2><b>왜 눈여겨볼까</b> {E(new.get('why_it_matters',''))}</p>"
    + block("원자료", f"<p class=src>{E(att.get('journal_or_publisher',''))} 「{E(att.get('title',''))}」"
                      f"<br>저자: {E(', '.join((att.get('authors') or [])[:6]))}"
                      f"<br>발표: {E(str(att.get('published','')))} · <a href='{E(att.get('url',''))}'>원자료 읽으러 가기</a>"
                      f"<br>이용 조건: {E(att.get('license',''))}"
                      f"<br>근거: {E(ev if isinstance(ev := att.get('rights_evidence',''), str) else ' / '.join(map(str, ev)))}"
                      f"<br>{E(att.get('notice',''))}</p>")
    + block("사실 확인 (근거를 밝힌 것)", ul(fc.get("verified_claims", [])))
    + block("확실하지 않은 것", ul(fc.get("uncertain_claims", [])))
    + block("원문에서 확인할 점", ul(fc.get("requires_verification", [])))
    + block("교과 연결", p(ach.get("primary_subject", "")) + ul(ach.get("standards", [])))
    + block("핵심 개념", "<ul>" + "".join(f"<li><b>{E(k.get('term',''))}</b> — {E(k.get('definition',''))}</li>"
                                          for k in new.get("key_concepts", [])) + "</ul>")
    + block("탐구 질문", f"<ol class=q>{qs}</ol>")
    + block("윤리 쟁점", p(eth.get("main_issue", "")) + ul(f"[{v.get('stance','')}] {v.get('reasoning','')}"
                                                          for v in eth.get("perspectives", []))
            + p("토론 질문: " + str(eth.get("discussion_question", ""))))
    + block("진로", p(str(new.get("career_exploration", ""))[:900]))
    + block("더 공부할 것", p(str(new.get("related_study_topics", ""))[:900]))
    + block("학생부 쓰기 팁", p(str(new.get("student_record_tip", ""))[:900]))
    + block("개념 지도", pre(new.get("concept_map", "")))
    + block("선생님께", p(str(new.get("teacher_note", ""))[:900]))
    + block("확인 목록", ul(chk.get("key_points", [])) + ul(chk.get("common_misconceptions", [])))
)

# ---------- 옛 글 ----------
ofc = old.get("fact_check") or {}
ocur = old.get("curriculum") or {}
oeth = old.get("ethics") or {}
oind = old.get("industry") or {}
ocar = old.get("career") or {}
ochk = old.get("checklist") or {}
oldhtml = (
    f"<p class=meta><span class=tag2>옛 글</span> {E(old.get('bio_field',''))} · {E(old.get('source',''))}</p>"
    f"<h2>{E(old.get('title',''))}</h2>"
    f"<p class=src>기사: <a href='{E(old.get('url',''))}'>{E(old.get('url',''))}</a></p>"
    + block("요약 (article_summary)", p(old.get("summary", "")))
    + block("사실 확인", ul(ofc.get("verified", [])) + ul(ofc.get("uncertain", [])))
    + block("교과 연결", p(ocur.get("primary_subject", "")) + ul(ocur.get("standards", [])))
    + block("핵심 개념", "<ul>" + "".join(f"<li><b>{E(k.get('term',''))}</b> — {E(k.get('definition',''))}</li>"
                                          for k in old.get("key_concepts", [])) + "</ul>")
    + block("탐구 질문", ul(old.get("inquiry_questions", [])))
    + block("윤리 쟁점", p(oeth.get("main_issue", "")) + ul(f"[{v.get('stance','')}] {v.get('reasoning','')}"
                                                           for v in oeth.get("perspectives", []))
            + p(oeth.get("discussion_question", "")))
    + block("산업 연결", p(str(oind.get("overview", ""))[:900]))
    + block("진로", ul(f"{j.get('job','')} — {j.get('description','')}" for j in ocar.get("jobs", [])))
    + block("앞으로 전망", p(str(old.get("future_prospects", ""))[:900]))
    + block("역사 이야기", p(str(old.get("historical_story", ""))[:900]))
    + block("더 공부할 것", p(str(old.get("related_study_topics", ""))[:900]))
    + block("학생부 쓰기 팁", p(str((old.get("student_record_tip") or {}).get("angle", ""))[:900]))
    + block("개념 지도", pre(old.get("concept_map", "")))
    + block("선생님께", p(str(old.get("teacher_note", ""))[:900]))
    + block("확인 목록", ul(ochk.get("key_points", [])))
)

page = f"""<!doctype html><html lang=ko><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>{E(ID)} 새 글 · 옛 글 나란히 보기</title>
<style>
*{{box-sizing:border-box}}
body{{font-family:-apple-system,'Apple SD Gothic Neo',sans-serif;margin:0;background:#f3f3ef;color:#222;line-height:1.65}}
header{{padding:10px 16px;background:#fff;border-bottom:1px solid #ddd;position:sticky;top:0;z-index:5}}
header h1{{margin:0;font-size:1.05em}} header p{{margin:2px 0 0;font-size:.85em;color:#777}}
.wrap{{display:flex;gap:10px;padding:10px;align-items:flex-start}}
.col{{flex:1 1 0;min-width:0;border-radius:10px;padding:12px;overflow-wrap:break-word;font-size:.92em}}
.new{{background:#fff;border:2px solid #9ccc9c}}
.old{{background:#ececec;border:2px solid #ccc;color:#555}}
.colhead{{position:sticky;top:0;font-weight:700;font-size:.9em;margin:-6px 0 8px}}
h2{{font-size:1.3em;margin:.3em 0}}
h4{{margin:1.2em 0 .2em;font-size:.95em;color:#2e7d32;border-top:1px dashed #ccc;padding-top:.6em}}
.old h4{{color:#777}}
.lead{{font-size:1.02em}}
.why2{{background:#fff8e1;padding:10px;border-radius:8px}}
.meta{{color:#777;font-size:.85em;margin:0}}
.tag{{background:#2e7d32;color:#fff;padding:2px 8px;border-radius:8px;font-size:.85em}}
.tag2{{background:#888;color:#fff;padding:2px 8px;border-radius:8px;font-size:.85em}}
.src{{font-size:.85em;color:#666}}
ul,ol{{padding-left:1.2em;margin:.3em 0}} li{{margin:.25em 0}}
.q>li{{margin:.9em 0}} .why{{color:#2e7d32;font-size:.9em}} .weak{{color:#999;text-decoration:line-through;font-size:.9em}}
.ans{{color:#666;font-size:.88em}}
pre{{white-space:pre-wrap;background:#fafafa;padding:8px;border-radius:6px;font-size:.85em;font-family:inherit}}
.old pre{{background:#e3e3e3}}
</style>
<header><h1>{E(ID)} — 왼쪽: 새 글(후) · 오른쪽: 옛 글(전)</h1>
<p>같은 소식입니다. 새 글은 원자료(논문·보도자료)를 근거로, 옛 글은 언론 기사 본문을 근거로 썼습니다.</p></header>
<div class=wrap>
<div class="col new"><div class=colhead>후 — 새 양식</div>{newhtml}</div>
<div class="col old"><div class=colhead>전 — 옛 양식</div>{oldhtml}</div>
</div></html>"""

out = Path(f"source_first_out/compare_{ID}.html")
out.write_text(page, encoding="utf-8")
print(out)
