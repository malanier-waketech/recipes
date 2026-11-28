from django.views.generic import TemplateView

from recipes.models import Category, Recipe


class HomePageView(TemplateView):
    """Display the personalized recipe dashboard."""

    template_name = "home.html"

    def get_context_data(self, **kwargs):
        """Provide dashboard information for the current user."""

        context = super().get_context_data(**kwargs)

        # Only retrieve dashboard data for authenticated users.
        if self.request.user.is_authenticated:
            user = self.request.user

            # Retrieve recipes belonging to the current user.
            recipes = Recipe.objects.filter(owner_id=user)

            # Dashboard statistics.
            context["recipe_count"] = recipes.count()

            context["favorite_count"] = recipes.filter(is_favorite=True).count()

            context["category_count"] = Category.objects.filter(owner_id=user).count()

            # Retrieve the three most recently added recipes.
            context["recent_recipes"] = recipes.select_related("category").order_by(
                "-created_at", "-pk"
            )[:3]

        return context
