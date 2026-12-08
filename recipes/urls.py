from django.urls import path

from .views import (
    CategoryListView,
    CategoryCreateView,
    CategoryUpdateView,
    CategoryDeleteView,
    RecipeCreateView,
    RecipeDeleteView,
    RecipeDetailView,
    RecipeListView,
    RecipeUpdateView,
    ingredient_create,
    contact_us,
    recipe_api_import,
    recipe_api_search,
)

urlpatterns = [
    path("contact/", contact_us, name="contact_us"),
    path("categories/", CategoryListView.as_view(), name="category_list"),
    path("categories/new/", CategoryCreateView.as_view(), name="category_new"),
    path("categories/<int:pk>/edit/", CategoryUpdateView.as_view(), name="category_edit"),
    path("categories/<int:pk>/delete/", CategoryDeleteView.as_view(), name="category_delete"),
    path("<int:pk>/", RecipeDetailView.as_view(), name="recipe_detail"),
    path("<int:pk>/edit/", RecipeUpdateView.as_view(), name="recipe_edit"),
    path("<int:pk>/delete/", RecipeDeleteView.as_view(), name="recipe_delete"),
    path("new/", RecipeCreateView.as_view(), name="recipe_new"),
    path("", RecipeListView.as_view(), name="recipe_list"),
    path("find/", recipe_api_search, name="recipe_api_search"),
    path("import/<str:meal_id>/", recipe_api_import, name="recipe_api_import"),
    path("ingredients/add/",ingredient_create,name="ingredient_create",),
]
