
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from db import (
    DatabaseUnavailable,
    create_profile_db,
    delete_profile_db,
    get_profile_db,
    init_db,
    load_profiles_db,
    update_profile_db,
)
from schemas import ProfileCreate, ProfileResponse, ProfileUpdate, validate_profile_commands


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CS2 Config Manager API", version="1.0.0", lifespan=lifespan)


@app.exception_handler(DatabaseUnavailable)
async def database_error_handler(request: Request, error: DatabaseUnavailable):
    return JSONResponse(status_code=503, content={"detail": str(error)})


def check_commands(binds: dict[str, str], extras: list[str]) -> None:
    error = validate_profile_commands(binds, extras)
    if error:
        raise HTTPException(status_code=422, detail=error)


@app.get("/api/profiles", response_model=list[ProfileResponse])
def list_profiles():
    profiles = load_profiles_db()
    return [{"name": name, **profile} for name, profile in profiles.items()]


@app.get("/api/profiles/{name}", response_model=ProfileResponse)
def get_profile(name: str):
    profile = get_profile_db(name)
    if profile is None:
        raise HTTPException(status_code=404, detail="Профиль не найден")
    return {"name": name, **profile}


@app.post("/api/profiles", response_model=ProfileResponse, status_code=status.HTTP_201_CREATED)
def create_profile(data: ProfileCreate):
    check_commands(data.binds, data.extras)
    created = create_profile_db(
        data.name,
        data.sensitivity,
        binds=data.binds,
        extras=data.extras,
    )
    if not created:
        raise HTTPException(status_code=409, detail="Профиль с таким именем уже существует")
    return {"name": data.name, **data.model_dump(exclude={"name"})}


@app.put("/api/profiles/{name}", response_model=ProfileResponse)
def update_profile(name: str, data: ProfileUpdate):
    check_commands(data.binds, data.extras)
    updated = update_profile_db(
        name,
        sensitivity=data.sensitivity,
        binds=data.binds,
        extras=data.extras,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Профиль не найден")
    return {"name": name, **get_profile_db(name)}


@app.delete("/api/profiles/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(name: str) -> None:
    if not delete_profile_db(name):
        raise HTTPException(status_code=404, detail="Профиль не найден")
