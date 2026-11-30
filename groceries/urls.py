from django.urls import path

from .views import (
    GroceryListCreateView,
    GroceryListDeleteView,
    GroceryListDetailView,
    GroceryListUpdateView,
    GroceryListPrintView,
    GroceryListView,
    grocery_clear_purchased,
    grocery_item_add,
    grocery_item_delete,
    grocery_item_edit,
    grocery_item_toggle,
    grocery_add_recipe,
)

app_name = "groceries"


urlpatterns = [
    # Grocery List CRUD
    path(
        "",
        GroceryListView.as_view(),
        name="grocery_list",
    ),
    path(
        "new/",
        GroceryListCreateView.as_view(),
        name="grocery_new",
    ),
    path(
        "<int:pk>/",
        GroceryListDetailView.as_view(),
        name="grocery_detail",
    ),
    path(
        "<int:pk>/edit/",
        GroceryListUpdateView.as_view(),
        name="grocery_edit",
    ),
    path(
        "<int:pk>/delete/",
        GroceryListDeleteView.as_view(),
        name="grocery_delete",
    ),
    # Grocery Item Management
    path(
        "<int:pk>/items/add/",
        grocery_item_add,
        name="grocery_item_add",
    ),
    path(
        "<int:pk>/items/<int:item_pk>/edit/",
        grocery_item_edit,
        name="grocery_item_edit",
    ),
    path(
        "<int:pk>/items/<int:item_pk>/delete/",
        grocery_item_delete,
        name="grocery_item_delete",
    ),
    path(
        "<int:pk>/items/<int:item_pk>/toggle/",
        grocery_item_toggle,
        name="grocery_item_toggle",
    ),
    path(
        "<int:pk>/clear-purchased/",
        grocery_clear_purchased,
        name="grocery_clear_purchased",
    ),
    # Recipe Integration
    path(
        "recipes/<int:recipe_pk>/add/",
        grocery_add_recipe,
        name="grocery_add_recipe",
    ),
    # Printable Grocery List
    path(
        "<int:pk>/print/",
        GroceryListPrintView.as_view(),
        name="grocery_print",
    ),
]
