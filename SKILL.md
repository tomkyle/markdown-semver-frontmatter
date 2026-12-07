---
name: markdown-semver-frontmatter
license: MIT
description: >-
  Checks and updates existing semantic version numbers in the YAML frontmatter
  of Markdown files. Use when an existing MAJOR.MINOR.PATCH version should be
  verified or bumped after a change. Leave files without an existing version
  entry unchanged; never introduce versioning.
---

# Markdown SemVer Frontmatter

## Zweck und Geltungsbereich

Prüfe und pflege **ausschließlich eine bereits vorhandene semantische Versionsnummer** im YAML-Frontmatter einer Markdown-Datei (`.md`, `.markdown`). Die vorhandene Angabe muss auf oberster Ebene unter dem Schlüssel `version` stehen.

- **Ohne Versionsangabe keine Aktion:** Fehlt das YAML-Frontmatter oder dessen Schlüssel `version`, überspringe die Datei unverändert. Ergänze weder Frontmatter noch Versionsnummer.
- **Vorhandene Versionsangabe:** Prüfe das Format und erhöhe die Versionsnummer nur, wenn eine tatsächliche Änderung und deren Einstufung vorliegen.
- **Begrenzter Schreibzugriff:** Verändere bei einer Versionserhöhung ausschließlich den Wert des vorhandenen Schlüssels `version`. Alle übrigen Dateiinhalte bleiben bytegenau erhalten.
- **Keine Folgeaktionen:** Dieser Skill verwaltet ausschließlich die Versionsnummer. Er löst keine anderen Abläufe aus und setzt keine weiteren Dateikonventionen voraus.

## Versionierung

Verwende das Format `MAJOR.MINOR.PATCH` aus drei nichtnegativen Ganzzahlen ohne führende Nullen, z. B. `0.3.1`. Präfixe (`v`), Prerelease- und Build-Suffixe werden von diesem Skill nicht unterstützt.

- **PATCH** (`0.3.1` → `0.3.2`): Fehlerkorrekturen und Präzisierungen ohne wesentliche Änderung von Bedeutung oder erwarteter Verwendung.
- **MINOR** (`0.3.1` → `0.4.0`): Rückwärtskompatible inhaltliche Ergänzungen oder Erweiterungen.
- **MAJOR** (`0.3.1` → `1.0.0`): Inkompatible Änderungen an Bedeutung, Struktur oder erwarteter Verwendung.

Diese Einordnung überträgt das Prinzip von SemVer auf Dokumente; sie behauptet keine Software-API-Kompatibilität. Die Kategorie ergibt sich aus der **Bedeutung** der Änderung, nicht aus ihrer Textlänge. Bei mehreren Änderungen gilt die höchste Kategorie. Ohne Änderung wird nicht erhöht. Ist die Differenz unbekannt oder ihre Einstufung unklar, melde den Klärungsbedarf, statt eine Versionsstufe zu erraten.

Berechnung: PATCH erhöht die dritte Zahl; MINOR erhöht die zweite und setzt PATCH auf `0`; MAJOR erhöht die erste und setzt MINOR sowie PATCH auf `0`. Die Version gilt jeweils nur für die betreffende Datei.

## Arbeitsablauf

1. Prüfe, ob eine Markdown-Datei mit oberem YAML-Frontmatter und einem eindeutigen Schlüssel `version` vorliegt. Fehlt eines davon, **überspringen**, nicht initialisieren.
2. Prüfe die vorhandene Versionsnummer. Bei mehrfachen, unlesbaren oder ungültigen Angaben keine Veränderung vornehmen; den Befund melden.
3. Ermittle anhand einer tatsächlichen Änderung oder einer verlässlichen Änderungsbeschreibung, ob PATCH, MINOR oder MAJOR nötig ist. Bei Unklarheit keine Versionsänderung.
4. Berechne die Folgeversion und ändere ausschließlich den vorhandenen Versionswert; erhalte Formatierung, übrigen Inhalt und Zeilenenden.
5. Prüfe anschließend den neuen Wert und melde Datei, alte und neue Version, Einstufung, knappe Begründung und `version_changed: true/false`. Bei übersprungenen Dateien melde den Grund.

## Optionales Hilfsskript

Wenn ein lokales Dateisystem und Python 3 verfügbar sind, nutze [`scripts/semver_frontmatter.py`](scripts/semver_frontmatter.py):

```bash
python3 scripts/semver_frontmatter.py check dokument.md
python3 scripts/semver_frontmatter.py bump dokument.md --level minor --expect 0.3.1
python3 scripts/semver_frontmatter.py bump dokument.md --level patch --dry-run
```

`check` prüft vorhandene Versionen ohne Schreibzugriff; `bump` benötigt eine bewusst gewählte Kategorie. Das Skript nimmt **keine inhaltliche Einstufung** vor. Fehlt ein Versionsschlüssel oder Frontmatter, liefern beide Befehle einen `skipped`-Bericht, ohne die Datei zu ändern. Bei vorhandener, aber fehlerhafter Version melden sie einen Fehler. Eine Initialisierungsfunktion gibt es bewusst nicht.
