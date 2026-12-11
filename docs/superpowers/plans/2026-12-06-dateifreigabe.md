# Dateifreigabe mit Zustimmung im Chat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Claude kann Dateien vom eigenen PC an Mail-Entwürfe hängen, auch vom Handy aus, wobei der Nutzer außerhalb freier Ordner jede Datei im Chat einmal freigeben muss.

**Architecture:** Die Cloud (Cloud Run) nimmt Aufträge an und reicht sie signiert an einen Dienst auf dem PC weiter, der selbst nachfragt (kein Zugang von außen). Der PC entscheidet allein, was er liest: Er prüft jede Datei gegen die Freigabe-Regeln, merkt sich offene Anfragen lokal und führt nur die Anfrage aus, die zu einer freigegebenen Nummer gehört. Die Cloud kennt weder Dateien noch Regeln, nur Nummern.

**Tech Stack:** Python 3 (Standardbibliothek plus `keyring`, wie bisher), `unittest` für Tests, Cloud Run (`server/app.py`), PC-Dienst (`plugins/mailmaster/auftrags_dienst.py`).

**Spec:** `docs/superpowers/specs/2026-12-04-dateifreigabe-design.md`

## Global Constraints

- Gesendet wird nur nach "absenden" im Chat. Diese Freigabe ändert daran nichts.
- Es entstehen nur Entwürfe, nie Versand.
- Der PC liest keine Dateiinhalte für die Suche, nur Dateinamen und Größen.
- Betriebsart und Ordnerliste stehen nur auf dem PC (`~/.config/mailmaster/freigabe.json`). Die Cloud darf sie nicht setzen.
- Jeder Auftrag und jede Rückmeldung ist HMAC-SHA256-signiert, Zeitfenster 120 Sekunden, Nonce einmal verwendbar.
- Dateigrenze: 20 MB je Datei (wie bisher).
- Offene Freigabe-Anfragen verfallen nach 10 Minuten.
- Pfade mit `pathlib` bauen, damit Windows später ohne Umbau läuft. Hier nur Linux getestet.

## Review Focus

1. **Symlink aus freiem Ordner nach außen** (`Downloads/x -> ~/.ssh/id_ed25519`): Die Prüfung muss den aufgelösten Pfad nehmen, sonst wird der Schlüssel gelesen. Erwartet: abgelehnt.
2. **Datei verschwindet oder wird ersetzt zwischen Anfrage und Freigabe:** Erwartet: Entwurf wird nicht angelegt, die Meldung nennt den Grund.
3. **Dateiname mit Leerzeichen, Umlauten, eckigen Klammern:** Erwartet: Suche und Anhang funktionieren ohne Sonderfall.
4. **Dieselbe Nummer zweimal bestätigt:** Erwartet: nur einmal ausgeführt, zweite Bestätigung wird abgewiesen.
5. **Datei über 20 MB oder Ordner mit sehr vielen Treffern:** Erwartet: klare Meldung, Suche bricht nach 50 Treffern ab.

## File Structure

- Create: `plugins/mailmaster/freigabe.py`: Regeln (Betriebsart, Sperrliste, Prüfung eines Pfads, Ordner laden und speichern). Eine Verantwortung: entscheiden, ob ein Pfad erlaubt ist.
- Create: `plugins/mailmaster/suche.py`: sucht Dateinamen in den erlaubten Wurzeln, filtert über `freigabe.py`.
- Create: `plugins/mailmaster/ausstehend.py`: offene Anfragen lokal speichern, abrufen, verbrauchen, verfallen lassen.
- Create: `plugins/mailmaster/protokoll.py`: schreibt jede Freigabe in `~/.local/share/mailmaster/freigaben.log` (eine JSON-Zeile je Vorgang).
- Modify: `plugins/mailmaster/auftrags_dienst.py`: neue Auftragstypen `suche`, `anhang_anfrage`, `bestaetigen`; Rückmeldungen mit Ergebnis.
- Modify: `plugins/mailmaster/server.py`: `create_draft` akzeptiert Anhänge über `freigabe.py`, nicht mehr nur über `_anhang_lesen`.
- Modify: `server/app.py`: neue Werkzeuge `datei_suchen`, `datei_anhaengen`, `freigabe_bestaetigen`, und Weiterleitung der Freigabe-Nummer an den PC.
- Create: `plugins/mailmaster/einrichten_freigabe.py`: fragt die Betriebsart ab und schreibt `freigabe.json`.
- Test: `plugins/mailmaster/tests/test_freigabe.py`, `test_suche.py`, `test_ausstehend.py`, `test_auftrag_flow.py`.

---

### Task 0: Stand sichern

**Files:** keine Codeänderung.

- [ ] **Step 1: Bestehende Tests des Branches laufen lassen**

Run: `cd ~/Downloads/mail-reader-marketplace && python3 -m unittest discover -s plugins/mailmaster/tests -p 'test_*.py' 2>/dev/null; echo ok`
Expected: Ausgabe endet mit `ok` (kein Test-Verzeichnis vorhanden ist ok, dann ist der Schritt nur Bestandsaufnahme).

