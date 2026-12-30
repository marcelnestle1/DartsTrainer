# DartsTrainer

Eine Desktop-Anwendung auf Basis von Python und Tkinter zur Erfassung und statistischen Auswertung von Darts-Würfen.

## Projektstruktur

```text
DartsTrainer/
├── main.py                     # Startpunkt der Anwendung
├── pyproject.toml              # Projektmetadaten
├── src/
│   └── darts_trainer/
│       ├── __init__.py
│       ├── app.py              # Initialisierung & Start der Anwendung
│       ├── models/             # Datenmodelle (Würfe, Aufnahmen, Sessions)
│       ├── stats/              # Statistik-Berechnungen
│       ├── storage/            # Datenspeicherung (z. B. JSON / SQLite)
│       └── ui/                 # Tkinter-Oberfläche (Hauptfenster, Views)
└── tests/                      # Automatisierte Tests (unittest)
```

## Starten

```bash
python3 main.py
```

## Tests ausführen

```bash
python3 -m unittest discover -s tests -v
```
