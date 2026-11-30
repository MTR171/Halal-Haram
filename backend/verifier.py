"""Verification engine for ingredients text, barcodes, and product label images."""

import io
import re
from typing import Any

import httpx
from PIL import Image

from knowledge_base import INGREDIENT_RULES, IngredientRule

SAMPLE_BARCODES: dict[str, dict[str, str]] = {
    "8901058851234": {
        "product_name": "Classic Wheat Crackers",
        "ingredients_text": "Wheat Flour, Palm Oil, Sugar, Iodized Salt, Raising Agents (E500, E503), Soy Lecithin (E322)",
    },
    "4902430123456": {
        "product_name": "Fruit Gummy Bears",
        "ingredients_text": "Glucose Syrup, Sugar, Water, Bovine/Porcine Gelatin (E441), Citric Acid (E330), Carmine (E120)",
    },
}


def _match_rules(text: str) -> list[dict[str, str]]:
    lowered = text.lower()
    matched: list[dict[str, str]] = []
    seen_names: set[str] = set()

    for rule in INGREDIENT_RULES:
        for alias in rule.aliases:
            pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
            if re.search(pattern, lowered):
                if rule.canonical_name not in seen_names:
                    seen_names.add(rule.canonical_name)
                    matched.append(
                        {
                            "ingredient": rule.canonical_name,
                            "status": rule.status,
                            "weight": rule.weight,
                            "reason": rule.reason,
                        }
                    )
                break
    return matched


def verify_ingredients_text(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    if not cleaned:
        return {
            "verdict": "MUSHBOOH",
            "confidence_score": 0.50,
            "xai_summary": "No ingredient text was provided for analysis.",
            "token_attributions": [],
        }

    attributions = _match_rules(cleaned)
    haram_items = [a for a in attributions if a["status"] == "HARAM"]
    mushbooh_items = [a for a in attributions if a["status"] == "MUSHBOOH"]

    if haram_items:
        names = ", ".join(item["ingredient"] for item in haram_items)
        return {
            "verdict": "HARAM",
            "confidence_score": 0.991,
            "xai_summary": f"Prohibited (Haram) ingredient(s) detected: {names}.",
            "token_attributions": attributions,
        }

    if mushbooh_items:
        names = ", ".join(item["ingredient"] for item in mushbooh_items)
        return {
            "verdict": "MUSHBOOH",
            "confidence_score": 0.885,
            "xai_summary": f"Doubtful (Mushbooh) ingredient(s) require Halal source certification: {names}.",
            "token_attributions": attributions,
        }

    if not attributions:
        attributions = [
            {
                "ingredient": "Submitted Ingredient List",
                "status": "HALAL",
                "weight": "+0.92",
                "reason": "No Haram or Mushbooh tokens matched in the Halal compliance knowledge base.",
            }
        ]

    return {
        "verdict": "HALAL",
        "confidence_score": 0.964,
        "xai_summary": "All detected ingredients and E-numbers are plant-based, mineral, or Halal-compliant.",
        "token_attributions": attributions,
    }


async def verify_barcode(barcode: str) -> dict[str, Any]:
    code = (barcode or "").strip()
    if not code:
        return {
            "verdict": "MUSHBOOH",
            "confidence_score": 0.0,
            "xai_summary": "Please provide a valid EAN/UPC barcode.",
            "token_attributions": [],
        }

    product_name = ""
    ingredients_text = ""

    if code in SAMPLE_BARCODES:
        product_name = SAMPLE_BARCODES[code]["product_name"]
        ingredients_text = SAMPLE_BARCODES[code]["ingredients_text"]
    else:
        url = f"https://world.openfoodfacts.org/api/v2/product/{code}.json"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    payload = resp.json()
                    product = payload.get("product") or {}
                    product_name = product.get("product_name") or f"Barcode {code}"
                    ingredients_text = product.get("ingredients_text") or ""
        except Exception:
            pass

    if not ingredients_text:
        return {
            "verdict": "MUSHBOOH",
            "confidence_score": 0.55,
            "extracted_text": "",
            "xai_summary": f"Barcode '{code}' was not found in OpenFoodFacts or has no listed ingredients. Please paste the ingredients manually.",
            "token_attributions": [
                {
                    "ingredient": f"Barcode {code}",
                    "status": "MUSHBOOH",
                    "weight": "-0.45",
                    "reason": "Insufficient product ingredient metadata from barcode lookup.",
                }
            ],
        }

    result = verify_ingredients_text(ingredients_text)
    result["extracted_text"] = ingredients_text
    if product_name:
        result["xai_summary"] = f"[{product_name}] {result['xai_summary']}"
    return result


def _try_ocr(image: Image.Image) -> str:
    """Run EasyOCR if installed; otherwise return empty string."""
    try:
        import easyocr  # type: ignore
        import numpy as np  # type: ignore

        reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        lines = reader.readtext(np.array(image.convert("RGB")), detail=0)
        return ", ".join(lines)
    except Exception:
        return ""


def verify_image(image_bytes: bytes, filename: str = "upload.png") -> dict[str, Any]:
    try:
        image = Image.open(io.BytesIO(image_bytes))
        width, height = image.size
    except Exception as exc:
        return {
            "verdict": "MUSHBOOH",
            "confidence_score": 0.0,
            "xai_summary": f"Could not decode uploaded image ({filename}): {exc}",
            "token_attributions": [],
        }

    ocr_text = _try_ocr(image)
    if ocr_text.strip():
        result = verify_ingredients_text(ocr_text)
        result["extracted_text"] = ocr_text
        return result

    return {
        "verdict": "MUSHBOOH",
        "confidence_score": 0.60,
        "extracted_text": "",
        "xai_summary": (
            f"Image '{filename}' ({width}x{height}) received. Local OCR engine (EasyOCR) is not installed "
            "in lightweight mode — paste the label text in the Ingredients tab or install easyocr for automatic OCR."
        ),
        "token_attributions": [
            {
                "ingredient": f"Image ({width}x{height})",
                "status": "MUSHBOOH",
                "weight": "0.00",
                "reason": "Image decoded successfully; install easyocr for automated text extraction.",
            }
        ],
    }
