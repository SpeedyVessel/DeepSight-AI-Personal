
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse


# Create a router for offline map tiles.
router = APIRouter(tags=["offline-tiles"])


# Find the folder containing the map images.
TILE_ROOT = Path(
    os.getenv("OFFLINE_TILE_DIR", "/app/offline_tiles")
)


# Define the endpoint for requesting tiles.
@router.get("/tiles/{z}/{x}/{y}.png")
def get_tile(z: int, x: int, y: int):

    # Step A: Validate the zoom level.
    if z < 0 or z > 3:
        raise HTTPException(
            status_code=404,
            detail="Invalid zoom level"
        )

    # Step B: Validate the tile coordinates.
    max_coordinate = 2 ** z

    if not (
        0 <= x < max_coordinate
        and 0 <= y < max_coordinate
    ):
        raise HTTPException(
            status_code=404,
            detail="Invalid tile coordinates"
        )

    # Step C: Construct the tile's file path.
    tile_path = TILE_ROOT / str(z) / str(x) / f"{y}.png"

    # Step D: Check whether the image exists.
    if not tile_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Tile not found"
        )

    # Step E: Return the PNG image.
    return FileResponse(
        path=tile_path,
        media_type="image/png",
        headers={
            "Cache-Control": "public, max-age=3600"
        }
    )
