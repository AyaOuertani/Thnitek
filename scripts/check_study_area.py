from pathlib import Path

import osmnx as ox

GRAND_TUNIS_GOVERNORATES = [
    "Tunis Governorate, Tunisia",
    "Ariana Governorate, Tunisia",
    "Ben Arous Governorate, Tunisia",
    "Manouba Governorate, Tunisia",
]
BOUNDARY_FIGURE_PATH = Path("docs/figures/study_area.png")

#Ask OSM's geocoder (Nominatim) for each place's boundary polygon.
def geocode_governorate_boundaries(place_queries):
    return ox.geocode_to_gdf(place_queries)

#Print each match's real area (km²), OSM type, and full name.
def print_boundary_report(boundaries):    
    boundaries_in_metres = boundaries.to_crs(boundaries.estimate_utm_crs())
    areas_km2 = boundaries_in_metres.area / 1e6
    for name, osm_type, area_km2 in zip(boundaries["display_name"], boundaries["type"], areas_km2):
        print(f"{area_km2:8.1f} km²  {osm_type:15}  {name}")
        
#Save a map of the boundaries for visual inspection
def save_boundary_map(boundaries, figure_path):
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    ax = boundaries.plot(edgecolor="black", alpha=0.4, figsize=(7, 7))
    ax.set_title("Thnitek study area: Grand Tunis")
    ax.figure.savefig(figure_path, dpi=150, bbox_inches="tight")

if __name__ == "__main__":
    boundaries = geocode_governorate_boundaries(GRAND_TUNIS_GOVERNORATES)
    print_boundary_report(boundaries)
    save_boundary_map(boundaries, BOUNDARY_FIGURE_PATH)
    print(f"Map saved to {BOUNDARY_FIGURE_PATH}")