"""industry/terms_*.json 을 하나로 합친다 (2026-12-11)."""
import glob, json, collections
from pathlib import Path

OUT = Path("source_first_out")


def main():
    all_terms, dup = {}, 0
    for p in sorted(glob.glob("source_first_out/industry/terms_*.json")):
        for k, v in json.loads(Path(p).read_text(encoding="utf-8")).items():
            if k in all_terms:
                dup += 1
            all_terms[k] = v
    (OUT / "industry_terms.json").write_text(json.dumps(all_terms, ensure_ascii=False, indent=1), encoding="utf-8")
    c = collections.Counter(v.get("type", "?") for v in all_terms.values())
    s = collections.Counter(v.get("sure", "?") for v in all_terms.values())
    print("합친 소식", len(all_terms), "(겹친 번호", dup, ")")
    print("  종류:", dict(c.most_common()))
    print("  확신:", dict(s.most_common()))


if __name__ == "__main__":
    main()
