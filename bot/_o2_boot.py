"""Import des modules Orange 2 même sans les dépendances du bot (SQLAlchemy, Telegram…).

Dans le dépôt réel, les imports normaux réussissent. Sinon, des paquets factices pointent vers les dossiers
(variable BOT_REPO = racine du dépôt du bot, pour retrouver field_mapper.py et les modèles de test).
"""
import os
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT = Path(os.environ.get('BOT_REPO', ROOT))
sys.path.insert(0, str(ROOT))
try:
    import app.services.orange2_core  # noqa: F401
    import app.services.field_mapper  # noqa: F401
except ImportError:
    for name, sub in (('app', 'app'), ('app.services', 'app/services'), ('app.plugins', 'app/plugins')):
        sys.modules.pop(name, None)
        module = types.ModuleType(name)
        module.__path__ = [str(ROOT / sub), str(BOT / sub)]
        sys.modules[name] = module
    import app.services.orange2_core  # noqa: F401
