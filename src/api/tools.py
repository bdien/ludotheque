import datetime

import cachetools.func
from jours_feries_france import JoursFeries
from vacances_scolaires_france import SchoolHolidayDates

__shd = SchoolHolidayDates()


@cachetools.func.ttl_cache(ttl=3600)
def get_next_opening():
    "Return next opening day (not during holidays or public holiday)"

    now = datetime.datetime.now()

    # If today is a saturday and it is after 12h, select the next day
    if now.weekday() == 5 and now.hour >= 12:
        now += datetime.timedelta(days=1)

    return get_next_saturday(now.date())


def is_holiday(date: datetime.date) -> bool:
    # Férié
    if JoursFeries.is_bank_holiday(date):
        return True
    # Fermeture de la ludo
    if date == datetime.date(2027, 1, 2):
        return True

    # Vacances scolaires zone B (Except first and last saturday)
    friday_before = date - datetime.timedelta(days=1)
    monday_after = date + datetime.timedelta(days=2)

    return (
        __shd.is_holiday_for_zone(date, "B")
        and __shd.is_holiday_for_zone(friday_before, "B")
        and __shd.is_holiday_for_zone(monday_after, "B")
    )


def get_next_saturday(today: datetime.date) -> datetime.date:
    "Return the following opened saturday (not during holidays or public holiday)"

    next_sat = today + datetime.timedelta(days=(5 - today.weekday() + 7) % 7)
    while is_holiday(next_sat):
        next_sat += datetime.timedelta(days=7)

    return next_sat
