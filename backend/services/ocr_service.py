from volcengine.visual.VisualService import VisualService
from config import VISUAL_AK, VISUAL_SK

_visual_service = None

def init_visual_service():
    global _visual_service
    if VISUAL_AK and VISUAL_SK:
        _visual_service = VisualService()
        _visual_service.set_ak(VISUAL_AK)
        _visual_service.set_sk(VISUAL_SK)
        print("[OK] VisualService initialized")
    else:
        print("[WARNING] VisualService not initialized (missing VISUAL_AK/VISUAL_SK)")

def get_visual_service():
    return _visual_service
