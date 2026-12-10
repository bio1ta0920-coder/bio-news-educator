"""글로 적힌 개념 지도를 그림(SVG)으로 그린다.

`concept_map` 칸은 이런 꼴이다.

    자가항체 → 관절 통증 → 류마티스 관절염
    T 림프구 활성화 ← 두 번째 신호 ← 아바타셉트

줄마다 → ← ↔ 로 이어진 하나의 흐름이다. 그 흐름을 상자와 화살표로 그린다.
그림은 우리가 직접 그리는 것이라 남의 사진·그림을 쓰지 않는다.

    from tools.concept_map_svg import to_svg
    svg = to_svg(글["concept_map"])
"""
import html
import re

E = html.escape
ARROW = "→←↔↑↓⟶⇄"
SPLIT = re.compile(f"([{ARROW}])")

FS = 15           # 글자 크기
PAD = 10          # 상자 안쪽 여백
LH = 21           # 상자 안 줄 간격
GAP = 8           # 상자와 화살표 사이
AR = 26           # 화살표 자리 너비
MAXW = 760        # 줄을 넘기는 기준 너비
BOXMAX = 15.5     # 상자 한 줄에 들어갈 글자 수(한글 기준)
ROWGAP = 16       # 줄과 줄 사이


def _w(s: str, fs: float = FS) -> float:
    """글자 너비를 어림한다(한글은 넓고 영문·숫자는 좁다)."""
    t = 0.0
    for ch in s:
        if ch == " ":
            t += 0.32
        elif ord(ch) > 0x2000:   # 한글·한자·기호
            t += 1.0
        else:
            t += 0.55
    return t * fs


def _wrap(text: str, limit: float = BOXMAX * FS) -> list:
    """상자 안에서 줄을 나눈다. 띄어쓰기 자리를 먼저 쓰고, 없으면 글자에서 자른다."""
    words, lines, cur = text.split(" "), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if _w(trial) <= limit or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    out = []
    for line in lines:
        while _w(line) > limit:
            n = len(line)
            while n > 1 and _w(line[:n]) > limit:
                n -= 1
            out.append(line[:n])
            line = line[n:]
        out.append(line)
    return out[:3] or [""]


def to_svg(concept_map: str, title: str = "") -> str:
    rows = [r.strip() for r in (concept_map or "").split("\n") if r.strip()]
    if not rows:
        return ""

    # 여러 줄에 거듭 나오는 개념은 같은 것이므로 같은 색으로 칠한다.
    seen = {}
    for n, row in enumerate(rows):
        for piece in SPLIT.split(row):
            piece = piece.strip()
            if piece and piece not in ARROW:
                seen.setdefault(piece, set()).add(n)
    repeated = {k for k, v in seen.items() if len(v) > 1}

    parts, y, maxx = [], 12, 0.0
    for row in rows:
        items = [p.strip() for p in SPLIT.split(row) if p.strip()]
        x, line_h, pending = 0, 0, ""
        for item in items:
            if item in ARROW:
                pending = item
                continue
            lines = _wrap(item)
            bw = max(_w(l) for l in lines) + PAD * 2
            bh = len(lines) * LH + PAD * 2 - 4
            need = (AR if pending else 0) + bw
            if x and x + need > MAXW:          # 자리가 모자라면 아랫줄로 넘긴다
                y += line_h + 10
                x, line_h = 0, 0
            if pending:
                parts.append(f'<text x="{x + AR/2:.0f}" y="{y + 26}" class="ar">{E(pending)}</text>')
                x += AR
                pending = ""
            cls = "box rep" if item in repeated else "box"
            parts.append(f'<rect x="{x:.0f}" y="{y}" rx="9" width="{bw:.0f}" height="{bh:.0f}" class="{cls}"/>')
            for k, l in enumerate(lines):
                parts.append(f'<text x="{x + bw/2:.0f}" y="{y + PAD + LH*k + 14}" class="t">{E(l)}</text>')
            x += bw + GAP
            maxx = max(maxx, x - GAP)
            line_h = max(line_h, bh)
        y += line_h + ROWGAP

    h, w = y + 4, max(360.0, maxx + 2)
    cap = f'<title>{E(title)} 개념 지도</title>' if title else ""
    return (f'<div class="cmwrap"><svg viewBox="0 0 {w:.0f} {h:.0f}" '
            f'style="min-width:{w:.0f}px;width:100%;height:auto" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="개념 지도">{cap}'
            f'<style>'
            f'.box{{fill:#fff;stroke:#bcd3bc;stroke-width:1.5}}'
            f'.rep{{fill:#eef5ee;stroke:#79a979}}'
            f'.t{{font:{FS}px -apple-system,"Apple SD Gothic Neo",sans-serif;fill:#223;text-anchor:middle}}'
            f'.ar{{font:19px sans-serif;fill:#6b926b;text-anchor:middle}}'
            f'</style>{"".join(parts)}</svg></div>')
