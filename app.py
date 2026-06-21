import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from werkzeug.utils import secure_filename
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from io import BytesIO
import config

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = config.MAX_CONTENT_LENGTH

os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(config.DB_DIR, exist_ok=True)

# directory to store generated chart images served as static files
STATIC_ANALYSIS_DIR = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'static', 'analysis')
os.makedirs(STATIC_ANALYSIS_DIR, exist_ok=True)


def create_chart_figure(df, chart_type):
    numeric = df.select_dtypes(include='number')
    categorical = df.select_dtypes(include=['object', 'category', 'bool'])
    fig, ax = plt.subplots(figsize=(8, 5), tight_layout=True)

    try:
        if chart_type == 'histogram' and not numeric.empty:
            column = numeric.columns[0]
            ax.hist(df[column].dropna(), bins=15, color='#4D79FF', edgecolor='white')
            ax.set_title(f'Histogram: {column}')
            ax.set_xlabel(column)
            ax.set_ylabel('Frequency')

        elif chart_type == 'bar':
            if not categorical.empty:
                column = categorical.columns[0]
                counts = df[column].fillna('Missing').value_counts().head(12)
                ax.bar(counts.index.astype(str), counts.values, color='#FF7A45')
                ax.set_title(f'Bar chart: {column}')
                ax.set_ylabel('Count')
                plt.xticks(rotation=45, ha='right')
            elif not numeric.empty:
                column = numeric.columns[0]
                counts = df[column].dropna().value_counts().head(12)
                ax.bar(counts.index.astype(str), counts.values, color='#FF7A45')
                ax.set_title(f'Bar chart (value counts): {column}')
                plt.xticks(rotation=45, ha='right')
            else:
                ax.text(0.5, 0.5, 'No data for bar chart', ha='center', va='center')

        elif chart_type == 'pie':
            if not categorical.empty:
                column = categorical.columns[0]
                counts = df[column].fillna('Missing').value_counts().head(8)
                ax.pie(counts.values, labels=counts.index.astype(str), autopct='%1.1f%%', startangle=140)
                ax.set_title(f'Pie chart: {column}')
            else:
                ax.text(0.5, 0.5, 'No categorical data for pie chart', ha='center', va='center')

        elif chart_type == 'line':
            if not numeric.empty:
                column = numeric.columns[0]
                ax.plot(df[column].dropna().values, color='#4D79FF')
                ax.set_title(f'Line chart: {column}')
                ax.set_xlabel('Index')
                ax.set_ylabel(column)
            else:
                ax.text(0.5, 0.5, 'No numeric data for line chart', ha='center', va='center')

        elif chart_type == 'scatter' and len(numeric.columns) >= 2:
            x_col, y_col = numeric.columns[:2]
            ax.scatter(df[x_col].dropna(), df[y_col].dropna(), color='#32C48D', alpha=0.7)
            ax.set_title(f'Scatter: {x_col} vs {y_col}')
            ax.set_xlabel(x_col)
            ax.set_ylabel(y_col)

        else:
            ax.text(0.5, 0.5, 'No chart available', ha='center', va='center', fontsize=14)
            ax.axis('off')

    except Exception:
        ax.text(0.5, 0.5, 'Error generating chart', ha='center', va='center')

    return fig


@app.route('/chart/<int:file_id>/<chart_type>')
def chart(file_id, chart_type):
    conn = get_db_connection()
    upload_record = conn.execute('SELECT * FROM uploads WHERE id = ?', (file_id,)).fetchone()
    conn.close()

    if upload_record is None:
        return 'Not found', 404

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], upload_record['filename'])
    df = load_dataframe(filepath)
    fig = create_chart_figure(df, chart_type)

    safe_name = f"{file_id}_{chart_type}.png"
    save_path = os.path.join(STATIC_ANALYSIS_DIR, safe_name)
    try:
        fig.savefig(save_path, format='png', bbox_inches='tight')
    except Exception:
        image = BytesIO()
        fig.savefig(image, format='png', bbox_inches='tight')
        plt.close(fig)
        image.seek(0)
        return send_file(image, mimetype='image/png')

    plt.close(fig)
    return redirect(url_for('static', filename=f'analysis/{safe_name}'))


