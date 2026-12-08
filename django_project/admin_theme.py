from django.templatetags.static import static
from django.urls import reverse_lazy


def item(title, icon, app, model, badge=None):
    result = {
        "title": title, "icon": icon,
        "link": reverse_lazy(f"admin:{app}_{model}_changelist"),
        "permission": lambda request: (
            request.user.has_perm(f"{app}.view_{model}")
            or request.user.has_perm(f"{app}.change_{model}")
        ),
    }
    if badge:
        result["badge"] = badge
    return result


UNFOLD = {
    "SITE_TITLE": "Ctrl + Alt + Eats Admin",
    "SITE_HEADER": "Ctrl + Alt + Eats",
    "SITE_SUBHEADER": "Administration Portal",
    "SITE_URL": "/",
    "SITE_LOGO": lambda request: static("images/logo.png"),
    "SITE_FAVICONS": [{"rel": "icon", "type": "image/png", "href": lambda request: static("images/favicon.png")}],
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "DASHBOARD_CALLBACK": "recipes.admin_dashboard.dashboard_callback",
    "STYLES": [lambda request: static("css/admin_custom.css")],
"COLORS": {
    "base": {
        "50": "247 245 237",
        "100": "232 238 227",
        "200": "214 223 210",
        "300": "197 216 191",
        "400": "140 167 131",
        "500": "89 105 88",
        "600": "69 87 68",
        "700": "52 75 56",
        "800": "41 76 56",
        "900": "32 62 45",
        "950": "16 32 23",
    },
    "primary": {
        "50": "240 245 237",
        "100": "220 231 215",
        "200": "197 216 191",
        "300": "166 194 157",
        "400": "131 167 124",
        "500": "82 118 83",
        "600": "56 99 74",
        "700": "41 76 56",
        "800": "32 62 45",
        "900": "25 49 35",
        "950": "16 32 23",
    },
    "font": {
        "subtle-light": "var(--color-base-500)",
        "subtle-dark": "var(--color-base-400)",
        "default-light": "var(--color-base-600)",
        "default-dark": "var(--color-base-300)",
        "important-light": "var(--color-base-900)",
        "important-dark": "var(--color-base-100)",
    },
},
    "SIDEBAR": {
        "show_search": True, "show_all_applications": True,
        "navigation": [
            {"title": "Overview", "items": [{"title": "Dashboard", "icon": "dashboard", "link": reverse_lazy("admin:index")}]},
            {"title": "User management", "separator": True, "items": [item("Users", "group", "accounts", "customuser"), item("Groups", "shield", "auth", "group")]},
            {"title": "Cookbook", "separator": True, "items": [item("Recipes", "menu_book", "recipes", "recipe"), item("Categories", "category", "recipes", "category"), item("Ingredients", "nutrition", "recipes", "ingredient"), item("Recipe ingredients", "list_alt", "recipes", "recipeingredient"), item("Comments", "chat", "recipes", "comment")]},
            {"title": "Grocery management", "separator": True, "items": [item("Grocery lists", "shopping_cart", "groceries", "grocerylist"), item("Grocery items", "checklist", "groceries", "grocerylistitem")]},
            {"title": "Customer support", "separator": True, "items": [item("Contact submissions", "mail", "recipes", "contactsubmission", "recipes.admin_dashboard.new_inquiry_count")]},
            {"title": "Quick links", "separator": True, "items": [{"title": "View website", "icon": "open_in_new", "link": "/"}]},
        ],
    },
}
