"""Deterministic Halal compliance knowledge base for ingredients and E-numbers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IngredientRule:
    canonical_name: str
    status: str  # "HARAM", "MUSHBOOH", or "HALAL"
    weight: str
    reason: str
    aliases: tuple[str, ...]


INGREDIENT_RULES: tuple[IngredientRule, ...] = (
    # --- HARAM ---
    IngredientRule(
        canonical_name="Porcine / Pork Derivative",
        status="HARAM",
        weight="-0.99",
        reason="Directly derived from swine, which is strictly prohibited (Haram) in Islam.",
        aliases=("pork", "porcine", "lard", "bacon", "ham", "swine", "pig"),
    ),
    IngredientRule(
        canonical_name="Gelatin (E441)",
        status="HARAM",
        weight="-0.99",
        reason="Animal collagen derivative (often porcine or non-zabiha bovine) prohibited unless explicitly certified Halal.",
        aliases=("e441", "gelatin", "gelatine"),
    ),
    IngredientRule(
        canonical_name="Carmine / Cochineal (E120)",
        status="HARAM",
        weight="-0.98",
        reason="Red pigment derived from crushed Dactylopius coccus insects; classified Haram by major Islamic authorities.",
        aliases=("e120", "carmine", "cochineal", "carminic acid"),
    ),
    IngredientRule(
        canonical_name="Alcohol / Ethanol",
        status="HARAM",
        weight="-0.97",
        reason="Intoxicant (Khamr) or alcoholic beverage ingredient prohibited for consumption.",
        aliases=("alcohol", "ethanol", "wine", "rum", "beer", "liqueur", "brandy", "whisky", "ethyl alcohol"),
    ),
    IngredientRule(
        canonical_name="Shellac (E904)",
        status="HARAM",
        weight="-0.90",
        reason="Resinous secretion from lac insects (Kerria lacca); commonly classified Haram or avoided.",
        aliases=("e904", "shellac"),
    ),
    IngredientRule(
        canonical_name="Blood / Plasma Protein",
        status="HARAM",
        weight="-0.99",
        reason="Flowing blood and blood-derived proteins are strictly Haram.",
        aliases=("blood", "plasma protein", "hemoglobin"),
    ),
    # --- MUSHBOOH (DOUBTFUL) ---
    IngredientRule(
        canonical_name="L-Cysteine (E920)",
        status="MUSHBOOH",
        weight="-0.65",
        reason="Ambiguous origin: may be derived from human hair, duck feathers, or microbial fermentation.",
        aliases=("e920", "l-cysteine", "cysteine"),
    ),
    IngredientRule(
        canonical_name="Mono- and Diglycerides (E471)",
        status="MUSHBOOH",
        weight="-0.60",
        reason="Emulsifier that can originate from either plant oils or animal fats; requires Halal source verification.",
        aliases=("e471", "mono- and diglycerides", "mono and diglycerides", "diglycerides"),
    ),
    IngredientRule(
        canonical_name="Glycerol / Glycerin (E422)",
        status="MUSHBOOH",
        weight="-0.55",
        reason="Can be produced from vegetable oils or animal tallow/fats.",
        aliases=("e422", "glycerol", "glycerin", "glycerine"),
    ),
    IngredientRule(
        canonical_name="Whey / Rennet / Animal Enzymes",
        status="MUSHBOOH",
        weight="-0.60",
        reason="Dairy/enzyme ingredients may use animal-derived rennet or pepsin; requires microbial/Halal certification.",
        aliases=("whey", "rennet", "pepsin", "lipase", "animal enzymes"),
    ),
    IngredientRule(
        canonical_name="Flavor Enhancers (E627 / E631 / E635)",
        status="MUSHBOOH",
        weight="-0.58",
        reason="Disodium guanylate/inosinate may be sourced from fish, meat, or yeast fermentation.",
        aliases=("e627", "e631", "e635", "disodium inosinate", "disodium guanylate"),
    ),
    IngredientRule(
        canonical_name="Tallow / Animal Shortening",
        status="MUSHBOOH",
        weight="-0.75",
        reason="Animal-fat shortening requires verified Zabiha Halal slaughter.",
        aliases=("tallow", "animal fat", "beef fat"),
    ),
    IngredientRule(
        canonical_name="Vanilla Extract",
        status="MUSHBOOH",
        weight="-0.50",
        reason="Traditional vanilla extract uses ethanol as a carrier solvent.",
        aliases=("vanilla extract",),
    ),
    # --- HALAL ---
    IngredientRule(
        canonical_name="Soy Lecithin (E322)",
        status="HALAL",
        weight="+0.94",
        reason="Plant-based emulsifier derived from soybeans.",
        aliases=("e322", "soy lecithin", "soya lecithin", "sunflower lecithin"),
    ),
    IngredientRule(
        canonical_name="Citric Acid (E330)",
        status="HALAL",
        weight="+0.96",
        reason="Organic acid produced via citrus extraction or microbial fermentation.",
        aliases=("e330", "citric acid"),
    ),
    IngredientRule(
        canonical_name="Raising Agents (E500 / E503)",
        status="HALAL",
        weight="+0.95",
        reason="Inorganic mineral carbonates (sodium/ammonium bicarbonate).",
        aliases=("e500", "e503", "sodium bicarbonate", "baking soda"),
    ),
    IngredientRule(
        canonical_name="Plant & Mineral Base Ingredients",
        status="HALAL",
        weight="+0.96",
        reason="Botanical, grain, sugar, salt, or mineral-derived food ingredients.",
        aliases=(
            "wheat flour",
            "palm oil",
            "vegetable shortening",
            "potato flakes",
            "sugar",
            "glucose syrup",
            "high fructose corn syrup",
            "salt",
            "iodized salt",
            "water",
            "carbonated water",
            "spices",
            "potassium sorbate",
        ),
    ),
)
