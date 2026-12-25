# other ways people say an allergen, mapped to the dataset's words
ALIASES = {"milk": "dairy", "soya": "soy", "wheat": "gluten",
           "prawn": "shellfish", "treenut": "tree_nut"}

def clean_allergens(words):
    # if it isn't a list, let the normal validation report the error
    if not isinstance(words, list):
        return words
    result = []
    for word in words:
        # "Tree Nuts" becomes "tree_nuts"
        word = str(word).strip().lower().replace(" ", "_").replace("-", "_")
        # remove the plural s: "peanuts" becomes "peanut"
        word = word.removesuffix("s")
        # "nuts" is unclear, so block both kinds to be safe
        if word == "nut":
            result += ["peanut", "tree_nut"]
        else:
            result.append(ALIASES.get(word, word))
    return result