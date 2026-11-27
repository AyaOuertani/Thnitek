from pathlib import Path
from shapely.geometry import Polygon
from thnitek.study_area import ensure_all_are_governorates, geocode_governorate_boundaries



BOUNDARY_FIGURE_PATH = Path("docs/figures/study_area.png")
   
#Print each match's real area (km²), OSM type, and full name.
def print_boundary_report(boundaries):    
    boundaries_in_metres = boundaries.to_crs(boundaries.estimate_utm_crs())
    areas_km2 = boundaries_in_metres.area / 1e6
    columns = ["osm_type", "osm_id", "type", "addresstype", "place_rank", "name"]
    report = boundaries[columns].assign(area_km2=areas_km2.round(1))
    print(report.to_string(index=False))
       
#Save a map of the boundaries for visual inspection
def save_boundary_map(boundaries, figure_path):
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    ax = boundaries.plot(edgecolor="black", alpha=0.4, figsize=(7, 7))
    ax.set_title("Thnitek study area: Grand Tunis")
    ax.figure.savefig(figure_path, dpi=150, bbox_inches="tight")

#Check that the governorates tile the area: no holes between them, no overlaps.
def print_coverage_gaps(boundaries):
    boundaries_in_metres = boundaries.to_crs(boundaries.estimate_utm_crs())
    union = boundaries_in_metres.union_all()
    parts = getattr(union, "geoms", [union])
    holes_km2 = sum(Polygon(ring).area for part in parts for ring in part.interiors) / 1e6
    overlap_km2 = (boundaries_in_metres.area.sum() - union.area) / 1e6
    print(f"Separate pieces: {len(parts)} | holes: {holes_km2:.2f} km² | overlaps: {overlap_km2:.2f} km²")
    print("Piece areas (km²):", sorted(round(part.area / 1e6, 2) for part in parts))
        
if __name__ == "__main__":
    boundaries = geocode_governorate_boundaries()
    print_boundary_report(boundaries)
    ensure_all_are_governorates(boundaries)
    print_coverage_gaps(boundaries)
    save_boundary_map(boundaries, BOUNDARY_FIGURE_PATH)
    print(f"Map saved to {BOUNDARY_FIGURE_PATH}")