#!/usr/bin/env python3
"""Apply the Gemini model migration to the bundled Android source archive."""
from pathlib import Path

source = Path(__file__).resolve().parents[1] / "app/src/main/java/com/srcreationfarm/youtubeseopro/MainActivity.java"
text = source.read_text(encoding="utf-8")

replacements = [
    ('prefs=getSharedPreferences("seo",0);showHome();',
     'prefs=getSharedPreferences("seo",0);String savedModel=prefs.getString("gm","");if(savedModel.isEmpty()||savedModel.equals("gemini-2.5-flash"))prefs.edit().putString("gm","gemini-3.8-flash").apply();showHome();'),
    ('prefs.getString("gm","gemini-2.5-flash")',
     'prefs.getString("gm","gemini-3.8-flash")'),
]
for old, new in replacements:
    count = text.count(old)
    if count == 0:
        raise SystemExit(f"Expected source pattern not found: {old}")
    text = text.replace(old, new)

source.write_text(text, encoding="utf-8")
print("Gemini model migration applied: gemini-2.5-flash -> gemini-3.8-flash")
