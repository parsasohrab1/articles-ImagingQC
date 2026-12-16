"""Read Open-i Indiana chest-radiograph reports."""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

from imagingqc.labels import categories_in_text


def _abstract(tree: ET.ElementTree, label: str) -> str:
    for node in tree.findall(".//AbstractText"):
        if (node.get("Label") or "").upper() == label:
            return node.text or ""
    return ""


def load_studies(report_dir: Path) -> list[dict]:
    studies = []
    for path in sorted(report_dir.glob("*.xml")):
        tree = ET.parse(path)
        root = tree.getroot()
        image_ids = [node.get("id") for node in root.findall("parentImage") if node.get("id")]
        text = _abstract(tree, "FINDINGS") + " " + _abstract(tree, "IMPRESSION")
        categories = categories_in_text(text)
        uid = root.find("uId")
        studies.append(
            {
                "study_id": uid.get("id") if uid is not None and uid.get("id") else path.stem,
                "image_ids": image_ids,
                "positive": bool(categories),
                "categories": sorted(categories),
            }
        )
    return studies
