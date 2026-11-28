import requests

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
# Nominatim's usage policy requires an identifying User-Agent and at most 1 request per second;
# heavy production use needs a self-hosted instance.
USER_AGENT = "Thnitek/0.1 (Master's project, delivery route planning)"
MAX_CANDIDATES = 5


#Up to 5 possible matches in Tunisia, best first; never picks one silently
def search_address_candidates(query):
    response = requests.get(NOMINATIM_SEARCH_URL, timeout=10, headers={"User-Agent": USER_AGENT}, params={
        "q": query, "format": "jsonv2", "countrycodes": "tn", "limit": MAX_CANDIDATES})
    response.raise_for_status()
    return [{"label": match["display_name"], "latitude": float(match["lat"]), "longitude": float(match["lon"]),
             "kind": match.get("type", "")} for match in response.json()]