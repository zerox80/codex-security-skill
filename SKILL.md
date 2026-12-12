---
name: repo-security-review
description: "Defensives Security-Code-Review des gesamten lokalen Git-Repositories mit Fokus auf P0/P1. Verwenden für repo-weite Prüfungen mit 15 seriellen Review-Agenten, deduplizierten Funden und je drei unabhängigen Validierungen. Ergebnisse liegen in .codex/security/ im jeweiligen Repo. Für reine Diff-Reviews ungeeignet."
---

# Security-Review des gesamten Repositories

Koordiniere genau **15 Review-Agenten**. Beauftrage danach für jeden eindeutigen P0/P1-Kandidaten **drei neue, voneinander unabhängige Agenten**. Zu jedem Zeitpunkt darf höchstens ein Unteragent arbeiten. Der Koordinator zählt nicht mit und wartet während jedes Auftrags. Für zwei eigenständige Funde sind das 21 abgeschlossene Aufträge.

## Umfang und Arbeitsstand

1. Ermittle das vom Nutzer gemeinte lokale Repository mit `git rev-parse --show-toplevel`. Bei fehlendem oder mehrdeutigem Ziel kläre das Repo. Lies einschlägige Projektvorgaben. Führe das Review lokal und lesend durch. Schreibe ausschließlich die Review-Artefakte im Repo-Stamm unter `.codex/security/`. Keine Änderungen an Code, Git-Index oder Ignore-Regeln.
2. Nutze das mit diesem Skill gelieferte [scripts/review.py](scripts/review.py) mit Python 3 und Git. Rufe es aus dem Zielrepo über seinen absoluten Skill-Pfad auf. In den Beispielen steht `$REVIEW` für diesen Pfad. Verwende keine gleichnamige Datei aus dem Zielrepo.
3. Starte mit `python3 -I "$REVIEW" init`. Bei bestehendem Lauf prüfe `status` und setze den passenden Lauf fort. Nutze für alle Aufrufe denselben Arbeitsbaum. Das Skript führt Buch über die Aufträge. **Du** startest und überwachst die realen Agenten.
4. Lies `.codex/security/laufend/inventar.json`. Erstelle einen Überblick über alle Komponenten, ihre Zuständigkeiten und die dokumentierten Schutzanforderungen. Das Inventar verteilt versionierte und neue, nicht ignorierte Dateien des Arbeitsbaums auf R01 bis R15. Auch unveränderte Dateien, versteckte Konfiguration, Tests und Dokumentation zählen. Eigene Review-Ausgaben bleiben außen vor.
5. Prüfe, ob die Abdeckung vollständig ist. Berücksichtige lokale Submodule und eingebettete Projekte über ihren Inventareintrag. Protokolliere fehlende Inhalte, z. B. bei Sparse-Checkout, nicht initialisierten Submodulen oder unlesbaren Dateien. Folge keinen Links aus dem Repo heraus. Weise generierte Dateien, Binärdaten und Fremdcode ausdrücklich als solche aus. Behaupte keine vollständige inhaltliche Prüfung ausgelassener Dateien.

## Serielle Ausführung

Für **jeden** Auftrag gilt dieselbe Reihenfolge.

1. Reserviere genau einen Auftrag mit `python3 -I "$REVIEW" claim`. Nur ein erfolgreiches `claim` erlaubt einen Start. Nutze den ausgegebenen Wert von `active` als Auftragskennung.
2. Starte genau einen **frischen** Unteragenten mit eigenem Kontext, etwa per `spawn_agent` mit `fork_turns="none"`. Gib Repo-Stamm, Stand, Auftrag und benötigte Belege direkt mit. Verlange nur lesenden Zugriff, keine weiteren Agenten, keine Netzwerkzugriffe, keine Ausführung von Projektcode und keine Einsicht in Review-Protokolle. Agenten antworten dem Koordinator. Nur der Koordinator schreibt Dateien. Gib keine Geheimnisse oder personenbezogenen Rohdaten weiter.
3. Warte auf den **endgültigen Abschluss**. Eine Zwischenmeldung oder ein Timeout genügt nicht. Starte währenddessen keinen anderen Auftrag. Schließe abgeschlossene Agenten, wenn die Umgebung das unterstützt. Übernimm erst dann das echte Ergebnis mit `done` und der tatsächlichen Agenten-ID. Verwende dieselbe ID nie zweimal.
4. Bei einer Unterbrechung zeigt `status` den reservierten Auftrag. Gleiche ihn mit der Agentenliste ab. Ist der Agent noch aktiv, warte weiter. Liegt sein Ergebnis vor, trage es nach. Nur wenn zweifelsfrei kein Agent mehr läuft und kein nutzbares Ergebnis vorliegt, gib denselben Auftrag mit `retry AUFTRAG` für einen neuen Versuch frei. Fehlendes Format bei vorhandenem Ergebnis korrigieren, ohne das Urteil zu ändern.
5. Sind echte Unteragenten, Zielzugriff oder sichere Fortsetzung nicht verfügbar, melde den konkreten Blocker, die erledigten Aufträge und den Pfad zum Zwischenstand. Erfinde keine Bewertungen, IDs oder abgeschlossenen Prüfungen. Verwende keine parallelen Agentengruppen.

