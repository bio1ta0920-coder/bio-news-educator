"""분야 다시 매긴 결과(source_first_out/retag/result_*.json)를 글에 적용한다 (2026-12-11)."""
import glob, json
from pathlib import Path
from curation import BIO_FIELDS

GEN = Path("source_first_out/regenerated")


def main():
    done, bad = [], []
    for p in sorted(glob.glob("source_first_out/retag/result_*.json")):
        for row in json.loads(Path(p).read_text(encoding="utf-8")):
            f = GEN / f"{row['id']}.json"
            if row["new"] not in BIO_FIELDS or not f.exists():
                bad.append(row); continue
            d = json.loads(f.read_text(encoding="utf-8"))
            d["bio_field_was"] = d.get("bio_field")
            d["bio_field"] = row["new"]
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            done.append(row)
    Path("source_first_out/retag/applied.json").write_text(
        json.dumps({"applied": done, "rejected": bad}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("분야 고친 글", len(done), "/ 못 받아들인 것", len(bad))


if __name__ == "__main__":
    main()
