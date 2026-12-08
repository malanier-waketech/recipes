from unfold.admin import ModelAdmin, TabularInline
from django.contrib import admin

from .models import GroceryList, GroceryListItem


class GroceryListItemInline(TabularInline):
    """Allows grocery items to be managed within a grocery list."""

    model = GroceryListItem

    extra = 3

    autocomplete_fields = ["ingredient"]

    fields = (
        "ingredient",
        "item_name",
        "quantity",
        "unit",
        "department",
        "is_purchased",
        "notes",
    )


@admin.register(GroceryList)
class GroceryListAdmin(ModelAdmin):
    """Admin configuration for grocery lists."""

    list_display = (
        "name",
        "owner",
        "is_active",
        "total_items",
        "purchased_items",
        "remaining_items",
        "shopping_progress",
        "created_at",
        "updated_at",
    )

    list_filter = (
        "is_active",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "name",
        "description",
        "owner__username",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = ("-updated_at",)

    list_per_page = 25

    inlines = [GroceryListItemInline]

    fieldsets = (
        (
            "Grocery List Information",
            {
                "fields": (
                    "name",
                    "owner",
                    "description",
                    "is_active",
                )
            },
        ),
        (
            "System Information",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    @admin.display(description="Shopping Progress")
    def shopping_progress(self, obj):
        return f"{obj.progress_percentage}%"


@admin.register(GroceryListItem)
class GroceryListItemAdmin(ModelAdmin):
    """Admin configuration for individual grocery items."""

    list_display = (
        "item_name",
        "grocery_list",
        "display_quantity",
        "department",
        "is_purchased",
        "created_at",
    )

    list_filter = (
        "department",
        "is_purchased",
        "created_at",
    )

    search_fields = (
        "item_name",
        "ingredient__name",
        "grocery_list__name",
        "notes",
    )

    autocomplete_fields = (
        "grocery_list",
        "ingredient",
    )

    list_editable = ("is_purchased",)

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = (
        "is_purchased",
        "department",
        "item_name",
    )

    list_per_page = 25
