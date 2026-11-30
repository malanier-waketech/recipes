from django import forms
from recipes.models import RecipeIngredient
from .models import GroceryList, GroceryListItem


class GroceryListForm(forms.ModelForm):
    """Form for creating and updating grocery lists."""

    class Meta:
        model = GroceryList

        fields = [
            "name",
            "description",
            "is_active",
        ]

        labels = {
            "name": "Grocery List Name",
            "description": "Description",
            "is_active": "Active Grocery List",
        }

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g., Weekly Groceries",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": (
                        "Add an optional description for your grocery list..."
                    ),
                }
            ),
            "is_active": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),
        }

        help_texts = {
            "is_active": ("Keep this list active while you are planning or shopping."),
        }



class GroceryListItemForm(forms.ModelForm):
    """Form for adding and editing grocery list items."""

    class Meta:
        model = GroceryListItem

        fields = [
            "ingredient",
            "item_name",
            "quantity",
            "unit",
            "department",
            "notes",
            "is_purchased",
        ]

        labels = {
            "ingredient": "Existing Ingredient",
            "item_name": "Item Name",
            "quantity": "Quantity",
            "unit": "Unit of Measurement",
            "department": "Store Department",
            "notes": "Shopping Notes",
            "is_purchased": "Already Purchased",
        }

        widgets = {
            "ingredient": forms.Select(
                attrs={"class": "form-select"}
            ),
            "item_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g., Fresh strawberries",
                }
            ),
            "quantity": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0.001",
                    "step": "0.001",
                }
            ),
            "unit": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g., cups, lbs, cloves",
                }
            ),
            "department": forms.Select(
                attrs={"class": "form-select"}
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Optional shopping notes...",
                }
            ),
            "is_purchased": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }

        help_texts = {
            "ingredient": (
                "Optional: select an ingredient "
                "from your recipe database."
            ),
            "item_name": (
                "Enter a custom item or leave blank "
                "when selecting an existing ingredient."
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["item_name"].required = False

        self.fields["ingredient"].queryset = (
            self.fields["ingredient"]
            .queryset.order_by("name")
        )

        self.fields["ingredient"].empty_label = (
            "Select an ingredient (optional)"
        )

    def clean(self):
        cleaned_data = super().clean()

        ingredient = cleaned_data.get("ingredient")
        item_name = (
            cleaned_data.get("item_name") or ""
        ).strip()

        if not item_name and ingredient:
            item_name = ingredient.name

        if not item_name:
            self.add_error(
                "item_name",
                "Enter an item name or select an ingredient.",
            )
        else:
            cleaned_data["item_name"] = item_name

        return cleaned_data


class AddRecipeToGroceryListForm(forms.Form):
    """Transfers selected recipe ingredients to a grocery list."""

    grocery_list = forms.ModelChoiceField(
        queryset=GroceryList.objects.none(),
        label="Select Grocery List",
        empty_label="Choose a grocery list",
        widget=forms.Select(
            attrs={"class": "form-select"}
        ),
    )

    ingredients = forms.ModelMultipleChoiceField(
        queryset=RecipeIngredient.objects.none(),
        label="Recipe Ingredients",
        widget=forms.CheckboxSelectMultiple,
        required=True,
        error_messages={
            "required": "Select at least one ingredient.",
        },
    )

    combine_duplicates = forms.BooleanField(
        label="Combine matching ingredients",
        required=False,
        initial=True,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input"}
        ),
    )

    def __init__(self, *args, user, recipe, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["grocery_list"].queryset = (
            GroceryList.objects.filter(
                owner=user,
                is_active=True,
            ).order_by("name")
        )

        recipe_ingredients = (
            RecipeIngredient.objects.filter(
                recipe=recipe
            ).select_related("ingredient")
        )

        self.fields["ingredients"].queryset = (
            recipe_ingredients
        )

        self.fields["ingredients"].initial = (
            recipe_ingredients.values_list(
                "pk",
                flat=True,
            )
        )

        self.fields["ingredients"].label_from_instance = (
            lambda item: (
                f"{item.ingredient.name} — " +
                (item.measurement or f"{item.quantity if item.quantity is not None else ''} {item.unit or ''}".strip() or "Quantity unspecified")
            )
        )
