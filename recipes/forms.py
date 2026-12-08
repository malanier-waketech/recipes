from django import forms
from django.forms import inlineformset_factory

from .models import Category, Comment, Ingredient, Recipe, RecipeIngredient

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
    prep_time = forms.IntegerField(
        min_value=0, max_value=10080, label="Prep time (minutes)"
    )
    cook_time = forms.IntegerField(
        min_value=0, max_value=10080, label="Cook time (minutes)"
    )
    servings = forms.IntegerField(min_value=1, max_value=1000)
    difficulty = forms.ChoiceField(choices=Recipe.DIFFICULTY_CHOICES, initial="easy")


class CategoryForm(forms.ModelForm):
    """Validate category names within the current user's cookbook."""

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    class Meta:
        model = Category
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Enter a category name.")
        if (
            Category.objects.filter(owner_id=self.user, name__iexact=name)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError("You already have a category with this name.")
        return name


from .models import ContactSubmission


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactSubmission
        fields = ["first_name", "last_name", "email", "subject", "message"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control", "autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"class": "form-control", "autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
            "subject": forms.Select(attrs={"class": "form-select"}),
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 6,
                                             "placeholder": "Tell us how we can help..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].choices = [("", "Select a subject")] + list(ContactSubmission.Subject.choices)
