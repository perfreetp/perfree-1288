import sqlite3
import os
from contextlib import contextmanager
from datetime import datetime, timedelta
import pandas as pd

DB_PATH = os.path.join(os.path.expanduser("~"), ".energy_inspector", "energy.db")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS buildings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                address TEXT,
                total_floors INTEGER,
                built_year INTEGER
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_number TEXT NOT NULL,
                building_name TEXT NOT NULL,
                floor INTEGER NOT NULL,
                area REAL,
                usage TEXT NOT NULL,
                capacity INTEGER,
                UNIQUE(room_number, building_name)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS electricity_prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                period TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                price_per_kwh REAL NOT NULL,
                season TEXT,
                UNIQUE(period, start_time, end_time, season)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS meter_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meter_id TEXT NOT NULL,
                room_number TEXT NOT NULL,
                building_name TEXT NOT NULL,
                reading_date TEXT NOT NULL,
                reading_time TEXT NOT NULL,
                reading_value REAL NOT NULL,
                consumption REAL,
                import_date TEXT NOT NULL,
                equipment_type TEXT,
                UNIQUE(meter_id, reading_date, reading_time)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS anomalies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meter_id TEXT NOT NULL,
                room_number TEXT NOT NULL,
                building_name TEXT NOT NULL,
                reading_date TEXT NOT NULL,
                reading_time TEXT NOT NULL,
                anomaly_type TEXT NOT NULL,
                description TEXT NOT NULL,
                severity TEXT NOT NULL,
                detected_at TEXT NOT NULL,
                reading_value REAL,
                expected_value REAL
            )
        """)
        conn.commit()


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def execute_query(query, params=None, fetch=True):
    with get_conn() as conn:
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        if fetch:
            return cursor.fetchall()
        conn.commit()
        return cursor.lastrowid


def execute_many(query, params_list):
    with get_conn() as conn:
        cursor = conn.cursor()
        cursor.executemany(query, params_list)
        conn.commit()
        return cursor.rowcount


def read_to_dataframe(query, params=None):
    with get_conn() as conn:
        return pd.read_sql_query(query, conn, params=params)
