# Release-Abnahme v0.5.0

Version: v0.5.0 (funktionaler Beta-Meilenstein, vom Nutzer am 15.12.2026 bestätigt). Eine reguläre Veröffentlichung und ein Release-Tag bleiben separate Schritte. Die eigene Projektlizenz wurde als AGPL-3.0-only bestätigt; Drittanbieterpflichten bleiben zu prüfen.

## Bereits erprobt

- [x] Windows-Installation: Nutzer meldete erfolgreichen Start am 13.12.2026.
- [x] Editor-Vorschau auf Linux: Nutzer meldete erfolgreichen PDF-Import nach Poppler-Installation.
- [x] Simulierte Tests des allgemeinen Tutorials und des Editor-Tutorials erfolgreich.
- [x] Simulierte Owner-Setup-Prüfungen erfolgreich.
- [x] Installationsanleitung und vorläufige Lizenzbestandsaufnahme erstellt.

## Technische Abnahme

- [x] Isolierter Linux-End-to-End-Test mit GPT-6 Luna erfolgreich (Nutzerbestätigung vom 14.12.2026).
- [x] Produktive Dokumenterstellung mit GPT-6 Luna erfolgreich (Nutzerbestätigung vom 15.12.2026).
- [x] CI nach Modellwechsel erfolgreich (Commit 4f41692, Run 49258513305).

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
- [x] Versionsnummer im Quellcode, in der Oberfläche, in der Dokumentation und im Health-Test auf 0.5.0 setzen.
- [ ] CI für den neuen Versionsstand erfolgreich abschließen.
- [x] Onboarding und Modellwechsel in main integriert (PR #4 und #5).
- [ ] Versionsänderung in main integrieren und prüfen.
- [ ] Release-Tag v0.5.0 am tatsächlich getesteten Merge-Commit erstellen.
- [x] Öffentliche Repo-Sichtbarkeit auf Nutzerwunsch verifiziert.
- [ ] Regulären Release erst nach technischer und lizenzrechtlicher Abnahme veröffentlichen.

## Hinweis

Ein erfolgreicher Setup-Lauf belegt noch nicht jeden einzelnen Punkt. Keine manuellen End-to-End- oder Lizenzprüfungen als bestanden markieren, bevor sie tatsächlich erfolgt sind.
