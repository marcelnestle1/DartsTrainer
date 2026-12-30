# DartsTrainer

A desktop application built with Python and Tkinter (dark theme) for tracking and analyzing darts throws and statistics. No external runtime dependencies are required—it uses the Python standard library (`tkinter`, `sqlite3`, `unittest`).

## Project Structure

```text
DartsTrainer/
├── main.py                     # Application entry point
├── pyproject.toml              # Project metadata
├── data/
│   └── darts_trainer.db        # Local SQLite database (created automatically)
├── src/
│   └── darts_trainer/
│       ├── __init__.py
│       ├── app.py              # Application bootstrap & wiring
│       ├── models/             # Data models (throws, visits, sessions)
│       ├── stats/              # Score and spatial throw statistics
│       ├── storage/            # SQLite persistence repository
│       └── ui/                 # Tkinter UI (theme, tabs, keypad, charts, dartboard)
└── tests/                      # Automated tests (unittest)
```

## Requirements

* Python 3.11+
* Tkinter (included with most Python installations; on Debian/Ubuntu install `python3-tk` if missing)

## Getting Started

Run the application from the repository root:

```bash
python3 main.py
```

## How to Use

### 1. Free Practice & X01 Practice
Both tabs share the same session workflow. In **X01 Practice**, you can additionally choose a game mode (`101`, `201`, `301`, `501`) and toggle **Double-In** / **Double-Out**.

1. Enter a session **Name** and **Date** (`DD.MM.YYYY`).
2. Click **Start Session** to enable input.
3. Record visits in either of two ways:
   * **Individual darts:** Type up to 3 throws separated by commas or spaces (e.g. `20, d20, t20` or `20 d20 t20`) and press `Enter` or click **Add**—or click segments directly on the **Dart Keypad** (Single, Double, Triple, Bull `25`, Bullseye `DB`, Miss `0`).
   * **3-dart total:** Type a total visit score (`0–180`) and press `Enter` or click **Add**.
4. Use **⌫ Last Dart** on the keypad to remove the last entered dart, or **Undo Last Visit** to remove the most recent visit.
5. Monitor live metrics (**Darts (Visits)**, **1-Dart Average**, **3-Dart Average**, **Highest Visit**, **Total Score**), the **Visit Score Histogram**, and the **Last 10 Visits** chart.
6. Click **Save Session** to store the session in the local SQLite database.

### 2. Throw Analysis
Track exact dart positions on a scaled WDF/PDC dartboard and analyze your grouping.

1. Enter a **Name** and **Date**, select a **Target** field, and click **Start Session**.
2. Click directly on the dartboard to record hits. Hovering shows the segment and coordinates.
3. Review live spatial metrics (**Darts / Score**, **Hits S/D/T/B/M**, **1-Dart / 3-Dart Average**, **Centroid (x, y)**, **Mean Spread**, **Variance X / Y**, **Total Variance**, **Std. Dev.**, **Target Error**) alongside the **Hit Scatter & X/Y Probability Distribution** plot (including 1σ and 2σ ellipses).
4. Click **Undo Last Throw** if needed, then **Save Session** to persist your throws and coordinates.

### 3. History
* View all saved sessions with date, time, type, name, darts (visits), total score, and averages.
* Select a session to inspect its recorded visits in the lower table.
* Click **Refresh** to reload from the database, or **Delete Selected Session** to permanently remove an entry.

### 4. Statistics
* Placeholder tab reserved for future advanced analytics.

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```
