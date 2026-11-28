import requests

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
# Nominatim's usage policy requires an identifying User-Agent and at most 1 request per second;
# heavy production use needs a self-hosted instance.
USER_AGENT = "Thnitek/0.1 (Master's project, delivery route planning)"
MAX_CANDIDATES = 5

#Results broader than a city (governorate, region...) can't be delivered to: Nominatim ranks them below 16
MIN_PLACE_RANK = 16


#Up to 5 possible matches in Tunisia, best first, names in French when OSM has them; never picks one silently
def search_address_candidates(query, language="fr"):
    response = requests.get(NOMINATIM_SEARCH_URL, timeout=10, headers={"User-Agent": USER_AGENT}, params={
        "q": query, "format": "jsonv2", "countrycodes": "tn", "limit": MAX_CANDIDATES,
                "accept-language": "ar,fr" if language == "ar" else "fr,ar"})
    response.raise_for_status()
    return [{"label": match["display_name"], "latitude": float(match["lat"]), "longitude": float(match["lon"]),
             "kind": match.get("type", "")}
            for match in response.json() if match.get("place_rank", 30) >= MIN_PLACE_RANK]