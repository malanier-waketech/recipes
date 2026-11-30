
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class GroceryList(models.Model):
    """Stores grocery lists created by individual users."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="grocery_lists",
    )

    name = models.CharField(max_length=150)

    description = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

        verbose_name = "Grocery List"
        verbose_name_plural = "Grocery Lists"

    def __str__(self):
        return self.name

    @property
    def total_items(self):
        """Returns the total number of grocery items."""
        return self.items.count()

    @property
    def purchased_items(self):
        """Returns the number of purchased items."""
        return self.items.filter(is_purchased=True).count()

    @property
    def remaining_items(self):
        """Returns the number of remaining items."""
        return self.items.filter(is_purchased=False).count()

    @property
    def progress_percentage(self):
        """Calculates the shopping completion percentage."""
        total = self.total_items

        if total == 0:
            return 0

        return round((self.purchased_items / total) * 100)

    @property
    def is_complete(self):
        """Determines whether all grocery items are purchased."""
        return self.total_items > 0 and self.remaining_items == 0


class GroceryListItem(models.Model):
    """Stores individual items associated with a grocery list."""

    class Department(models.TextChoices):
        PRODUCE = "produce", "Produce"
        DAIRY = "dairy", "Dairy & Eggs"
        MEAT = "meat", "Meat & Seafood"
        BAKERY = "bakery", "Bakery"
        PANTRY = "pantry", "Pantry"
        FROZEN = "frozen", "Frozen Foods"
        BEVERAGES = "beverages", "Beverages"
        SNACKS = "snacks", "Snacks"
        HOUSEHOLD = "household", "Household"
        OTHER = "other", "Other"

    grocery_list = models.ForeignKey(
        GroceryList,
        on_delete=models.CASCADE,
        related_name="items",
    )

    ingredient = models.ForeignKey(
        "recipes.Ingredient",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grocery_items",
    )

    item_name = models.CharField(max_length=150)

    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        default=Decimal("1.000"),
        validators=[
            MinValueValidator(Decimal("0.001"))
        ],
    )

    unit = models.CharField(
        max_length=50,
        blank=True,
    )

    department = models.CharField(
        max_length=20,
        choices=Department.choices,
        default=Department.OTHER,
    )

    is_purchased = models.BooleanField(default=False)

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = [
            "is_purchased",
            "department",
            "item_name",
        ]

        verbose_name = "Grocery List Item"
        verbose_name_plural = "Grocery List Items"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="grocery_item_quantity_positive",
            )
        ]

    def __str__(self):
        return self.item_name

    @property
    def display_quantity(self):
        """Displays quantity without unnecessary trailing zeros."""
        quantity = format(self.quantity, "f")

        if "." in quantity:
            quantity = quantity.rstrip("0").rstrip(".")

        return f"{quantity} {self.unit}".strip()

