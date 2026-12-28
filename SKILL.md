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

Überspringe Dateien mit anderen Endungen als `.md` oder `.markdown` unverändert und ohne ihren Inhalt zu lesen. Das Hilfsskript meldet dafür `result: skipped`, `reason: not_markdown` und Exitcode 0.

Prüfe und pflege **ausschließlich eine bereits vorhandene semantische Versionsnummer** im obersten YAML-Frontmatter einer Markdown-Datei. Die vorhandene Angabe muss auf oberster Ebene unter dem Schlüssel `version` stehen.

- **Ohne Versionsangabe keine Aktion:** Fehlt das YAML-Frontmatter oder dessen Schlüssel `version`, überspringe die Datei unverändert. Ergänze weder Frontmatter noch Versionsnummer.
- **Vorhandene Versionsangabe:** Prüfe das Format und erhöhe die Versionsnummer nur, wenn eine tatsächliche Änderung und deren Einstufung vorliegen.
- **Begrenzter Schreibzugriff:** Verändere bei einer Versionserhöhung ausschließlich den Wert des vorhandenen Schlüssels `version`. Alle übrigen Dateiinhalte bleiben bytegenau erhalten, einschließlich Zeilenenden (auch einzelner CR), BOM, Anführungszeichen und Inline-Kommentar.
- **Keine Folgeaktionen:** Dieser Skill verwaltet ausschließlich die Versionsnummer. Er löst keine anderen Abläufe aus und setzt keine weiteren Dateikonventionen voraus.

Erkannt wird nur eine einfache Skalarform des Schlüssels auf oberster Ebene des Frontmatter, ohne Einrückung: `version: <Wert>` direkt oder in einfachen beziehungsweise doppelten Anführungszeichen, optional mit Inline-Kommentar. Auf den Doppelpunkt muss Leerzeichen oder Zeilenende folgen; `version:1.0.0` ohne Leerzeichen ist in YAML kein Feld und wird mit `no_version` übersprungen. Ein Inline-Kommentar braucht ein Leerzeichen vor dem `#`; `0.3.1#next` ist kein gültiger Wert und führt zu Exitcode 2. Andere Schreibweisen des **Schlüssels** — eingerückt, in Anführungszeichen oder gar nicht vorhanden — gelten als fehlend und werden mit `no_version` übersprungen: kein Frontmatter, keine Version. Blockskalare (`version: >`), leere Werte und verschachtelte Zuordnungen (`version:` mit Unter-Schlüsseln) dagegen werden wie ein unlesbarer Wert behandelt: Das Skript bricht mit Exitcode 2 ab und ändert nichts. Für den Ausnahmeweg ohne ausführbares Hilfsskript gilt dieselbe Formregel.

## Versionierung

Verwende das Format `MAJOR.MINOR.PATCH` aus drei nichtnegativen Ganzzahlen ohne führende Nullen, z. B. `0.3.1`. Präfixe (`v`), Prerelease- und Build-Suffixe werden von diesem Skill nicht unterstützt.

- **PATCH** (`0.3.1` → `0.3.2`): Fehlerkorrekturen und Präzisierungen ohne wesentliche Änderung von Bedeutung oder erwarteter Verwendung.
- **MINOR** (`0.3.1` → `0.4.0`): Rückwärtskompatible inhaltliche Ergänzungen oder Erweiterungen.
- **MAJOR** (`0.3.1` → `1.0.0`): Inkompatible Änderungen an Bedeutung, Struktur oder erwarteter Verwendung.

Diese Einordnung überträgt das Prinzip von SemVer auf Dokumente; sie behauptet keine Software-API-Kompatibilität. Die Kategorie ergibt sich aus der **Bedeutung** der Änderung, nicht aus ihrer Textlänge. Bei mehreren Änderungen gilt die höchste Kategorie. Ohne Änderung wird nicht erhöht. Ist die Differenz unbekannt oder ihre Einstufung unklar, melde den Klärungsbedarf, statt eine Versionsstufe zu erraten.

Berechnung: PATCH erhöht die dritte Zahl; MINOR erhöht die zweite und setzt PATCH auf `0`; MAJOR erhöht die erste und setzt MINOR sowie PATCH auf `0`. Die Version gilt jeweils nur für die betreffende Datei.

