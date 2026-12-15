# Bewerbius – Installation und Betrieb (v0.6.0-rc.1)

Diese Anleitung beschreibt die lokale Windows-Komplettinstallation. Der Stand 0.6.0-rc.1 ergänzt die Lebenslaufoptimierung; die praktische Abnahme steht noch aus. Die vorhandene Serverinstallation mit eigenem n8n ist ein separater Betriebsweg; siehe [n8n-Setup](n8n-setup.md).

## Voraussetzungen

- Windows mit einer von Docker Desktop unterstützten Version, WSL 2, aktivierter Virtualisierung und Linux-Containern.
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) einschließlich Docker Compose; die [Lizenzbedingungen](https://docs.docker.com/subscription-billing/desktop-license/) beachten.
- Vollständige Projektdateien und Internetzugang für Docker-Images, Python-Abhängigkeiten und KI-Aufrufe.
- Für KI: eigener [OpenAI-API-Key](https://platform.openai.com/api-keys), API-Abrechnung und Zugriff auf GPT-6 Luna (`gpt-6-luna`), Responses API und Websuche. Ein ChatGPT-Abo allein genügt nicht.

Git ist nur für Git-basierte Installation und Updates nötig. Python, Node.js, Poppler und n8n werden für die Docker-Komplettinstallation nicht zusätzlich auf Windows installiert.

## 1. Start

Docker Desktop starten und die Datei **Start-Bewerbius.cmd** aus dem entpackten Projektordner öffnen. Alternativ im PowerShell-Terminal im Projektordner:

~~~powershell
.\Start-Bewerbius.cmd
~~~

Bei der ersten Ausführung erstellt der Starter die lokale Konfiguration .env.standalone, baut bzw. lädt die Images, startet beide Container und legt bei Bedarf einen lokalen n8n-Owner an. Anschließend kann die KI-Anbindung eingerichtet werden. Den OpenAI-Key verdeckt im Terminal eingeben. Ein erfolgreich eingerichteter Webhook wird nicht automatisch neu importiert.

Das Skript öffnet Bewerbius nach erfolgreicher Prüfung im Browser. Standard:

| Dienst | Lokale Adresse |
| --- | --- |
| Bewerbius | http://localhost:18084 |
| n8n | http://localhost:15679 |

Beide Ports sind ausschließlich an die Loopback-Adresse gebunden. Der Starter öffnet keine öffentlichen Ports. Bewerbius hat keine eigene Nutzeranmeldung: nicht per Portweiterleitung, Reverse Proxy oder öffentlichem Tunnel ins Internet stellen.

Der KI-Setup-Schritt kann übersprungen werden. Beim nächsten Start erneut bestätigen, sofern der Webhook noch fehlt. Der OpenAI-Modelltest prüft Modellzugriff, nicht Abrechnung, Websuche oder eine vollständige Bewerbung. Auch ein vorhandener authentifizierter Webhook beweist nicht, dass die hinterlegten API-Credentials noch funktionieren.

## 2. Erste Bewerbung

- Allgemeine Einführung lesen oder überspringen.
- Textbasierte PDF-Vorlage importieren; beim ersten Anschreiben erscheint die Editor-Führung. Unternehmen, Anschrift (oder das gemeinsame Empfängerfeld), Stellenbezeichnung, Anrede und Datum zuordnen. KI-Absätze freigeben, feste Inhalte sperren.
- Vorlage speichern und mit Testtexten das Layout prüfen.
- Unter Mein Profil ein gültiges Kompetenzprofil importieren und speichern.
- Unter Erstellen die Vorlage wählen, eine Stellenbeschreibung einfügen, optional Sprache und Hinweise einstellen, externer Verarbeitung zustimmen und das Anschreiben erstellen.
- Ergebnis, Anschrift, Quellen und E-Mail-Entwurf prüfen. PDF herunterladen; Versand erfolgt selbst.

## 3. Starten, stoppen und Diagnose

Die folgenden Befehle gelten ausschließlich für das neue Compose-Projekt bewerbius und seine Konfigurationsdatei. Im Projektordner ausführen:

~~~powershell
docker compose -p bewerbius --env-file .env.standalone -f compose.standalone.yml ps
docker compose -p bewerbius --env-file .env.standalone -f compose.standalone.yml logs --tail 100 pdf-engine
docker compose -p bewerbius --env-file .env.standalone -f compose.standalone.yml stop
~~~

Zum erneuten Start Start-Bewerbius.cmd öffnen. Stoppen löscht keine Daten. Nicht down -v, volume prune oder volume rm verwenden, wenn Vorlagen, Profile und Credentials erhalten bleiben sollen.

## 4. Updates

Vor einem Update die Daten sichern (siehe unten). Nur aus einer vertrauenswürdigen Quelle aktualisieren. Bei einer Git-Installation zunächst git status prüfen; lokale Änderungen nicht überschreiben. Nach dem Wechsel auf eine geprüfte Version den Starter erneut aufrufen. Bei einer Archivinstallation die bisherige .env.standalone sicher in den neuen Projektordner übernehmen.

Der Starter baut das Backend neu, aktualisiert aber **keinen bereits funktionierenden Workflow** automatisch. Ein Release, das einen neuen Workflow erfordert, benötigt eine ausdrücklich geplante Migration. Die mitgelieferten Bootstrap-Skripte nicht blind erneut ausführen, da sie die vorgesehenen Workflow- und Credential-IDs verwenden. Bestehende externe n8n-Installationen separat behandeln.

## 5. Daten und Sicherung

- .env.standalone enthält Webhook-Token, n8n-Verschlüsselungsschlüssel und lokale Einstellungen. Nicht weitergeben oder neu erzeugen, solange die zugehörigen Datenvolumes bestehen.
- bewerbius_templates enthält Vorlagen, Profile und hochgeladene Schriften.
- bewerbius_n8n_data enthält n8n-Datenbank, verschlüsselte Credentials und ggf. die lokale Owner-Wiederherstellungsdatei bewerbius-owner.json (Dateirechte 0600 im Container, nicht zusätzlich verschlüsselt). Das n8n-Owner-Passwort wird nicht automatisch angezeigt.
- Tutorial-Status und bestimmte UI-Einstellungen liegen im Browser-Speicher.
- Für eine konsistente Sicherung beide Container stoppen; beide Docker-Volumes sowie .env.standalone gemeinsam in einem geschützten Backup sichern. Die Wiederherstellung in einer getrennten Testinstallation prüfen, bevor man sich auf ein Backup verlässt. Das bloße Sichern der Projektdateien ist keine Datensicherung.
- Fertige Bewerbungen selbst herunterladen; eine dauerhafte Historie ist nicht Bestandteil dieser Version.

Für bestehende DEV-Installationen (bewerbius-dev) gelten andere Volumes und Ports. Nicht mit dem produktiven Compose-Projekt oder dessen .env vermischen.

## 6. Häufige Probleme

| Problem | Maßnahme |
| --- | --- |
| Docker fehlt oder Engine nicht erreichbar | Docker Desktop installieren bzw. starten; Linux-Container, WSL 2 und Docker-Kontext prüfen. |
| Port belegt | Andere lokale Anwendung identifizieren. Nicht unbekannte Container löschen. Bei Bedarf die Port-Einstellungen in .env.standalone bei gestoppter Installation ändern. |
| Fehlender oder ungültiger Schlüssel | Originale .env.standalone aus der Sicherung wiederherstellen. Keine neuen Schlüssel für vorhandene n8n-Daten erzeugen. |
| KI-Modelltest scheitert | API-Key, Modellberechtigungen, Internet und API-Abrechnung prüfen. Keine Schlüssel in Screenshots oder Support-Anfragen veröffentlichen. |
| Webhook fehlt | Starter erneut ausführen und KI-Einrichtung bestätigen. Bei unerwartetem Status die Ursache prüfen; kein automatischer Neuimport bei unklarer Antwort. |
| Pflichtfelder fehlen | Im Vorlageneditor dynamische Felder zuordnen und speichern. Info-Symbol neben Schnellzuordnung nutzen. |
| Schrift oder Layout passt nicht | Originalschrift bzw. zulässige statische TTF/OTF ergänzen; Bearbeitungsfläche und Testtexte prüfen. |
| PDF-Analyse scheitert | Textbasiertes PDF statt Scan verwenden. Bei lokaler Entwickler-Vorschau ohne Docker Poppler/pdftotext installieren. |
| Tutorial erneut ansehen | Allgemeines Info-Fenster bzw. Info-Symbol im Editor öffnen. |

Fehler-ID aus der Oberfläche bei Diagnose nutzen. Logs vor dem Teilen auf personenbezogene Daten und Zugangsdaten prüfen. Ein sauberer Setup-Test verwendet ausschließlich fiktive Bewerbungsdaten.

## 7. Andere Betriebssysteme

Die Windows-Komplettinstallation wurde im privaten Test erprobt. Linux/macOS sind technisch über Docker und bestehendes n8n möglich, aber ein gleichwertiger getesteter Komplettstarter wird in diesem Release nicht angeboten. Für vorhandene n8n-Instanzen gilt die separate Anleitung.

## Upgrade auf v0.6

Vor dem Update Daten und n8n-Workflow sichern. Bei Neuinstallationen richtet das Bootstrap beide Workflows ein. Bestehende Installationen behalten ihre Anschreiben-Credentials und Workflows; den separaten Lebenslauf-Workflow v1.1 gemäß [n8n-Setup](n8n-setup.md) importieren bzw. kontrolliert ersetzen. Nicht den gesamten Bootstrap erneut starten, nur um den Lebenslauf-Workflow zu ergänzen.
