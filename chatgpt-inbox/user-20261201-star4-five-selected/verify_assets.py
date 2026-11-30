"""Validate this art delivery's files and cross references. Requires Pillow."""
from pathlib import Path
import csv
import hashlib
import json
import re
from collections import Counter

from PIL import Image

ROOT = Path(__file__).resolve().parent
manifest = json.loads((ROOT / "asset_manifest.json").read_text(encoding="utf-8"))
images = manifest["production_images"]
references = manifest["adopted_references"]
history = manifest["superseded_images"]
assert len(images) == 50
assert len(references) == 5
assert len(history) == 6
assert Counter(x["source_code"] for x in images) == dict.fromkeys(manifest["selection"], 10)
assert Counter(x["kind"] for x in images) == dict.fromkeys(
    ["hi3d_main", "hi3d_front", "hi3d_back", "hi3d_left", "hi3d_right", "setting", "armor", "weapons_a", "weapons_b", "weapons_c"], 5
)
all_records = images + references + history
assert len({x["file"] for x in all_records}) == len(all_records)
assert len({x["sha256"] for x in images}) == len(images), "Duplicate production images"
for record in all_records:
    path = ROOT / record["file"]
    assert path.is_file(), record["file"]
    assert path.stat().st_size == record["bytes"] > 0, record["file"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"], record["file"]
    with Image.open(path) as im:
        assert im.format == "PNG", record["file"]
        im.verify()
    with Image.open(path) as im:
        assert list(im.size) == [record["width"], record["height"]], record["file"]
        assert im.width >= 1024 and im.height >= 1024, record["file"]
assert {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.png")} == {r["file"] for r in all_records}
with (ROOT / "design/equipment_catalog.csv").open(encoding="utf-8-sig", newline="") as f:
    equipment = list(csv.DictReader(f))
assert len(equipment) == 80
assert len({r["proposal_id"] for r in equipment}) == 80
for code in manifest["selection"]:
    rows = [r for r in equipment if r["source_code"] == code]
    assert Counter(r["item_kind"] for r in rows) == {"weapon": 11, "armor": 5}, code
    assert len({r["family_or_slot"] for r in rows}) == 16, code
for row in equipment:
    assert (ROOT / row["image_path"]).is_file(), row["image_path"]
    assert row["image_path"] in {x["file"] for x in images}, row["image_path"]
with (ROOT / "design/model_dimensions.csv").open(encoding="utf-8-sig", newline="") as f:
    dimensions = list(csv.DictReader(f))
assert len(dimensions) == 5
prompts = json.loads((ROOT / "generation_prompts.json").read_text(encoding="utf-8"))["attempts"]
for job in prompts:
    for reference in job["reference_files"]:
        assert (ROOT / reference).is_file(), reference
    if job["file"]:
        assert (ROOT / job["file"]).is_file(), job["file"]
links_checked = 0
for doc in ROOT.rglob("*.md"):
    for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
        if "://" in target or target.startswith("#"):
            continue
        target = target.split("#", 1)[0]
        assert (doc.parent / target).resolve().exists(), f"{doc.name}: {target}"
        links_checked += 1
report = {
    "status": "passed", "production_images": len(images), "adopted_references": len(references),
    "superseded_images": len(history), "total_pngs": len(all_records),
    "equipment_rows": len(equipment), "weapon_designs": 55, "armor_parts": 25,
    "dimension_rows": len(dimensions), "generation_attempts": len(prompts),
    "markdown_links_checked": links_checked,
    "production_dimensions": sorted({f"{r['width']}x{r['height']}" for r in images}),
    "total_png_bytes": sum(r["bytes"] for r in all_records),
    "visual_review": "Recorded separately in design/visual_review.md",
    "hi3d_service_test": "not_performed", "runtime_test": "not_performed"
}
(ROOT / "verification_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
