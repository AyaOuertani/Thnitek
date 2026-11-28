from datetime import datetime
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path

from thnitek.geocoding import search_address_candidates
from thnitek.planning_service import RegionPlanner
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
    
#The driver app: plain HTML/CSS/JS files served by the same server (D21)
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/app", StaticFiles(directory=STATIC_DIR, html=True), name="app")