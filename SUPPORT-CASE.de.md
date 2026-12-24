[English](SUPPORT-CASE.md) · **Deutsch** · [Zurück zum Lab](README.de.md)

# Dienst aktiv, Antwort falsch

**Entscheidung — Vorfall offen lassen und Freigabe zurückhalten.** Nach dem Neustart meldet systemd einen laufenden Prozess. Auf eine neue Anfrage kommt ein falscher Wert zurück. Wer der Antwort vertraut, könnte auf Basis veralteter Informationen handeln.

Der fiktive Supportfall nutzt den Echo-Dienst des Labs. Kundendaten und Produktivsysteme sind nicht beteiligt.

## Rückmeldung an den Kunden

> Der Dienst ist neu gestartet. Bei unserer letzten Prüfung lieferte er jedoch eine falsche Antwort. Wir halten die Freigabe zurück und prüfen, welche Anfragen betroffen sind. Wir melden uns nach dem erneuten Test und dem Abgleich mit dem Anwendungsteam. Ändern sich die Auswirkungen, informieren wir Sie früher.

## Entscheidung nachvollziehen

Die folgenden Befehle im Projektordner mit Python ab Version 3.10 ausführen. Dafür muss kein Dienst laufen.

~~~sh
python3 lab.py replay stale --lang de
python3 lab.py replay recover --lang de
python3 lab.py replay limit --lang de
~~~

Alle drei Tests sollten `PASS` melden. Das Lab hat dann das erwartete Muster erkannt. Für die Entscheidung zählt der Wert unter `verdict`. Jede Zeile beschreibt einen eigenen Fall.

| Beobachtung | Befund | Empfehlung für den Support |
| --- | --- | --- |
| [Prozess 1 antwortet korrekt, Prozess 2 läuft und antwortet falsch](examples/stale.json) | `stale` | Freigabe zurückhalten. Dem Anwendungsteam die fehlerhafte Prüfung und einen erfolgreichen Vergleich übergeben. |
| [Zwei unterschiedliche Prozesse liefern den erwarteten Wert](examples/recover.json) | `recovered` | Erholung am Messpunkt bestätigen. Den betroffenen Vorgang vor Abschluss erneut prüfen. |
| [Drei Starts gelingen, der vierte wird blockiert](examples/limit.json) | `limit` | Weitere Versuche stoppen. Den Plattformbetrieb mit dem Beleg für die Startsperre einschalten. |

## Übergabe und Grenzen

- **Belege sichern.** Zeitpunkt, Unit, Prozessgeneration, Soll- und Ist-Antwort sowie betroffenen Vorgang festhalten. Sensible Werte entfernen. Das Replay zeigt nur die vereinheitlichten Messwerte.
- **Bei fehlenden Belegen.** Bleibt die Prozessgeneration gleich oder fehlt eine Antwort, ist die Erholung unbestätigt. Den Fall offen lassen. Ein Exitcode allein belegt keine Startsperre. Das Ergebnis der Unit oder den passenden Journaleintrag prüfen.
- **Ursache und Restrisiko.** Im Versuch antwortet [der Testdienst](worker.py) absichtlich mit `old`, wenn eine Markierungsdatei existiert. Bei einer echten Störung bleiben Ursache und Zahl der betroffenen Anfragen nach einer einzelnen falschen Antwort offen. Die direkte Dienstantwort mit der Antwort über den Kundenzugang vergleichen. Eine erfolgreiche Stichprobe belegt keine lückenlose Verfügbarkeit.
