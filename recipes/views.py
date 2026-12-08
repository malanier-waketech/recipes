from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import IntegrityError, transaction
from django.db.models import BooleanField, Case, Count, F, Q, Value, When
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, FormView, ListView
from django.views.generic.detail import SingleObjectMixin
from django.views.generic.edit import CreateView, DeleteView, UpdateView

from groceries.forms import AddRecipeToGroceryListForm

from .forms import CategoryForm, CommentForm, RecipeImportForm, RecipeIngredientFormSet
from .models import Category, Comment, Ingredient, Recipe, RecipeIngredient
from .services.recipe_metadata import fetch_metadata
from .services.themealdb import (
    MealDBError,
    extract_ingredients,
    filter_meals,
    get_meal,
    list_search_options,
    search_meals,
)

# Create your views here.


class RecipeCommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("comment",)
        widgets = {
            "comment": forms.Textarea(
                attrs={"class": "form-control", "rows": 3, "maxlength": 140}
            )
        }


class CommentPost(SingleObjectMixin, FormView):
    model = Recipe
    form_class = CommentForm
    template_name = "recipe_detail.html"

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        comment = form.save(commit=False)
        comment.recipe = self.object
        comment.owner_id = self.request.user
        comment.save()
        return super().form_valid(form)

    def get_success_url(self):
        recipe = self.object
        return reverse("recipe_detail", kwargs={"pk": recipe.pk})


class CommentGet(DetailView):
    model = Recipe
    template_name = "recipe_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = CommentForm
        return context


