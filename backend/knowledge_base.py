"""Deterministic Halal compliance knowledge base for ingredients and E-numbers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IngredientRule:
    canonical_name: str
    status: str  # "HARAM", "MUSHBOOH", or "HALAL"
    weight: str
    reason: str
    aliases: tuple[str, ...]


# Phrases that explicitly certify or negate a risky keyword in context.
SAFE_CONTEXT_OVERRIDES: tuple[tuple[str, str], ...] = (
    ("alcohol-free", "alcohol"),
    ("alcohol free", "alcohol"),
    ("non-alcoholic", "alcohol"),
    ("non alcoholic", "alcohol"),
    ("0% alcohol", "alcohol"),
    ("halal gelatin", "gelatin"),
    ("halal certified gelatin", "gelatin"),
    ("fish gelatin", "gelatin"),
    ("halal beef gelatin", "gelatin"),
    ("plant-based glycerin", "glycerin"),
    ("vegetable glycerin", "glycerin"),
    ("vegetable glycerol", "glycerol"),
    ("vegetable mono- and diglycerides", "mono- and diglycerides"),
    ("plant mono- and diglycerides", "mono- and diglycerides"),
    ("microbial rennet", "rennet"),
    ("vegetable rennet", "rennet"),
)


INGREDIENT_RULES: tuple[IngredientRule, ...] = (
    # --- HARAM ---
    IngredientRule(
        canonical_name="Porcine / Pork Derivative",
        status="HARAM",
        weight="-0.99",
        reason="Directly derived from swine, which is strictly prohibited (Haram) in Islam.",
        aliases=("pork", "porcine", "lard", "bacon", "ham", "swine", "pig", "pancetta", "prosciutto"),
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
        aliases=("alcohol", "ethanol", "wine", "rum", "beer", "liqueur", "brandy", "whisky", "ethyl alcohol", "vodka", "champagne"),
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
        aliases=("blood", "plasma protein", "hemoglobin", "black pudding"),
    ),
    IngredientRule(
        canonical_name="Bone Phosphate (E542)",
        status="HARAM",
        weight="-0.92",
        reason="Edible bone phosphate derived from animal bones; requires Zabiha Halal verification.",
        aliases=("e542", "bone phosphate", "bone meal"),
    ),
    # --- MUSHBOOH (DOUBTFUL) ---
    IngredientRule(
        canonical_name="L-Cysteine (E920 / E921)",
        status="MUSHBOOH",
        weight="-0.65",
        reason="Ambiguous origin: may be derived from human hair, duck feathers, or microbial fermentation.",
        aliases=("e920", "e921", "l-cysteine", "cysteine"),
    ),
    IngredientRule(
        canonical_name="Mono- and Diglycerides (E471 / E472)",
        status="MUSHBOOH",
        weight="-0.60",
        reason="Emulsifier that can originate from either plant oils or animal fats; requires Halal source verification.",
        aliases=("e471", "e472", "e472a", "e472b", "e472c", "e472e", "mono- and diglycerides", "mono and diglycerides", "diglycerides"),
    ),
    IngredientRule(
        canonical_name="Polyglycerol Polyricinoleate / Polysorbates (E432-E436, E476)",
        status="MUSHBOOH",
        weight="-0.58",
        reason="Fatty-acid emulsifiers that may be sourced from animal fat or vegetable oils.",
        aliases=("e432", "e433", "e434", "e435", "e436", "e476", "polysorbate 60", "polysorbate 80", "pgpr"),
    ),
    IngredientRule(
        canonical_name="Stearoyl Lactylates / Magnesium Stearate (E470b / E481 / E482)",
        status="MUSHBOOH",
        weight="-0.55",
        reason="Stearic acid salts may be plant-derived or animal-tallow-derived.",
        aliases=("e470b", "e481", "e482", "magnesium stearate", "stearic acid", "sodium stearoyl lactylate"),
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
        aliases=("whey", "whey powder", "rennet", "pepsin", "lipase", "animal enzymes", "casein"),
    ),
    IngredientRule(
        canonical_name="Flavor Enhancers (E627 / E631 / E635)",
        status="MUSHBOOH",
        weight="-0.58",
        reason="Disodium guanylate/inosinate may be sourced from fish, meat, or yeast fermentation.",
        aliases=("e627", "e631", "e635", "disodium inosinate", "disodium guanylate", "ribonucleotides"),
    ),
    IngredientRule(
        canonical_name="Tallow / Animal Shortening / Collagen",
        status="MUSHBOOH",
        weight="-0.75",
        reason="Animal-derived fat or collagen requires verified Zabiha Halal slaughter.",
        aliases=("tallow", "animal fat", "beef fat", "collagen", "shortening", "suet"),
    ),
    IngredientRule(
        canonical_name="Vanilla Extract / Natural Flavors",
        status="MUSHBOOH",
        weight="-0.50",
        reason="Flavor extracts may use ethanol as a carrier solvent or animal-derived flavorings.",
        aliases=("vanilla extract", "natural flavors", "natural flavourings"),
    ),
    IngredientRule(
        canonical_name="Beeswax (E901)",
        status="MUSHBOOH",
        weight="-0.40",
        reason="Insect-produced wax; generally permissible by most schools but flagged for strict verification.",
        aliases=("e901", "beeswax"),
    ),
    # --- HALAL ---
    IngredientRule(
        canonical_name="Soy / Sunflower Lecithin (E322)",
        status="HALAL",
        weight="+0.94",
        reason="Plant-based emulsifier derived from soybeans or sunflower seeds.",
        aliases=("e322", "soy lecithin", "soya lecithin", "sunflower lecithin", "lecithin"),
    ),
    IngredientRule(
        canonical_name="Citric / Ascorbic / Lactic Acid (E330 / E300 / E270)",
        status="HALAL",
        weight="+0.96",
        reason="Organic acids produced via citrus extraction or plant/microbial fermentation.",
        aliases=("e330", "e300", "e270", "citric acid", "ascorbic acid", "lactic acid"),
    ),
    IngredientRule(
        canonical_name="Raising Agents & Mineral Salts (E500 / E503)",
        status="HALAL",
        weight="+0.95",
        reason="Inorganic mineral carbonates (sodium/ammonium bicarbonate).",
        aliases=("e500", "e503", "sodium bicarbonate", "baking soda", "ammonium bicarbonate"),
    ),
    IngredientRule(
        canonical_name="Plant & Mineral Base Ingredients",
        status="HALAL",
        weight="+0.96",
        reason="Botanical, grain, sugar, salt, or mineral-derived food ingredients.",
        aliases=(
            "wheat flour",
            "palm oil",
            "sunflower oil",
            "canola oil",
            "vegetable oil",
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
            "cocoa powder",
            "cocoa butter",
            "milk solids",
            "potassium sorbate",
            "sodium benzoate",
            "e202",
            "e211",
            "e621",
            "monosodium glutamate",
        ),
    ),
)
