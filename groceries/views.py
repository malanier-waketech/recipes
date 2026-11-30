from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.urls import reverse, reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .forms import GroceryListForm, GroceryListItemForm
from .models import GroceryList, GroceryListItem
from django.core.exceptions import ValidationError

from recipes.models import Recipe

from .forms import AddRecipeToGroceryListForm
from .services import add_recipe_ingredients

class GroceryListOwnerMixin(LoginRequiredMixin):
    """Restricts grocery list access to the current owner."""

    model = GroceryList

    def get_queryset(self):
        return super().get_queryset().filter(
            owner=self.request.user
        )


class GroceryListView(GroceryListOwnerMixin, ListView):
    """Displays grocery lists belonging to the current user."""

    template_name = "groceries/grocery_list.html"

    context_object_name = "grocery_lists"

    def get_queryset(self):
        return super().get_queryset().annotate(
            item_count=Count("items"),
            purchased_count=Count(
                "items",
                filter=Q(items__is_purchased=True),
            ),
        ).order_by("-is_active", "-updated_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        grocery_lists = context["grocery_lists"]

        grocery_items = GroceryListItem.objects.filter(
            grocery_list__owner=self.request.user
        )

        context["total_lists"] = grocery_lists.count()

        context["active_lists"] = grocery_lists.filter(
            is_active=True
        ).count()

        context["total_items"] = grocery_items.count()

        context["purchased_items"] = grocery_items.filter(
            is_purchased=True
        ).count()

        context["remaining_items"] = grocery_items.filter(
            is_purchased=False
        ).count()

        return context


def build_grocery_detail_context(
    grocery_list,
    add_form=None,
    edit_form=None,
    editing_item=None,
):
    """Builds the grocery list detail page context."""

    grocery_items = list(
        grocery_list.items.select_related("ingredient")
    )

    department_groups = []

    for value, label in GroceryListItem.Department.choices:

        items = [
            item
            for item in grocery_items
            if item.department == value
        ]

        if items:
            department_groups.append(
                {
                    "name": label,
                    "items": items,
                    "total": len(items),
                    "purchased": sum(
                        item.is_purchased for item in items
                    ),
                }
            )

    edit_forms = []

    for item in grocery_items:

        if (
            editing_item is not None
            and item.pk == editing_item.pk
        ):
            form = edit_form
        else:
            form = GroceryListItemForm(
                instance=item,
                prefix=f"edit-{item.pk}",
            )

        edit_forms.append(
            {
                "item": item,
                "form": form,
            }
        )

    total_items = len(grocery_items)

    purchased_items = sum(
        item.is_purchased for item in grocery_items
    )

    remaining_items = total_items - purchased_items

    progress = (
        round(purchased_items / total_items * 100)
        if total_items
        else 0
    )

    return {
        "grocery_list": grocery_list,
        "grocery_items": grocery_items,
        "department_groups": department_groups,
        "add_form": (
            add_form
            if add_form is not None
            else GroceryListItemForm(prefix="add")
        ),
        "edit_forms": edit_forms,
        "total_items": total_items,
        "purchased_items": purchased_items,
        "remaining_items": remaining_items,
        "progress_percentage": progress,
        "is_complete": (
            total_items > 0 and remaining_items == 0
        ),
        "open_modal": (
            f"editItemModal{editing_item.pk}"
            if editing_item is not None
            else "addItemModal"
            if add_form is not None
            else ""
        ),
    }



class GroceryListDetailView(
    GroceryListOwnerMixin,
    DetailView,
):
    """Displays an interactive grocery shopping list."""

    template_name = "groceries/grocery_detail.html"

    context_object_name = "grocery_list"

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)

        context.update(
            build_grocery_detail_context(self.object)
        )

        return context



class GroceryListCreateView(
    GroceryListOwnerMixin,
    CreateView,
):
    """Creates a grocery list for the current user."""

    form_class = GroceryListForm

    template_name = "groceries/grocery_new.html"

    def form_valid(self, form):
        form.instance.owner = self.request.user

        response = super().form_valid(form)

        messages.success(
            self.request,
            f'"{self.object.name}" was created successfully!',
        )

        return response

    def get_success_url(self):
        return reverse(
            "groceries:grocery_detail",
            kwargs={"pk": self.object.pk},
        )