- [ ] **Step 2: Festhalten, dass der Stand committet werden muss**

Die Fehlerbehebungen (Anhang-Prüfung, Rückmeldung) sind unter `fix/anhang-und-auftraege` nur lokal. Erst nach deinem Ja committen (Commit-Nachricht mit Co-Authored-By-Zeile).

---

### Task 1: Freigabe-Regeln (`freigabe.py`)

**Interfaces:**
- Produces: `BETRIEBSARTEN = ("sicher", "eigene", "ganzer_pc")`; `lade() -> dict` (Felder `modus`, `ordner`); `pruefe_pfad(pfad: str, regeln: dict) -> Pfad` (wirft `FreigabeFehler` mit deutschem Grund); `ist_gesperrt(pfad: Path) -> bool`; `class FreigabeFehler(ValueError)`.

- [ ] **Step 1: Failing tests** in `tests/test_freigabe.py`

```python
def test_symlink_nach_aussen_wird_abgelehnt(tmp_path):
    # Downloads/x zeigt auf ein Geheimnis außerhalb: aufgelöster Pfad zählt
    ...  # assert raises FreigabeFehler

def test_versteckter_ordner_gesperrt(tmp_path):
    assert ist_gesperrt(Path.home() / ".ssh" / "id_ed25519")

def test_sicher_erlaubt_nur_ordner_AMM_Freigabe(tmp_path):
    ...  # Datei in Dokumente/AMM-Freigabe ok, Dokumente/privat abgelehnt

def test_ganzer_pc_verlangt_zustimmung(tmp_path):
    ...  # Modus ganzer_pc -> Rückgabe Hinweis "zustimmung nötig", nicht Fehler
```

- [ ] **Step 2: Run, expect FAIL** (`python3 -m unittest plugins/mailmaster/tests/test_freigabe.py`)

- [ ] **Step 3: Implement** Sperrliste: jede Pfadkomponente mit `.` am Anfang; Namen `*.pem`, `*.key`, `id_*`, `*.kdbx`, `.env`, `*passwort*`, `*password*`; Pfade unter `~/.mozilla`, `~/.config/google-chrome`, `~/.config/chromium`, `~/.thunderbird`, `~/.local/share/keyrings`. Pfad immer mit `.resolve()` prüfen.

- [ ] **Step 4: Run, expect PASS**

- [ ] **Step 5: Commit** (nach Ja des Nutzers)

---

### Task 2: Suche (`suche.py`)

**Interfaces:**
- Consumes: `freigabe.ist_gesperrt`, `freigabe.lade`
- Produces: `suche(name_teil: str, regeln: dict, grenze: int = 50) -> list[dict]` mit Feldern `pfad`, `groesse`, `ordner_frei: bool`. Nur Namen, kein Inhalt.

- [ ] **Step 1: Failing test:** Datei `Rechnung Mai.pdf` im Downloads-Ordner wird gefunden (Teilstring, Groß-/Kleinschreibung egal). Gesperrte Treffer fehlen in der Liste. Bei 60 Treffern kommen genau 50 zurück.
- [ ] **Step 2: FAIL** · **Step 3: Implement** mit `os.scandir`, nicht `rglob` auf dem ganzen Home, um Symlinks nicht zu folgen (`follow_symlinks=False`). Wurzeln: Home (Modus `ganzer_pc`) oder die freien Ordner. · **Step 4: PASS** · **Step 5: Commit**

---

### Task 3: Ausstehende Anfragen (`ausstehend.py`)

**Interfaces:**
- Produces: `anlegen(pfad: Path, entwurf: dict) -> str` (gibt eine 6-stellige Nummer zurück, speichert Pfad und Entwurfsdaten lokal); `verbrauchen(nummer: str) -> dict | None` (liefert die Anfrage nur, wenn sie offen und nicht verfallen ist, und löscht sie sofort); `verfall(jetzt: float | None = None)`.
- Storage: `~/.local/share/mailmaster/ausstehend.json`, Dateirechte 0600.

- [ ] **Step 1: Failing tests:** Nummer wird genau einmal ausgegeben; zweites `verbrauchen` mit derselben Nummer liefert `None`; nach 10 Minuten liefert es `None`; falsche Nummer liefert `None`.
- [ ] **Step 2: FAIL** · **Step 3: Implement** (Zufallsnummer mit `secrets`, Vergleich mit `hmac.compare_digest`) · **Step 4: PASS** · **Step 5: Commit**

---

### Task 4: Protokoll (`protokoll.py`)

**Interfaces:**
- Produces: `schreibe(vorgang: str, pfad: str, empfaenger: str, ergebnis: str) -> None`. Eine JSON-Zeile mit Zeitstempel. Datei-Rechte 0600.

- [ ] **Step 1: Failing test:** Nach zwei Aufrufen stehen zwei gültige JSON-Zeilen in der Datei, Felder `zeit`, `vorgang`, `pfad`, `empfaenger`, `ergebnis`.
- [ ] **Step 2–5:** FAIL, implementieren, PASS, Commit

---

