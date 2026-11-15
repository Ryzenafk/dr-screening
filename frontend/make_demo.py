"""Build the demo/ folder for DrishtiScreen from held-out test images.

It picks one photo per severity class from test_ids.csv (photos the models
were not trained on), saves a smaller JPEG copy of each, and writes demo.json
so the home page can show them as "Demo photos".

Example (Windows, run inside the backend virtual environment):
  python make_demo.py ^
    --ids "C:\\path\\to\\test_ids.csv" ^
    --images "C:\\Users\\Yash\\Downloads\\aptos2019-blindness-detection\\train_images" ^
    --out "D:\\Dr-screening\\frontend\\demo"
"""
import argparse
import csv
import json
import random
from pathlib import Path

from PIL import Image

CLASS_NAMES = ["No DR", "Mild", "Moderate", "Severe", "Proliferative"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ids", required=True, help="Path to test_ids.csv (columns: id_code, diagnosis)")
    parser.add_argument("--images", required=True, help="Folder with the original APTOS train_images")
    parser.add_argument("--out", required=True, help="Output folder, for example frontend/demo")
    parser.add_argument("--seed", type=int, default=7, help="Change this to get different photos")
    parser.add_argument("--max-side", type=int, default=1024, help="Longest side of the saved JPEG in pixels")
    args = parser.parse_args()

    images_dir, out_dir = Path(args.images), Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    by_label = {i: [] for i in range(len(CLASS_NAMES))}
    with open(args.ids, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            by_label[int(row["diagnosis"])].append(row["id_code"])

    rng = random.Random(args.seed)
    manifest = []
    for label, codes in by_label.items():
        if not codes:
            print(f"No test image for class {CLASS_NAMES[label]}, skipping")
            continue
        code = rng.choice(codes)
        source = images_dir / f"{code}.png"
        if not source.exists():
            print(f"Image not found: {source}, skipping")
            continue
        img = Image.open(source).convert("RGB")
        img.thumbnail((args.max_side, args.max_side))
        name = f"demo_{label}_{code}.jpg"
        img.save(out_dir / name, quality=90)
        manifest.append({"file": name, "label": label, "label_name": CLASS_NAMES[label]})
        print(f"Saved {name} ({CLASS_NAMES[label]})")

    with open(out_dir / "demo.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"Done: {len(manifest)} demo photos in {out_dir}")


if __name__ == "__main__":
    main()
