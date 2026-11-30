
import requests
import sqlite3
from datetime import datetime

# KONFIGURASI
LATITUDE = -6.9175
LONGITUDE = 107.6191

START_DATE = "20251201"
END_DATE = "20251225"

DATABASE = "warehouse.db"

PARAMETERS = [
    "ALLSKY_SFC_SW_DWN",
    "T2M",
    "WS10M",
    "PRECTOTCORR"
]


# EXTRACT: Mengambil data dari NASA POWER
def extract_data():
    url = "https://power.larc.nasa.gov/api/temporal/daily/point"

    params = {
        "parameters": ",".join(PARAMETERS),
        "community": "RE",
        "longitude": LONGITUDE,
        "latitude": LATITUDE,
        "start": START_DATE,
        "end": END_DATE,
        "format": "JSON"
    }

    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()

    result = response.json()

    print("EXTRACT berhasil!")

    return result["properties"]["parameter"]


# TRANSFORM: Membersihkan data
def transform_data(raw_data):
    hasil = []

    dates = raw_data[PARAMETERS[0]].keys()

    for date in dates:
        tanggal = datetime.strptime(date, "%Y%m%d")

        values = [
            raw_data[p][date] for p in PARAMETERS
        ]

        # Mengubah nilai -999 menjadi None
        values = [
            None if value == -999 else value
            for value in values
        ]

        hasil.append({
            "date_id": int(date),
            "tanggal": tanggal.strftime("%Y-%m-%d"),
            "tahun": tanggal.year,
            "bulan": tanggal.month,
            "hari": tanggal.day,
            "radiasi": values[0],
            "suhu": values[1],
            "angin": values[2],
            "hujan": values[3]
        })

    print("TRANSFORM berhasil!")
    return hasil


# LOAD: Memasukkan data ke SQLite
def load_data(data):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dim_lokasi (
            location_id INTEGER PRIMARY KEY,
            nama_wilayah TEXT,
            latitude REAL,
            longitude REAL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dim_waktu (
            date_id INTEGER PRIMARY KEY,
            tanggal TEXT,
            tahun INTEGER,
            bulan INTEGER,
            hari INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fact_lingkungan (
            date_id INTEGER,
            location_id INTEGER,
            radiasi_matahari REAL,
            suhu_udara REAL,
            kecepatan_angin REAL,
            curah_hujan REAL,
            PRIMARY KEY (date_id, location_id)
        )
    """)

    cursor.execute("""
        INSERT OR REPLACE INTO dim_lokasi
        VALUES (1, 'Bandung', ?, ?)
    """, (LATITUDE, LONGITUDE))

    for row in data:

        cursor.execute("""
            INSERT OR REPLACE INTO dim_waktu
            VALUES (?, ?, ?, ?, ?)
        """, (
            row["date_id"],
            row["tanggal"],
            row["tahun"],
            row["bulan"],
            row["hari"]
        ))

        cursor.execute("""
            INSERT OR REPLACE INTO fact_lingkungan
            VALUES (?, 1, ?, ?, ?, ?)
        """, (
            row["date_id"],
            row["radiasi"],
            row["suhu"],
            row["angin"],
            row["hujan"]
        ))

    conn.commit()

    jumlah = cursor.execute(
        "SELECT COUNT(*) FROM fact_lingkungan"
    ).fetchone()[0]

    conn.close()

    print("LOAD berhasil!")
    print("Jumlah data fakta:", jumlah)


# MENJALANKAN ETL
if __name__ == "__main__":
    data = extract_data()
    hasil = transform_data(data)
    load_data(hasil)

    print("ETL SELESAI!")