### Task 5: Auftrags-Dienst auf dem PC (`auftrags_dienst.py`)

**Consumes:** Tasks 1–4.

**Interfaces:**
- Produces: `fuehre_aus(auftrag)` erweitert um Typen:
  - `suche` → `suche.suche(...)`, Ergebnis als Liste; sofort zurückmelden.
  - `anhang_anfrage` → prüft Pfad über `freigabe.pruefe_pfad`. Erlaubt → Entwurf direkt anlegen. Nicht erlaubt im Modus `ganzer_pc` → `ausstehend.anlegen`, Rückmeldung enthält Nummer, Dateiname, Ordner, Größe, Empfänger, **keine** Nummer bei Sperrung (dann Fehler).
  - `bestaetigen` → `ausstehend.verbrauchen(nummer)`; wenn Anfrage vorhanden, Entwurf anlegen, Protokoll schreiben; sonst Fehler "Nummer unbekannt oder abgelaufen".
- Rückmeldung: bestehender Weg `melde(...)`, aber jetzt mit Feld `daten` (Liste oder Objekt) neben `ok`, `meldung`.

- [ ] **Step 1: Failing flow tests** in `test_auftrag_flow.py` (Nutzung der bestehenden Testattrappen wie in der Prüfung vom 04.12.):
  - Anfrage für Datei außerhalb → Rückmeldung mit Nummer, kein Entwurf.
  - `bestaetigen` mit Nummer → Entwurf angelegt, Protokoll eine Zeile.
  - `bestaetigen` zweimal → zweite Antwort "abgelaufen oder verbraucht".
  - Gesperrte Datei → Fehler, auch wenn Nummer stimmt.
- [ ] **Step 2: FAIL** · **Step 3: Implement** · **Step 4: PASS** · **Step 5: Commit**

---

### Task 6: Cloud-Werkzeuge (`server/app.py`)

**Consumes:** `auftrag_einreihen` (bestehend, nimmt jetzt beliebige Auftragsarten an), Rückmeldungsweg (bestehend).

**Interfaces:**
- Produces Werkzeuge:
  - `datei_suchen(account, name)` → Auftrag `suche`, gibt Trefferliste (Pfade) zurück.
  - `datei_anhaengen(account, subject, body, to, anhaenge)` → Auftrag `anhang_anfrage`. Gibt bei freier Datei den Entwurf zurück, sonst "Freigabe nötig: <Dateiname> aus <Ordner>, <Größe>, Empfänger <to>. Schreib 'freigeben <Nummer>'".
  - `freigabe_bestaetigen(nummer)` → Auftrag `bestaetigen`, nur mit der Nummer, keine Datei, kein Empfänger.
- Die Cloud bewahrt keine Dateinamen über die Anfrage hinaus; sie reicht Antworten nur durch.

- [ ] **Step 1: Failing test** in `test_werkzeuge.py`: `freigabe_bestaetigen` mit ungültiger Nummer (z. B. 'abc', 9 Zeichen) wird abgewiesen, bevor ein Auftrag entsteht.
- [ ] **Step 2–5:** FAIL, implementieren, PASS, Commit

---

### Task 7: Einrichtung der Betriebsart (`einrichten_freigabe.py`)

**Interfaces:**
- Produces: `main()` fragt 1) Sicher 2) Eigene Ordner 3) Ganzer PC; schreibt `~/.config/mailmaster/freigabe.json` (0600); legt bei "Sicher" den Ordner `~/Dokumente/AMM-Freigabe` an, falls er fehlt.

- [ ] **Step 1: Test:** Eingabe `3` schreibt `modus: ganzer_pc`; Eingabe ungültig fragt erneut.
- [ ] **Step 2–5:** FAIL, implementieren, PASS, Commit

---

### Task 8: Handprüfung und Doku

- [ ] **Step 1:** Auf dem W520 mit echtem Konto einen Entwurf mit einer Testdatei in `AMM-Freigabe` anlegen; dann eine Datei außerhalb (Modus `ganzer_pc`), Nummer im Chat bestätigen. Ergebnis je Schritt notieren.
- [ ] **Step 2:** README und Einrichtungsseite um die drei Betriebsarten und die Sperrliste ergänzen.
- [ ] **Step 3:** Commit, nach Ja des Nutzers.

---

## Self-Review (Ergebnis)

- **Spec-Abdeckung:** Betriebsarten (Task 7), Ablauf mit Nummer (Tasks 3, 5, 6), Sperrliste (Task 1), zehn Minuten (Task 3), Protokoll (Task 4), Nur-Entwurf (Task 5, Bestätigung ruft nie Versand auf), bekannte Schwäche (in Spec, keine Aufgabe nötig).
- **Typkonsistenz:** `pruefe_pfad`, `verbrauchen`, `anlegen`, `suche` und die Auftragsnamen (`suche`, `anhang_anfrage`, `bestaetigen`) sind in allen Aufgaben gleich geschrieben.
- **Platzhalter:** Die Testkörper in Task 1 sind nur angedeutet. Der Ausführende schreibt sie anhand der Interfaces aus.
