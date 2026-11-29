from fastapi import FastAPI

app = FastAPI(title="RideShare")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
