import osmnx as ox

GRAND_TUNIS_GOVERNORATES = [
    {"state": name, "country": "Tunisia"}
    for name in ["Tunis", "Ariana", "Ben Arous", "Manouba"]
]


#Ask OSM's geocoder (Nominatim) for each governorate's boundary polygon
def geocode_governorate_boundaries(place_queries=GRAND_TUNIS_GOVERNORATES):
    return ox.geocode_to_gdf(place_queries)


#Stop if any match is not a governorate-level boundary
def ensure_all_are_governorates(boundaries):
    wrong_level = boundaries[boundaries["addresstype"] != "state"]
    if not wrong_level.empty:
        raise ValueError(f"Not governorate boundaries:\n{wrong_level[['name', 'addresstype']]}")


def load_grand_tunis_polygon():
    """Return the validated Grand Tunis area as a single geometry (lat/lon)."""
    boundaries = geocode_governorate_boundaries()
    ensure_all_are_governorates(boundaries)
    return boundaries.union_all()