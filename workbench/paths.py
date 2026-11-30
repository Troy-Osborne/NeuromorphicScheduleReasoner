"""User-selected Workbench storage. Registry preferences take effect on next launch."""
import json
import os
from pathlib import Path
import uuid

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.5.0"
KEY = r"Software\NeuromorphicScheduleReasoner\Workbench"


def key_for(scope):
    if scope == "all":
        return KEY
    if scope == "version":
        return KEY + "\\Versions\\" + VERSION
    raise ValueError("Choose all versions or this version")


def preference(scope):
    key = key_for(scope)
    if os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            value, kind = winreg.QueryValueEx(handle, "DataRoot")
            if kind == winreg.REG_SZ and Path(value).is_absolute():
                return value
    except FileNotFoundError:
        pass
    return None


def save(scope, value):
    key = key_for(scope)
    if os.name != "nt":
        raise ValueError("On this platform set NSR_DATA_ROOT before launching")
    if not isinstance(value, str) or (value and not Path(value).is_absolute()):
        raise ValueError("Enter an absolute folder, or clear the field to inherit")
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as handle:
        if value:
            winreg.SetValueEx(handle, "DataRoot", 0, winreg.REG_SZ, str(Path(value).resolve()))
        else:
            try:
                winreg.DeleteValue(handle, "DataRoot")
            except FileNotFoundError:
                pass
    return {"ok": True}


def data_root(root=ROOT):
    root = Path(root).resolve()
    if root != ROOT:
        return root
    return ACTIVE


def selected():
    value = os.environ.get("NSR_DATA_ROOT") or preference("version") or preference("all")
    if value and not Path(value).is_absolute():
        raise ValueError("NSR_DATA_ROOT must be an absolute path")
    return Path(value).resolve() if value else ROOT


ACTIVE = selected()


def describe(db):
    return dict(version=VERSION, windows=os.name=="nt", all=preference("all"), version_path=preference("version"),
                data=str(ACTIVE), database=db.execute("PRAGMA database_list").fetchone()[2],
                batches=str(ACTIVE/"batches"), exports=str(ACTIVE/"exports"))


def export_path(category, suffix):
    folder = ACTIVE / "exports" / category
    folder.mkdir(parents=True, exist_ok=True)
    return folder / (uuid.uuid4().hex + suffix)


def archive(db, category, ident):
    from workbench import queue_pack, sprint
    if category == "pack":
        path = export_path("packs", ".zip")
        queue_pack.export(db, ROOT, ident, path)
    elif category == "sprint":
        record = sprint.report(db, ident, evidence=True)
        path = export_path("sprints", ".json")
        text = json.dumps(record, indent=2, allow_nan=False)
        with path.open("x", encoding="utf-8") as stream:
            stream.write(text)
    else:
        raise ValueError("Choose a sprint or pack")
    return {"path": str(path)}