class GroceryListUpdateView(
    GroceryListOwnerMixin,
    UpdateView,
):
    """Updates an existing grocery list."""

    form_class = GroceryListForm

    template_name = "groceries/grocery_edit.html"

    context_object_name = "grocery_list"

    def form_valid(self, form):
        response = super().form_valid(form)

        messages.success(
            self.request,
            f'"{self.object.name}" was updated successfully!',
        )

        return response

    def get_success_url(self):
        return reverse(
            "groceries:grocery_detail",
            kwargs={"pk": self.object.pk},
        )


class GroceryListDeleteView(
    GroceryListOwnerMixin,
    DeleteView,
):
    """Deletes an existing grocery list and its items."""

    template_name = "groceries/grocery_delete.html"

    context_object_name = "grocery_list"

    success_url = reverse_lazy("groceries:grocery_list")

    def form_valid(self, form):
        grocery_list_name = self.object.name

        response = super().form_valid(form)

        messages.success(
            self.request,
            f'"{grocery_list_name}" was deleted successfully.',
        )

        return response


def update_grocery_timestamp(grocery_list):
    """Updates the parent list's last modified timestamp."""

    GroceryList.objects.filter(
        pk=grocery_list.pk
    ).update(updated_at=timezone.now())


@login_required
@require_POST
def grocery_item_add(request, pk):
    """Adds an item to the current user's grocery list."""

    grocery_list = get_object_or_404(
        GroceryList,
        pk=pk,
        owner=request.user,
    )

    form = GroceryListItemForm(
        request.POST,
        prefix="add",
    )

    if form.is_valid():

        with transaction.atomic():

            item = form.save(commit=False)
            item.grocery_list = grocery_list
            item.save()

            update_grocery_timestamp(grocery_list)

        messages.success(
            request,
            f'"{item.item_name}" was added to your grocery list.',
        )

        return redirect(
            "groceries:grocery_detail",
            pk=grocery_list.pk,
        )

    context = build_grocery_detail_context(
        grocery_list,
        add_form=form,
    )

    return render(
        request,
        "groceries/grocery_detail.html",
        context,
    )


@login_required
@require_POST
def grocery_item_edit(request, pk, item_pk):
    """Updates an existing grocery item."""

    grocery_list = get_object_or_404(
        GroceryList,
        pk=pk,
        owner=request.user,
    )

    item = get_object_or_404(
        GroceryListItem,
        pk=item_pk,
        grocery_list=grocery_list,
    )

    form = GroceryListItemForm(
        request.POST,
        instance=item,
        prefix=f"edit-{item.pk}",
    )

    if form.is_valid():

        with transaction.atomic():

            form.save()

            update_grocery_timestamp(grocery_list)

        messages.success(
            request,
            f'"{item.item_name}" was updated successfully.',
        )

        return redirect(
            "groceries:grocery_detail",
            pk=grocery_list.pk,
        )

    context = build_grocery_detail_context(
        grocery_list,
        edit_form=form,
        editing_item=item,
    )

    return render(
        request,
        "groceries/grocery_detail.html",
        context,
    )


@login_required
@require_POST
def grocery_item_delete(request, pk, item_pk):
    """Deletes an individual grocery item."""

    grocery_list = get_object_or_404(
        GroceryList,
        pk=pk,
        owner=request.user,
    )

    item = get_object_or_404(
        GroceryListItem,
        pk=item_pk,
        grocery_list=grocery_list,
    )

    item_name = item.item_name

    with transaction.atomic():

        item.delete()

        update_grocery_timestamp(grocery_list)

    messages.success(
        request,
        f'"{item_name}" was removed from your grocery list.',
    )

    return redirect(
        "groceries:grocery_detail",
        pk=grocery_list.pk,
    )