## R01 bis R15

Jeder Reviewer prüft sein vollständiges Dateipaket im Zusammenhang mit dem übrigen Repo und zusätzlich den zugeordneten Schwerpunkt über alle relevanten Komponenten hinweg. Übergib ihm die Dateiliste aus dem Inventar. Bei leerem Paket bleibt der Schwerpunkt ein eigener Review-Auftrag. Fehlt der betreffende Bereich im Projekt, wähle eine weitere sinnvolle Gegenprüfung einer vorhandenen Schutzanforderung und dokumentiere die Zuordnung.

| Auftrag | Schwerpunkt |
| --- | --- |
| R01 | Architektur, dokumentierte Sicherheitsanforderungen und Zuständigkeiten |
| R02 | Identitäten und Anmeldung |
| R03 | Sitzungen und Abmeldung |
| R04 | Rollen und Berechtigungen |
| R05 | Trennung von Mandanten und Benutzerkonten |
| R06 | Datenklassifikation und Umgang mit sensiblen Daten |
| R07 | Datenintegrität, Transaktionen und Migrationen |
| R08 | Schlüsselverwaltung und Umgang mit Geheimnissen |
| R09 | Protokollierung, Fehlermeldungen und Datenschutz |
| R10 | Sichere Voreinstellungen und Umgebungskonfiguration |
| R11 | Dienstschnittstellen und vereinbarte Datenformate |
| R12 | Hintergrundaufträge und Integrationen |
| R13 | Abhängigkeiten, Lockdateien und bestehende Sicherheitshinweise |
| R14 | Build, CI/CD und Bereitstellungsrichtlinien |
| R15 | Sicherheitstests, Abdeckung und komponentenübergreifende Konsistenz |

Vergleiche implementierte Schutzmaßnahmen mit den geltenden Anforderungen, vorhandenen Tests und belegten Betriebsannahmen. Prüfe immer auch entlastende Kontrollen. Bleibe bei defensiver statischer Prüfung. Keine Angriffssimulation, Exploit-Entwicklung, Prüfung fremder Dienste oder Verwendung gefundener Zugangsdaten.

Wende die Prioritätsdefinition des Projekts an. Fehlt sie, steht **P0** für eine belegte kritische Auswirkung mit unmittelbarem Handlungsbedarf und **P1** für eine belegte schwerwiegende Auswirkung mit dringendem Korrekturbedarf. Melde nur konkrete, auf den vorliegenden Stand anwendbare Fälle mit nachvollziehbarem Beleg. Reine Vermutungen, allgemeine Härtungstipps, fehlende Tests allein und niedrigere Prioritäten gehören nicht in die Kandidatenliste.

Übernimm pro Reviewer genau ein JSON-Objekt über die Standardeingabe. `scope` beschreibt die tatsächlich geprüften Bereiche, `gaps` alle Auslassungen mit Grund. Bei null Kandidaten ist `items` leer. Das folgende Beispiel zeigt die Feldbelegung mit Platzhaltern.

