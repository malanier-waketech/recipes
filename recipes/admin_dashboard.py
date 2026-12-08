from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from groceries.models import GroceryList
from .models import Category, Ingredient, Recipe, ContactSubmission


def allowed(request, model):
    opts = model._meta
    return any(request.user.has_perm(f"{opts.app_label}.{action}_{opts.model_name}") for action in ("view", "change"))


def new_inquiry_count(request):
    if not allowed(request, ContactSubmission):
        return None
    return ContactSubmission.objects.filter(status=ContactSubmission.Status.NEW).count() or None


def dashboard_callback(request, context):
    User = get_user_model()
    cards = []
    def add(label, model, icon, query=None):
        if allowed(request, model):
            opts = model._meta
            cards.append({"label": label, "icon": icon, "value": (query if query is not None else model.objects.all()).count(), "url": reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")})
    add("Registered users", User, "group")
    add("New users (30 days)", User, "person_add", User.objects.filter(date_joined__gte=timezone.now()-timedelta(days=30)))
    add("Total recipes", Recipe, "menu_book")
    add("Imported recipes", Recipe, "download", Recipe.objects.filter(Q(themealdb_id__isnull=False) & ~Q(themealdb_id="") | ~Q(source_name="")))
    add("Favorite recipes", Recipe, "favorite", Recipe.objects.filter(is_favorite=True))
    add("Categories", Category, "category")
    add("Ingredients", Ingredient, "nutrition")
    add("Grocery lists", GroceryList, "shopping_cart")
    for status, label in ContactSubmission.Status.choices:
        add(label + " inquiries", ContactSubmission, "mail", ContactSubmission.objects.filter(status=status))
    context["dashboard_cards"] = cards
    if allowed(request, ContactSubmission):
        context["show_contacts"] = True
        context["recent_contacts"] = ContactSubmission.objects.order_by("-created_at")[:5]
    if allowed(request, User):
        context["show_users"] = True
        context["recent_users"] = User.objects.order_by("-date_joined")[:5]
    if allowed(request, Recipe):
        context["show_recipes"] = True
        today = timezone.localdate()
        months = []
        for offset in range(5, -1, -1):
            year, month = divmod(today.year * 12 + today.month - 1 - offset, 12)
            month += 1
            count = Recipe.objects.filter(created_at__year=year, created_at__month=month).count()
            from datetime import date
            months.append({"label": date(year, month, 1).strftime("%b %Y"), "count": count})
        maximum = max([m["count"] for m in months] + [1])
        for m in months:
            m["width"] = round(100*m["count"]/maximum)
        context["recipe_months"] = months
    return context
