from datetime import datetime
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path
from typing import Literal

from thnitek.geocoding import search_address_candidates
from thnitek.planning_service import RegionPlanner
from thnitek.field_data import save_field_round
from thnitek.regions import REGIONS


app = FastAPI(title="Thnitek API", description="SMARTER ROUTES. CLOSER DELIVERIES.")

@app.get("/", include_in_schema=False)
def open_app():
    return RedirectResponse("/app/")

class Point(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Stop(Point):
    id: str = Field(min_length=1, max_length=60)


class RoundRequest(BaseModel):
    region: str = "grand_tunis"
    departure_time: datetime  # without a time zone, read as Tunis local time
    depot: Point
    stops: list[Stop] = Field(min_length=1, max_length=50)
    service_minutes_per_stop: float = Field(default=5, ge=0, le=60)  # dispatcher's estimate, not a model output


#A region's data is loaded once (about a minute for Grand Tunis), then kept in memory
@lru_cache(maxsize=None)
def planner_for(region_id):
    return RegionPlanner(REGIONS[region_id])


@app.get("/regions")
def list_regions():
    return [{"id": region_id, "name": region.name} for region_id, region in REGIONS.items()]


@app.get("/geocode")
def geocode(q: str, language: str = "fr"):
    try:
        return search_address_candidates(q, language)
    except Exception as error:  # the geocoder is an outside service: report its failure, don't hide it
        raise HTTPException(status_code=502, detail=f"Geocoding service unavailable: {error}")


@app.post("/plan-round")
def plan_round(request: RoundRequest):
    if request.region not in REGIONS:
        raise HTTPException(status_code=404, detail=f"Unknown region '{request.region}'")
    if len({stop.id for stop in request.stops}) != len(request.stops):
        raise HTTPException(status_code=422, detail="Stop ids must be unique")
    return planner_for(request.region).plan_round(
        request.depot.model_dump(), [stop.model_dump() for stop in request.stops],
        request.departure_time, request.service_minutes_per_stop)
 
class LegRecord(BaseModel):
    order: int = Field(ge=1, le=50)
    planned_leg_minutes: float = Field(ge=0)
    planned_arrival: datetime
    departed_at: datetime                 # round start, or "Livré" at the previous stop
    arrived_at: datetime | None = None    # first position within 50 m of the stop; None without GPS
    delivered_at: datetime
    replanned: bool = False
    status: Literal["delivered", "not_delivered"] = "delivered"
    reason: Literal["absent", "address_not_found", "refused"] | None = None

class FieldRound(BaseModel):
    region: str = "grand_tunis"
    started_at: datetime
    planned_minutes: float
    legs: list[LegRecord] = Field(min_length=1, max_length=50)
    # [time in ms since 1970, latitude, longitude, accuracy in m]
    trace: list[tuple[int, float, float, int]] = Field(default_factory=list, max_length=20000)


#A round the driver chose to share (D25): times and trace, no customer names or addresses
@app.post("/field-rounds", status_code=201)
def receive_field_round(field_round: FieldRound):
    if field_round.region not in REGIONS:
        raise HTTPException(status_code=404, detail=f"Unknown region '{field_round.region}'")
    return {"id": save_field_round(field_round.model_dump(mode="json"))}
   
#The driver app: plain HTML/CSS/JS files served by the same server (D21)
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/app", StaticFiles(directory=STATIC_DIR, html=True), name="app")