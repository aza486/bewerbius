# Bewerbius 0.4.0: n8n und OpenAI verbinden

## Voraussetzungen

- Bestehendes n8n, z. B. self-hosted 2.x; die Node-Typen entsprechen dem bisherigen Workflow. Noch kein Live-Import in n8n getestet.
- OpenAI-API-Projekt mit gültigem Key, Guthaben/Abrechnung, Zugriff auf `gpt-5-mini`, Responses API und `web_search`. ChatGPT-Abonnements enthalten keine API-Nutzung.
- Bewerbius auf einem vertrauenswürdigen Host mit lokalem Zugriff oder SSH-Tunnel. Keine öffentliche Freigabe: die UI und PDF-API haben noch keine Nutzer-Authentifizierung.

## 1. Server konfigurieren

Die URL und der Webhook-Token sind Serverkonfiguration, keine Browser-Einstellung. Kopiere `.env.example` nach `.env`, wenn noch keine `.env` existiert. Erzeuge einen Token mit `openssl rand -hex 32` und setze ihn in `BEWERBIUS_WEBHOOK_TOKEN`. Dateirechte auf 600 setzen. Den OpenAI-Key **nicht** in `.env`, Workflow-JSON oder Git eintragen.

```bash
cd /opt/application-generator
umask 077
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s/^BEWERBIUS_WEBHOOK_TOKEN=$/BEWERBIUS_WEBHOOK_TOKEN=$(openssl rand -hex 32)/" .env
fi
chmod 600 .env
```

Für ein vorhandenes n8n im gleichen Docker-Host: zuerst dessen Netzwerke prüfen:

```bash
docker inspect n8n --format '{{range $name,$net := .NetworkSettings.Networks}}{{println $name}}{{end}}'
```

Auf Raptor war `n8n_n8n_network` eingerichtet. Wenn dies noch zutrifft, ist die Beispielkonfiguration passend. Sonst `BEWERBIUS_N8N_NETWORK` und ggf. Hostnamen in `BEWERBIUS_N8N_URL` anpassen. `http://n8n:5678/webhook/bewerbius-v1` ist die interne Produktions-URL, nicht die Test-URL. Die optionale Compose-Datei verbindet nur den Bewerbius-Container mit einem existierenden Netzwerk; n8n wird nicht neu gestartet. Kopiere sie einmalig als lokales Override (bestehende Overrides nicht überschreiben):

```bash
if [ ! -f docker-compose.override.yml ]; then
  cp compose.n8n.yml docker-compose.override.yml
fi
docker compose up -d --build
```

Alternativ bei einem externen n8n eine erreichbare **HTTPS-Produktions-URL** setzen und ohne Netzwerk-Override starten. Keine Umleitungen: der Server folgt keinen Redirects, damit der Token nicht an andere Hosts gelangt. Auf dem Host bleibt Port 18084 an 127.0.0.1 gebunden. Auf einem fremden Host kein unverschlüsseltes HTTP verwenden.

## 2. Workflow importieren und Credentials wählen

1. In n8n `workflows/bewerbius-v1.json` importieren (Import from File). Alter Workflow bleibt unverändert. Der neue Workflow heißt **Bewerbius – Anschreiben & Layoutkorrektur v1**; sein Pfad `bewerbius-v1` ist unabhängig vom bisherigen Pfad.
2. In `Bewerbius Webhook` steht Authentication auf **Header Auth**. Ein neues Header-Auth-Credential erstellen: Name des HTTP-Headers `X-Bewerbius-Token`, Value der Wert von `BEWERBIUS_WEBHOOK_TOKEN` aus `.env`. Den Token nur lokal anzeigen/kopieren, nie in einen Chat oder Screenshot mit Credentials kopieren. Lokal anzeigen: `sed -n 's/^BEWERBIUS_WEBHOOK_TOKEN=//p' .env`.
3. Ein HTTP **Bearer Auth** Credential erstellen, z. B. `Bewerbius OpenAI`. Als Bearer Token den OpenAI-API-Key einfügen, ohne zusätzliches `Bearer `-Präfix. Existiert schon ein passendes Credential, kann dieses verwendet werden.
4. In allen fünf HTTP Request Nodes das gleiche Bearer-Credential auswählen:
   - `02 · Recherche-Agent + Websuche`
   - `02b · PLZ-Nachrecherche (Websuche)`
   - `OpenAI · Anschreiben schreiben und prüfen`
   - `OpenAI · Betroffenen Absatz kürzen`
   - `OpenAI · Inhalt unabhängig prüfen`
