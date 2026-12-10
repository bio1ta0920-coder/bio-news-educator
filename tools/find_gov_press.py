"""기사 제목으로 공공 보도자료를 찾아본다 (시험용).

    python tools/find_gov_press.py --n 30

왜: 뿌리를 못 찾은 526편 가운데 325편이 BioIN-뉴스인데, 상당수가 국내 연구기관 연구 소식이다.
기사에 논문 주소는 없어도 **기관·부처 보도자료**는 있을 법하다. 보도자료는 공공누리라 조건도 깨끗하다.
한글 제목으로 한글 보도자료를 찾는 일이라 인공지능 없이도 된다(영어 번역이 필요 없다).

어디를 찾나: 대한민국 정책브리핑(korea.kr) 보도자료 — 이미 '가' 등급으로 등록된 곳이고
여러 부처·기관의 보도자료가 한곳에 모여 있다.

짝이 맞는지는 **제목끼리 글자를 견줘** 본다(두 글자씩 끊어 겹치는 비율). 날짜도 가깝게 본다.
찾은 보도자료는 평소와 같은 공공누리 검사(`check_gov_press`)를 거친다.

결과: source_first_out/gov_retry.jsonl, gov_retry.md
"""
import argparse
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote, urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import source_first as sf  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

OUT = Path("source_first_out")
LIST = "https://www.korea.kr/briefing/pressReleaseList.do?srchWord="
# 제목에 흔해서 가려내는 데 도움이 안 되는 말
COMMON = set("""연구 개발 규명 발견 확인 성공 밝혀 밝혔다 국내 세계 최초 교수 박사 연구팀 연구진 기술
치료 환자 가능 새로운 처음 공동 국제 학술지 게재 논문 등 및 수 것 더 왜 어떻게 통해 위해 대한 관련""".split())
JOSA = ("으로써", "에서는", "에게서", "으로", "에서", "에게", "까지", "부터", "라며", "하며",
        "들의", "들이", "들을", "은", "는", "이", "가", "을", "를", "에", "의", "와", "과", "도", "만", "로")


def keywords(title: str, k: int = 3) -> list:
    """제목에서 찾기에 쓸 낱말을 고른다. 긴 말일수록 가려내는 힘이 세다."""
    words = []
    for w in re.split(r"[\s,·…‘’“”\"'()\[\]{}<>「」『』]+", title):
        w = re.sub(r"[^가-힣A-Za-z0-9]", "", w)
        for j in JOSA:                       # 끝에 붙은 조사를 떼어 본다
            if len(w) > len(j) + 1 and w.endswith(j):
                w = w[: -len(j)]
                break
        if len(w) >= 2 and w not in COMMON:
            words.append(w)
    return sorted(set(words), key=len, reverse=True)[:k]


def bigrams(text: str) -> set:
    t = re.sub(r"[^가-힣A-Za-z0-9]", "", text)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def similarity(a: str, b: str) -> float:
    """두 제목이 얼마나 닮았나 (0~1). 두 글자씩 끊어 겹치는 비율."""
    x, y = bigrams(a), bigrams(b)
    return len(x & y) / max(1, min(len(x), len(y)))


def search(words: list) -> list:
    """정책브리핑 보도자료에서 후보를 모은다."""
    if not words:
        return []
    out = []
    for q in (" ".join(words[:2]), words[0]):      # 두 낱말 → 안 되면 한 낱말
        try:
            r = sf._get(LIST + quote(q), "root", timeout=25)
            soup = BeautifulSoup(r.text, "lxml")
        except Exception:  # noqa: BLE001
            continue
        for a in soup.find_all("a", href=True):
            if "pressReleaseView" not in a["href"]:
                continue
            title = a.get_text(" ", strip=True)
            if title:
                out.append({"title": title, "url": urljoin("https://www.korea.kr/", a["href"])})
        if out:
            break
        time.sleep(0.5)
    return out[:30]


def main(n: int, pause: float, min_sim: float) -> None:
    rows = [json.loads(l) for l in open(OUT / "roots_944.jsonl", encoding="utf-8")]
    lost = [r for r in rows if r["kind"] == sf.KIND_CARD and "찾지 못함" in r["kind_reason"]
            and r["press_source"] in {"BioIN-뉴스", "한겨레과학"}]
    todo = lost[:: max(1, len(lost) // n)][:n]
    out = []
    for k, r in enumerate(todo, 1):
        kw = keywords(r["press_title"])
        best, bs = None, 0.0
        for c in search(kw):
            s = similarity(r["press_title"], c["title"])
            if s > bs:
                best, bs = c, s
        rec = {"id": r["id"], "source": r["press_source"], "press_title": r["press_title"],
               "keywords": kw, "best_title": (best or {}).get("title", ""),
               "best_url": (best or {}).get("url", ""), "sim": round(bs, 3)}
        if bs >= min_sim and rec["best_url"]:
            try:
                g = sf.check_gov_press(rec["best_url"])
                rec["rights_status"] = g["rights_status"]
                rec["has_text"] = bool(g.get("text"))
            except Exception as e:  # noqa: BLE001
                rec["rights_status"] = "오류: " + type(e).__name__
        out.append(rec)
        print(f"[{k}/{len(todo)}] {r['id']} 닮은 정도 {bs:.2f} {rec['best_title'][:30]}")
        time.sleep(pause)

    hit = [x for x in out if x["sim"] >= min_sim]
    usable = [x for x in hit if x.get("rights_status") == "verified" and x.get("has_text")]
    lines = ["# 기사 제목으로 공공 보도자료 찾기 — %d편 시험" % len(out), "",
             f"- 시험한 글: {len(out)}편", f"- 닮은 보도자료를 찾은 글(기준 {min_sim}): {len(hit)}편",
             f"- 그중 공공누리 확인되고 글까지 있는 것: {len(usable)}편", "",
             "닮은 정도는 제목을 두 글자씩 끊어 겹치는 비율이다. 짝이 맞는지는 아래 목록을 눈으로 봐야 한다.", ""]
    for x in sorted(out, key=lambda z: -z["sim"]):
        lines += [f"## {x['id']} (닮은 정도 {x['sim']})", f"- 기사: {x['press_title']}",
                  f"- 찾은 말: {', '.join(x['keywords']) or '—'}",
                  f"- 보도자료: {x['best_title'] or '—'}",
                  f"- 주소: {x['best_url'] or '—'} · 조건: {x.get('rights_status', '—')}", ""]
    (OUT / "gov_retry.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out), encoding="utf-8")
    (OUT / "gov_retry.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n닮은 것 찾음 {len(hit)}/{len(out)}편 · 조건까지 통과 {len(usable)}편 → {OUT / 'gov_retry.md'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--pause", type=float, default=0.8)
    ap.add_argument("--min-sim", type=float, default=0.35)
    a = ap.parse_args()
    main(a.n, a.pause, a.min_sim)
