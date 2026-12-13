# Release-Abnahme v0.5.0

Kandidat: v0.5.0-rc.1. Main und Produktivsystem werden bis zur Abnahme nicht automatisch geändert. Die eigene Projektlizenz wurde als AGPL-3.0-only bestätigt; Drittanbieterpflichten bleiben zu prüfen.

## Bereits erprobt

- [x] Windows-Installation: Nutzer meldete erfolgreichen Start am 13.12.2026.
- [x] Editor-Vorschau auf Linux: Nutzer meldete erfolgreichen PDF-Import nach Poppler-Installation.
- [x] Simulierte Tests des allgemeinen Tutorials und des Editor-Tutorials erfolgreich.
- [x] Simulierte Owner-Setup-Prüfungen erfolgreich.
- [x] Installationsanleitung und vorläufige Lizenzbestandsaufnahme erstellt.

## Technische Abnahme

- [x] Gesamte Python-Test-Suite mit Poppler und Schriften bestanden (CI, Commit 67819f2).
- [x] n8n-Workflow-Tests mit simulierten Responses bestanden (CI, Commit 67819f2).
- [x] Owner- und UI-Test-Suites unter echtem Node.js bestanden (CI, Commit 67819f2).
- [x] Docker-Image und lokaler Smoke-Test erfolgreich (CI, Commit 67819f2); Windows-Build ebenfalls erfolgreich.
- [ ] Vollständige Testbewerbung auf der neuen Windows-Instanz mit fiktiven Daten: Recherche, Schreiben, PDF-Layout, Ergebnisbearbeitung, Download und E-Mail.
- [x] Windows-Update: vorhandenes Konto und authentifizierter Webhook bleiben erhalten (Nutzerprotokoll vom 13.12.2026); vollständiger Daten- und OpenAI-Funktionstest noch separat.
- [ ] Fehlendes Docker und absichtlich ungültiger API-Key: verständlicher Fehler, keine Schlüssel in Ausgabe oder Git.
- [ ] Browser: beide Tutorials, Skip, Replay, Scroll/Fokus und schmale Ansicht prüfen.
- [ ] Versionsanzeige, /health und Release-Tag stimmen überein.

## Öffentliche Freigabe

- [x] Eigene Projektlizenz AGPL-3.0-only bestätigt und hinterlegt.
- [ ] Offene Drittanbieterpflichten in [licensing.md](licensing.md) abgeschlossen.
- [ ] Sicherheitsprüfung der gepinnten Abhängigkeiten, insbesondere n8n und Docker-Basisimage.
- [ ] Repository-Historie, Assets und Beispieldaten auf Secrets, fremde Rechte und personenbezogene Inhalte geprüft.
- [ ] Version von 0.5.0-rc.1 auf 0.5.0 setzen; Tests erneut ausführen.
- [ ] Pull Request prüfen und in main mergen.
- [ ] Release-Tag v0.5.0 am tatsächlich getesteten Merge-Commit erstellen.
- [x] Öffentliche Repo-Sichtbarkeit auf Nutzerwunsch verifiziert.
- [ ] Regulären Release erst nach technischer und lizenzrechtlicher Abnahme veröffentlichen.

## Hinweis

Ein erfolgreicher Setup-Lauf belegt noch nicht jeden einzelnen Punkt. Keine manuellen End-to-End- oder Lizenzprüfungen als bestanden markieren, bevor sie tatsächlich erfolgt sind.
