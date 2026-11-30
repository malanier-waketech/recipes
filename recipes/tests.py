from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase, SimpleTestCase
from django.urls import reverse
from .models import Recipe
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
        self.assertEqual(recipe.recipe_ingredients.get().measurement, "1 tsp")

    @patch("recipes.views.get_meal")
    def test_missing_values_not_saved(self, get_meal):
        get_meal.return_value = self.meal
        response = self.client.post(self.url, {"difficulty":"easy"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Recipe.objects.exists())
