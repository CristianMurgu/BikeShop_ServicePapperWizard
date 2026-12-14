from email_sender import trimite_email
import os

test_pdf = "test.pdf"
with open(test_pdf, "wb") as f:
    f.write(b"%PDF-1.4\n%Test\n")

try:
    trimite_email(
        destinatar="adresa_ta@gmail.com",   # ← pune adresa ta reală
        subiect="Test BikeCenter",
        corp_mesaj="Acesta este un test.",
        cale_pdf=test_pdf,
        gmail_user="bikecenter51@gmail.com",  # ← expeditorul corect
        gmail_pass="nfijrtvdvkgedwxa"         # ← parola de aplicație
    )
    print("✅ TEST REUȘIT")
except Exception as e:
    print(f"❌ TEST EȘUAT: {e}")