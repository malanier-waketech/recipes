# Ctrl + Alt + Eat

**Your recipes. Your cookbook. Your grocery list.**

A personal recipe cookbook and grocery list management web application built with Python and Django for the Wake Technical Community College CSC 122 final project.

**Developer:** Mary Lanier  
**Repository:** [malanier-waketech/recipes](https://github.com/malanier-waketech/recipes)

## Project Overview

Ctrl + Alt + Eat gives home cooks, students, and beginner cooks a central place to organize original recipes and discover new meals. Users can maintain a personal cookbook, import recipes from TheMealDB, and combine ingredients from saved recipes into printable grocery lists.

The project demonstrates Django models, relational database design, class-based views, forms, authentication, authorization, external API integration, responsive templates, and automated testing.

## Features

### Personal Cookbook

- Create, view, edit, and delete recipes.
- Organize recipes into personal categories and manage those categories.
- Search recipes by title, description, category, or ingredient.
- Filter by difficulty or favorites and sort recipes.
- Upload recipe photos and view preparation time, cooking time, total time, servings, and difficulty.
- Manage ingredients, quantities, units, and preparation instructions.
- Use ingredient checklists, favorites, and recipe comments.

### Discover Recipes

- Search [TheMealDB](https://www.themealdb.com/) by recipe name, ingredient, category, or cuisine.
- Preview results and import selected recipes into a personal cookbook.
- Import available images, instructions, ingredients, and measurements.
- Check for existing imports to avoid ordinary duplicate saves.
- Review preparation time, cooking time, servings, and difficulty before saving. Metadata retrieval is attempted when a suitable source is available; missing or inaccurate values can be corrected manually.

### Grocery Lists

- Create, edit, and delete personal grocery lists.
- Add ingredients from multiple recipes to the same saved list, one recipe at a time.
- Combine matching ingredients with equivalent normalized units.
- Add, edit, and delete individual shopping items.
- Organize items by department, mark purchases, and clear purchased items.
- Track shopping progress and print grocery lists with display options.

### User Accounts and Administration

- Register, log in, and log out using Django authentication.
- Update personal profiles, bios, and avatars.
- Restrict personal cookbook, category, and grocery list operations by ownership.
- Manage application records through customized Django Admin, including inline recipe ingredients.

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python 3.13 | Application development |
| Django 5.2.19 | Web framework, ORM, authentication, and routing |
| SQLite | Local development database |
| HTML, CSS, JavaScript | User interface and interactions |
| Bootstrap 5 | Responsive layout and styling |
| django-crispy-forms / crispy-bootstrap5 | Form rendering |
| Pillow | Image upload support |
| TheMealDB API | External recipe discovery and import |
| urllib.request / http.client | Server-side HTTP integration |
| Django TestCase / Coverage.py | Automated testing and coverage |
| Git / GitHub | Version control |
| uv | Python environment and dependency management |

## Getting Started

### Prerequisites

- Python 3.13
- Git (or a downloaded ZIP of the repository)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Internet access for installing dependencies and using external recipe search
- A modern web browser

### 1. Clone the repository

```bash
git clone https://github.com/malanier-waketech/recipes.git
cd recipes
```

If the repository is private, GitHub access must be granted first. Alternatively, extract the downloaded ZIP and open the extracted project directory containing `manage.py`.

### 2. Create the virtual environment and install dependencies

```bash
uv venv --python 3.13
uv pip install -r requirements.txt
```

The repository uses `requirements.txt`; a `pyproject.toml` or `uv.lock` file is not required for these instructions.

### 3. Apply database migrations

```bash
uv run python manage.py migrate
```

This creates the local SQLite database and applies the included migrations. A fresh installation starts with an empty database.

### 4. Create an administrator (optional)

```bash
uv run python manage.py createsuperuser
```

Follow the prompts to create an administrator account. Regular users can register through the application instead.

### 5. Start the development server

```bash
uv run python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in your browser. Press `Ctrl+C` in the terminal to stop the server.

## Using the Application

1. Open the home page and create an account or log in.
2. Open My Cookbook and create a recipe or discover a recipe using TheMealDB.
3. Review the recipe details, organize it into a category, and save it as a favorite if desired.
4. Create a grocery list and add ingredients from a saved recipe.
5. Add another recipe to the same list to consolidate matching ingredients.
6. Review quantities, mark purchased items, and use the print option to create a shopping list.
7. Use the profile menu to personalize your account.

### Main URLs

| URL | Description |
| --- | --- |
| `/` | Home page and dashboard |
| `/accounts/signup/` | Registration |
| `/accounts/login/` | Login |
| `/accounts/profile/` | Profile settings |
| `/recipes/` | My Cookbook |
| `/recipes/new/` | Create a recipe |
| `/recipes/categories/` | Manage categories |
| `/recipes/find/` | Search TheMealDB |
| `/groceries/` | Grocery lists |
| `/admin/` | Django Admin (staff access required) |

## Project Structure

```text
recipes/
├── accounts/               # Custom user model, registration, profiles, tests
├── django_project/         # Project settings and root URL configuration
├── groceries/              # Grocery lists, items, services, views, tests
├── pages/                  # Home page and dashboard
├── recipes/                # Recipe, category, ingredient, and comment logic
│   ├── migrations/         # Recipe database migrations
│   ├── services/           # TheMealDB and recipe metadata integration
│   ├── static/             # CSS, JavaScript, logos, and other assets
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   └── tests.py
├── templates/              # Shared and application HTML templates
├── media/                  # Uploaded recipe images and avatars
├── manage.py
├── requirements.txt
└── .gitignore
```

## Database Design

| Model | Purpose |
| --- | --- |
| CustomUser | Authentication, profile information, and avatar |
| Category | User-owned recipe categories |
| Recipe | Original or imported recipes, images, timing, servings, and favorite status |
| Ingredient | Reusable ingredient names |
| RecipeIngredient | Links recipes and ingredients with quantities, units, and measurement text |
| Comment | Comments associated with recipes and users |
| GroceryList | User-owned saved shopping lists |
| GroceryListItem | Shopping items, quantities, departments, and purchase status |

```mermaid
erDiagram
    CustomUser ||--o{ Category : owns
    CustomUser ||--o{ Recipe : owns
    CustomUser ||--o{ Comment : writes
    CustomUser ||--o{ GroceryList : owns
    Category o|--o{ Recipe : categorizes
    Recipe ||--o{ RecipeIngredient : contains
    Ingredient ||--o{ RecipeIngredient : identifies
    Recipe ||--o{ Comment : receives
    GroceryList ||--o{ GroceryListItem : contains
    Ingredient o|--o{ GroceryListItem : identifies
```

Recipes and ingredients have a many-to-many relationship through `RecipeIngredient`. Categories and grocery item ingredient references are optional. Favorites are stored as a Boolean field on the user-owned recipe rather than a separate model.

## Automated Testing

The repository snapshot contains 124 test methods across `accounts`, `recipes`, `groceries`, and `pages`. Tests address model behavior, views, ownership restrictions, recipe imports, API errors, ingredient parsing, and grocery list operations.

Run the full test suite:

```bash
uv run python manage.py test
```

Run Django configuration and migration checks:

```bash
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
```

Generate a coverage report:

```bash
uv run coverage run --source=accounts,recipes,groceries,pages manage.py test
uv run coverage report -m
uv run coverage html
```

Open `htmlcov/index.html` to view the HTML coverage report. Test pass counts and coverage percentages should be confirmed by running these commands locally.

## Design Decisions and Development Challenges

The revised proposal focuses on a personal cookbook rather than a meal scheduling application. During development, the grocery list feature evolved into persistent shopping lists with individual item management and purchase tracking. The application also uses a custom user model and a Boolean favorite indicator to support personalization.

Key development challenges included managing related ingredients through inline formsets, applying database migrations, handling image uploads, parsing inconsistent external recipe measurements, retrieving missing recipe metadata, and enforcing user ownership. These challenges provided opportunities to apply Django's ORM, form validation, authentication, and testing tools.

## Known Limitations and Development Notes

- TheMealDB and original recipe websites may not provide reliable preparation times, cooking times, or servings. Users can review and correct imported values.
- Grocery consolidation normalizes equivalent unit names but does not perform general conversions between different units (for example, tablespoons to cups).
- Duplicate imports are checked in application logic; a database-level uniqueness constraint would provide stronger protection against simultaneous requests.
- The current import workflow stores the external meal ID and available source URL, but does not populate every source metadata field.
- The project is configured for local classroom development. Before public deployment, configure a secure environment-provided secret key, disable debug mode, configure allowed hosts, and use appropriate static and media file hosting.
- The local email backend prints messages to the console rather than sending real email.

## Future Enhancements

- Select multiple recipes in one grocery-list action.
- Automatically scale ingredient quantities when servings change.
- Add recipe ratings and enhanced pantry-based search.
- Strengthen database-level duplicate import protection.

## Acknowledgments

- Wake Technical Community College — CSC 122 course instruction and project guidance.
- [Django](https://www.djangoproject.com/) — web framework and documentation.
- [TheMealDB](https://www.themealdb.com/) — external recipe data and images.
- [Bootstrap](https://getbootstrap.com/) — responsive interface components.
- ChatGPT — assistance with brainstorming, proposal refinement, development troubleshooting, and documentation.

This application was developed as an educational final project. TheMealDB recipe content and images remain subject to the external provider's applicable terms.
