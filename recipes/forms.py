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


class RecipeImportForm(forms.Form):
    prep_time = forms.IntegerField(min_value=0, max_value=10080, label="Prep time (minutes)")
    cook_time = forms.IntegerField(min_value=0, max_value=10080, label="Cook time (minutes)")
    servings = forms.IntegerField(min_value=1, max_value=1000)
    difficulty = forms.ChoiceField(choices=Recipe.DIFFICULTY_CHOICES, initial="easy")
