from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.units import cm
import os
import json
import sqlite3
from paths import PDF_DIR, DB_PATH


def _to_float(v, default=0.0):
    try:
        return float(v)
    except (ValueError, TypeError):
        return default


def _get_deviz_as_dict(deviz_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM devize WHERE id = ?", (deviz_id,))
    row = c.fetchone()
    conn.close()
    if row is None:
        return None
    return dict(row)


def genereaza_pdf(deviz_data):
    if isinstance(deviz_data, dict):
        deviz_id = deviz_data.get("id")
    elif isinstance(deviz_data, (tuple, list)):
        deviz_id = deviz_data[0]
    else:
        deviz_id = deviz_data

    deviz = _get_deviz_as_dict(deviz_id)
    if deviz is None:
        raise ValueError(f"Devizul cu id={deviz_id} nu exista in baza de date.")

    numar_deviz = deviz.get("numar_deviz", 0)
    data_primire = deviz.get("data_primire", "")
    nume_client = deviz.get("nume_client", "")
    email_client = deviz.get("email_client", "")
    telefon = deviz.get("telefon", "")
    bicicleta = deviz.get("bicicleta", "")
    reparatii = deviz.get("reparatii", "")
    piese_manopera = deviz.get("piese_manopera", "")
    servicii_json = deviz.get("servicii_json", "")
    tva_procent = _to_float(deviz.get("tva_procent", 19), 19.0)
    total_lei = _to_float(deviz.get("total_lei", 0))
    status = deviz.get("status", "")
    mecanic_creare = deviz.get("mecanic_creare", "") or ""
    mecanic_aprobare = deviz.get("mecanic_aprobare", "") or ""

    status_normalizat = "Gata" if str(status).strip().lower() == "gata" else "In lucru"

    nume_fisier = os.path.join(PDF_DIR, f"deviz_{numar_deviz}_{nume_client.replace(' ', '_')}.pdf")
    doc = SimpleDocTemplate(nume_fisier, pagesize=A4,
                            leftMargin=1.5*cm, rightMargin=1.5*cm,
                            topMargin=1.5*cm, bottomMargin=1.5*cm)
    elements = []
    styles = getSampleStyleSheet()

    titlu = Paragraph("<b>BIKE CENTER - Deviz Service</b>", styles['Title'])
    elements.append(titlu)
    elements.append(Spacer(1, 0.3*cm))

    info = f"""
    <b>S.C. Premium Services Ltd</b><br/>
    CUI: 41803015 | Telefon: 0740600907<br/>
    IASI, Str. Magurei, Nr. 4, Bl 625, SC B, parter<br/>
    <b>Nr. Deviz: {numar_deviz}</b> | Data primire: {data_primire}
    """
    elements.append(Paragraph(info, styles['Normal']))
    elements.append(Spacer(1, 0.5*cm))

    date_client = [
        ["Nume si Prenume", nume_client, "Data primire", data_primire],
        ["Numar telefon", telefon, "Email", email_client],
        ["Bicicleta / Trotineta (km)", bicicleta, "Status", status_normalizat],
    ]
    t1 = Table(date_client, colWidths=[4*cm, 6*cm, 3*cm, 4*cm])
    t1.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.black),
        ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
        ('BACKGROUND', (2,0), (2,-1), colors.lightgrey),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
    ]))
    elements.append(t1)
    elements.append(Spacer(1, 0.5*cm))

    elements.append(Paragraph("<b>Reparatii solicitate / Defectiuni semnalate:</b>", styles['Normal']))
    elements.append(Paragraph((reparatii or "").replace("\n", "<br/>"), styles['Normal']))
    elements.append(Spacer(1, 0.5*cm))

    servicii = []
    try:
        servicii = json.loads(servicii_json) if servicii_json else []
    except Exception:
        servicii = []

    total_manopera_baza = 0.0
    total_piese_baza = 0.0
    for s in servicii:
        total_manopera_baza += _to_float(s.get("manopera", 0))
        total_piese_baza += _to_float(s.get("piese", 0))

    if servicii:
        # Manopera
        manopera_rows = [["Serviciu (manopera)", "Pret manopera", f"TVA {tva_procent:g}%", "Total manopera"]]
        for s in servicii:
            manopera = _to_float(s.get("manopera", 0))
            if manopera <= 0:
                continue
            tva = manopera * (tva_procent / 100.0)
            total_rand = manopera + tva
            manopera_rows.append([s.get("nume", ""), f"{manopera:.2f}", f"{tva:.2f}", f"{total_rand:.2f}"])

        if len(manopera_rows) > 1:
            tva_manopera = total_manopera_baza * (tva_procent / 100.0)
            total_manopera_cu_tva = total_manopera_baza + tva_manopera
            manopera_rows.append(["", f"{total_manopera_baza:.2f}", f"{tva_manopera:.2f}", f"{total_manopera_cu_tva:.2f}"])

            elements.append(Paragraph("<b>Manopera:</b>", styles['Heading3']))
            elements.append(Spacer(1, 0.2*cm))
            tm = Table(manopera_rows, colWidths=[7*cm, 3*cm, 3*cm, 3*cm])
            tm.setStyle(TableStyle([
                ('GRID', (0,0), (-1,-1), 0.5, colors.black),
                ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
                ('BACKGROUND', (0,-1), (-1,-1), colors.lightblue),
                ('ALIGN', (1,0), (-1,-1), 'CENTER'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
            ]))
            elements.append(tm)
            elements.append(Spacer(1, 0.4*cm))

        # Piese
        piese_rows = [["Piesa", "Pret piesa", f"TVA {tva_procent:g}%", "Total piesa"]]
        for s in servicii:
            piese = _to_float(s.get("piese", 0))
            if piese <= 0:
                continue
            tva = piese * (tva_procent / 100.0)
            total_rand = piese + tva
            piese_rows.append([s.get("nume", ""), f"{piese:.2f}", f"{tva:.2f}", f"{total_rand:.2f}"])

        if len(piese_rows) > 1:
            tva_piese = total_piese_baza * (tva_procent / 100.0)
            total_piese_cu_tva = total_piese_baza + tva_piese
            piese_rows.append(["", f"{total_piese_baza:.2f}", f"{tva_piese:.2f}", f"{total_piese_cu_tva:.2f}"])

            elements.append(Paragraph("<b>Piese:</b>", styles['Heading3']))
            elements.append(Spacer(1, 0.2*cm))
            tp = Table(piese_rows, colWidths=[7*cm, 3*cm, 3*cm, 3*cm])
            tp.setStyle(TableStyle([
                ('GRID', (0,0), (-1,-1), 0.5, colors.black),
                ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
                ('BACKGROUND', (0,-1), (-1,-1), colors.lightyellow),
                ('ALIGN', (1,0), (-1,-1), 'CENTER'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
            ]))
            elements.append(tp)
            elements.append(Spacer(1, 0.4*cm))

        # Total general ca TEXT BOX
        elements.append(Spacer(1, 0.3*cm))
        total_text = f"<b>TOTAL GENERAL: {total_lei:.2f} LEI</b>"
        total_para = Paragraph(total_text, styles['Heading2'])
        total_table = Table([[total_para]], colWidths=[16*cm])
        total_table.setStyle(TableStyle([
            ('BOX', (0,0), (-1,-1), 1.5, colors.black),
            ('BACKGROUND', (0,0), (-1,-1), colors.lightgreen),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 10),
            ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ]))
        elements.append(total_table)

    else:
        elements.append(Paragraph("<b>Piese + Manopera:</b>", styles['Heading3']))
        elements.append(Spacer(1, 0.2*cm))

        piese_rows = [["Piese + Manopera", "Buc", "Pret", "TOTAL"]]
        for linie in (piese_manopera or "").split("\n"):
            if linie.strip():
                parts = linie.split("|")
                if len(parts) == 3:
                    piese_rows.append([parts[0].strip(), "1", parts[1].strip(), parts[2].strip()])
                else:
                    piese_rows.append([linie, "", "", ""])
        piese_rows.append(["", "", "PRET TOTAL LEI", f"{total_lei:.2f}"])
        t2 = Table(piese_rows, colWidths=[10*cm, 2*cm, 2.5*cm, 2.5*cm])
        t2.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 0.5, colors.black),
            ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
            ('BACKGROUND', (0,-1), (-1,-1), colors.lightgreen),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
            ('FONTSIZE', (0,0), (-1,-1), 9),
        ]))
        elements.append(t2)

    elements.append(Spacer(1, 0.8*cm))

    # Mecanici: creat de / aprobat de
    mecanici_text = f"<b>Deviz creat de:</b> {mecanic_creare or '-'} &nbsp;&nbsp;&nbsp;&nbsp; <b>Deviz aprobat de:</b> {mecanic_aprobare or '-'}"
    elements.append(Paragraph(mecanici_text, styles['Normal']))
    elements.append(Spacer(1, 0.5*cm))

    # Semnaturi
    semnaturi = [["Semnatura Client:", "", "Semnatura Mecanic:", ""]]
    t3 = Table(semnaturi, colWidths=[4*cm, 4*cm, 4*cm, 5*cm])
    t3.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.black),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 20),
    ]))
    elements.append(t3)

    doc.build(elements)
    return nume_fisier