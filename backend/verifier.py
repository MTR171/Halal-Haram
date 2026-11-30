"""Verification engine for ingredients text, barcodes, batch datasets, and product images."""

import io
import re
from typing import Any

import httpx
from PIL import Image

from db import get_product_by_barcode, upsert_product
from knowledge_base import INGREDIENT_RULES, SAFE_CONTEXT_OVERRIDES

HTTP_HEADERS = {"User-Agent": "HalalVerifyXAI/1.2 (https://github.com/MTR171/Halal-Haram)"}


def _sanitize_safe_context(lowered: str) -> str:
    """Mask explicitly certified/negated phrases so risky keywords inside them don't false-trigger."""
    masked = lowered
    for safe_phrase, _ in SAFE_CONTEXT_OVERRIDES:
        if safe_phrase in masked:
            masked = masked.replace(safe_phrase, " ")
    return masked


def _match_rules(text: str) -> list[dict[str, str]]:
    lowered = text.lower()
    masked = _sanitize_safe_context(lowered)
    matched: list[dict[str, str]] = []
    seen_names: set[str] = set()

    for rule in INGREDIENT_RULES:
        target_text = lowered if rule.status == "HALAL" else masked
        for alias in rule.aliases:
            pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
            if re.search(pattern, target_text):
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


async def _lookup_open_facts(client: httpx.AsyncClient, base_url: str, code: str) -> tuple[str, str, str]:
    try:
        resp = await client.get(f"{base_url}/api/v2/product/{code}.json", headers=HTTP_HEADERS)
        if resp.status_code == 200:
            product = (resp.json() or {}).get("product") or {}
            name = product.get("product_name") or product.get("product_name_en") or ""
            brand = product.get("brands") or ""
            ing = product.get("ingredients_text") or product.get("ingredients_text_en") or ""
            return name, brand, ing
    except Exception:
        pass
    return "", "", ""


async def _lookup_upcitemdb(client: httpx.AsyncClient, code: str) -> tuple[str, str]:
    try:
        resp = await client.get(
            "https://api.upcitemdb.com/prod/trial/lookup",
            params={"upc": code},
            headers=HTTP_HEADERS,
        )
        if resp.status_code == 200:
            items = (resp.json() or {}).get("items") or []
            if items:
                return items[0].get("title") or "", items[0].get("brand") or ""
    except Exception:
        pass
    return "", ""


async def verify_barcode(barcode: str) -> dict[str, Any]:
    code = (barcode or "").strip()
    if not code:
        return {
            "verdict": "MUSHBOOH",
            "confidence_score": 0.0,
            "xai_summary": "Please provide a valid EAN/UPC barcode.",
            "token_attributions": [],
        }

    # 1. Local products_catalog DB (instant)
    cached = get_product_by_barcode(code)
    if cached and cached.get("ingredients_text"):
        result = verify_ingredients_text(cached["ingredients_text"])
        result["extracted_text"] = cached["ingredients_text"]
        result["source"] = f"local_catalog ({cached.get('source', 'db')})"
        result["product_name"] = cached["product_name"]
        result["xai_summary"] = f"[{cached['product_name']}] {result['xai_summary']}"
        return result

    # 2. Multi-source external lookup (OpenFoodFacts -> OpenBeautyFacts -> UPCitemdb)
    product_name = ""
    brand = ""
    ingredients_text = ""
    source = ""

    async with httpx.AsyncClient(timeout=7.0) as client:
        for src_name, url in (
            ("openfoodfacts", "https://world.openfoodfacts.org"),
            ("openbeautyfacts", "https://world.openbeautyfacts.org"),
        ):
            name, br, ing = await _lookup_open_facts(client, url, code)
            if ing:
                product_name, brand, ingredients_text, source = name or f"Barcode {code}", br, ing, src_name
                break
            if name and not product_name:
                product_name, brand, source = name, br, src_name

        if not product_name:
            upc_title, upc_brand = await _lookup_upcitemdb(client, code)
            if upc_title:
                product_name, brand, source = upc_title, upc_brand, "upcitemdb"

    # Auto-cache into local catalog when ingredients are found
    if ingredients_text:
        upsert_product(code, product_name or f"Barcode {code}", ingredients_text, brand=brand, source=source)
        result = verify_ingredients_text(ingredients_text)
        result["extracted_text"] = ingredients_text
        result["source"] = source
        result["product_name"] = product_name
        result["xai_summary"] = f"[{product_name}] {result['xai_summary']}"
        return result

    note = (
        f"Product '{product_name}' found via {source}, but no ingredient list is available."
        if product_name
        else f"Barcode '{code}' was not found in Local Catalog, OpenFoodFacts, OpenBeautyFacts, or UPCitemdb."
    )
    return {
        "verdict": "MUSHBOOH",
        "confidence_score": 0.55,
        "extracted_text": "",
        "barcode": code,
        "product_name": product_name,
        "missing_ingredients": True,
        "xai_summary": f"{note} You can submit its ingredients to save it permanently in the catalog.",
        "token_attributions": [
            {
                "ingredient": product_name or f"Barcode {code}",
                "status": "MUSHBOOH",
                "weight": "-0.45",
                "reason": "Missing ingredient metadata across barcode sources.",
            }
        ],
    }


def verify_batch_items(items: list[dict[str, str]]) -> dict[str, Any]:
    """Fast in-memory batch verification for CSV/JSONL big-data product lists."""
    results: list[dict[str, Any]] = []
    counts = {"HALAL": 0, "MUSHBOOH": 0, "HARAM": 0}

    for idx, item in enumerate(items, start=1):
        name = (item.get("product_name") or item.get("name") or f"Item #{idx}").strip()
        ingredients = (item.get("ingredients_text") or item.get("ingredients") or item.get("text") or "").strip()
        res = verify_ingredients_text(ingredients)
        verdict = res["verdict"]
        counts[verdict] = counts.get(verdict, 0) + 1
        results.append(
            {
                "row": idx,
                "product_name": name,
                "verdict": verdict,
                "confidence_score": res["confidence_score"],
                "xai_summary": res["xai_summary"],
            }
        )

    return {
        "total_processed": len(results),
        "summary": counts,
        "results": results,
    }


def _try_ocr(image: Image.Image) -> str:
    """Run EasyOCR or pytesseract if installed; otherwise return empty string."""
    try:
        import easyocr  # type: ignore
        import numpy as np  # type: ignore

        reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        lines = reader.readtext(np.array(image.convert("RGB")), detail=0)
        return ", ".join(lines)
    except Exception:
        pass

    try:
        import pytesseract  # type: ignore

        return pytesseract.image_to_string(image.convert("RGB")).strip()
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
        "ocr_unavailable": True,
        "xai_summary": (
            f"Image '{filename}' ({width}x{height}) received. Server OCR is unavailable in lightweight mode."
        ),
        "token_attributions": [
            {
                "ingredient": f"Image ({width}x{height})",
                "status": "MUSHBOOH",
                "weight": "0.00",
                "reason": "Image decoded successfully; browser OCR fallback can extract text automatically.",
            }
        ],
    }
