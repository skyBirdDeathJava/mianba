import os
import time

_CORRECTOR_INSTANCE = None
_ASR_CONFUSION_MAP = {
    "城市员": "程序员",
    "城市": "程序",
    "程勋": "程序",
    "成勋": "程序",
    "面视": "面试",
    "面世": "面试",
    "面是": "面试",
    "简立": "简历",
    "简厉": "简历",
    "减立": "简历",
    "简力": "简历",
    "项木": "项目",
    "象目": "项目",
    "像目": "项目",
    "目路": "目录",
    "充新": "重新",
    "冲新": "重新",
    "充头": "从头",
    "冲头": "从头",
    "这快": "这块",
    "那快": "那块",
    "关建": "关键",
    "管建": "关键",
    "关件": "关键",
    "设及": "涉及",
    "社及": "涉及",
    "以经": "已经",
    "已精": "已经",
    "现已": "现在",
    "线在": "现在",
    "向目": "项目",
    "xiang目": "项目",
    "相目": "项目",
    "幕个": "那个",
    "那个": "那个",
    "这个": "这个",
    "介个": "这个",
    "捷个": "这个",
    "体同": "系统",
    "提桶": "系统",
    "戏桶": "系统",
    "习桶": "系统",
    "戏统": "系统",
    "架够": "架构",
    "架购": "架构",
    "价的": "架构",
    "搞好": "搞好",
    "搞的": "搞得",
    "做的": "做得",
    "做的": "做得",
    "用的": "用得",
    "学的": "学得",
    "做的更": "做得更",
    "能更": "能够",
    "能过": "能够",
    "龙易": "容易",
    "容意": "容易",
    "绒易": "容易",
    "比竞": "比较",
    "比叫": "比较",
    "比交": "比较",
    "更佳": "更加",
    "跟家": "更加",
    "耿佳": "更加",
    "树勋": "数据",
    "树居": "数据",
    "数居": "数据",
    "输居": "数据",
    "树句": "数据",
    "数句": "数据",
    "术据": "数据",
    "数库": "数据库",
    "树库": "数据库",
    "数酷": "数据库",
    "树酷": "数据库",
    "发方": "方法",
    "方发": "方法",
    "放法": "方法",
    "效绿": "效率",
    "笑率": "效率",
    "效录": "效率",
    "笑绿": "效率",
    "系同": "系统",
    "戏同": "系统",
    "细统": "系统",
    "细同": "系统",
}

def _get_corrector():
    global _CORRECTOR_INSTANCE
    if _CORRECTOR_INSTANCE is not None:
        return _CORRECTOR_INSTANCE
    try:
        from pycorrector import Corrector
        inst = Corrector()
        inst.correct("测试")
        _CORRECTOR_INSTANCE = inst
        print("[INFO] pycorrector Corrector initialized")
        return _CORRECTOR_INSTANCE
    except Exception:
        pass

    try:
        from pycorrector import ConfusionCorrector
        inst = ConfusionCorrector(_ASR_CONFUSION_MAP)
        _CORRECTOR_INSTANCE = inst
        print("[INFO] pycorrector ConfusionCorrector initialized (ASR confusion pairs)")
        return _CORRECTOR_INSTANCE
    except Exception as e:
        print(f"[WARN] pycorrector fallback init failed: {e}")
        _CORRECTOR_INSTANCE = False
        return None

def correct_asr_text(text: str) -> str:
    if not text or not text.strip():
        return text
    corrector = _get_corrector()
    if corrector is None:
        return text
    try:
        result = corrector.correct(text)
        corrected = result.get("target", text)
        errors = result.get("errors", [])
        if errors:
            print(f"[INFO] pycorrector corrected {len(errors)} errors in ASR text")
        return corrected
    except Exception as e:
        err_msg = str(e)
        if "kenlm" in err_msg.lower() or "dependencies" in err_msg.lower():
            return text
        print(f"[WARN] pycorrector correction failed: {e}")
        return text
