"""Point d'entrée Vercel (runtime Python Serverless).

Vercel exécute ce fichier pour chaque requête (voir vercel.json, qui redirige
toutes les URL ici). On ajoute le dossier backend/ au chemin d'import puis on
expose l'application FastAPI sous le nom `app`, détecté automatiquement (ASGI).
"""
import sys
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from app.main import app  # noqa: E402,F401
