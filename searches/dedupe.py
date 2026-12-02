"""Remove the same job listed on several sites. Keeps the first copy, so put richer sources first."""
import re


def key(j):
    t = re.sub(r"\((m|w|f|d|x|all genders|f/m/d|m/w/d|w/m/d|m/f/d|m/f/x|d/f/m)[^)]*\)", "", (j.get("title") or "").lower())
    o = re.sub(r"\b(b\.?v\.?|n\.?v\.?|gmbh|ag|ltd|limited|plc|inc|se|group|groep|nederland|deutschland|ireland)\b", "",
               (j.get("org") or "").lower())
    return re.sub(r"[^a-z0-9]", "", t)[:50], re.sub(r"[^a-z0-9]", "", o)[:12]


def dedupe(rows):
    seen, out = set(), []
    for j in rows:
        k = key(j)
        if k in seen:
            continue
        seen.add(k)
        out.append(j)
    return out
