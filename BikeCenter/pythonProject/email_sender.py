import smtplib
from email.message import EmailMessage
import os


def trimite_email(destinatar, subiect, corp_mesaj, cale_pdf, gmail_user, gmail_pass):
    if not gmail_user or not gmail_pass:
        raise ValueError("Credentialele Gmail nu sunt setate! Mergi la Setari.")

    gmail_user = gmail_user.strip()
    gmail_pass = gmail_pass.replace(" ", "").strip()

    msg = EmailMessage()
    msg['Subject'] = subiect
    msg['From'] = gmail_user
    msg['To'] = destinatar
    msg.set_content(corp_mesaj)

    if cale_pdf and os.path.exists(cale_pdf):
        with open(cale_pdf, 'rb') as f:
            pdf_data = f.read()
        msg.add_attachment(pdf_data, maintype='application', subtype='pdf',
                           filename=os.path.basename(cale_pdf))

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=60) as smtp:
            smtp.login(gmail_user, gmail_pass)
            smtp.send_message(msg)
        return
    except Exception as e1:
        print(f"[EMAIL] SSL 465 a esuat: {e1}")

    with smtplib.SMTP('smtp.gmail.com', 587, timeout=60) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(gmail_user, gmail_pass)
        smtp.send_message(msg)