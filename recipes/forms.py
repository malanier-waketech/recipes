from django import forms
from django.forms import inlineformset_factory

from .models import Comment, Ingredient, Recipe, RecipeIngredient

RecipeIngredientFormSet = inlineformset_factory(
    Recipe,
    RecipeIngredient,
    fields=[
        "ingredient",
        "quantity",
        "unit",
    ],
    extra=3,
    can_delete=True,
)


class IngredientForm(forms.ModelForm):
    """Allow users to create new ingredients."""

    class Meta:
        model = Ingredient
        fields = ["name"]

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter ingredient name",
                }
            )
        }


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = {
            "comment",
        }
