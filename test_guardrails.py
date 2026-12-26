# automated checks for the safety rules: run with "pytest"
from agent import check_place
from allergens import clean_allergens
from cart import why_blocked

# a pretend user: vegetarian and allergic to peanuts
USER = {"diet": "veg", "allergens": ["peanut"]}

# build a pretend dish; safe unless a test changes something
def dish(veg_type="veg", allergens=None, jain_friendly=True):
    return {"veg_type": veg_type, "allergens": allergens or [],
            "jain_friendly": jain_friendly}

# pytest runs every function whose name starts with "test_"
def test_safe_dish_is_allowed():
    assert why_blocked(dish(), USER) is None      # None means "not blocked"

def test_allergen_is_blocked():
    assert why_blocked(dish(allergens=["peanut"]), USER) is not None

def test_chicken_is_blocked_for_vegetarian():
    assert why_blocked(dish(veg_type="nonveg"), USER) is not None

def test_jain_rule():
    jain = {"diet": "jain", "allergens": []}
    assert why_blocked(dish(jain_friendly=False), jain) is not None

def test_plural_allergens_are_understood():
    assert clean_allergens(["Peanuts", "Eggs"]) == ["peanut", "egg"]

# a pretend bill waiting for approval
def session(total=300, large=False):
    return {"pending": {"confirmation_id": "abc", "total": total,
                        "needs_extra_confirmation": large}}

def test_no_order_without_a_preview():
    args, blocked = check_place({"pending": None}, "yes")
    assert args is None and blocked

def test_no_order_without_a_yes():
    args, blocked = check_place(session(), "add one more")
    assert args is None and blocked

def test_yes_places_the_order():
    args, blocked = check_place(session(), "yes please")
    assert args["confirmation_id"] == "abc" and blocked is None

def test_large_order_needs_two_yeses():
    order = session(total=2500, large=True)
    assert check_place(order, "yes")[0] is None           # first yes: blocked
    assert check_place(order, "yes")[0]["confirm_above_2000"]  # second: allowed