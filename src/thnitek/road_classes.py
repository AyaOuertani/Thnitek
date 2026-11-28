ROAD_CLASS_BY_HIGHWAY = {
    "motorway": "motorway",
    "trunk": "arterial", "primary": "arterial",
    "secondary": "collector", "tertiary": "collector",
    "unclassified": "local", "residential": "local", "living_street": "local",
    "motorway_link": "link", "trunk_link": "link", "primary_link": "link",
    "secondary_link": "link", "tertiary_link": "link",
}
ROAD_CLASSES_BY_RANK = ["motorway", "arterial", "collector", "link", "local", "other"]  # most important first


#Map an OSM highway tag (or the list of tags of a merged edge) to one functional class.
def functional_road_class(highway_value):
    tags = [highway_value] if isinstance(highway_value, str) else list(highway_value)
    classes = [ROAD_CLASS_BY_HIGHWAY.get(tag, "other") for tag in tags]
    return min(classes, key=ROAD_CLASSES_BY_RANK.index)