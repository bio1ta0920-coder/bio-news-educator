"""글과 맞지 않는 「언론 보도」 링크를 뗀다 (2026-12-11).

까닭: 언론 기사 하나가 논문을 여러 편 가리킬 때 엉뚱한 논문이 뿌리로 붙었다.
글은 뿌리 논문을 보고 제대로 썼지만, 화면에 함께 붙는 언론 링크를 학생이 누르면
글과 다른 내용이 나온다. 그래서 어긋난 글에서는 링크만 뗀다.

지우지 않는다: `press` 칸을 `press_removed` 로 옮기고 까닭을 적어 둔다.
"""
import json
import re
import sys
from pathlib import Path

OUT = Path("source_first_out")
GEN = OUT / "regenerated"

# 다시 쓴 21편 — 뿌리를 바른 논문으로 바꿔 끼웠으니 언론 링크가 다시 맞는다
REROOTED = {
    "2026-06-05-2", "2026-06-19-2", "2026-07-21-4", "2026-07-25-2", "2026-08-01-3",
    "2026-08-04-2", "2026-08-24-5", "2026-08-30-4", "2026-09-17-5", "2026-09-22-1",
    "2026-10-19-5", "2026-11-04-4", "2026-11-09-2", "2026-11-13-2", "2026-11-14-1",
    "2026-11-14-5", "2026-11-15-3", "2026-11-15-4", "2026-12-03-2", "2026-12-04-4",
    "2026-12-08-3",
    # 2026-12-12 보탬 (살구쌤 결정): 언론 쪽 참고문헌 첫째가 원논문인데 이용 조건 때문에
    # 둘째(총설)가 뿌리로 붙어 있었다. 원논문(Metabolism 2025, miR-93)으로 바꿔 끼우고
    # 소재 글로 다시 썼으니 언론 링크가 다시 맞는다.
    "2026-12-03-5",
    # 2026-12-12 보탬: 네이처 쪽 오른쪽 '관련 논문' 칸이 참고문헌으로 잘못 긁혀
    # 엉뚱한 논문이 뿌리로 붙어 있던 글. 참고문헌 첫째(진짜 원논문)로 바꿔 끼웠으니
    # 언론 링크가 다시 맞는다. (PAIR-CHECK-20261212.md)
    "2026-10-10-3", "2026-11-02-3", "2026-10-29-5", "2026-11-27-5", "2026-12-07-5",
}

# 되살린 93편을 쓰면서 글 쓴 쪽이 새로 찾아낸 어긋남 (뿌리 검사 때는 안 걸렸던 것)
FOUND_WHILE_WRITING = {
    "2026-11-05-3": "언론은 뇌전증 유전자치료, 뿌리는 생쥐 간 혈우병 교정"
                     " (2026-12-12: 진짜 원논문은 NEJM 서신인데 초록이 없어 바꾸지 못함)",
    # 2026-12-12 보탬: 설명형 기사라 원논문이 아예 없다. 붙어 있던 뿌리도, 참고문헌 첫째도
    # 모두 배경 문헌이다. 글(2016년 세포 수 다시 세기)은 그 논문을 보고 바르게 썼으므로 두고,
    # 글과 상관없는 언론 링크만 뗀다. (PAIR-CHECK-20261212.md)
    "2026-11-21-1": "언론은 방귀 냄새 설명 기사, 뿌리는 2016년 몸속 세포·세균 수 세기",
    "2026-10-25-2": "언론은 혈액 조기진단, 뿌리는 호중구 총설",
    "2026-11-11-3": "언론은 치매 저항 유전자, 뿌리는 2025년 총설(새 발견 아님)",
    "2026-10-22-1": "언론은 크루즈선 집단감염, 뿌리는 구조생물학",
    "2026-10-20-1": "언론은 위험 유전자를 피한 사람, 뿌리는 APOE4 장벽 붕괴 기전 — 반쯤만 맞음",
    "2026-08-04-3": "언론 제목과 뿌리 주제가 다름(T세포 지질 살해)",
    "2026-07-31-1": "뿌리가 소식과 다름",
    "2026-06-10-3": "뿌리가 소식과 다름",
    "2026-06-22-5": "뿌리가 소식과 다름",
    "2026-11-06-4": "언론은 치료 성과, 뿌리는 독일 학회 합의 지침 — 결이 어긋남",
}


def audit_ids():
    """검사 표에서 어긋남·의심으로 가려낸 번호를 읽어 온다."""
    text = (OUT / "root_mismatch_audit.md").read_text(encoding="utf-8")
    out = {}
    for line in text.splitlines():
        m = re.match(r"\|\s*(20\d\d-\d\d-\d\d-\d)\s*\|\s*(맞음|의심|어긋남)\s*\|", line)
        if m and m.group(2) != "맞음":
            out[m.group(1)] = m.group(2)
    return out


def main():
    verdict = audit_ids()
    todo = {}
    for i, v in verdict.items():
        if i in REROOTED:
            continue                      # 뿌리를 고쳐 끼웠으니 링크가 맞는다
        todo[i] = "뿌리 검사에서 '%s'으로 가려낸 글" % v
    for i, why in FOUND_WHILE_WRITING.items():
        todo[i] = why

    done, missing, nopress = [], [], []
    for i, why in sorted(todo.items()):
        p = GEN / f"{i}.json"
        if not p.exists():
            missing.append(i)
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if not d.get("press"):
            nopress.append(i)
            continue
        d["press_removed"] = dict(d.pop("press"), removed_on="2026-12-11", reason=why)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        done.append(i)

    (OUT / "press_links_removed.json").write_text(
        json.dumps({"removed": {i: todo[i] for i in done},
                    "이미 없음": nopress, "글이 없음": missing},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("링크 뗀 글", len(done), "/ 이미 없던 글", len(nopress), "/ 글 파일 없음", len(missing))
    if missing:
        print("  글 없음:", ", ".join(missing))


if __name__ == "__main__":
    main()
