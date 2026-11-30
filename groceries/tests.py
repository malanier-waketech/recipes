from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import GroceryList, GroceryListItem
from recipes.models import (
    Category,
    Ingredient,
    Recipe,
    RecipeIngredient,
)

from .services import (
    add_recipe_ingredients,
    normalize_unit,
)

class GroceryListModelTests(TestCase):
    """Tests the GroceryList and GroceryListItem models."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="testuser",
            email="test@example.com",
            password="TestPassword123!",
        )

        self.grocery_list = GroceryList.objects.create(
            owner=self.user,
            name="Weekly Groceries",
        )

        self.item = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="Butter",
            quantity=Decimal("0.500"),
            unit="cup",
            department=GroceryListItem.Department.DAIRY,
        )

    def test_grocery_list_string(self):
        self.assertEqual(
            str(self.grocery_list),
            "Weekly Groceries",
        )

    def test_grocery_list_owner(self):
        self.assertEqual(
            self.grocery_list.owner,
            self.user,
        )

    def test_grocery_item_string(self):
        self.assertEqual(str(self.item), "Butter")

    def test_total_items(self):
        self.assertEqual(
            self.grocery_list.total_items,
            1,
        )

    def test_remaining_items(self):
        self.assertEqual(
            self.grocery_list.remaining_items,
            1,
        )

    def test_purchased_items(self):
        self.item.is_purchased = True
        self.item.save()

        self.assertEqual(
            self.grocery_list.purchased_items,
            1,
        )

    def test_progress_percentage(self):
        GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="Eggs",
            is_purchased=True,
        )

        self.assertEqual(
            self.grocery_list.progress_percentage,
            50,
        )

    def test_empty_list_progress(self):
        empty_list = GroceryList.objects.create(
            owner=self.user,
            name="Empty List",
        )

        self.assertEqual(
            empty_list.progress_percentage,
            0,
        )

        self.assertFalse(empty_list.is_complete)

    def test_completed_grocery_list(self):
        self.item.is_purchased = True
        self.item.save()

        self.assertTrue(self.grocery_list.is_complete)

    def test_display_quantity(self):
        self.assertEqual(
            self.item.display_quantity,
            "0.5 cup",
        )

    def test_manual_item_without_ingredient(self):
        self.assertIsNone(self.item.ingredient)

    def test_invalid_quantity(self):
        self.item.quantity = Decimal("-1.000")

        with self.assertRaises(ValidationError):
            self.item.full_clean()

    def test_delete_grocery_list_cascades(self):
        item_id = self.item.pk

        self.grocery_list.delete()

        self.assertFalse(GroceryListItem.objects.filter(pk=item_id).exists())


class GroceryListCRUDTests(TestCase):
    """Tests grocery list CRUD operations and permissions."""

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="groceryuser",
            password="TestPassword123!",
        )

        self.other_user = User.objects.create_user(
            username="otheruser",
            password="TestPassword123!",
        )

        self.grocery_list = GroceryList.objects.create(
            owner=self.user,
            name="Weekly Groceries",
        )

        self.other_list = GroceryList.objects.create(
            owner=self.other_user,
            name="Private Grocery List",
        )

        self.client.force_login(self.user)

    def test_grocery_list_page(self):
        response = self.client.get(reverse("groceries:grocery_list"))

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "Weekly Groceries")

        self.assertNotContains(
            response,
            "Private Grocery List",
        )

    def test_grocery_list_detail(self):
        response = self.client.get(
            reverse(
                "groceries:grocery_detail",
                args=[self.grocery_list.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "Weekly Groceries")

    def test_create_grocery_list(self):
        response = self.client.post(
            reverse("groceries:grocery_new"),
            {
                "name": "Weekend Cookout",
                "description": "Grilling ingredients",
                "is_active": True,
            },
        )

        new_list = GroceryList.objects.get(
            name="Weekend Cookout",
            owner=self.user,
        )

        self.assertRedirects(
            response,
            reverse(
                "groceries:grocery_detail",
                args=[new_list.pk],
            ),
        )

        self.assertEqual(new_list.owner, self.user)

    def test_update_grocery_list(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_edit",
                args=[self.grocery_list.pk],
            ),
            {
                "name": "Updated Groceries",
                "description": "Updated description",
                "is_active": True,
            },
        )

        self.grocery_list.refresh_from_db()

        self.assertEqual(
            self.grocery_list.name,
            "Updated Groceries",
        )

        self.assertEqual(response.status_code, 302)

    def test_delete_grocery_list(self):
        grocery_list_id = self.grocery_list.pk

        response = self.client.post(
            reverse(
                "groceries:grocery_delete",
                args=[grocery_list_id],
            )
        )

        self.assertFalse(GroceryList.objects.filter(pk=grocery_list_id).exists())

        self.assertRedirects(
            response,
            reverse("groceries:grocery_list"),
        )

    def test_cannot_view_another_users_list(self):
        response = self.client.get(
            reverse(
                "groceries:grocery_detail",
                args=[self.other_list.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_cannot_edit_another_users_list(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_edit",
                args=[self.other_list.pk],
            ),
            {
                "name": "Unauthorized Update",
                "is_active": True,
            },
        )

        self.assertEqual(response.status_code, 404)

        self.other_list.refresh_from_db()

        self.assertEqual(
            self.other_list.name,
            "Private Grocery List",
        )

    def test_cannot_delete_another_users_list(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_delete",
                args=[self.other_list.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

        self.assertTrue(GroceryList.objects.filter(pk=self.other_list.pk).exists())

    def test_login_required(self):
        self.client.logout()

        response = self.client.get(reverse("groceries:grocery_list"))

        self.assertEqual(response.status_code, 302)

    def test_invalid_grocery_list_form(self):
        response = self.client.post(
            reverse("groceries:grocery_new"),
            {
                "name": "",
                "description": "",
                "is_active": True,
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(response.context["form"].errors)

        self.assertEqual(
            GroceryList.objects.filter(owner=self.user).count(),
            1,
        )

    def test_delete_confirmation_does_not_delete(self):
        response = self.client.get(
            reverse(
                "groceries:grocery_delete",
                args=[self.grocery_list.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(GroceryList.objects.filter(pk=self.grocery_list.pk).exists())


class GroceryItemCRUDTests(TestCase):
    """Tests grocery item management and permissions."""

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="shopper",
            password="TestPassword123!",
        )

        self.other_user = User.objects.create_user(
            username="othershopper",
            password="TestPassword123!",
        )

        self.grocery_list = GroceryList.objects.create(
            owner=self.user,
            name="Weekly Groceries",
        )

        self.other_list = GroceryList.objects.create(
            owner=self.other_user,
            name="Private Groceries",
        )

        self.item = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="Butter",
            quantity=Decimal("0.500"),
            unit="cup",
            department="dairy",
        )

        self.other_item = GroceryListItem.objects.create(
            grocery_list=self.other_list,
            item_name="Private Item",
        )

        self.client.force_login(self.user)

    def test_add_grocery_item(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_item_add",
                args=[self.grocery_list.pk],
            ),
            {
                "add-item_name": "Garlic",
                "add-quantity": "4",
                "add-unit": "cloves",
                "add-department": "produce",
                "add-notes": "",
            },
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(self.grocery_list.items.filter(item_name="Garlic").exists())

    def test_add_item_requires_name(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_item_add",
                args=[self.grocery_list.pk],
            ),
            {
                "add-item_name": "",
                "add-quantity": "1",
                "add-department": "other",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(response.context["add_form"].errors)

        self.assertEqual(
            response.context["open_modal"],
            "addItemModal",
        )

    def test_edit_grocery_item(self):
        prefix = f"edit-{self.item.pk}"

        response = self.client.post(
            reverse(
                "groceries:grocery_item_edit",
                args=[
                    self.grocery_list.pk,
                    self.item.pk,
                ],
            ),
            {
                f"{prefix}-item_name": "Unsalted Butter",
                f"{prefix}-quantity": "2",
                f"{prefix}-unit": "cups",
                f"{prefix}-department": "dairy",
                f"{prefix}-notes": "",
            },
        )

        self.item.refresh_from_db()

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            self.item.item_name,
            "Unsalted Butter",
        )

        self.assertEqual(
            self.item.quantity,
            Decimal("2"),
        )

    def test_delete_grocery_item(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_item_delete",
                args=[
                    self.grocery_list.pk,
                    self.item.pk,
                ],
            )
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(GroceryListItem.objects.filter(pk=self.item.pk).exists())

    def test_mark_item_purchased(self):
        self.client.post(
            reverse(
                "groceries:grocery_item_toggle",
                args=[
                    self.grocery_list.pk,
                    self.item.pk,
                ],
            ),
            {"is_purchased": "on"},
        )

        self.item.refresh_from_db()

        self.assertTrue(self.item.is_purchased)

        self.assertEqual(
            self.grocery_list.progress_percentage,
            100,
        )

    def test_unmark_item_purchased(self):
        self.item.is_purchased = True
        self.item.save()

        self.client.post(
            reverse(
                "groceries:grocery_item_toggle",
                args=[
                    self.grocery_list.pk,
                    self.item.pk,
                ],
            ),
            {},
        )

        self.item.refresh_from_db()

        self.assertFalse(self.item.is_purchased)

    def test_clear_purchased_items(self):
        purchased_item = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="Eggs",
            is_purchased=True,
        )

        self.client.post(
            reverse(
                "groceries:grocery_clear_purchased",
                args=[self.grocery_list.pk],
            )
        )

        self.assertFalse(GroceryListItem.objects.filter(pk=purchased_item.pk).exists())

        self.assertTrue(GroceryListItem.objects.filter(pk=self.item.pk).exists())

    def test_cannot_add_to_another_users_list(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_item_add",
                args=[self.other_list.pk],
            ),
            {
                "add-item_name": "Unauthorized Item",
                "add-quantity": "1",
                "add-department": "other",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_cannot_edit_another_users_item(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_item_edit",
                args=[
                    self.other_list.pk,
                    self.other_item.pk,
                ],
            ),
        )

        self.assertEqual(response.status_code, 404)

    def test_cannot_delete_another_users_item(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_item_delete",
                args=[
                    self.other_list.pk,
                    self.other_item.pk,
                ],
            ),
        )

        self.assertEqual(response.status_code, 404)

        self.assertTrue(GroceryListItem.objects.filter(pk=self.other_item.pk).exists())

    def test_item_must_belong_to_requested_list(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_item_toggle",
                args=[
                    self.grocery_list.pk,
                    self.other_item.pk,
                ],
            ),
            {"is_purchased": "on"},
        )

        self.assertEqual(response.status_code, 404)

    def test_cannot_clear_another_users_list(self):
        response = self.client.post(
            reverse(
                "groceries:grocery_clear_purchased",
                args=[self.other_list.pk],
            ),
        )

        self.assertEqual(response.status_code, 404)

    def test_get_request_cannot_delete_item(self):
        response = self.client.get(
            reverse(
                "groceries:grocery_item_delete",
                args=[
                    self.grocery_list.pk,
                    self.item.pk,
                ],
            ),
        )

        self.assertEqual(response.status_code, 405)

        self.assertTrue(GroceryListItem.objects.filter(pk=self.item.pk).exists())

    def test_department_grouping(self):
        response = self.client.get(
            reverse(
                "groceries:grocery_detail",
                args=[self.grocery_list.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        groups = response.context["department_groups"]

        self.assertEqual(groups[0]["name"], "Dairy & Eggs")

        self.assertEqual(groups[0]["total"], 1)


class GroceryRecipeIntegrationTests(TestCase):
    """Tests recipe transfers and ingredient consolidation."""

    
    def setUp(self):

        User = get_user_model()

        self.user = User.objects.create_user(
            username="recipeuser",
            password="TestPassword123!",
        )

        self.other_user = User.objects.create_user(
            username="otherrecipeuser",
            password="TestPassword123!",
        )

        self.grocery_list = GroceryList.objects.create(
            owner=self.user,
            name="Weekly Groceries",
        )

        self.other_list = GroceryList.objects.create(
            owner=self.other_user,
            name="Private Groceries",
        )

        # Category uses owner_id instead of owner
        self.category = Category.objects.create(
            name="Dinner",
            owner_id=self.user,
        )

        # Recipe uses owner_id instead of owner
        self.recipe = Recipe.objects.create(
            title="Garlic Butter Pasta",
            description="An easy pasta recipe.",
            instructions="Cook pasta and add garlic butter.",
            prep_time=5,
            cook_time=20,
            servings=4,
            difficulty="easy",
            category=self.category,
            owner_id=self.user,
        )

        self.butter = Ingredient.objects.create(
            name="Butter",
        )

        self.garlic = Ingredient.objects.create(
            name="Garlic",
        )

        self.recipe_butter = RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=self.butter,
            quantity=Decimal("4"),
            unit="tbsp",
        )

        self.recipe_garlic = RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=self.garlic,
            quantity=Decimal("4"),
            unit="cloves",
        )

        self.client.force_login(self.user)


    def test_add_recipe_ingredients(self):

        result = add_recipe_ingredients(
            grocery_list=self.grocery_list,
            recipe_ingredients=[
                self.recipe_butter,
                self.recipe_garlic,
            ],
        )

        self.assertEqual(result["created"], 2)
        self.assertEqual(result["merged"], 0)
        self.assertEqual(self.grocery_list.items.count(), 2)

    def test_merge_matching_ingredients(self):

        item = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            ingredient=self.butter,
            item_name="Butter",
            quantity=Decimal("2"),
            unit="tbsp",
        )

        result = add_recipe_ingredients(
            grocery_list=self.grocery_list,
            recipe_ingredients=[self.recipe_butter],
        )

        item.refresh_from_db()

        self.assertEqual(item.quantity, Decimal("6"))
        self.assertEqual(result["merged"], 1)
        self.assertEqual(self.grocery_list.items.count(), 1)

    def test_merge_equivalent_units(self):

        item = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            ingredient=self.butter,
            item_name="Butter",
            quantity=Decimal("2"),
            unit="tablespoons",
        )

        add_recipe_ingredients(
            grocery_list=self.grocery_list,
            recipe_ingredients=[self.recipe_butter],
        )

        item.refresh_from_db()

        self.assertEqual(item.quantity, Decimal("6"))

    def test_different_units_are_not_merged(self):

        GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            ingredient=self.butter,
            item_name="Butter",
            quantity=Decimal("1"),
            unit="cup",
        )

        add_recipe_ingredients(
            grocery_list=self.grocery_list,
            recipe_ingredients=[self.recipe_butter],
        )

        self.assertEqual(self.grocery_list.items.count(), 2)

    def test_purchased_items_are_not_merged(self):

        purchased_item = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            ingredient=self.butter,
            item_name="Butter",
            quantity=Decimal("2"),
            unit="tbsp",
            is_purchased=True,
        )

        add_recipe_ingredients(
            grocery_list=self.grocery_list,
            recipe_ingredients=[self.recipe_butter],
        )

        purchased_item.refresh_from_db()

        self.assertEqual(
            purchased_item.quantity,
            Decimal("2"),
        )

        self.assertTrue(purchased_item.is_purchased)

        self.assertEqual(self.grocery_list.items.count(), 2)

    def test_disable_duplicate_consolidation(self):

        GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            ingredient=self.butter,
            item_name="Butter",
            quantity=Decimal("2"),
            unit="tbsp",
        )

        add_recipe_ingredients(
            grocery_list=self.grocery_list,
            recipe_ingredients=[self.recipe_butter],
            combine_duplicates=False,
        )

        self.assertEqual(self.grocery_list.items.count(), 2)

    def test_normalize_measurement_units(self):

        self.assertEqual(normalize_unit(" CUPS "), "cup")

        self.assertEqual(
            normalize_unit("Tablespoons"),
            "tbsp",
        )

        self.assertEqual(normalize_unit("LBS"), "lb")

    def test_transfer_selected_ingredients(self):

        response = self.client.post(
            reverse(
                "groceries:grocery_add_recipe",
                args=[self.recipe.pk],
            ),
            {
                "grocery_list": self.grocery_list.pk,
                "ingredients": [self.recipe_butter.pk],
                "combine_duplicates": "on",
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "groceries:grocery_detail",
                args=[self.grocery_list.pk],
            ),
        )

        self.assertTrue(
            self.grocery_list.items.filter(
                item_name="Butter"
            ).exists()
        )

        self.assertFalse(
            self.grocery_list.items.filter(
                item_name="Garlic"
            ).exists()
        )

    def test_cannot_transfer_to_another_users_list(self):

        response = self.client.post(
            reverse(
                "groceries:grocery_add_recipe",
                args=[self.recipe.pk],
            ),
            {
                "grocery_list": self.other_list.pk,
                "ingredients": [self.recipe_butter.pk],
                "combine_duplicates": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.other_list.items.count(), 0)

    def test_no_ingredients_selected(self):

        response = self.client.post(
            reverse(
                "groceries:grocery_add_recipe",
                args=[self.recipe.pk],
            ),
            {
                "grocery_list": self.grocery_list.pk,
                "combine_duplicates": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.grocery_list.items.count(), 0)

    def test_get_request_cannot_transfer_ingredients(self):

        response = self.client.get(
            reverse(
                "groceries:grocery_add_recipe",
                args=[self.recipe.pk],
            )
        )

        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.grocery_list.items.count(), 0)

    def test_merge_manually_entered_ingredient(self):

        item = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="  BUTTER  ",
            quantity=Decimal("2"),
            unit="tbsp",
        )

        add_recipe_ingredients(
            grocery_list=self.grocery_list,
            recipe_ingredients=[self.recipe_butter],
        )

        item.refresh_from_db()

        self.assertEqual(item.quantity, Decimal("6"))
        self.assertEqual(item.ingredient, self.butter)
        self.assertEqual(self.grocery_list.items.count(), 1)

    def test_cannot_transfer_to_inactive_list(self):

        self.grocery_list.is_active = False
        self.grocery_list.save()

        response = self.client.post(
            reverse(
                "groceries:grocery_add_recipe",
                args=[self.recipe.pk],
            ),
            {
                "grocery_list": self.grocery_list.pk,
                "ingredients": [self.recipe_butter.pk],
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.grocery_list.items.count(), 0)


class GroceryListPrintTests(TestCase):
    """Tests printable grocery list functionality."""

    def setUp(self):

        User = get_user_model()

        self.user = User.objects.create_user(
            username="printuser",
            password="TestPassword123!",
        )

        self.other_user = User.objects.create_user(
            username="otherprintuser",
            password="TestPassword123!",
        )

        self.grocery_list = GroceryList.objects.create(
            owner=self.user,
            name="Weekly Groceries",
            description="Ingredients for this week's meals.",
        )

        self.other_list = GroceryList.objects.create(
            owner=self.other_user,
            name="Private Groceries",
        )

        self.butter = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="Butter",
            quantity=Decimal("6"),
            unit="tbsp",
            department=GroceryListItem.Department.DAIRY,
            notes="Unsalted",
        )

        self.garlic = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="Garlic",
            quantity=Decimal("4"),
            unit="cloves",
            department=GroceryListItem.Department.PRODUCE,
        )

        self.eggs = GroceryListItem.objects.create(
            grocery_list=self.grocery_list,
            item_name="Eggs",
            quantity=Decimal("12"),
            department=GroceryListItem.Department.DAIRY,
            is_purchased=True,
        )

        self.print_url = reverse(
            "groceries:grocery_print",
            args=[self.grocery_list.pk],
        )

        self.client.force_login(self.user)


    def test_print_page_loads(self):

        response = self.client.get(self.print_url)

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            "groceries/grocery_print.html",
        )


    def test_print_displays_grocery_list_name(self):

        response = self.client.get(self.print_url)

        self.assertContains(
            response,
            "Weekly Groceries",
        )


    def test_print_displays_unpurchased_items(self):

        response = self.client.get(self.print_url)

        self.assertContains(response, "Butter")
        self.assertContains(response, "Garlic")

        self.assertEqual(
            response.context["print_item_count"],
            2,
        )


    def test_purchased_items_excluded_by_default(self):

        response = self.client.get(self.print_url)

        self.assertNotIn(
            self.eggs,
            response.context["grocery_items"],
        )


    def test_include_purchased_items(self):

        response = self.client.get(
            self.print_url,
            {"include_purchased": "1"},
        )

        self.assertIn(
            self.eggs,
            response.context["grocery_items"],
        )

        self.assertEqual(
            response.context["print_item_count"],
            3,
        )


    def test_include_shopping_notes(self):

        response = self.client.get(self.print_url)

        self.assertContains(response, "Unsalted")


    def test_exclude_shopping_notes(self):

        response = self.client.get(
            self.print_url,
            {"include_notes": "0"},
        )

        self.assertNotContains(response, "Unsalted")


    def test_group_items_by_department(self):

        response = self.client.get(self.print_url)

        department_names = [
            group["name"]
            for group in response.context["department_groups"]
        ]

        self.assertIn("Produce", department_names)
        self.assertIn("Dairy & Eggs", department_names)


    def test_disable_department_grouping(self):

        response = self.client.get(
            self.print_url,
            {"group_departments": "0"},
        )

        groups = response.context["department_groups"]

        self.assertEqual(len(groups), 1)

        self.assertEqual(
            groups[0]["name"],
            "Shopping Items",
        )


    def test_cannot_print_another_users_list(self):

        response = self.client.get(
            reverse(
                "groceries:grocery_print",
                args=[self.other_list.pk],
            )
        )

        self.assertEqual(response.status_code, 404)


    def test_print_requires_login(self):

        self.client.logout()

        response = self.client.get(self.print_url)

        self.assertEqual(response.status_code, 302)


    def test_empty_grocery_list_print(self):

        empty_list = GroceryList.objects.create(
            owner=self.user,
            name="Empty Grocery List",
        )

        response = self.client.get(
            reverse(
                "groceries:grocery_print",
                args=[empty_list.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "No grocery items to print.",
        )


    def test_print_does_not_modify_grocery_items(self):

        self.client.get(
            self.print_url,
            {"include_purchased": "1"},
        )

        self.butter.refresh_from_db()
        self.eggs.refresh_from_db()

        self.assertFalse(self.butter.is_purchased)
        self.assertTrue(self.eggs.is_purchased)

        self.assertEqual(
            self.grocery_list.items.count(),
            3,
        )


class ImportedGroceryRecipeTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="importshopper")
        self.recipe = Recipe.objects.create(title="Imported recipe", owner_id=self.user, instructions="Cook")
        self.grocery_list = GroceryList.objects.create(owner=self.user, name="Shopping")
        self.client.force_login(self.user)

    def ingredient(self, name, measurement):
        return RecipeIngredient.objects.create(recipe=self.recipe, ingredient=Ingredient.objects.create(name=name), measurement=measurement)

    def test_imported_measurements_transfer_through_post(self):
        items = [self.ingredient("Sugar", "1 1/2 tbsp"), self.ingredient("Flour", "200g"), self.ingredient("Salt", "to taste"), self.ingredient("Oil", "")]
        response = self.client.post(reverse("groceries:grocery_add_recipe", args=[self.recipe.pk]), {"grocery_list": self.grocery_list.pk, "ingredients": [item.pk for item in items], "combine_duplicates": "on"})
        self.assertRedirects(response, reverse("groceries:grocery_detail", args=[self.grocery_list.pk]))
        self.assertEqual(self.grocery_list.items.count(), 4)
        self.assertEqual(self.grocery_list.items.get(item_name="Sugar").quantity, Decimal("1.5"))
        self.assertEqual(self.grocery_list.items.get(item_name="Flour").unit, "g")
        self.assertIn("to taste", self.grocery_list.items.get(item_name="Salt").notes)
        self.assertIn("unspecified", self.grocery_list.items.get(item_name="Oil").notes)

    def test_imported_fraction_merges(self):
        item = self.ingredient("Butter", "½ cup")
        add_recipe_ingredients(self.grocery_list, [item])
        add_recipe_ingredients(self.grocery_list, [item])
        self.assertEqual(self.grocery_list.items.count(), 1)
        self.assertEqual(self.grocery_list.items.get().quantity, Decimal("1"))

    def test_ambiguous_measurement_does_not_merge(self):
        item = self.ingredient("Salt", "a pinch")
        add_recipe_ingredients(self.grocery_list, [item])
        add_recipe_ingredients(self.grocery_list, [item])
        self.assertEqual(self.grocery_list.items.count(), 2)
