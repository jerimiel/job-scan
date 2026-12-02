"""Search registry.

Every module in this folder that defines LABEL and run() is a search the app can show and run.
Helper modules (no LABEL) are ignored. To add a search (Germany, Nigeria, PhD positions...),
copy _template.py to a new file, fill it in, and restart the app.
"""
import importlib, pkgutil


def all_searches():
    out = {}
    for m in pkgutil.iter_modules(__path__):
        if m.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{__name__}.{m.name}")
        if hasattr(mod, "LABEL") and hasattr(mod, "run"):
            out[m.name] = mod
    return dict(sorted(out.items(), key=lambda kv: kv[1].LABEL))
