from math import asin, atan2, cos, degrees, radians, sin, sqrt

EARTH_RADIUS_M = 6_371_000

# A junction becomes an instruction when the road turns enough (D23)
SLIGHT_TURN_DEG = 30    # below this: straight on
TURN_DEG = 60           # from here: a real left or right turn
UTURN_DEG = 150         # from here: U-turn


#Distance on the ground between two (lat, lon) points
def metres_between(a, b):
    lat1, lon1, lat2, lon2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(h))


def shape_length(shape):
    return sum(metres_between(a, b) for a, b in zip(shape[:-1], shape[1:]))


#Compass direction from a to b, in degrees: 0 = north, 90 = east
def bearing(a, b):
    north = b[0] - a[0]
    east = (b[1] - a[1]) * cos(radians(a[0]))
    return degrees(atan2(east, north)) % 360


#How much the road turns, from -180 to 180: negative = left, positive = right
def turn_angle(incoming_bearing, outgoing_bearing):
    return (outgoing_bearing - incoming_bearing + 540) % 360 - 180


def maneuver_for(angle):
    size = abs(angle)
    if size < SLIGHT_TURN_DEG:
        return "straight"
    side = "right" if angle > 0 else "left"
    if size < TURN_DEG:
        return f"slight_{side}"
    if size < UTURN_DEG:
        return side
    return "uturn"


#Turn-by-turn steps of one leg. A junction gives a step when the road turns sharply (>= 60°),
#or turns a little (>= 30°) onto a street with another name. A roundabout gives one step,
#placed where the driver enters it, saying which way he leaves it.
#Each step: maneuver, street (None if OSM has no name), distance_m from the start of the leg.
def leg_instructions(edges, shapes, names, is_roundabout):
    steps, walked = [], 0.0
    roundabout_entry = None   # (bearing when entering, distance at the entry) while inside a roundabout
    for previous, edge in zip(edges[:-1], edges[1:]):
        shape_in, shape_out = shapes[previous], shapes[edge]
        walked += shape_length(shape_in)
        arriving = bearing(shape_in[-2], shape_in[-1])
        leaving = bearing(shape_out[0], shape_out[1])

        if is_roundabout[edge] and not is_roundabout[previous]:
            roundabout_entry = (arriving, walked)
        elif is_roundabout[previous] and not is_roundabout[edge] and roundabout_entry:
            entry_bearing, entry_distance = roundabout_entry
            steps.append({"maneuver": "roundabout",
                          "exit": maneuver_for(turn_angle(entry_bearing, leaving)),
                          "street": names[edge], "distance_m": round(entry_distance)})
            roundabout_entry = None
        elif not is_roundabout[edge]:
            angle = turn_angle(arriving, leaving)
            new_street = names[edge] != names[previous]
            if abs(angle) >= TURN_DEG or (abs(angle) >= SLIGHT_TURN_DEG and new_street):
                steps.append({"maneuver": maneuver_for(angle), "street": names[edge],
                              "distance_m": round(walked)})
    return steps