5. Speichern und aktivieren bzw. veröffentlichen. Die Produktions-URL muss mit `BEWERBIUS_N8N_URL` übereinstimmen. `webhook-test` funktioniert nur während einer manuellen Testausführung und wird vom Backend abgelehnt.
6. In den Workflow-Einstellungen prüfen, dass erfolgreiche/fehlgeschlagene/manuelle Ausführungsdaten und Fortschrittsdaten nicht dauerhaft gespeichert werden. Das Export-JSON setzt diese Werte bereits auf aus. Falls zur Fehlersuche vorübergehend aktiviert, enthalten Ausführungsdaten ggf. personenbezogene Angaben. Ausführungsdaten/Backups entsprechend behandeln. `store:false` in OpenAI-Aufrufen vermeidet die reguläre Speicherung von Responses zur späteren API-Abfrage, ist jedoch **keine** Garantie für vollständige Datenlöschung oder Zero Data Retention.

## 3. Prüfen

```bash
curl -fsS http://127.0.0.1:18084/health
curl -fsS http://127.0.0.1:18084/applications/status
python3 smoke_test.py
```

Erwartet: `{"ok":true,"version":"0.4.0","phase":4}` und `{"configured":true,"document_type":"cover_letter"}`. `configured` prüft nur die lokale Konfiguration, nicht n8n-Erreichbarkeit, Aktivierung oder API-Key. Der Smoke-Test benötigt keine OpenAI-Anfrage.

## 4. Erste echte Bewerbung

- Unter Vorlagen eine PDF importieren und als Anschreiben speichern. Mindestens einen KI-Abschnitt (Anpassung/Neugenerierung) oder ein dynamisches Feld freigeben. Originale Firmen-/Datums-/Anredefelder nicht vergessen. Feldwerte ersetzen den ganzen Bereich, nicht einzelne Wörter. Falls nötig die Bearbeitungsfläche erweitern (ohne andere Inhalte zu überdecken); der originale Textbereich ist zunächst eng begrenzt.
- Unter Mein Profil das eigene gültige JSON speichern. Für einen ersten Test dürfen fiktive Daten verwendet werden, aber bestehendes Profil vorher exportieren und später wiederherstellen.
- Unter Erstellen die Vorlage wählen, mindestens 80 Zeichen Stellenbeschreibung einfügen, optional URL, Firma, Ansprechperson und Hinweise angeben. Manuelle Stellenbezeichnung, Anrede und vollständige Anschrift haben Vorrang. Einverstanden mit externer Datenverarbeitung? Checkbox setzen und Anschreiben erstellen.
- PDF und erzeugte Texte prüfen; recherchierte Quellen sind Hinweise aus der KI-Recherche, keine unabhängige Verifizierung. Nicht automatisch versenden. Die fertige Datei wird im Browser zum Download gehalten, nicht dauerhaft als Bewerbungshistorie gespeichert.

## 5. Verhalten und Grenzen

Bewerbius sendet einen begrenzten Auftrag an n8n. Der Forschungsagent erhält Stellenangaben, aber kein separates Kompetenzprofil. Der Schreibagent erhält die Kompetenzdaten ohne das separate Objekt `personal_information` sowie die ausdrücklich freigegebenen KI-Originaltexte, Feldanweisungen und recherchierte Daten. Freitext kann dennoch personenbezogene Angaben enthalten. Manuelle und gesperrte Abschnitte werden nicht zur Textgenerierung geschickt. Name, Kontakt, Datum und Feldwerte werden lokal eingesetzt. Es gibt keine feste Absatzanzahl. Korrekte Rechtschreibung ist Bestandteil des Schreibprompts; noch keine unabhängige separate Korrekturrunde. Die Python-Engine prüft die tatsächliche Layoutpassung und fordert höchstens zwei gezielte Kürzungen für überlaufende KI-Blöcke pro Bewerbung an. Bei festen/manuellen Feldern wird niemals automatisch gekürzt. Fehlende Pflichtwerte blockieren die Ausgabe mit einem Feldhinweis; keine erfundene Anschrift. Bei API-/Layoutfehlern keine unvollständige PDF-Ausgabe.

