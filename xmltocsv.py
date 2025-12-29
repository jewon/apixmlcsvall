import csv
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any
import yaml
import sys


def load_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fp:
        return yaml.safe_load(fp)


def xml_items_to_csv(
    xml_path: Path,
    csv_path: Path,
    items_path: str,
    encoding: str,
):
    tree = ET.parse(xml_path)
    root = tree.getroot()

    items = root.findall(items_path)
    if not items:
        raise ValueError(f"XML 경로 '{items_path}' 에 item이 없습니다")

    fieldnames = [child.tag for child in items[0]]

    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with open(csv_path, "w", newline="", encoding=encoding) as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for item in items:
            row = {
                child.tag: (child.text.strip() if child.text else "")
                for child in item
            }
            writer.writerow(row)

def merge_csv_files(csv_files, merged_csv_path, encoding):
    merged_csv_path.parent.mkdir(parents=True, exist_ok=True)

    header_written = False

    with open(merged_csv_path, "w", newline="", encoding=encoding) as fout:
        writer = None

        for csv_file in csv_files:
            with open(csv_file, "r", encoding=encoding) as fin:
                reader = csv.DictReader(fin)

                if not header_written:
                    writer = csv.DictWriter(fout, fieldnames=reader.fieldnames)
                    writer.writeheader()
                    header_written = True

                for row in reader:
                    writer.writerow(row)

    print(f"[OK] CSV 병합 완료 → {merged_csv_path}")

def main():
    import sys

    config_path = sys.argv[1] if len(sys.argv) > 1 else "config.yml"
    cfg = load_config(config_path)

    xml_dir = Path(cfg["paths"]["xml_dir"])
    csv_dir = Path(cfg["paths"]["csv_dir"])
    merged_csv_path = Path(cfg["paths"]["merged_csv"])

    items_path = cfg["xml"].get("items_path", "body/items/item")
    encoding = cfg["csv"].get("encoding", "utf-8-sig")

    if not xml_dir.exists():
        raise FileNotFoundError(f"XML 디렉터리 없음: {xml_dir}")

    csv_dir.mkdir(parents=True, exist_ok=True)

    generated_csv_files = []

    # 1. XML → CSV
    for xml_file in sorted(xml_dir.glob("*.xml")):
        csv_file = csv_dir / f"{xml_file.stem}.csv"

        try:
            xml_items_to_csv(
                xml_path=xml_file,
                csv_path=csv_file,
                items_path=items_path,
                encoding=encoding,
            )
            generated_csv_files.append(csv_file)
            print(f"[OK] {xml_file.name} → {csv_file.name}")

        except Exception as e:
            print(f"[ERROR] {xml_file.name}: {e}")

    # 2. CSV 병합
    if generated_csv_files:
        merge_csv_files(
            csv_files=generated_csv_files,
            merged_csv_path=merged_csv_path,
            encoding=encoding,
        )
    else:
        print("[WARN] 병합할 CSV 파일이 없습니다.")

if __name__ == "__main__":
    main()