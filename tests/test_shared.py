"""What is shared about appliances is brand, model and type: never the user's own words."""
import json

from custom_components.cozify_han_dev.shared import shared_appliances

OPTIONS = {
    "household_models": {"sauna": "Mikaels bastu, Harvia Kivi PI70", "oven": "min ugn", "ev": ""},
    "described": [
        {"name": "Jura E8 kaffemaskin", "model": "", "text": "Jura E8. Används mest på morgonen i köket hos Mikael."},
        {"name": "Torktumlaren", "model": "Miele TWE720 WP", "text": "går en timme"},
        {"name": "Hemlig apparat", "model": "Okänd X1", "text": "bara min"},
    ],
}


def test_only_brand_model_and_type_are_shared():
    got = shared_appliances(OPTIONS)
    assert got["appliances"] == [
        {"brand": "Harvia", "model": "Kivi PI70", "type": "electric sauna heater"},
        {"brand": "Jura", "model": "E8", "type": "coffee machine"},
        {"brand": "Miele", "model": "TWE720 WP", "type": "tumble dryer"},
    ]
    text = json.dumps(got, ensure_ascii=False)
    for private in ("Mikael", "bastu", "kaffemaskin", "morgonen", "köket", "Hemlig", "Okänd", "bara min", "min ugn"):
        assert private not in text, private
    assert got["not_in_catalogue"] == 2          # "min ugn" and "Okänd X1" are only counted


def test_nothing_known_gives_an_empty_list():
    assert shared_appliances({}) == {"appliances": [], "not_in_catalogue": 0}