def get_db_connection():
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            original_name TEXT NOT NULL,
            upload_time TEXT NOT NULL,
            rows INTEGER NOT NULL,
            columns INTEGER NOT NULL
        )
        '''
    )
    conn.commit()
    conn.close()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in config.ALLOWED_EXTENSIONS


def load_dataframe(filepath):
    return pd.read_csv(filepath)


def compute_metrics(df):
    numeric = df.select_dtypes(include='number')
    metrics = []
    for column in numeric.columns:
        values = numeric[column].dropna()
        metrics.append({
            'column': column,
            'mean': float(values.mean()) if not values.empty else None,
            'median': float(values.median()) if not values.empty else None,
            'min': float(values.min()) if not values.empty else None,
            'max': float(values.max()) if not values.empty else None,
        })
    return metrics


def build_summary(df):
    summary = df.describe(include='all').transpose().fillna('')
    summary_rows = []
    for index, row in summary.iterrows():
        row_data = {'column': index}
        for label in summary.columns:
            row_data[label] = row[label]
        summary_rows.append(row_data)
    missing = df.isna().sum().reset_index()
    missing.columns = ['column', 'missing']
    missing = missing.to_dict(orient='records')
    top_categories = []
    for column in df.select_dtypes(include=['object', 'category', 'bool']).columns:
        counts = df[column].value_counts(dropna=False).head(5).reset_index()
        counts.columns = ['value', 'count']
        top_categories.append({'column': column, 'values': counts.to_dict(orient='records')})
    return summary_rows, missing, top_categories


@app.route('/')
def index():
    conn = get_db_connection()
    uploads = conn.execute('SELECT * FROM uploads ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('index.html', uploads=uploads)


@app.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        flash('No file part in the request', 'danger')
        return redirect(url_for('index'))

    file = request.files['file']
    if file.filename == '':
        flash('No selected file', 'warning')
        return redirect(url_for('index'))

    if not file or not allowed_file(file.filename):
        flash('Only CSV files are allowed', 'warning')
        return redirect(url_for('index'))

    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    saved_filename = f'{timestamp}_{filename}'
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], saved_filename)
    file.save(filepath)

    try:
        df = load_dataframe(filepath)
        rows, cols = df.shape
        metrics = compute_metrics(df)
    except Exception as ex:
        os.remove(filepath)
        flash(f'Failed to parse CSV: {ex}', 'danger')
        return redirect(url_for('index'))

    conn = get_db_connection()
    cursor = conn.execute(
        'INSERT INTO uploads (filename, original_name, upload_time, rows, columns) VALUES (?, ?, ?, ?, ?)',
        (saved_filename, filename, datetime.now().isoformat(timespec='seconds'), rows, cols)
    )
    conn.commit()
    file_id = cursor.lastrowid
    conn.close()

    flash('CSV uploaded successfully', 'success')
    return redirect(url_for('dashboard', file_id=file_id))


@app.route('/api/upload', methods=['POST'])
def api_upload():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part in the request'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if not file or not allowed_file(file.filename):
        return jsonify({'error': 'Only CSV files are allowed'}), 400

    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    saved_filename = f'{timestamp}_{filename}'
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], saved_filename)
    file.save(filepath)

    try:
        df = load_dataframe(filepath)
        rows, cols = df.shape
        metrics = compute_metrics(df)
    except Exception as ex:
        os.remove(filepath)
        return jsonify({'error': f'Failed to parse CSV: {ex}'}), 400

    conn = get_db_connection()
    cursor = conn.execute(
        'INSERT INTO uploads (filename, original_name, upload_time, rows, columns) VALUES (?, ?, ?, ?, ?)',
        (saved_filename, filename, datetime.now().isoformat(timespec='seconds'), rows, cols)
    )
    conn.commit()
    file_id = cursor.lastrowid
    conn.close()

    return jsonify({
        'id': file_id,
        'original_name': filename,
        'upload_time': datetime.now().isoformat(timespec='seconds'),
        'rows': rows,
        'columns': cols,
        'metrics': metrics,
    }), 201


@app.route('/dashboard/<int:file_id>')
def dashboard(file_id):
    conn = get_db_connection()
    upload_record = conn.execute('SELECT * FROM uploads WHERE id = ?', (file_id,)).fetchone()
    conn.close()

    if upload_record is None:
        flash('Upload not found', 'danger')
        return redirect(url_for('index'))

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], upload_record['filename'])
    try:
        df = load_dataframe(filepath)
    except Exception as ex:
        flash(f'Unable to load uploaded file: {ex}', 'danger')
        return redirect(url_for('index'))

    summary_rows, missing, top_categories = build_summary(df)
    metrics = compute_metrics(df)
    preview_rows = df.head(10).to_dict(orient='records')
    columns = df.columns.tolist()

    return render_template(
        'dashboard.html',
        upload=upload_record,
        columns=columns,
        preview_rows=preview_rows,
        summary_rows=summary_rows,
        missing=missing,
        top_categories=top_categories,
        metrics=metrics,
    )


@app.route('/download/<int:file_id>')
def download(file_id):
    conn = get_db_connection()
    upload_record = conn.execute('SELECT * FROM uploads WHERE id = ?', (file_id,)).fetchone()
    conn.close()

    if upload_record is None:
        flash('File not found', 'danger')
        return redirect(url_for('index'))

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], upload_record['filename'])
    return send_file(filepath, as_attachment=True, download_name=upload_record['original_name'])


if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