@login_required
@require_POST
def grocery_item_toggle(request, pk, item_pk):
    """Updates an item's purchased status."""

    grocery_list = get_object_or_404(
        GroceryList,
        pk=pk,
        owner=request.user,
    )

    item = get_object_or_404(
        GroceryListItem,
        pk=item_pk,
        grocery_list=grocery_list,
    )

    with transaction.atomic():

        item.is_purchased = (
            request.POST.get("is_purchased") == "on"
        )

        item.save(
            update_fields=[
                "is_purchased",
                "updated_at",
            ]
        )

        update_grocery_timestamp(grocery_list)

    return redirect(
        "groceries:grocery_detail",
        pk=grocery_list.pk,
    )


@login_required
@require_POST
def grocery_clear_purchased(request, pk):
    """Removes all purchased items from a grocery list."""

    grocery_list = get_object_or_404(
        GroceryList,
        pk=pk,
        owner=request.user,
    )

    purchased_items = grocery_list.items.filter(
        is_purchased=True
    )

    with transaction.atomic():

        _, deleted_objects = purchased_items.delete()

        deleted_count = deleted_objects.get(
            GroceryListItem._meta.label,
            0,
        )

        if deleted_count:
            update_grocery_timestamp(grocery_list)

    messages.success(
        request,
        f"{deleted_count} purchased item(s) removed.",
    )

    return redirect(
        "groceries:grocery_detail",
        pk=grocery_list.pk,
    )


@login_required
@require_POST
def grocery_add_recipe(request, recipe_pk):
    """Adds selected recipe ingredients to a grocery list."""

    recipe = get_object_or_404(
        Recipe,
        pk=recipe_pk,
        owner_id=request.user,
    )

    form = AddRecipeToGroceryListForm(
        request.POST,
        user=request.user,
        recipe=recipe,
    )

    if not form.is_valid():

        for field, errors in form.errors.items():

            for error in errors:

                messages.error(
                    request,
                    str(error),
                )

        return redirect(
            "recipe_detail",
            pk=recipe.pk,
        )

    grocery_list = form.cleaned_data["grocery_list"]

    recipe_ingredients = (
        form.cleaned_data["ingredients"]
    )

    combine_duplicates = (
        form.cleaned_data["combine_duplicates"]
    )

    try:

        result = add_recipe_ingredients(
            grocery_list=grocery_list,
            recipe_ingredients=recipe_ingredients,
            combine_duplicates=combine_duplicates,
        )

    except ValidationError as error:

        messages.error(
            request,
            " ".join(error.messages),
        )

        return redirect(
            "recipe_detail",
            pk=recipe.pk,
        )

    messages.success(
        request,
        (
            f'Ingredients from "{recipe.title}" '
            f'were added to "{grocery_list.name}". '
            f'{result["created"]} new item(s) added and '
            f'{result["merged"]} matching item(s) combined.'
        ),
    )

    return redirect(
        "groceries:grocery_detail",
        pk=grocery_list.pk,
    )


class GroceryListPrintView(GroceryListOwnerMixin, DetailView):
    """Displays a printer-friendly grocery list."""

    template_name = "groceries/grocery_print.html"
    context_object_name = "grocery_list"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        grocery_list = self.object

        # Print preferences
        include_purchased = (
            self.request.GET.get("include_purchased", "0") == "1"
        )

        include_notes = (
            self.request.GET.get("include_notes", "1") == "1"
        )

        group_departments = (
            self.request.GET.get("group_departments", "1") == "1"
        )

        # Retrieve grocery items
        grocery_items = grocery_list.items.all()

        if not include_purchased:
            grocery_items = grocery_items.filter(
                is_purchased=False
            )

        grocery_items = list(
            grocery_items.order_by(
                "department",
                "item_name",
            )
        )

        department_groups = []

        if group_departments:

            for value, label in GroceryListItem.Department.choices:

                items = [
                    item
                    for item in grocery_items
                    if item.department == value
                ]

                if items:
                    department_groups.append({
                        "name": label,
                        "items": items,
                    })

        elif grocery_items:

            department_groups.append({
                "name": "Shopping Items",
                "items": grocery_items,
            })

        context.update({
            "grocery_items": grocery_items,
            "department_groups": department_groups,
            "include_purchased": include_purchased,
            "include_notes": include_notes,
            "group_departments": group_departments,
            "print_date": timezone.localdate(),
            "print_item_count": len(grocery_items),
        })

        return context
