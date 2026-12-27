"""Ancien point d’entrée conservé pour compatibilité.

La V1 ne lance plus Telegram en long polling. Utiliser `api/index.py` sur Vercel
ou `main.py` pour servir FastAPI en local.
"""
from __future__ import annotations

import os

import uvicorn

from app.web import app


def run() -> None:
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))


if __name__ == "__main__":
    run()
