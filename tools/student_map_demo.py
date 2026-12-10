"""학생의 개념 지도가 한 개부터 자라는 모습을 보여 주는 맛보기 그림.

    python tools/student_map_demo.py
    → source_first_out/student_map_demo.html

한 학생이 글을 하나씩 '좋아요' 누른다고 보고, 누를 때마다 지도를 다시 그린다.
점 = 그 글의 꼬리표(개념·분야·직업), 선 = 같은 글 안에서 함께 나온 것들.
다시 나온 꼬리표는 점이 커지고 숫자(·2, ·3)가 붙는다 — 그 학생의 관심 축이 된다.
두 글에 같은 꼬리표가 있으면 점 하나로 합쳐지고, 거기서 글과 글이 이어진다.

진짜 화면은 사이트 세션이 만든다. 이것은 "꼬리표만으로 이만큼 그려진다"를 보이는 맛보기다.
"""
import html
import json
import math
from pathlib import Path

E = html.escape
W, H = 560, 430   # 점이 늘면 draw()에서 키운다
CX, CY = W / 2, H / 2 + 6

# 한 학생이 이 차례로 눌렀다고 본다 (면역 쪽에서 시작해 유전·치료 쪽으로 번지는 학생)
LIKES = ["2026-06-01-3", "2026-12-03-3", "2026-08-14-1", "2026-06-09-3", "2026-12-01-1", "2026-11-03-4"]


def tags_of(art):
    t = art.get("tags") or {}
    out = [("개념", c) for c in t.get("concepts", [])]
    if t.get("field"):
        out.append(("분야", t["field"]))
    out += [("직업", j) for j in t.get("jobs", [])[:3]]
    return out


def layout(nodes):
    """처음 나온 차례대로 나선으로 놓는다 — 먼저 안은 것이 가운데에 남는다."""
    pos = {}
    for n, key in enumerate(nodes):
        if n == 0:
            pos[key] = (CX, CY)
            continue
        per = 8
        ring = int((n - 1) // per) + 1
        idx = (n - 1) % per
        r = 78 + ring * 70
        ang = (idx / per) * 2 * math.pi + ring * 0.55
        pos[key] = (CX + r * math.cos(ang), CY + r * math.sin(ang) * 0.78)
    return pos


def draw(step_arts, order):
    seen, edges, owner = [], set(), {}
    for art in step_arts:
        keys = [f"{kind}:{name}" for kind, name in tags_of(art)]
        for k in keys:
            if k not in seen:
                seen.append(k)
            owner.setdefault(k, set()).add(art["id"])
        hub = next((k for k in keys if k.startswith("분야:")), keys[0])
        for k in keys:                      # 분야를 가운데 두고 별 모양으로 잇는다
            if k != hub:
                edges.add(tuple(sorted((hub, k))))
    pos = layout([k for k in order if k in seen] + [k for k in seen if k not in order])
    order[:] = list(pos)

    out, box = [], [CX, CY, CX, CY]   # 그림 테두리를 점에 맞춘다
    for a, b in sorted(edges):
        (x1, y1), (x2, y2) = pos[a], pos[b]
        shared = len(owner[a] & owner[b]) > 1
        out.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
                   f'class="{"ln sh" if shared else "ln"}"/>')
    for k in seen:
        kind, name = k.split(":", 1)
        x, y = pos[k]
        cnt = len(owner[k])                 # 몇 편에서 나온 꼬리표인가
        many = cnt > 1
        f = min(1.0 + 0.22 * (cnt - 1), 1.9)  # 다시 나올수록 점이 커진다
        cls = {"개념": "c", "분야": "f", "직업": "j"}[kind] + (" many" if many else "")
        fs, h = 12 * f, 24 * f
        w = max(34.0 * f, len(name) * 10.2 * f + 14 * f)
        out.append(f'<rect x="{x - w/2:.0f}" y="{y - h/2:.0f}" rx="{h/2:.0f}" width="{w:.0f}" '
                   f'height="{h:.0f}" class="{cls}"/>')
        out.append(f'<text x="{x:.0f}" y="{y + fs*0.35:.0f}" class="t{" tm" if many else ""}" '
                   f'style="font-size:{fs:.1f}px">{E(name)}{"" if cnt < 2 else f" ·{cnt}"}</text>')
        box = [min(box[0], x - w/2), min(box[1], y - h/2 - 2), max(box[2], x + w/2), max(box[3], y + h/2 + 2)]
    m = 10
    vb = f"{box[0]-m:.0f} {box[1]-m:.0f} {box[2]-box[0]+2*m:.0f} {box[3]-box[1]+2*m:.0f}"
    return "".join(out), len(seen), sum(1 for k in seen if len(owner[k]) > 1), vb


