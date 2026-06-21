# Data Analysis Website

A complete Python Flask data analysis website with CSV upload, SQLite storage, Pandas analysis, and Matplotlib chart generation.

## Features

- Upload CSV files
- Store file metadata in SQLite
- Analyze uploaded data with Pandas
- Display summary statistics, missing values, and preview rows
- Generate charts using Matplotlib
- Responsive dashboard with HTML, CSS, and JavaScript

## Setup

1. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Run the app:
   ```powershell
   python app.py
   ```
4. Open http://127.0.0.1:5000 in your browser.

## Project structure

- `app.py` — Flask application and data analysis logic
- `templates/` — HTML pages
- `static/css/` — styling
- `static/js/` — dashboard interactions
- `uploads/` — uploaded CSV files
- `analysis/` — SQLite database and chart output storage
