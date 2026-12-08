from django.utils import timezone


def seasonal_theme(request):
    today = timezone.localdate()
    month = today.month
    day = today.day

    season = "default"

    if month == 1 and day <= 7:
        season = "new_year"

    elif month == 2 and day <= 14:
        season = "valentines"

    elif month == 3 and day <= 17:
        season = "st_patricks"

    elif (month == 3 and day >= 20) or month in (4, 5):
        season = "spring"

    elif month in (6, 7, 8):
        season = "summer"

    elif month == 9:
        season = "fall"

    elif month == 10:
        season = "halloween"

    elif month == 11:
        season = "thanksgiving"

    elif month == 12:
        season = "christmas"

    return {
        "seasonal_theme": season,
        "seasonal_active": season != "default",
    }