# Lizenzprüfung – Stand 13. Dezember 2026

**Status: AGPL-3.0-only für den eigenen Quellcode beschlossen und hinterlegt.** Der Rechteinhaber hat am 13. Dezember 2026 zugestimmt. Das Repository ist öffentlich. Dieses Dokument ist eine technische Lizenzbestandsaufnahme, keine rechtsverbindliche Freigabe für Drittkomponenten oder eine gemeinsame Distribution.

Copyright © 2026 Daniel Podjapolski (aza486), soweit eigene Rechte vorliegen.

## Wesentliche Komponenten

| Komponente | Lizenz / zu prüfende Bedingungen | Einordnung |
| --- | --- | --- |
| PyMuPDF 1.26.7 / MuPDF | GNU AGPL v3 oder kommerzielle Artifex-Lizenz | Direkt in Python importiert; maßgebliches Copyleft-Risiko für Bewerbius selbst. |
| Poppler | GPL-Lizenzbedingungen, abhängig von Paket/Komponente | Separates Programm pdftotext; Paketlizenz, Quellen- und Weitergabepflichten bei Image-Verteilung prüfen. |
| n8n 2.25.7 | Sustainable Use License / separate Enterprise-Bedingungen | Offizielles unverändertes Image in eigenem Container; nicht unter der Bewerbius-Lizenz weiterlizenzieren. |
| FastAPI, Pydantic, Uvicorn, fonttools | Üblicherweise MIT, MIT, BSD-3-Clause, MIT | Tatsächliche Lizenztexte der installierten Versionen und transitiven Abhängigkeiten inventarisieren. |
| Python und Debian-Basisimage | PSF bzw. paketabhängige Lizenzen | Basisimage und apt-Abhängigkeiten separat erfassen. |
| Liberation, DejaVu, Noto, Lato, Carlito, Caladea | Je nach Familie und Paket, u. a. OFL und weitere Font-Lizenzen | Originale Hinweise und Rechte zur Einbettung/Verteilung beachten; nicht pauschal alle als OFL bezeichnen. |
| Docker Desktop | Docker Subscription Service Agreement | Wird vom Nutzer installiert; eigene Nutzungsvoraussetzungen. |
| OpenAI API | Vertragsbedingungen des API-Anbieters | Nutzer verwendet eigenen Key; keine API-Kostenübernahme durch Bewerbius. |

## Empfohlener Weg für das Portfolio-Projekt

Bewerbius als kostenloses, lokal selbst gehostetes Projekt mit offenem Quellcode veröffentlichen. Wegen der direkten PyMuPDF-Integration ist AGPL-3.0 als Lizenz für den eigenen, entsprechend berechtigten Projektcode die naheliegende Option. Alternativ eine kommerzielle Artifex-Lizenz erwerben oder die PDF-Engine auf eine rechtlich geeignete Alternative umstellen. MIT oder ein bloßer Copyright-Hinweis allein lösen das AGPL-Thema nicht.

Die Projektlizenz ist entschieden; Rechte an allen eigenen bzw. beigesteuerten Dateien und Assets sind weiterhin zu prüfen. AGPL erlaubt auch kommerzielle Nutzung unter ihren Bedingungen; sie ist keine nichtkommerzielle Lizenz. Die n8n-Bedingungen gelten unabhängig davon. Die konkrete Abgrenzung der getrennten Komponenten und Pflichten für eine gemeinsame Distribution muss geprüft werden.

## n8n

Die Sustainable Use License gestattet grundsätzlich interne geschäftliche, persönliche und nichtkommerzielle Nutzung. Eine Weitergabe von n8n ist auf kostenlose nichtkommerzielle Zwecke beschränkt; bestehende Lizenz- und Urheberrechtshinweise müssen erhalten bleiben. Das aktuelle Compose-Setup lässt den jeweiligen Nutzer das offizielle Image selbst beziehen und lokal mit eigenen Credentials betreiben. Bewerbius enthält keine modifizierte n8n-Software und soll nicht als gehosteter n8n-Dienst verkauft werden.

Diese Architektur ist nicht automatisch eine verbindliche Freigabe durch n8n. Vor Veröffentlichung das konkrete nichtkommerzielle lokale Angebot, die automatisierte Einrichtung und die Nutzung eigener Nutzer-Keys anhand der Bedingungen der gepinnten Version prüfen; bei Zweifeln schriftliche Bestätigung von n8n einholen. Ein kommerzielles Angebot, Hosting für Dritte, White-Label oder weitere Einbettung separat klären. Keine n8n-Enterprise-Funktionen freischalten oder neu lizenzieren.

## Vor öffentlicher Freigabe

- [ ] Rechte an Bewerbius-Quellcode, Logos, Screenshots, Beispieldokumenten und sonstigen Assets bestätigen.
- [x] Eigene Projektlizenz AGPL-3.0-only gewählt; vollständigen Lizenztext und Copyright-Hinweis in README hinzugefügt.
- [ ] AGPL-Pflichten (einschließlich korrespondierendem Quellcode bei Weitergabe und ggf. Netzwerkangebot) erfüllen oder kommerzielle Lizenz sichern.
- [ ] n8n-Nutzung und getrennte Distribution verbindlich bewerten.
- [ ] Exakte Abhängigkeiten, transitive Pakete und Lizenzen der tatsächlich gebauten Images inventarisieren, ggf. SBOM erstellen.
- [ ] Drittanbieter-Hinweise und erforderliche Lizenztexte/Quellcode-Angebote gemäß den jeweiligen Bedingungen bereitstellen, besonders falls fertige Images verteilt werden.
- [ ] Sicherheitsprüfung, Secrets-/Git-Historienprüfung und Screenshot-/Datenschutzprüfung durchführen.
- [ ] Öffentliche Repository-Sichtbarkeit auf ausdrücklichen Nutzerwunsch beibehalten; offene Drittanbieterpflichten vor regulärer Distribution oder Veröffentlichung fertiger Images klären.

Die eigene Projektlizenz ist in LICENSE festgelegt. Keine fertigen Containerimages veröffentlichen, bis die dafür erforderlichen Prüfungen abgeschlossen sind.

## Primärquellen

- [PyMuPDF: Lizenz und Produktinformationen](https://pymupdf.readthedocs.io/en/latest/about.html)
- [Artifex: Lizenzmodelle](https://artifex.com/licensing/)
- [GNU AGPL v3](https://www.gnu.org/licenses/agpl-3.0.html)
- [n8n: Lizenztext](https://github.com/n8n-io/n8n/blob/master/LICENSE.md) (für die konkrete Image-Version abgleichen)
- [n8n: Lizenz-FAQ](https://support.n8n.io/article/can-i-use-your-license-for-my-use-case)
- [Docker Desktop: Lizenz](https://docs.docker.com/subscription-billing/desktop-license/)
- [Debian: Poppler-Paket und Copyright-Datei](https://packages.debian.org/trixie/poppler-utils)

Die Liste ist kein vollständiges Lizenzinventar. Debian-Paketlizenzen sind im installierten Image insbesondere unter /usr/share/doc/<Paket>/copyright zu prüfen. Die gepinnten Python-Pakete und das Basisimage einschließlich transitiver Abhängigkeiten sind zusätzlich zu erfassen.