## Arbeitsablauf

Führe Versionsänderungen mit dem Hilfsskript aus (siehe unten); der Ausnahmeweg ohne Skript gilt nur, wenn das Skript nicht ausführbar ist.

1. Prüfe, ob eine Markdown-Datei mit oberstem YAML-Frontmatter und einem eindeutigen Schlüssel `version` vorliegt. Fehlt eines davon, **überspringen**, nicht initialisieren, und das Überspringen nach der Regel unten melden.
2. Prüfe die vorhandene Versionsnummer. Bei mehrfachen, unlesbaren oder ungültigen Angaben keine Veränderung vornehmen; den Befund melden.
3. Ermittle anhand einer tatsächlichen Änderung oder einer verlässlichen Änderungsbeschreibung, ob PATCH, MINOR oder MAJOR nötig ist. Bei Unklarheit keine Versionsänderung.
4. Berechne die Folgeversion mit `bump` und `--level`. Gib bei jedem `bump` `--expect` mit der zuvor gelesenen Version an. Nutze `--dry-run` für eine Simulation. Ändere die `version:`-Zeile niemals selbst mit `edit`, `write`, `sed` oder ähnlichen Werkzeugen — auch nicht als Fallback nach einem Fehler.
5. Prüfe anschließend den neuen Wert und melde Datei, alte und neue Version, Einstufung, knappe Begründung, den ausgeführten Befehl, den Exitcode, `version_changed: true/false` sowie den Beleg aus `git diff` oder erneutem Lesen, dass nur der Versionswert geändert wurde. Bei Simulation melde `would_change` und dass nichts geschrieben wurde. Bei übersprungenen Dateien melde den Grund.

## Ein Überspringen ist kein Vollzug

Ein Bericht mit `result: skipped` bedeutet: **Die Datei wurde nicht geändert.** Das gilt auch dann, wenn das Hilfsskript Exitcode 0 liefert — dieser Exitcode steht für „ohne Fehler geprüft", nicht für „Version erhöht". Ursachen sind `not_markdown`, `no_frontmatter` oder `no_version`.

- Meldest du ein Überspringen, sage der zuständigen Person unmissverständlich, dass **nichts geschrieben wurde** und warum: zum Beispiel „Kein `version`-Feld gefunden – die Datei wurde nicht geändert."
- Behaupte niemals eine erfolgte Versionserhöhung, ohne `version_changed: true` (bzw. `would_change` bei Simulation) gesehen zu haben. Im Ausnahmeweg ohne Skript gilt das nur, wenn du die Änderung nach dem Schreiben durch erneutes Lesen der Datei geprüft und als manuelle Änderung berichtet hast.
- Der Skill legt nie von selbst ein `version`-Feld oder Frontmatter an. Ob das manuell geschehen soll, entscheidet allein die zuständige Person.

## Mehrere Dateien

Prüfe Dateien einzeln und unabhängig. Ein Fehler bei einer Datei (Exitcode 2) bricht die übrigen nicht ab: Führe fort, sammle die Befunde und melde sie am Ende zusammen — übersprungene und fehlerhafte Dateien ausdrücklich getrennt von den tatsächlich geänderten.

## Hilfsskript

Versionsänderungen erfolgen ausschließlich über [`scripts/semver_frontmatter.py`](scripts/semver_frontmatter.py). Die Pfadangabe ist relativ zum **Installationsverzeichnis dieses Skills**, nicht zum Arbeitsverzeichnis des Projekts; bei einer Installation über einen Skill-Manager liegt das Skript im dortigen Skill-Ordner. Achte außerdem darauf, dass ein projekt-eigenes `scripts/semver_frontmatter.py` nicht versehentlich aufgerufen wird. Unter Windows heißt der Interpreter oft `python` oder `py -3` statt `python3`.

```bash
python3 scripts/semver_frontmatter.py check dokument.md
python3 scripts/semver_frontmatter.py bump dokument.md --level minor --expect 0.3.1
python3 scripts/semver_frontmatter.py bump dokument.md --level patch --expect 0.3.1 --dry-run
```