def main():
    gen = Path("source_first_out/regenerated")
    arts = []
    for i in LIKES:
        d = json.loads((gen / f"{i}.json").read_text(encoding="utf-8"))
        d["id"] = i
        arts.append(d)

    order, cards = [], []
    for n in range(1, len(arts) + 1):
        body, nodes, shared, vb = draw(arts[:n], order)
        titles = "".join(f"<li>{E(a['title'])}</li>" for a in arts[:n])
        note = (f"글 한 편으로 점 {nodes}개. 아직 이어 줄 다른 글이 없다." if n == 1 else
                f"점 {nodes}개 · 그 가운데 {shared}개는 두 편 이상에 나온 것이라 글과 글을 잇는다."
                if shared else f"점 {nodes}개. 아직 겹치는 것이 없어 떨어져 있다.")
        cards.append(
            f'<section><h2>{n}번째 글을 눌렀을 때</h2><p class=note>{E(note)}</p>'
            f'<svg viewBox="{vb}" width="100%" xmlns="http://www.w3.org/2000/svg">{body}</svg>'
            f'<details><summary>누른 글 {n}편</summary><ol>{titles}</ol></details></section>')

    page = f"""<!doctype html><html lang=ko><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>학생의 개념 지도가 자라는 모습 (맛보기)</title>
<style>
body{{font-family:-apple-system,'Apple SD Gothic Neo',sans-serif;background:#f3f3ef;color:#222;margin:0;padding:14px;max-width:1200px;margin:0 auto;line-height:1.6}}
h1{{font-size:1.15em}} h2{{font-size:.95em;margin:.2em 0}}
.wrap{{display:flex;flex-wrap:wrap;gap:12px}}
section{{background:#fff;border-radius:12px;padding:12px;flex:1 1 340px}}
.note{{font-size:.85em;color:#666;margin:.2em 0 .4em}}
.ln{{stroke:#dcdcd4;stroke-width:1.2}} .sh{{stroke:#86b886;stroke-width:2}}
.c{{fill:#fff;stroke:#bcd3bc;stroke-width:1.5}} .f{{fill:#2e7d32;stroke:#2e7d32}} .j{{fill:#f3f0e4;stroke:#d8cfa8}}
.many{{fill:#dff0df;stroke:#4f9b4f;stroke-width:2}}
.t{{font:12px -apple-system,'Apple SD Gothic Neo',sans-serif;fill:#333;text-anchor:middle}}
.tm{{font-weight:700;fill:#1b5e20}}
.f+.t{{fill:#fff}}
details{{font-size:.82em;color:#777}} summary{{cursor:pointer}} ol{{margin:.3em 0;padding-left:1.2em}}
</style>
<h1>학생의 개념 지도가 자라는 모습 — 맛보기</h1>
<p class=note>한 학생이 왼쪽 위부터 차례로 글에 '좋아요'를 눌렀다고 본 것입니다. 점은 그 글에 붙은 꼬리표(개념·분야·직업),
초록으로 진해지고 커진 점은 <b>여러 편에서 다시 만난 것</b>이고, 옆 숫자가 몇 편에 나왔는지입니다. 굵은 초록 선이 글과 글을 잇는 자리입니다.
실제 화면은 사이트 쪽에서 만들고, 이것은 꼬리표만으로 이만큼 그려진다는 것을 보이는 맛보기입니다.</p>
<div class=wrap>{''.join(cards)}</div></html>"""
    out = Path("source_first_out/student_map_demo.html")
    out.write_text(page, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
