from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1 import auth, user, vpn, admin, orange2

app = FastAPI(
    title="VPN Files Generator API",
    version="3.0.0",
    description="API for VPN configuration file generation"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(user.router)
app.include_router(vpn.router)
app.include_router(admin.router)
app.include_router(orange2.router)

@app.get("/")
def root():
    return {"message": "VPN Files Generator API v3.0", "status": "online"}

@app.get("/health")
def health():
    return {"status": "ok"}
