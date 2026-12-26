**[Demo öffnen](https://matesc4.github.io/github-showcase/projects/linux-service-reliability-lab/index.html?lang=de)** · [Kernlogik](lab.py) · [Tests](test_lab.py) · **Deutsch** · [English](README.md)

# Linux Service Reliability Lab

*Eigenes Testprojekt · [Offline-Datei](index.html?lang=de) nach dem Herunterladen lokal öffnen.*

Ein Dienst startet nach einem Fehler neu und meldet `active`. Kann der Support den Vorfall schließen? Entscheidend ist, ob der neue Prozess eine **frische Anfrage korrekt beantwortet**. Dieses Lab prüft beides getrennt.

[**Live-Protokoll mit systemd**](evidence/live-stale.de.json) · `python3 lab.py live stale --lang de` · Prozess 1 antwortet korrekt. Nach dem Wechsel zu Prozess 2 kommt auf die neue Anfrage ein alter Wert zurück. Der Vorfall bleibt offen. Die Bereinigung wurde geprüft.

Bei leerer oder abgebrochener Antwort fehlt der Nachweis (`unknown`). Eine falsche Antwort (`wrong`) setzt eine vollständige, nicht leere Zeile voraus.

**[Supportfall · Dienst aktiv, Antwort falsch](SUPPORT-CASE.de.md)** — Kundeninformation, Freigabe und Übergabe.

Die [CI-Läufe](https://github.com/matesc4/linux-service-reliability-lab/actions/workflows/ci.yml) prüfen die Beispieldaten, die zweisprachige Kommandozeile und die Vorschau offline. Der echte systemd-Versuch läuft separat.

![Der erste Prozess antwortet korrekt. Nach Exit 23 läuft Prozess 2, liefert aber einen falschen Wert.](preview.de.svg)

## In einer Minute ausprobieren

Öffne `index.html` lokal. Die Demo zeigt **Falsche Antwort** bei **Neustart 1**. Prozess 2 läuft, antwortet aber mit `old`. Wähle zum Vergleich **Erholung** und dann **Neustart 1**. Hier gibt Prozess 2 den angefragten Wert korrekt zurück. Die Ansicht zeigt feste Beispieldaten und startet keine Dienste.

| Beispiel | Beobachtung | Empfehlung für den Support |
| --- | --- | --- |
| `recover` | Zwei unterschiedliche Prozesse, beide Antworten korrekt | Erholung am Messpunkt bestätigen und weitere Fehler beobachten |
| `stale` | Prozess 2 läuft, liefert aber einen alten Wert | Freigabe zurückhalten und Antwortpfad prüfen |
| `limit` | Drei Prozesse antworten, ein vierter Start wird blockiert | Wiederholungen stoppen und Fehlerursache klären |

## Lokal nachstellen

Python 3.10 oder neuer genügt. Keine Zusatzpakete. Alle Befehle im Projektordner ausführen. Unter Windows gegebenenfalls `python` statt `python3` verwenden.

~~~sh
python3 lab.py replay recover --lang de
python3 lab.py replay stale --lang de
python3 lab.py replay limit --lang de
python3 -B -m unittest discover -v
~~~

`replay` liest die [Beispiele](examples) und prüft die Messfolge. `--lang en` liefert die Zusammenfassung auf Englisch. Ein `PASS` bedeutet, dass der Test das erwartete Verhalten erkannt hat. Auch ein absichtlich fehlerhafter Dienst kann daher einen bestandenen Test ergeben. Der Zustand steht unter `verdict`. Exitcode 0 bedeutet erwartetes Ergebnis, 1 Abweichung und 2 ungültiger Aufruf oder unvollständiger Lauf.

## Echten systemd-Versuch ausführen

Nur in einer isolierten Linux-Testumgebung als normaler Benutzer mit aktivem systemd-Benutzermanager ausführen. Erforderlich sind `systemd-run`, `systemctl`, ein beschreibbares `/tmp` und bei Bedarf Zugriff auf das eigene Journal mit `journalctl`. Weder Root noch Paketinstallation sind nötig. Der Versuch verursacht absichtlich Fehler im Testdienst und hinterlässt entsprechende Einträge im Journal.

~~~sh
python3 lab.py live recover --lang de
python3 lab.py live stale --lang de
python3 lab.py live limit --lang de
~~~

1. [lab.py](lab.py) kopiert ausschließlich [worker.py](worker.py) in ein privates temporäres Verzeichnis und startet eine zufällig benannte transiente User-Unit. Der Testdienst verwendet einen lokalen Unix-Socket ohne Netzwerkport.
2. Vor und nach dem Testfehler vergleicht der Prüfer die Antwort auf eine zufällige Zeichenfolge. Er kontrolliert `InvocationID` vor und nach dem Aufruf sowie `NRestarts`. Die Ausgabe enthält nur fortlaufende Prozessnummern.
3. Der Worker beendet sich auf das Testsignal mit Code 23. `Restart=on-failure` bewirkt einen Neustart nach 500 ms. Im Fall `stale` antwortet der neue Worker absichtlich mit einem alten Wert.
4. Für `limit` sind drei Starts in 60 Sekunden erlaubt. Nach dem dritten Fehler bestätigt entweder `start-limit-hit` oder eine passende Meldung im Journal der Test-Unit die Sperre. Ein bloßer `exit-code` genügt nicht. Fehlt der Beleg, bricht der Versuch ab.
5. Die Bereinigung stoppt ausschließlich die erzeugte Unit, setzt bei Bedarf deren Fehlerstatus zurück und prüft, ob sie inaktiv oder entladen ist. Das temporäre Verzeichnis wird entfernt. Bei einem harten Abbruch kann die Bereinigung ausbleiben. Die Laufzeit je Prozess ist zusätzlich auf 30 Sekunden begrenzt.

## Messprotokoll und Grenzen

Die drei obigen Live-Fälle wurden mit Ubuntu unter WSL2, systemd 259 und Python 3.14.4 ausgeführt. Alle drei ergaben die erwarteten normalisierten Messfolgen. Im dritten Fall bestätigte das Journal die Startsperre. Die automatisierten Tests nutzen keinen laufenden Dienst. Sie prüfen unter anderem fehlende Antworten, identische Prozesskennungen in der normalisierten Folge, eine unvollständige Messreihe und eine unpassende Journalmeldung.

Die Stichproben belegen keine lückenlose Verfügbarkeit. Der Versuch untersucht einen künstlichen Echo-Dienst. Er bewertet weder Kundenumgebungen noch Hochverfügbarkeit oder eine konkrete Enterprise-Distribution.

## Ergänzende Arbeitsprobe

[Monitoring mit systemd, Prometheus und Grafana](https://github.com/matesc4/github-showcase/blob/main/operations/monitoring/README.de.md). Woran erkennt man den Unterschied zwischen einer fehlgeschlagenen Bereitschaftsprüfung und einer Messlücke? Das Beispiel spielt fünf synthetische Minuten durch.
