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


def preference(scope, name="DataRoot"):
    key = key_for(scope)
    if os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            value, kind = winreg.QueryValueEx(handle, name)
            if name != "DataRoot" and kind == winreg.REG_MULTI_SZ:
                return [str(Path(p).resolve()) for p in value if Path(p).is_absolute()]
            if name == "DataRoot" and kind == winreg.REG_SZ and Path(value).is_absolute():
                return value
    except FileNotFoundError:
        pass
    return None


EXPORT_VALUES = {"pack":"PackExportFolders", "sprint":"SprintExportFolders"}


def export_choices(category):
    name = EXPORT_VALUES[category]
    return preference("version", name) or preference("all", name) or [str(ACTIVE/"exports"/(category+"s"))]


def save(scope, value, category=None):
    key = key_for(scope)
    if os.name != "nt":
        raise ValueError("On this platform set NSR_DATA_ROOT before launching")
    if category is not None:
        if category not in EXPORT_VALUES or not isinstance(value, list) or len(value) > 16:
            raise ValueError("Choose up to 16 export folders")
        if any(not isinstance(p,str) or not Path(p).is_absolute() for p in value):
            raise ValueError("Export folders must use absolute paths")
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as handle:
            winreg.SetValueEx(handle, EXPORT_VALUES[category], 0, winreg.REG_MULTI_SZ,
                              list(dict.fromkeys(str(Path(p).resolve()) for p in value)))
        return {"ok":True}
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
    destinations = {c:{"effective":export_choices(c), "all":preference("all",n) or [],
                       "version":preference("version",n) or []} for c,n in EXPORT_VALUES.items()}
    return dict(destinations=destinations, version=VERSION, windows=os.name=="nt", all=preference("all"), version_path=preference("version"),
                data=str(ACTIVE), database=db.execute("PRAGMA database_list").fetchone()[2],
                batches=str(ACTIVE/"batches"), exports=str(ACTIVE/"exports"))


def export_path(category, suffix, destination):
    choices = export_choices(category)
    if destination is not None and destination not in choices:
        raise ValueError("Export destination changed. Refresh and select a configured folder.")
    folder = Path(destination or choices[0])
    if any(folder == ACTIVE/p or ACTIVE/p in folder.parents for p in ("batches", ".nsr")):
        raise ValueError("Select an export folder outside the database and native batch directories")
    folder.mkdir(parents=True, exist_ok=True)
    return folder / (uuid.uuid4().hex + suffix)


def archive(db, category, ident, destination=None):
    from workbench import queue_pack, sprint
    if category == "pack":
        path = export_path("pack", ".zip", destination)
        queue_pack.export(db, ROOT, ident, path)
    elif category == "sprint":
        record = sprint.report(db, ident, evidence=True)
        path = export_path("sprint", ".json", destination)
        text = json.dumps(record, indent=2, allow_nan=False)
        with path.open("x", encoding="utf-8") as stream:
            stream.write(text)
    else:
        raise ValueError("Choose a sprint or pack")
    return {"path": str(path)}
