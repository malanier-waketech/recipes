import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from django.conf import settings
from django.core.cache import cache
import re
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

BASE_URL = (
    "https://www.themealdb.com/api/json/v1/"
    f"{getattr(settings, 'THEMEALDB_API_KEY', '1')}"
)


class MealDBError(Exception):
    """Raised when TheMealDB cannot be accessed."""


def fetch_meals(endpoint, params):
    """Make a server-side request to TheMealDB."""

    try:
        url = f"{BASE_URL}/{endpoint}?{urlencode(params)}"
        with urlopen(url, timeout=10) as response:
            data = json.loads(response.read())

        if not isinstance(data, dict):
            raise MealDBError("Invalid API response.")

        meals = data.get("meals") or []
        if not isinstance(meals, list) or any(not isinstance(item, dict) for item in meals):
            raise MealDBError("Invalid API response.")
        return meals

    except (URLError, TimeoutError, ValueError) as exc:
        raise MealDBError(
            "Unable to retrieve recipes from TheMealDB."
        ) from exc


def search_meals(query):
    """Search meals by name."""

    return fetch_meals(
        "search.php",
        {"s": query},
    )


SEARCH_FILTERS = {"ingredient": "i", "category": "c", "cuisine": "a"}


def filter_meals(mode, query):
    """Search by one ingredient, category, or cuisine."""
    if mode not in SEARCH_FILTERS:
        raise ValueError("Unsupported search method.")
    return fetch_meals("filter.php", {SEARCH_FILTERS[mode]: query})


def list_search_options(mode):
    """Cache the API's available filter values for one hour."""
    fields = {"ingredient": "strIngredient", "category": "strCategory", "cuisine": "strArea"}
    if mode not in fields:
        raise ValueError("Unsupported search method.")
    key = f"themealdb:search-options:{mode}"
    options = cache.get(key)
    if options is None:
        rows = fetch_meals("list.php", {SEARCH_FILTERS[mode]: "list"})
        options = sorted({
            row[fields[mode]].strip()
            for row in rows
            if isinstance(row.get(fields[mode]), str) and row[fields[mode]].strip()
        }, key=str.casefold)
        cache.set(key, options, 3600)
    return options


def get_meal(meal_id):
    """Retrieve one meal by its API ID."""

    meals = fetch_meals(
        "lookup.php",
        {"i": meal_id},
    )

    return meals[0] if meals else None

def parse_measurement(measurement):
    """Separate an ingredient measurement into quantity and unit."""

    measurement = (measurement or "").strip()

    if not measurement:
        return None, ""

    # Convert common Unicode fractions.
    fractions = {
        "½": "1/2",
        "¼": "1/4",
        "¾": "3/4",
        "⅓": "1/3",
        "⅔": "2/3",
        "⅛": "1/8",
        "⅜": "3/8",
        "⅝": "5/8",
        "⅞": "7/8",
    }

    for symbol, replacement in fractions.items():
        measurement = measurement.replace(
            symbol, f" {replacement}"
        )

    measurement = measurement.strip()

    # Support whole numbers, decimals, and fractions.
    pattern = (
        r"^(\d+\s+\d+/\d+|\d+/\d+|"
        r"\d+(?:\.\d+)?|\.\d+)\s*(.*)$"
    )

    match = re.match(pattern, measurement)

    if not match:
        return None, measurement[:50]

    quantity_text = match.group(1)
    unit = match.group(2).strip()

    try:
        quantity = sum(
            (Fraction(part) for part in quantity_text.split()),
            Fraction(0),
        )

        quantity = (
            Decimal(quantity.numerator)
            / Decimal(quantity.denominator)
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

        if quantity > Decimal("999999.99"):
            return None, measurement[:50]

        return quantity, unit[:50]

    except (ValueError, ZeroDivisionError, ArithmeticError):
        return None, measurement[:50]

def extract_ingredients(meal):
    """Convert API ingredient fields into a list."""

    ingredients = []

    for number in range(1, 21):
        name = (
            meal.get(f"strIngredient{number}") or ""
        ).strip()

        measurement = (
            meal.get(f"strMeasure{number}") or ""
        ).strip()

        if name:
            quantity, unit = parse_measurement(measurement)

            ingredients.append({
                "name": name,
                "measurement": measurement,
                "quantity": quantity,
                "unit": unit,
            })

    return ingredients