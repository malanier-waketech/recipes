from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase, SimpleTestCase
from django.urls import reverse
from .models import Category, Ingredient, Recipe, RecipeIngredient
from .services.themealdb import extract_ingredients, parse_measurement
from .services.recipe_metadata import parse_metadata, minutes, servings


class MetadataTests(SimpleTestCase):
    def test_duration(self):
        self.assertEqual(minutes("PT1H15M"), 75)
        self.assertIsNone(minutes("unknown"))

    def test_yield(self):
        self.assertEqual(servings("4 servings"), 4)
        self.assertIsNone(servings("4-6 servings"))

    def test_json_ld(self):
        html = '<script type="application/ld+json">{"@graph":[{"@type":"Recipe","name":"Soup","prepTime":"PT10M","cookTime":"PT20M","recipeYield":"4 servings"}]}</script>'
        self.assertEqual(parse_metadata(html, "Soup")["servings"], 4)
        self.assertEqual(parse_metadata(html, "Different recipe"), {})


class RecipeImportTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="importer", password="test-password")
        self.client.force_login(self.user)
        self.url = reverse("recipe_api_import", args=["123"])
        self.meal = {"strMeal":"Soup", "strCategory":"Starter", "strInstructions":"Cook", "strIngredient1":"Salt", "strMeasure1":"1 tsp"}

    @patch("recipes.views.fetch_metadata", return_value={"prep_time":10,"cook_time":20,"servings":4})
    @patch("recipes.views.get_meal")
    def test_review_does_not_save(self, get_meal, metadata):
        get_meal.return_value = self.meal
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].initial["servings"], 4)
        self.assertFalse(Recipe.objects.exists())

    @patch("recipes.views.get_meal")
    def test_import_values(self, get_meal):
        get_meal.return_value = self.meal
        response = self.client.post(self.url, {"prep_time":10,"cook_time":20,"servings":4,"difficulty":"easy"})
        recipe = Recipe.objects.get(owner_id=self.user)
        self.assertEqual(response.status_code, 302)
        self.assertEqual((recipe.prep_time, recipe.cook_time, recipe.total_time, recipe.servings), (10,20,30,4))
        ingredient = recipe.recipe_ingredients.get()
        self.assertEqual(ingredient.measurement, "1 tsp")
        self.assertEqual(ingredient.quantity, Decimal("1"))
        self.assertEqual(ingredient.unit, "tsp")

    @patch("recipes.views.get_meal")
    def test_missing_values_not_saved(self, get_meal):
        get_meal.return_value = self.meal
        response = self.client.post(self.url, {"difficulty":"easy"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Recipe.objects.exists())

    @patch("recipes.views.get_meal")
    def test_duplicate_import(self, get_meal):
        get_meal.return_value = self.meal
        data = {"prep_time": 10, "cook_time": 20, "servings": 4, "difficulty": "easy"}
        self.client.post(self.url, data)
        self.client.post(self.url, data)
        self.assertEqual(Recipe.objects.filter(owner_id=self.user).count(), 1)

    @patch("recipes.views.get_meal")
    def test_multiple_ingredients(self, get_meal):
        get_meal.return_value = {**self.meal, "strIngredient2": "Flour", "strMeasure2": "250g"}
        response = self.client.post(self.url, {"prep_time": 10, "cook_time": 20, "servings": 4, "difficulty": "easy"})
        self.assertEqual(response.status_code, 302)
        recipe = Recipe.objects.get(owner_id=self.user)
        self.assertEqual(recipe.recipe_ingredients.count(), 2)
        flour = recipe.recipe_ingredients.get(ingredient__name="Flour")
        self.assertEqual((flour.quantity, flour.unit), (Decimal("250"), "g"))

    @patch("recipes.views.get_meal", return_value=None)
    def test_missing_meal(self, get_meal):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Recipe.objects.exists())


class IngredientMeasurementTests(SimpleTestCase):
    """Regression tests for imported ingredient measurements."""

    def test_measurement_formats(self):
        cases = [
            ("250g", Decimal("250"), "g"),
            ("1 tsp", Decimal("1"), "tsp"),
            ("1/2 cup", Decimal("0.5"), "cup"),
            ("1 1/2 cups", Decimal("1.5"), "cups"),
            ("½ cup", Decimal("0.5"), "cup"),
            ("2.5 tbsp", Decimal("2.5"), "tbsp"),
            ("3", Decimal("3"), ""),
            ("To taste", None, "To taste"),
            ("", None, ""),
            (None, None, ""),
        ]
        for measurement, quantity, unit in cases:
            with self.subTest(measurement=measurement):
                self.assertEqual(parse_measurement(measurement), (quantity, unit))

    def test_extract_ingredients_preserves_measurement(self):
        items = extract_ingredients({
            "strIngredient1": "Flour", "strMeasure1": "250g",
            "strIngredient2": "", "strMeasure2": "",
            "strIngredient3": "Milk", "strMeasure3": "1/2 cup",
        })
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["measurement"], "250g")
        self.assertEqual(items[0]["quantity"], Decimal("250"))
        self.assertEqual(items[0]["unit"], "g")
        self.assertEqual(items[1]["quantity"], Decimal("0.5"))
        self.assertEqual(items[1]["unit"], "cup")


class RecipeModelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="cook")
        self.recipe = Recipe.objects.create(
            owner_id=self.user, title="Tomato Soup", instructions="Simmer.",
            prep_time=10, cook_time=20,
        )

    def test_string_representation(self):
        self.assertEqual(str(self.recipe), "Tomato Soup")

    def test_total_time(self):
        self.assertEqual(self.recipe.total_time, 30)

    def test_defaults(self):
        self.assertEqual(self.recipe.servings, 1)
        self.assertEqual(self.recipe.difficulty, "easy")
        self.assertFalse(self.recipe.is_favorite)

    def test_absolute_url(self):
        self.assertEqual(self.recipe.get_absolute_url(), reverse("recipe_detail", args=[self.recipe.pk]))

    def test_ingredient_relationship(self):
        ingredient = Ingredient.objects.create(name="Salt")
        RecipeIngredient.objects.create(recipe=self.recipe, ingredient=ingredient, quantity=Decimal("1"), unit="tsp")
        self.assertEqual(self.recipe.ingredients.get(), ingredient)
        self.assertEqual(self.recipe.recipe_ingredients.get().quantity, Decimal("1"))


class RecipeViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="owner")
        self.other = get_user_model().objects.create_user(username="other")
        self.recipe = Recipe.objects.create(owner_id=self.user, title="Tomato Soup", instructions="Simmer.")
        self.private_recipe = Recipe.objects.create(owner_id=self.other, title="Private Pasta", instructions="Boil.")
        self.client.force_login(self.user)

    def test_cookbook_only_shows_owned_recipes(self):
        response = self.client.get(reverse("recipe_list"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.recipe, response.context["recipe_list"])
        self.assertNotIn(self.private_recipe, response.context["recipe_list"])

    def test_search(self):
        response = self.client.get(reverse("recipe_list"), {"q": "Tomato"})
        self.assertEqual(list(response.context["recipe_list"]), [self.recipe])

    def test_detail(self):
        response = self.client.get(self.recipe.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["object"], self.recipe)

    def test_private_detail_denied(self):
        self.assertIn(self.client.get(self.private_recipe.get_absolute_url()).status_code, (403, 404))

    def test_login_required(self):
        self.client.logout()
        for url in (reverse("recipe_list"), self.recipe.get_absolute_url()):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 302)

    def test_favorite_toggle(self):
        for expected in (True, False):
            response = self.client.post(self.recipe.get_absolute_url(), {"action": "favorite"})
            self.assertEqual(response.status_code, 302)
            self.recipe.refresh_from_db()
            self.assertEqual(self.recipe.is_favorite, expected)

    def test_favorites_filter(self):
        self.recipe.is_favorite = True
        self.recipe.save(update_fields=["is_favorite"])
        Recipe.objects.create(owner_id=self.user, title="Plain Rice", instructions="Cook.")
        response = self.client.get(reverse("recipe_list"), {"favorites": "1"})
        self.assertEqual(list(response.context["recipe_list"]), [self.recipe])

    def test_delete_owned_recipe(self):
        response = self.client.post(reverse("recipe_delete", args=[self.recipe.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Recipe.objects.filter(pk=self.recipe.pk).exists())

    def test_cannot_delete_another_users_recipe(self):
        response = self.client.post(reverse("recipe_delete", args=[self.private_recipe.pk]))
        self.assertIn(response.status_code, (403, 404))
        self.assertTrue(Recipe.objects.filter(pk=self.private_recipe.pk).exists())

    def test_cannot_edit_another_users_recipe(self):
        response = self.client.get(reverse("recipe_edit", args=[self.private_recipe.pk]))
        self.assertIn(response.status_code, (403, 404))



class RecipeDiscoveryServiceTests(SimpleTestCase):
    @patch("recipes.services.themealdb.fetch_meals", return_value=[])
    def test_filter_endpoints(self, fetch):
        from .services.themealdb import filter_meals
        for mode, key, query in [
            ("ingredient", "i", "Chicken Breast"),
            ("category", "c", "Dessert"),
            ("cuisine", "a", "Italian"),
        ]:
            with self.subTest(mode=mode):
                filter_meals(mode, query)
                fetch.assert_called_with("filter.php", {key: query})

    @patch("recipes.services.themealdb.cache")
    @patch("recipes.services.themealdb.fetch_meals")
    def test_options_sorted_and_cached(self, fetch, cache):
        from .services.themealdb import list_search_options
        cache.get.return_value = None
        fetch.return_value = [{"strCategory": "Dessert"}, {"strCategory": "beef"}]
        self.assertEqual(list_search_options("category"), ["beef", "Dessert"])
        fetch.assert_called_once_with("list.php", {"c": "list"})
        cache.set.assert_called_once_with(
            "themealdb:search-options:category", ["beef", "Dessert"], 3600
        )


class RecipeDiscoveryViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="discoverer")
        self.client.force_login(self.user)
        self.url = reverse("recipe_api_search")
        self.meal = {"idMeal": "123", "strMeal": "Soup"}

    @patch("recipes.views.search_meals")
    def test_name_search(self, search):
        search.return_value = [self.meal]
        response = self.client.get(self.url, {"q": "Soup"})
        search.assert_called_once_with("Soup")
        self.assertContains(response, "Soup")
        self.assertEqual(response.context["result_count"], 1)
        self.assertFalse(Recipe.objects.exists())

    @patch("recipes.views.list_search_options", return_value=[])
    @patch("recipes.views.filter_meals")
    def test_filter_searches(self, search, options):
        search.return_value = [self.meal]
        for mode, query in [("ingredient", "Salt"), ("category", "Starter"), ("cuisine", "Italian")]:
            with self.subTest(mode=mode):
                response = self.client.get(self.url, {"mode": mode, "q": query})
                self.assertEqual(response.status_code, 200)
                search.assert_called_with(mode, query)
                self.assertEqual(response.context["result_count"], 1)

    @patch("recipes.views.search_meals", return_value=[])
    def test_no_results(self, search):
        self.assertContains(self.client.get(self.url, {"q": "Unknown"}), "No matching recipes")

    @patch("recipes.views.search_meals")
    def test_api_error(self, search):
        from .services.themealdb import MealDBError
        search.side_effect = MealDBError("API unavailable")
        self.assertContains(self.client.get(self.url, {"q": "Soup"}), "API unavailable")

    @patch("recipes.views.search_meals")
    def test_saved_indicator_is_owner_specific(self, search):
        search.return_value = [self.meal]
        other = get_user_model().objects.create_user(username="other_discoverer")
        Recipe.objects.create(owner_id=other, title="Soup", instructions="Cook", themealdb_id="123")
        response = self.client.get(self.url, {"q": "Soup"})
        self.assertFalse(response.context["meals"][0]["saved_url"])
        recipe = Recipe.objects.create(owner_id=self.user, title="Soup", instructions="Cook", themealdb_id="123")
        response = self.client.get(self.url, {"q": "Soup"})
        self.assertEqual(response.context["meals"][0]["saved_url"], recipe.get_absolute_url())

    def test_guest_can_open_discovery(self):
        self.client.logout()
        self.assertContains(self.client.get(self.url), "Find New Recipes")

    @patch("recipes.views.search_meals")
    def test_guest_name_search(self, search):
        self.client.logout()
        search.return_value = [self.meal]
        response = self.client.get(self.url, {"q": "Soup"})
        self.assertContains(response, "Soup")
        self.assertContains(response, "Log In to Import")
        self.assertNotContains(response, "Review &amp; Import Recipe")
        self.assertFalse(Recipe.objects.exists())

    @patch("recipes.views.list_search_options", return_value=[])
    @patch("recipes.views.filter_meals")
    def test_guest_filter_searches(self, search, options):
        self.client.logout()
        search.return_value = [self.meal]
        for mode, query in [("ingredient", "Salt"), ("category", "Starter"), ("cuisine", "Italian")]:
            with self.subTest(mode=mode):
                response = self.client.get(self.url, {"mode": mode, "q": query})
                self.assertContains(response, "Log In to Import")
                search.assert_called_with(mode, query)
                self.assertEqual(response.context["result_count"], 1)
        self.assertFalse(Recipe.objects.exists())

    @patch("recipes.views.search_meals")
    def test_guest_cannot_see_saved_recipe(self, search):
        Recipe.objects.create(owner_id=self.user, title="Soup", instructions="Cook", themealdb_id="123")
        self.client.logout()
        search.return_value = [self.meal]
        response = self.client.get(self.url, {"q": "Soup"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["meals"][0]["saved_url"])
        self.assertNotContains(response, "Already in My Cookbook")

    @patch("recipes.views.get_meal")
    def test_guest_cannot_import(self, get_meal):
        self.client.logout()
        url = reverse("recipe_api_import", args=["123"])
        expected = reverse("login") + "?next=" + url
        for response in (self.client.get(url), self.client.post(url, {"prep_time": 10, "cook_time": 20, "servings": 4, "difficulty": "easy"})):
            self.assertRedirects(response, expected, fetch_redirect_response=False)
        get_meal.assert_not_called()
        self.assertFalse(Recipe.objects.exists())

    @patch("recipes.views.search_meals")
    def test_invalid_mode(self, search):
        self.assertContains(self.client.get(self.url, {"mode": "invalid", "q": "Soup"}), "Choose a valid search method")
        search.assert_not_called()

class CategoryOwnershipTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="category_owner")
        self.other = get_user_model().objects.create_user(username="category_other")
        self.own = Category.objects.create(owner_id=self.user, name="Breakfast")
        self.private = Category.objects.create(owner_id=self.other, name="Private")
        self.recipe = Recipe.objects.create(owner_id=self.user, title="Toast", instructions="Toast.", category=self.own)
        self.client.force_login(self.user)

    def test_list_owned_only(self):
        response = self.client.get(reverse("category_list"))
        self.assertEqual(list(response.context["categories"]), [self.own])

    def test_create(self):
        response = self.client.post(reverse("category_new"), {"name": "Dessert", "owner_id": self.other.pk})
        self.assertRedirects(response, reverse("category_list"))
        self.assertTrue(Category.objects.filter(owner_id=self.user, name="Dessert").exists())

    def test_duplicate_and_blank_names(self):
        for name in (" breakfast ", " "):
            response = self.client.post(reverse("category_new"), {"name": name})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
        self.assertEqual(Category.objects.filter(owner_id=self.user).count(), 1)

    def test_same_name_different_owner(self):
        self.assertEqual(self.client.post(reverse("category_new"), {"name": "Private"}).status_code, 302)

    def test_edit(self):
        response = self.client.post(reverse("category_edit", args=[self.own.pk]), {"name": "Brunch"})
        self.assertEqual(response.status_code, 302)
        self.own.refresh_from_db()
        self.assertEqual(self.own.name, "Brunch")

    def test_delete_preserves_recipe(self):
        url = reverse("category_delete", args=[self.own.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Category.objects.filter(pk=self.own.pk).exists())
        self.assertEqual(self.client.post(url).status_code, 302)
        self.recipe.refresh_from_db()
        self.assertIsNone(self.recipe.category_id)

    def test_other_category_access_denied(self):
        for route in ("category_edit", "category_delete"):
            url = reverse(route, args=[self.private.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {"name": "Changed"}).status_code, 404)
        self.private.refresh_from_db()
        self.assertEqual(self.private.name, "Private")

    def test_recipe_category_choices_and_forged_post(self):
        for url in (reverse("recipe_new"), reverse("recipe_edit", args=[self.recipe.pk])):
            response = self.client.get(url)
            self.assertEqual(list(response.context["form"].fields["category"].queryset), [self.own])
            prefix = response.context["ingredient_formset"].prefix
            data = {"title": "Toast", "instructions": "Toast.", "prep_time": 1,
                    "cook_time": 2, "servings": 1, "difficulty": "easy",
                    "category": self.private.pk, f"{prefix}-TOTAL_FORMS": 0,
                    f"{prefix}-INITIAL_FORMS": 0}
            response = self.client.post(url, data)
            self.assertEqual(response.status_code, 200)
            self.assertIn("category", response.context["form"].errors)
        self.recipe.refresh_from_db()
        self.assertEqual(self.recipe.category, self.own)
        self.assertEqual(Recipe.objects.count(), 1)

    def test_owned_category_assignment(self):
        url = reverse("recipe_new")
        prefix = self.client.get(url).context["ingredient_formset"].prefix
        data = {"title": "New Toast", "instructions": "Toast.", "prep_time": 1,
                "cook_time": 2, "servings": 1, "difficulty": "easy",
                "category": self.own.pk, f"{prefix}-TOTAL_FORMS": 0,
                f"{prefix}-INITIAL_FORMS": 0}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(Recipe.objects.get(title="New Toast").category, self.own)

    def test_login_required(self):
        self.client.logout()
        for route, args in [("category_list", []), ("category_new", []),
                            ("category_edit", [self.own.pk]), ("category_delete", [self.own.pk])]:
            self.assertEqual(self.client.get(reverse(route, args=args)).status_code, 302)

    @patch("recipes.views.get_meal")
    def test_import_category_owned(self, get_meal):
        get_meal.return_value = {"strMeal": "Soup", "strCategory": "Private", "strInstructions": "Cook"}
        response = self.client.post(reverse("recipe_api_import", args=["999"]),
                                    {"prep_time": 1, "cook_time": 2, "servings": 1, "difficulty": "easy"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Recipe.objects.get(themealdb_id="999").category.owner_id, self.user)
