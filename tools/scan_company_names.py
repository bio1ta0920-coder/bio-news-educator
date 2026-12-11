"""글에 나온 회사·기관 이름이 원자료에 실제로 적혀 있는지 전수로 훑는다 (2026-12-11).

까닭: 먼저 쓴 100여 편에는 모델이 알고 있던 회사 이름이 섞여 있을 수 있다.
원자료(본문·초록·연구비·감사의 말)에 그 이름이 없으면, 글이 그것을 '자료에 적힌 것'처럼
읽히게 두면 안 된다. 공개 전에 한 번 전수로 훑어 두는 것이 안전하다.

공공기관(식약처·질병관리청 같은 곳)은 "어디서 확인하면 되는지" 안내로 쓰는 것이 지침이라
따로 센다. 학술지 이름과 대학 이름도 가려 둔다.
"""
import json
import re
from pathlib import Path

OUT = Path("source_first_out")
GEN = OUT / "regenerated"
CACHE = OUT / "cache" / "roots"

PUBLIC = ("식품의약품안전처", "질병관리청", "보건복지부", "과학기술정보통신부", "한국연구재단",
          "국립암센터", "건강보험심사평가원", "국민건강보험공단", "한국보건산업진흥원", "NTIS",
          "국가신약개발사업", "기초과학연구원", "한국생명공학연구원", "한국화학연구원",
          "국립보건연구원", "국가임상시험지원재단", "미국 식품의약국", "미국 국립보건원",
          "국립수산과학원", "한국해양과학기술원", "중앙치매센터", "한국뇌연구원", "국가유산청",
          "한국지질자원연구원", "국제동물명명위원회", "미국 국립의학도서관", "질병청",
          "한국기초과학지원연구원", "유럽의약품청", "세계보건기구", "농림축산식품부", "환경부")
ROLE_WORDS = ("기업", "업체", "회사", "기관", "병원", "대학", "연구소", "연구원", "학회", "센터")


# 공공·학계·공개 자료 쪽은 "어디서 확인하면 되는지" 안내로 쓰는 것이 지침이라 위험하지 않다.
PUBLIC_WORDS = ("국립", "국가", "공단", "진흥원", "연구재단", "위원회", "학회", "대학", "병원",
                "연구원", "연구소", "과학관", "진흥청", "식품의약국", "보건원", "암연구소",
                "ClinicalTrials", "PMC", "펍메드", "오픈알렉스", "Crossref", "NTIS", "WHO",
                "세계보건기구", "의약품청", "안전처", "복지부", "정보통신부", "관리청", "생태원",
                "자원관", "암센터", "심사평가원", "지원재단", "정보센터", "표준원", "기상청",
                "해양수산부", "농림축산", "환경부", "통계청", "특허청", "교육부")


def is_public(name: str) -> bool:
    flat = name.replace(" ", "")
    return any(w.replace(" ", "") in flat for w in PUBLIC + PUBLIC_WORDS)


def role_name(name: str) -> bool:
    """'위탁생산 기업'처럼 자리 이름인지."""
    return any(name.rstrip().endswith(w) for w in ROLE_WORDS) and " " in name.strip()


def main():
    rows = {json.loads(l)["id"]: json.loads(l)
            for l in (OUT / "roots_944.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    flagged, counts = [], {}
    for p in sorted(GEN.glob("*.json")):
        if p.name.endswith(".draft.json"):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("kind") not in ("풀이 글", "소재 글", "산업 소식"):
            continue
        rid = d["id"]
        names = list((d.get("industry_map") or {}).get("organizations") or [])
        names += list((d.get("tags") or {}).get("orgs") or [])
        if not names:
            continue
        rp = CACHE / f"{rid}.json"
        root = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
        hay = " ".join(str(root.get(k, "")) for k in ("text", "abstract", "title", "journal", "publisher"))
        hay += " " + " ".join(root.get("authors") or []) + " " + json.dumps(root.get("record") or {}, ensure_ascii=False)
        hay = hay.replace(" ", "")   # 띄어쓰기가 달라도 찾히게
        bad = []
        for n in dict.fromkeys(names):
            n = str(n).strip()
            if not n or role_name(n) or is_public(n):
                continue
            # 괄호 안 영문 약어를 떼고, 한국어·영문 어느 쪽으로든 원자료에 있나
            plain = re.sub(r"\([^)]*\)", "", n).strip()
            eng = re.findall(r"[A-Za-z][A-Za-z0-9&.\- ]{2,}", n)
            found = plain and plain.replace(" ", "") in hay
            found = found or any(e.strip() and e.strip().replace(" ", "").lower() in hay.lower() for e in eng)
            if not found:
                bad.append(n)
                counts[n] = counts.get(n, 0) + 1
        if bad:
            flagged.append({"id": rid, "kind": d.get("kind"), "names": bad,
                            "has_root_text": bool(root.get("text"))})
    (OUT / "company_name_scan.json").write_text(json.dumps(
        {"안내": "원자료에서 이름을 찾지 못한 것만 모았다. 공공기관·자리 이름은 뺐다. "
                 "널리 알려진 일반 지식으로 쓴 것일 수 있으니 글을 보고 가린다.",
         "글": flagged, "이름별 횟수": dict(sorted(counts.items(), key=lambda kv: -kv[1]))},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"이름이 원자료에 없는 글 {len(flagged)}편 · 서로 다른 이름 {len(counts)}개")
    for n, c in sorted(counts.items(), key=lambda kv: -kv[1])[:15]:
        print(f"  {c:3} {n}")


if __name__ == "__main__":
    main()