Der Workflow verwendet `gpt-5-mini` als Ausgangspunkt aus dem alten Workflow. Modell in den Code-Nodes mit `apiBody.model` ändern, wenn die API-Kompatibilität geprüft wurde. Die Anzahl der API-Aufrufe liegt im vorgesehenen Pfad bei 2 bis 5 (Recherche, ggf. Adress-Nachrecherche, Schreiben, bis zu zwei Kürzungen). Jede Recherche kann intern mehrere Websuchen auslösen. API-Kosten variieren. Die App prüft die Struktur und den Layoutvertrag, nicht die Wahrheit jedes KI-generierten Satzes. Eigene Profilangaben und Ergebnis müssen kontrolliert werden.

Phase 4 unterstützt Anschreiben. Lebenslauf, visuelles Nachrücken, Änderungsverlauf, mehrere Profile, Nutzer-Authentifizierung und ein unabhängiger Korrektur-Agent sind noch nicht umgesetzt. Bei 401/403 n8n Header-Auth und OpenAI-Credentials prüfen; bei 404 Aktivierung und Produktions-URL; bei Timeout die n8n-Ausführung prüfen. Der Server wartet synchron pro Workflow-Aufruf maximal 600 Sekunden; keine automatischen Transport-Retries, um versehentliche doppelte API-Aufrufe zu vermeiden. Die lokale Web-App ist kein Multiuser-Produkt und das gemeinsame Docker-Netzwerk ist vertrauenswürdig zu halten.

## Update 0.4.1 / Workflow v1.1

Deaktiviere den bisherigen Bewerbius-Workflow, importiere die neue Datei und weise in der Webhook-Node Header Auth und in allen vier OpenAI-HTTP-Nodes das Bearer-Credential zu. Der Pfad bleibt `bewerbius-v1`. Nur einen Workflow mit diesem Produktionspfad aktivieren. Der alte persönliche Bewerbungsworkflow bleibt unverändert. Die API-Verträge zwischen Python und n8n sind unverändert; intern verwendet OpenAI nun Pflichtfelder für jede freigegebene Block-ID. Fehlerpfade liefern einen sicheren Schritt-Namen und bei Blockfehlern IDs zurück. n8n kann aufgrund behandelter Fehler eine Execution als erfolgreich anzeigen, obwohl der Webhook HTTP 502 zurückgibt; prüfe die Fehler-Route und die Antwort. Authentifizierungsfehler vor dem Webhook und Verbindungsfehler werden im Python-Service behandelt.

Bei Problemen `docker compose logs --since 15m pdf-engine | grep 'bewerbius trace='` nutzen. Fehler-ID aus der Oberfläche entspricht `trace`. Die Diagnose protokolliert Status, Schritte, Block-IDs und Laufzeit, keine Bewerbungsinhalte oder Tokens. Bestehende n8n-Execution-Speicherung ist davon unabhängig.

## Update 0.4.6 / Workflow v1.4

Alten Workflow deaktivieren, `workflows/bewerbius-v1.json` importieren, vorhandenes Header-Auth- und OpenAI-Bearer-Credential zuordnen und veröffentlichen. Die Webhook-URL bleibt unverändert. Der Reparaturzweig verarbeitet jetzt auch `underflow` (zu kurze Absätze). Die historischen Node-Namen bleiben für bestehende Verbindungen und Fehlerdiagnosen erhalten.

## Workflow v1.7 – inhaltliche Qualitätsprüfung

Alle OpenAI-Aufrufe nutzen GPT-5 mini mit niedrigem Reasoning-Aufwand. Die Modellreihe ist bereits als deprecated gelistet; vor dem Einsatz Modellzugriff im eigenen API-Projekt prüfen. KI-Neugenerierung übermittelt keine alten Absatztexte an OpenAI; KI-Anpassung erhält sie ausschließlich als Stilreferenz. Nach der initialen JSON-Validierung prüft ein separater OpenAI-Aufruf alle freigegebenen Absätze auf Stellenrelevanz und belegte Aussagen und korrigiert sie bei Bedarf. Bei fehlenden KI-Blöcken wird der Prüfschritt übersprungen. Die finale Validierung erzwingt weiterhin genau die freigegebenen IDs. Layoutkorrektur erhält vom aktualisierten Python-Backend den aktuellen Stellen- und Profilkontext. Die unabhängige Prüfung verursacht einen zusätzlichen API-Aufruf, ist keine Garantie für faktische Richtigkeit und ersetzt keine menschliche Prüfung. Für vorhandene n8n-Installationen: Workflow v1.7 importieren, bisherigen Workflow mit identischem Webhookpfad deaktivieren, Header-Auth und alle fünf Bearer-Auth-Nodes zuweisen, speichern und veröffentlichen. Backend ebenfalls aktualisieren.
