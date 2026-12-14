import sqlite3
import os
from datetime import datetime, timedelta
from paths import DB_PATH


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS devize (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numar_deviz INTEGER,
            data_primire TEXT,
            nume_client TEXT,
            email_client TEXT,
            telefon TEXT,
            bicicleta TEXT,
            reparatii TEXT,
            piese_manopera TEXT,
            servicii_json TEXT,
            tva_procent REAL DEFAULT 19,
            total_lei REAL,
            status TEXT DEFAULT 'In lucru',
            poza_bicicleta TEXT,
            poza_defectiune TEXT,
            poza_reparatie TEXT,
            pdf_path TEXT,
            mecanic_creare TEXT,
            mecanic_aprobare TEXT
        )
    """)
    # Migrare pentru baze de date existente
    c.execute("PRAGMA table_info(devize)")
    cols = [row[1] for row in c.fetchall()]
    for col, definition in [
        ("servicii_json", "TEXT"),
        ("tva_procent", "REAL DEFAULT 19"),
        ("mecanic_creare", "TEXT"),
        ("mecanic_aprobare", "TEXT"),
    ]:
        if col not in cols:
            c.execute(f"ALTER TABLE devize ADD COLUMN {col} {definition}")
    conn.commit()
    conn.close()
    _migreaza_cai_relative()


def adauga_deviz(data):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO devize (numar_deviz, data_primire, nume_client, email_client, telefon,
                            bicicleta, reparatii, piese_manopera, servicii_json, tva_procent,
                            total_lei, status, poza_bicicleta, poza_defectiune, poza_reparatie,
                            mecanic_creare, mecanic_aprobare)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data['numar_deviz'], data['data_primire'], data['nume_client'], data['email_client'],
        data['telefon'], data['bicicleta'], data.get('reparatii', ''),
        data.get('piese_manopera', ''), data.get('servicii_json', '[]'),
        data.get('tva_procent', 19), data['total_lei'], data.get('status', 'In lucru'),
        data['poza_bicicleta'], data['poza_defectiune'], data['poza_reparatie'],
        data.get('mecanic_creare', ''), data.get('mecanic_aprobare', '')
    ))
    conn.commit()
    deviz_id = c.lastrowid
    conn.close()
    return deviz_id


def actualizeaza_deviz(deviz_id, data):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        UPDATE devize SET
            nume_client = ?,
            email_client = ?,
            telefon = ?,
            bicicleta = ?,
            reparatii = ?,
            servicii_json = ?,
            tva_procent = ?,
            total_lei = ?,
            mecanic_creare = ?,
            poza_bicicleta = ?,
            poza_defectiune = ?,
            poza_reparatie = ?
        WHERE id = ?
    """, (
        data['nume_client'], data['email_client'], data['telefon'],
        data['bicicleta'], data.get('reparatii', ''),
        data.get('servicii_json', '[]'), data.get('tva_procent', 19),
        data['total_lei'], data.get('mecanic_creare', ''),
        data['poza_bicicleta'], data['poza_defectiune'], data['poza_reparatie'],
        deviz_id
    ))
    conn.commit()
    conn.close()


def get_devize_ultimele_30_zile():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    data_limita = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    c.execute("SELECT * FROM devize WHERE data_primire >= ? ORDER BY data_primire DESC", (data_limita,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_deviz_by_id(deviz_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM devize WHERE id = ?", (deviz_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def actualizeaza_status(deviz_id, status_nou, mecanic_aprobare=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if mecanic_aprobare is not None:
        c.execute("UPDATE devize SET status = ?, mecanic_aprobare = ? WHERE id = ?",
                  (status_nou, mecanic_aprobare, deviz_id))
    else:
        c.execute("UPDATE devize SET status = ? WHERE id = ?", (status_nou, deviz_id))
    conn.commit()
    conn.close()


def actualizeaza_pdf_path(deviz_id, pdf_path):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE devize SET pdf_path = ? WHERE id = ?", (pdf_path, deviz_id))
    conn.commit()
    conn.close()


def sterge_deviz(deviz_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM devize WHERE id = ?", (deviz_id,))
    conn.commit()
    conn.close()

def get_devize_istoric(max_gata=5):
    """
    Returneaza toate devizele 'In lucru' + cel mult `max_gata` devize 'Gata'
    (cele mai recente dupa data_primire).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Toate devizele In lucru
    c.execute("""
        SELECT * FROM devize
        WHERE LOWER(TRIM(status)) != 'gata'
        ORDER BY data_primire DESC
    """)
    in_lucru = [dict(r) for r in c.fetchall()]

    # Ultimele `max_gata` devize Gata
    c.execute("""
        SELECT * FROM devize
        WHERE LOWER(TRIM(status)) = 'gata'
        ORDER BY data_primire DESC
        LIMIT ?
    """, (max_gata,))
    gata = [dict(r) for r in c.fetchall()]

    conn.close()

    # Combinam: intai In lucru, apoi Gata (in ordinea datei)
    return in_lucru + gata

def get_toate_devizele():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM devize ORDER BY data_primire DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def _migreaza_cai_relative():
    """Converteste caile absolute vechi din DB in nume simple de fisiere."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, poza_bicicleta, poza_defectiune, poza_reparatie, pdf_path FROM devize")
    rows = c.fetchall()
    for deviz_id, p1, p2, p3, pdf in rows:
        noi = [
            os.path.basename(p1) if p1 else None,
            os.path.basename(p2) if p2 else None,
            os.path.basename(p3) if p3 else None,
            os.path.basename(pdf) if pdf else None,
        ]
        c.execute(
            "UPDATE devize SET poza_bicicleta=?, poza_defectiune=?, poza_reparatie=?, pdf_path=? WHERE id=?",
            (*noi, deviz_id)
        )
    conn.commit()
    conn.close()
