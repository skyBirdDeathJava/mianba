from volcengine.visual.VisualService import VisualService
from config import AK, SK

_visual_service = None

def init_visual_service():
    global _visual_service
    if AK and SK:
        _visual_service = VisualService()
        _visual_service.set_ak(AK)
        _visual_service.set_sk(SK)
        print("[OK] VisualService initialized")
    else:
        print("[WARNING] VisualService not initialized (missing AK/SK)")

def get_visual_service():
    return _visual_service