class RecipeListView(LoginRequiredMixin, ListView):
    """Browse and filter the current user's cookbook."""

    model = Recipe
    template_name = "recipe_list.html"
    context_object_name = "recipe_list"

    def get_queryset(self):
        params = self.request.GET
        recipes = Recipe.objects.filter(owner_id=self.request.user)
        query = params.get("q", "").strip()
        category = params.get("category", "")
        difficulty = params.get("difficulty", "")
        if query:
            recipes = recipes.filter(
                Q(title__icontains=query)
                | Q(description__icontains=query)
                | Q(ingredients__name__icontains=query)
                | Q(category__name__icontains=query)
            ).distinct()
        if category.isascii() and category.isdecimal() and len(category) <= 18:
            recipes = recipes.filter(
                category__pk=int(category), category__owner_id=self.request.user
            )
        if difficulty in dict(Recipe.DIFFICULTY_CHOICES):
            recipes = recipes.filter(difficulty=difficulty)
        if params.get("favorites") == "1":
            recipes = recipes.filter(is_favorite=True)
        ordering = {
            "newest": ("-created_at", "-pk"),
            "oldest": ("created_at", "pk"),
            "title": ("title", "pk"),
            "quickest": ("duration", "pk"),
        }
        return (
            recipes.select_related("category")
            .prefetch_related("comment_set__owner_id")
            .annotate(
                duration=F("prep_time") + F("cook_time"),
                comment_count=Count("comment", distinct=True),
            )
            .order_by(*ordering.get(params.get("sort"), ordering["newest"]))
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        context.update(
            categories=Category.objects.filter(owner_id=self.request.user).order_by(
                "name"
            ),
            difficulties=Recipe.DIFFICULTY_CHOICES,
            q=params.get("q", ""),
            selected_category=params.get("category", ""),
            selected_difficulty=params.get("difficulty", ""),
            selected_sort=params.get("sort", "newest"),
            favorites_only=params.get("favorites") == "1",
            result_count=self.object_list.count(),
            total_count=Recipe.objects.filter(owner_id=self.request.user).count(),
        )
        return context


class RecipeDetailView(LoginRequiredMixin, DetailView):
    """Displays recipe details, comments, and grocery list integration."""

    model = Recipe
    template_name = "recipe_detail.html"

    def get_queryset(self):
        return (
            Recipe.objects.filter(owner_id=self.request.user)
            .select_related("category", "owner_id")
            .prefetch_related(
                "recipe_ingredients__ingredient",
                "comment_set__owner_id",
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        recipe = self.object

        # Recipe comment form
        context.setdefault("comment_form", RecipeCommentForm())

        # Convert recipe instructions into individual steps
        context["steps"] = [
            line.strip() for line in recipe.instructions.splitlines() if line.strip()
        ]

        # Grocery list integration form
        grocery_form = AddRecipeToGroceryListForm(
            user=self.request.user,
            recipe=recipe,
        )

        context["grocery_form"] = grocery_form

        # Available active grocery lists owned by the user
        context["available_grocery_lists"] = grocery_form.fields[
            "grocery_list"
        ].queryset

        # Recipe ingredients available for transfer
        context["grocery_recipe_ingredients"] = recipe.recipe_ingredients.all()

        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        if request.POST.get("action") == "favorite":
            Recipe.objects.filter(pk=self.object.pk, owner_id=request.user).update(
                is_favorite=Case(
                    When(is_favorite=True, then=Value(False)),
                    default=Value(True),
                    output_field=BooleanField(),
                )
            )
            return redirect(self.object.get_absolute_url())
        if request.POST.get("action") == "comment":
            form = RecipeCommentForm(request.POST)
            if form.is_valid():
                comment = form.save(commit=False)
                comment.recipe = self.object
                comment.owner_id = request.user
                comment.save()
                return redirect(self.object.get_absolute_url() + "#comments")
            return self.render_to_response(self.get_context_data(comment_form=form))
        from django.http import HttpResponseBadRequest

        return HttpResponseBadRequest("Unknown action")


class OwnedCategoryChoicesMixin:
    """Restrict category selection and POST validation to owned categories."""

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["category"].queryset = Category.objects.filter(
            owner_id=self.request.user
        ).order_by(Lower("name"), "pk")
        return form


class RecipeUpdateView(
    LoginRequiredMixin, UserPassesTestMixin, OwnedCategoryChoicesMixin, UpdateView
):
    """Allow users to edit recipes and their associated ingredients."""

    model = Recipe
    template_name = "recipe_edit.html"

    fields = (
        "title",
        "description",
        "image",
        "instructions",
        "prep_time",
        "cook_time",
        "servings",
        "difficulty",
        "category",
        "is_favorite",
    )

    def test_func(self):
        obj = self.get_object()
        return obj.owner_id == self.request.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        if "ingredient_formset" not in context:
            context["ingredient_formset"] = RecipeIngredientFormSet(
                self.request.POST if self.request.method == "POST" else None,
                instance=self.object,
            )

        return context

    def form_valid(self, form):
        ingredient_formset = RecipeIngredientFormSet(
            self.request.POST,
            instance=self.object,
        )

        if not ingredient_formset.is_valid():
            return self.render_to_response(
                self.get_context_data(
                    form=form,
                    ingredient_formset=ingredient_formset,
                )
            )

        with transaction.atomic():
            self.object = form.save()

            ingredient_formset.instance = self.object
            ingredient_formset.save()

        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse_lazy(
            "recipe_detail",
            kwargs={"pk": self.object.pk},
        )


class RecipeDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Recipe
    template_name = "recipe_delete.html"
    success_url = reverse_lazy("recipe_list")

    def test_func(self):
        obj = self.get_object()
        return obj.owner_id == self.request.user


class RecipeCreateView(LoginRequiredMixin, OwnedCategoryChoicesMixin, CreateView):
    model = Recipe
    template_name = "recipe_new.html"

    fields = (
        "title",
        "description",
        "image",
        "instructions",
        "prep_time",
        "cook_time",
        "servings",
        "difficulty",
        "category",
        "is_favorite",
    )

    success_url = reverse_lazy("recipe_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        if "ingredient_formset" not in context:
            context["ingredient_formset"] = RecipeIngredientFormSet(
                self.request.POST if self.request.method == "POST" else None
            )

        return context

    def form_valid(self, form):
        ingredient_formset = RecipeIngredientFormSet(self.request.POST)

        if not ingredient_formset.is_valid():
            return self.render_to_response(
                self.get_context_data(
                    form=form,
                    ingredient_formset=ingredient_formset,
                )
            )

        with transaction.atomic():
            form.instance.owner_id = self.request.user
            self.object = form.save()

            ingredient_formset.instance = self.object
            ingredient_formset.save()

        return redirect(self.get_success_url())


## Search View
def recipe_api_search(request):
    """Discover external recipes without saving anything."""
    modes = [
        ("name", "Recipe Name"),
        ("ingredient", "Ingredient"),
        ("category", "Category"),
        ("cuisine", "Cuisine"),
    ]
    mode = request.GET.get("mode", "name")
    query = request.GET.get("q", "").strip()
    meals = []
    options = []
    error = None
    options_error = None

    if mode not in dict(modes):
        mode = "name"
        error = "Choose a valid search method."
    if mode != "name":
        try:
            options = list_search_options(mode)
        except MealDBError:
            options_error = (
                "Options are temporarily unavailable. Enter a search value manually."
            )

    if len(query) > 150:
        error = "Search terms must contain no more than 150 characters."
    if query and not error:
        try:
            if mode == "name":
                meals = search_meals(query)
            else:
                query = next(
                    (
                        option
                        for option in options
                        if option.casefold() == query.casefold()
                    ),
                    query,
                )
                meals = filter_meals(mode, query)
        except MealDBError as exc:
            error = str(exc)

    meals = sorted(
        (dict(meal) for meal in meals if meal.get("idMeal") and meal.get("strMeal")),
        key=lambda meal: meal["strMeal"].casefold(),
    )
    imported = {}
    if meals and request.user.is_authenticated:
        imported = {
            str(recipe.themealdb_id): recipe.get_absolute_url()
            for recipe in Recipe.objects.filter(
                owner_id=request.user,
                themealdb_id__in=[str(meal["idMeal"]) for meal in meals],
            )
        }
    for meal in meals:
        meal["saved_url"] = imported.get(str(meal["idMeal"]))
        if mode == "category":
            meal.setdefault("strCategory", query)
        elif mode == "cuisine":
            meal.setdefault("strArea", query)

    return render(
        request,
        "recipe_api_search.html",
        {
            "query": query,
            "mode": mode,
            "modes": modes,
            "options": options,
            "options_error": options_error,
            "meals": meals,
            "error": error,
            "result_count": len(meals),
        },
    )


## Import View
@login_required
def recipe_api_import(request, meal_id):
    """Import a meal into the user's cookbook."""

    try:
        meal = get_meal(meal_id)
    except MealDBError as exc:
        messages.error(request, str(exc))
        return redirect("recipe_api_search")

    if not meal:
        messages.error(request, "Recipe not found.")
        return redirect("recipe_api_search")

    # Prevent duplicate imports for this user.
    existing = Recipe.objects.filter(
        owner_id=request.user,
        themealdb_id=meal_id,
    ).first()

    if existing:
        messages.info(request, "Recipe already imported.")
        return redirect(existing.get_absolute_url())

    if request.method == "GET":
        metadata = fetch_metadata(
            meal.get("strSource") or "", meal.get("strMeal") or ""
        )
        form = RecipeImportForm(
            initial={k: v for k, v in metadata.items() if v is not None}
        )
        return render(
            request,
            "recipe_import_review.html",
            {"meal": meal, "form": form, "metadata": metadata},
        )
    if request.method != "POST":
        from django.http import HttpResponseNotAllowed

        return HttpResponseNotAllowed(["GET", "POST"])
    form = RecipeImportForm(request.POST)
    if not form.is_valid():
        return render(
            request, "recipe_import_review.html", {"meal": meal, "form": form}
        )

    with transaction.atomic():
        category_name = (meal.get("strCategory") or "Uncategorized").strip()

        category = (
            Category.objects.filter(name__iexact=category_name, owner_id=request.user)
            .order_by("pk")
            .first()
        )
        if category is None:
            category = Category.objects.create(
                name=category_name, owner_id=request.user
            )

        recipe = Recipe.objects.create(
            title=meal.get("strMeal") or "Untitled Recipe",
            description=(
                f"Imported from TheMealDB - "
                f"{meal.get('strArea') or 'International'} cuisine"
            ),
            instructions=meal.get("strInstructions") or "",
            category=category,
            owner_id=request.user,
            difficulty=form.cleaned_data["difficulty"],
            prep_time=form.cleaned_data["prep_time"],
            cook_time=form.cleaned_data["cook_time"],
            servings=form.cleaned_data["servings"],
            themealdb_id=meal_id,
            image_url=meal.get("strMealThumb") or "",
            source_url=meal.get("strSource") or "",
            source_name="TheMealDB",
            source_id=str(meal_id),
        )

        for item in extract_ingredients(meal):
            ingredient, created = Ingredient.objects.get_or_create(
                name=item["name"],
            )

            RecipeIngredient.objects.create(
                recipe=recipe,
                ingredient=ingredient,
                measurement=item["measurement"],
                quantity=item["quantity"],
                unit=item["unit"],
            )

    messages.success(
        request,
        f"{recipe.title} was imported successfully!",
    )

    return redirect(recipe.get_absolute_url())


@login_required
@require_POST
def ingredient_create(request):
    """Allow authenticated users to add ingredients."""

    name = " ".join(request.POST.get("name", "").split())

    if not name:
        return JsonResponse(
            {"error": "Ingredient name is required."},
            status=400,
        )

    if len(name) > 150:
        return JsonResponse(
            {"error": "Ingredient name cannot exceed 150 characters."},
            status=400,
        )

    existing = Ingredient.objects.filter(name__iexact=name).first()

    if existing:
        return JsonResponse(
            {
                "id": existing.pk,
                "name": existing.name,
                "created": False,
            }
        )

    try:
        ingredient, created = Ingredient.objects.get_or_create(name=name.title())
    except IntegrityError:
        return JsonResponse(
            {"error": "Unable to add ingredient. Please try again."},
            status=409,
        )

    return JsonResponse(
        {
            "id": ingredient.pk,
            "name": ingredient.name,
            "created": created,
        },
        status=201 if created else 200,
    )


class OwnedCategoryMixin(LoginRequiredMixin):
    model = Category
    success_url = reverse_lazy("category_list")

    def get_queryset(self):
        return Category.objects.filter(owner_id=self.request.user).order_by(
            Lower("name"), "pk"
        )


class CategoryListView(OwnedCategoryMixin, ListView):
    template_name = "category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .annotate(
                recipe_count=Count(
                    "recipes", filter=Q(recipes__owner_id=self.request.user)
                )
            )
        )


class CategoryFormMixin:
    form_class = CategoryForm
    template_name = "category_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.owner_id = self.request.user
        return super().form_valid(form)


class CategoryCreateView(OwnedCategoryMixin, CategoryFormMixin, CreateView):
    pass


class CategoryUpdateView(OwnedCategoryMixin, CategoryFormMixin, UpdateView):
    pass


class CategoryDeleteView(OwnedCategoryMixin, DeleteView):
    template_name = "category_delete.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["recipe_count"] = self.object.recipes.filter(
            owner_id=self.request.user
        ).count()
        return context

    def form_valid(self, form):
        # Avoid modifying another user's recipes if legacy invalid links exist.
        if self.object.recipes.exclude(owner_id=self.request.user).exists():
            messages.error(
                self.request,
                "This category has invalid recipe links. Contact an administrator.",
            )
            return redirect("category_list")
        return super().form_valid(form)


from .forms import ContactForm
from .models import ContactSubmission
from django.utils import timezone
from datetime import timedelta
from django.views.decorators.http import require_http_methods


@login_required
@require_http_methods(["GET", "POST"])
def contact_us(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            if ContactSubmission.objects.filter(
                user=request.user, created_at__gte=timezone.now() - timedelta(hours=1)
            ).count() >= 5:
                form.add_error(None, "You have reached the hourly message limit. Please try again later.")
            else:
                submission = form.save(commit=False)
                submission.user = request.user
                submission.save()
                messages.success(request, "Thank you for contacting us! Your message has been received.")
                return redirect("contact_us")
    else:
        form = ContactForm(initial={
            "first_name": request.user.first_name,
            "last_name": request.user.last_name,
            "email": request.user.email,
        })
    return render(request, "contact_us.html", {"form": form})