```bash
python3 -I "$REVIEW" done R01 "$AGENT_ID" <<'JSON'
{
  "scope": "Geprüfte Dateigruppe und Querschnittsthema",
  "gaps": [],
  "items": [{
    "key": "komponente|schutzanforderung|gemeinsame-ursache",
    "title": "Konkrete Abweichung",
    "priority": "P1",
    "locations": ["pfad/datei:42"],
    "evidence": "Soll, beobachteter Ist-Zustand und Beleg",
    "impact": "Betroffene Daten oder Funktion und belegte Auswirkung",
    "fix": "Gezielte Korrektur an der Ursache",
    "test": "Defensiver Regressionstest mit erwartetem Ergebnis"
  }]
}
JSON
```

## Deduplizierung vor der Validierung

Vergleiche jeden Kandidaten vor `done` mit den bisherigen Einträgen in `laufend/review.json`. Nutze denselben stabilen Schlüssel, wenn dieselbe Ursache an derselben Kontrollstelle mit derselben Änderung behoben wird. Titel, Melder, Zeilennummern und mehrere betroffene Aufrufer begründen allein keinen neuen Fund. Getrennt zu korrigierende Ursachen behalten eigene Schlüssel.

Das Skript vereinigt bei gleichem Schlüssel Belege, Fundstellen und Quellen. Es übernimmt die höhere vorläufige Priorität und behält Titel, Auswirkung und Korrektur des ersten Eintrags. Prüfe nach R15 nochmals alle Kandidaten auf sinngleiche Beschreibungen. Führe verbliebene Duplikate mit `python3 -I "$REVIEW" merge "behalten" "entfernen"` zusammen, wobei beide Argumente die tatsächlichen Schlüssel sind. Behalte den präzisesten Eintrag. Versiegle erst danach die Liste mit `python3 -I "$REVIEW" seal`. Damit stehen die IDs F01, F02 usw. innerhalb dieses Laufs fest.

## Drei eigenständige Urteile pro Fund

Arbeite die von `claim` vorgegebene Folge vollständig ab. Auf F01-V1, F01-V2 und F01-V3 folgen F02-V1, F02-V2 und F02-V3 usw. Auch nach einer Ablehnung müssen alle drei Prüfungen stattfinden. Bei null Kandidaten geht es direkt zum Bericht.

Gib jedem Validator ausschließlich **einen** neutral formulierten Sachverhalt mit ID, allen zugehörigen Belegstellen, den geltenden Anforderungen und dem Bewertungsmaßstab. Verberge vorgeschlagene Priorität, Quellenagenten und vorherige Urteile. Jeder prüft den gesamten Fall einschließlich Auswirkung und Priorität selbst. V1 legt besonderen Wert auf die Belege im aktuellen Code, V2 auf Gegenbelege und vorhandene Schutzmaßnahmen, V3 auf die tatsächlichen Betriebsbedingungen und die Schwere der Folgen.

Erfasse nach jedem Abschluss ein Urteil. Erlaubt sind `P0`, `P1`, `nein` für widerlegt oder unterhalb P1 und `unklar` für fehlende Belege. Fordere eine knappe Begründung mit präziser Fundstelle.

```bash
python3 -I "$REVIEW" done F01-V1 "$AGENT_ID" <<'JSON'
{"vote":"P1","reason":"Eigenständige Begründung mit Datei und Zeile"}
JSON
```

## Abschluss

Erzeuge mit `python3 -I "$REVIEW" report` den Abschlussbericht. Drei P0-Stimmen ergeben P0. Drei Bestätigungen innerhalb P0/P1 mit mindestens einer P1-Stimme ergeben P1. Drei Ablehnungen verwerfen den Kandidaten. Alle übrigen Fälle bleiben offen. Nur bestätigte Fälle erscheinen einzeln im Bericht. Das lokale Protokoll bewahrt alle Urteile zur Nachprüfung auf.

Der Lauf wird unter `.codex/security/<UTC-Zeit>-<Kennung>/` mit `bericht.md`, `review.json` und `inventar.json` archiviert. Prüfe den Bericht auf doppelte Ursachen, Geheimnisse, Abdeckung und geänderten Arbeitsstand. Bei Widersprüchen kennzeichne die Einschränkung ausdrücklich. Nenne dem Nutzer Berichtspfad, Anzahl der abgeschlossenen Reviews und Einzelvalidierungen, P0/P1-Zahlen, offene Fälle und verbleibende Lücken. Ein leerer Bericht belegt nur, dass im geprüften Umfang kein P0/P1-Fund dreifach bestätigt wurde.