`check` prüft vorhandene Versionen ohne Schreibzugriff; `bump` benötigt eine bewusst gewählte Kategorie. Das Skript nimmt **keine inhaltliche Einstufung** vor. `--expect` prüft die erwartete bisherige Version vor der Änderung; eine Abweichung schlägt mit Exitcode 2 fehl. Im Skill-Protokoll ist `--expect` bei jedem `bump` verbindlich. `--dry-run` führt keine Dateiänderung aus. Eine Initialisierungsfunktion gibt es bewusst nicht.

Fehlende Voraussetzungen führen zu einem `skipped`-Bericht auf stdout mit Exitcode 0 (`not_markdown`, `no_frontmatter`, `no_version`). Ein ungültiger oder unlesbarer Versionswert, eine doppelte `version`-Angabe, ein fehlendes schließendes Frontmatter, ein ungültiges `--expect`, eine schreibgeschützte Datei, ein Symlink oder ein Schreibfehler schlagen mit `Error: ...` auf stderr und Exitcode 2 fehl, ohne die Datei zu ändern. Beim Ändern erhält das Skript die Berechtigungsbits der Datei, überschreibt schreibgeschützte Dateien und Symlinks nicht und ersetzt die Datei atomar über eine temporäre Datei im selben Verzeichnis.

### Ergebnis auswerten

- `version_changed: true` (Exitcode 0): Die Änderung ist erfolgt. Melde sie nach dem Ablauf und belege sie mit `git diff` oder erneutem Lesen.
- `result: skipped` (Exitcode 0): Die Datei wurde nicht geändert. Das ist kein Fehler und kein Anlass für den Ausnahmeweg; melde das Überspringen nach dem Abschnitt „Ein Überspringen ist kein Vollzug“.
- `--dry-run` mit `would_change: true` und `version_changed: false` (Exitcode 0): Die Änderung wurde nur simuliert; die Datei wurde nicht geändert.
- Exitcode 2: Das Skript hat gelaufen und die Änderung verweigert (zum Beispiel schreibgeschützte Datei, Symlink, ungültige Version, `--expect`-Konflikt oder Schreibfehler). **Kein Fallback:** Ändere nichts manuell, umgehe die Prüfung nicht und versuche nicht, den Fehler zu provozieren. Melde den Fehler und eskaliere, wenn nötig.
- Unerwarteter Abbruch (Traceback, Timeout oder Exitcode weder 0 noch 2): Prüfe zuerst mit `check` beziehungsweise durch erneutes Lesen, ob die Datei bereits geändert wurde. Ist sie geändert, melde das Ergebnis; ist sie unverändert, ändere nichts, sondern melde den Fehler und eskaliere.

### Wenn das Skript nicht ausführbar ist

Nur wenn du das Skript nicht starten kannst — kein Shell-Werkzeug, kein Python 3, die Skriptdatei fehlt am Installationsort oder der Interpreter startet nicht — darfst du die Version mit deinen Datei-Werkzeugen (Edit/Write) manuell ändern. Dabei gelten dieselben Regeln wie beim Skript:

- Nur den Wert der bestehenden `version`-Zeile ändern; die Formregel oben gilt unverändert. Kein Frontmatter und kein `version`-Feld anlegen, `skipped`-Fälle bleiben unverändert.
- Alle anderen Bytes erhalten, einschließlich Zeilenenden, BOM, Anführungszeichen und Inline-Kommentar.
- Schreibgeschützte Dateien nicht überschreiben; Symlinks weder ersetzen noch ihnen folgen.
- Dieselben Einstufungsregeln einhalten; die Versionsstufe nicht raten. Eine fehlende oder unklare Einstufung öffnet den Ausnahmeweg nicht.
- Nach dem Schreiben die Datei erneut lesen (oder `git diff` prüfen) und sicherstellen, dass nur der Versionswert geändert wurde. Melde die Änderung ausdrücklich als manuelle Änderung ohne Skriptbericht, mit Datei, alter und neuer Version, Einstufung, Begründung und Diff-Beleg.
- Ist eine sichere manuelle Änderung nicht möglich, ändere nichts und eskaliere an die zuständige Person beziehungsweise die Hauptsession.
