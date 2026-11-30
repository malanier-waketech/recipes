
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import GroceryList, GroceryListItem


UNIT_ALIASES = {
    "cup": "cup",
    "cups": "cup",

    "tablespoon": "tbsp",
    "tablespoons": "tbsp",
    "tbsp": "tbsp",
    "tbs": "tbsp",

    "teaspoon": "tsp",
    "teaspoons": "tsp",
    "tsp": "tsp",

    "pound": "lb",
    "pounds": "lb",
    "lb": "lb",
    "lbs": "lb",

    "ounce": "oz",
    "ounces": "oz",
    "oz": "oz",

    "gram": "g",
    "grams": "g",
    "g": "g",

    "kilogram": "kg",
    "kilograms": "kg",
    "kg": "kg",

    "milliliter": "ml",
    "milliliters": "ml",
    "ml": "ml",

    "liter": "l",
    "liters": "l",
    "l": "l",

    "clove": "clove",
    "cloves": "clove",

    "bottle": "bottle",
    "bottles": "bottle",

    "can": "can",
    "cans": "can",

    "package": "package",
    "packages": "package",

    "piece": "piece",
    "pieces": "piece",
}


def normalize_name(name):
    """Normalizes an ingredient name for comparison."""

    return " ".join(
        (name or "").strip().casefold().split()
    )


def normalize_unit(unit):
    """Normalizes equivalent measurement units."""

    unit = " ".join(
        (unit or "").strip().casefold().split()
    )

    return UNIT_ALIASES.get(unit, unit)


def normalize_quantity(quantity):
    """Converts a quantity to a positive Decimal."""

    try:
        value = Decimal(str(quantity))

    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(
            f"Invalid ingredient quantity: {quantity}"
        )

    if not value.is_finite() or value <= 0:
        raise ValidationError(
            "Ingredient quantities must be positive numbers."
        )

    return value


def resolve_recipe_measurement(recipe_item):
    """Return quantity, unit, and notes without losing imported measurements."""
    if recipe_item.quantity is not None:
        return normalize_quantity(recipe_item.quantity), (recipe_item.unit or "").strip(), ""

    original = (recipe_item.measurement or "").strip()
    text = original
    for symbol, fraction in {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8"}.items():
        text = text.replace(symbol, " " + fraction)
    text = text.strip().replace("⁄", "/")
    match = re.fullmatch(r"(\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?|\.\d+)\s*([a-zA-Z ]*)", text)
    if match:
        number, unit = match.groups()
        unit = unit.strip()
        # Only interpret known units or bare counts; retain ambiguous text.
        if not unit or normalize_unit(unit) in UNIT_ALIASES.values():
            try:
                if "/" in number:
                    parts = number.split()
                    numerator, denominator = parts[-1].split("/")
                    quantity = Decimal(numerator) / Decimal(denominator)
                    if len(parts) == 2:
                        quantity += Decimal(parts[0])
                else:
                    quantity = Decimal(number)
                quantity = quantity.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
                if Decimal("0.001") <= quantity <= Decimal("9999999.999"):
                    return quantity, unit, ""
            except (ArithmeticError, InvalidOperation):
                pass

    # One shopping entry, not a claimed recipe quantity. Keep it separate.
    return Decimal("1.000"), "", (
        f"Recipe measurement: {original}. Quantity is a shopping placeholder."
        if original else "Recipe measurement: unspecified. Quantity is a shopping placeholder."
    )


def find_matching_item(
    grocery_list,
    ingredient,
    unit,
):
    """Finds an unpurchased item with a compatible unit."""

    candidates = grocery_list.items.filter(
        is_purchased=False
    ).order_by("pk")

    for item in candidates:

        if item.notes.startswith("Recipe measurement:"):
            continue

        if item.ingredient_id is not None:

            same_ingredient = (
                item.ingredient_id == ingredient.pk
            )

        else:

            same_ingredient = (
                normalize_name(item.item_name)
                == normalize_name(ingredient.name)
            )

        same_unit = (
            normalize_unit(item.unit)
            == normalize_unit(unit)
        )

        if same_ingredient and same_unit:
            return item

    return None


@transaction.atomic
def add_recipe_ingredients(
    grocery_list,
    recipe_ingredients,
    combine_duplicates=True,
):
    """Transfers recipe ingredients to a grocery list."""

    grocery_list = (
        GroceryList.objects.select_for_update()
        .get(pk=grocery_list.pk)
    )

    if not grocery_list.is_active:
        raise ValidationError(
            "Please select an active grocery list."
        )

    created_count = 0
    merged_count = 0

    for recipe_item in recipe_ingredients:

        ingredient = recipe_item.ingredient

        quantity, unit, notes = resolve_recipe_measurement(recipe_item)

        existing_item = None

        if combine_duplicates and not notes:

            existing_item = find_matching_item(
                grocery_list=grocery_list,
                ingredient=ingredient,
                unit=unit,
            )

        if existing_item is not None:

            existing_item.quantity = (
                normalize_quantity(
                    existing_item.quantity
                ) + quantity
            )

            if existing_item.ingredient_id is None:
                existing_item.ingredient = ingredient

            existing_item.full_clean()
            existing_item.save()

            merged_count += 1

        else:

            new_item = GroceryListItem(
                grocery_list=grocery_list,
                ingredient=ingredient,
                item_name=ingredient.name,
                quantity=quantity,
                unit=unit,
                department="other",
                notes=notes,
                is_purchased=False,
            )

            new_item.full_clean()
            new_item.save()

            created_count += 1

    if created_count or merged_count:

        GroceryList.objects.filter(
            pk=grocery_list.pk
        ).update(
            updated_at=timezone.now()
        )

    return {
        "created": created_count,
        "merged": merged_count,
        "total": created_count + merged_count,
    }
