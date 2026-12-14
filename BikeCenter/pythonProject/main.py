import customtkinter as ctk
from tkinter import messagebox, filedialog
from datetime import datetime
import json
import os
import shutil
import hashlib
import sys

import database
import pdf_generator
import email_sender
from paths import (
    ICON_PATH, SETTINGS_FILE, POZE_DIR, PDF_DIR, ARHIVA_DIR,
    rezolva_cale_poza, rezolva_cale_pdf,
)


def load_settings():
    if not os.path.exists(SETTINGS_FILE):
        return {"next_invoice": 10, "gmail_user": "", "gmail_pass": "",
                "tva_procent": 19, "font_size": 13}
    with open(SETTINGS_FILE, "r") as f:
        data = json.load(f)
    data.setdefault("tva_procent", 19)
    data.setdefault("font_size", 13)
    return data


def save_settings(s):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=2)


settings = load_settings()


def _to_float(v, default=0.0):
    try:
        return float(v)
    except (ValueError, TypeError):
        return default


def _file_hash(cale):
    h = hashlib.md5()
    with open(cale, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _extrage_tva(suma_cu_tva, tva_procent):
    """Extrage TVA-ul din suma introdusa (suma este considerata cu TVA inclus)."""
    if tva_procent <= 0:
        return suma_cu_tva, 0.0, suma_cu_tva
    baza = suma_cu_tva / (1 + tva_procent / 100.0)
    tva = suma_cu_tva - baza
    return baza, tva, suma_cu_tva


class BikeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("BikeCenter - Devize Service")

        try:
            base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
            icon_path = os.path.join(base_path, "app.ico")
            if os.path.exists(icon_path):
                self.iconbitmap(icon_path)
        except Exception:
            pass

        latime = 1250
        inaltime = 900
        ecran_lat = self.winfo_screenwidth()
        ecran_inalt = self.winfo_screenheight()

        inaltime_disponibila = ecran_inalt - 120
        if inaltime > inaltime_disponibila:
            inaltime = inaltime_disponibila

        x = (ecran_lat - latime) // 2
        y = max(20, (ecran_inalt - inaltime) // 2 - 30)

        self.geometry(f"{latime}x{inaltime}+{x}+{y}")
        self.minsize(1000, 650)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        database.init_db()

        self.poza_primire_1 = None
        self.poza_primire_2 = None
        self.poza_primire_3 = None

        self.defectiuni_rows = []
        self.manopera_rows = []
        self.piese_rows = []

        self.font_size = settings.get("font_size", 13)

        self._dropdown_activ = None

        self.top_bar = ctk.CTkFrame(self, height=45)
        self.top_bar.pack(fill="x", padx=10, pady=(10, 0))
        self.top_bar.pack_propagate(False)

        ctk.CTkButton(self.top_bar, text="A-", width=45, height=30,
                      font=("Arial", 14, "bold"),
                      command=self.micsoreaza_font).pack(side="left", padx=5)

        ctk.CTkButton(self.top_bar, text="A+", width=45, height=30,
                      font=("Arial", 14, "bold"),
                      command=self.mareste_font).pack(side="left", padx=5)

        self.lbl_font = ctk.CTkLabel(self.top_bar, text=f"Font: {self.font_size}",
                                     font=("Arial", 12))
        self.lbl_font.pack(side="left", padx=10)

        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(padx=20, pady=(5, 20), fill="both", expand=True)

        self.tab_nou = self.tabview.add("Deviz Nou")
        self.tab_istoric = self.tabview.add("Istoric (30 zile)")
        self.tab_setari = self.tabview.add("Setari")

        self.build_tab_nou()
        self.build_tab_istoric()
        self.build_tab_setari()

    # ============================================================
    # FONT SIZE
    # ============================================================
    def mareste_font(self):
        if self.font_size < 24:
            self.font_size += 1
            settings["font_size"] = self.font_size
            save_settings(settings)
            self.rebuild_ui()

    def micsoreaza_font(self):
        if self.font_size > 8:
            self.font_size -= 1
            settings["font_size"] = self.font_size
            save_settings(settings)
            self.rebuild_ui()

    def rebuild_ui(self):
        tab_curent = self.tabview.get()
        for widget in self.winfo_children():
            widget.destroy()

        self._dropdown_activ = None

        self.top_bar = ctk.CTkFrame(self, height=45)
        self.top_bar.pack(fill="x", padx=10, pady=(10, 0))
        self.top_bar.pack_propagate(False)

        ctk.CTkButton(self.top_bar, text="A-", width=45, height=30,
                      font=("Arial", 14, "bold"),
                      command=self.micsoreaza_font).pack(side="left", padx=5)

        ctk.CTkButton(self.top_bar, text="A+", width=45, height=30,
                      font=("Arial", 14, "bold"),
                      command=self.mareste_font).pack(side="left", padx=5)

        self.lbl_font = ctk.CTkLabel(self.top_bar, text=f"Font: {self.font_size}",
                                     font=("Arial", 12))
        self.lbl_font.pack(side="left", padx=10)

        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(padx=20, pady=(5, 20), fill="both", expand=True)

        self.tab_nou = self.tabview.add("Deviz Nou")
        self.tab_istoric = self.tabview.add("Istoric (30 zile)")
        self.tab_setari = self.tabview.add("Setari")

        self.build_tab_nou()
        self.build_tab_istoric()
        self.build_tab_setari()

        try:
            self.tabview.set(tab_curent)
        except Exception:
            self.tabview.set("Deviz Nou")

    def _font(self, size_offset=0, bold=False):
        size = self.font_size + size_offset
        weight = "bold" if bold else "normal"
        return ("Arial", size, weight)

    # ============================================================
    # DROPDOWN MENU
    # ============================================================
    def _inchide_dropdown(self):
        if self._dropdown_activ is not None:
            try:
                if self._dropdown_activ.winfo_exists():
                    self._dropdown_activ.destroy()
            except Exception:
                pass
            self._dropdown_activ = None

    def _deschide_dropdown(self, buton_parinte, optiuni):
        if self._dropdown_activ is not None:
            self._inchide_dropdown()
            return

        menu = ctk.CTkToplevel(self)
        menu.overrideredirect(True)
        menu.attributes("-topmost", True)
        menu.configure(fg_color="gray15")

        buton_parinte.update_idletasks()
        x = buton_parinte.winfo_rootx()
        y = buton_parinte.winfo_rooty() + buton_parinte.winfo_height() + 2
        latime = max(buton_parinte.winfo_width(), 180)

        frame = ctk.CTkFrame(menu, fg_color="gray20", corner_radius=6,
                             border_width=1, border_color="gray40")
        frame.pack(fill="both", expand=True, padx=0, pady=0)

        for text, callback, culoare in optiuni:
            def _make_cmd(cb=callback):
                def _cmd():
                    self._inchide_dropdown()
                    cb()
                return _cmd

            btn = ctk.CTkButton(
                frame, text=text, anchor="w", width=latime - 10, height=32,
                font=self._font(-1), corner_radius=4,
                fg_color="transparent",
                hover_color=culoare if culoare else "gray30",
                text_color=culoare if culoare else "white",
                command=_make_cmd()
            )
            btn.pack(fill="x", padx=5, pady=2)

        menu.update_idletasks()
        inaltime = menu.winfo_reqheight()
        menu.geometry(f"{latime}x{inaltime}+{x}+{y}")

        self._dropdown_activ = menu

        def _click_afara(event):
            try:
                widget = event.widget
                if widget == menu or str(widget).startswith(str(menu)):
                    return
                if widget == buton_parinte:
                    return
                self._inchide_dropdown()
            except Exception:
                self._inchide_dropdown()

        self.after(50, lambda: self.bind_all("<Button-1>", _click_afara, add="+"))

        def _on_destroy(event=None):
            try:
                self.unbind_all("<Button-1>")
            except Exception:
                pass

        menu.bind("<Destroy>", _on_destroy)

    # ============================================================
    # TAB 1 - DEVIZ NOU
    # ============================================================
    def build_tab_nou(self):
        frame = ctk.CTkScrollableFrame(self.tab_nou)
        frame.pack(fill="both", expand=True, padx=20, pady=20)

        self.lbl_numar = ctk.CTkLabel(
            frame, text=f"Numar Deviz curent: {settings['next_invoice']}",
            font=self._font(4, bold=True)
        )
        self.lbl_numar.pack(pady=(10, 25))

        ctk.CTkLabel(frame, text="Date Client",
                     font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(10, 10))

        self.entry_nume = ctk.CTkEntry(frame, placeholder_text="Nume si Prenume client",
                                       width=600, height=35, font=self._font())
        self.entry_nume.pack(pady=8)

        self.entry_email = ctk.CTkEntry(frame, placeholder_text="Email client",
                                        width=600, height=35, font=self._font())
        self.entry_email.pack(pady=8)

        self.entry_telefon = ctk.CTkEntry(frame, placeholder_text="Telefon",
                                          width=600, height=35, font=self._font())
        self.entry_telefon.pack(pady=8)

        self.entry_bicicleta = ctk.CTkEntry(frame, placeholder_text="Bicicleta (marca/model/km)",
                                            width=600, height=35, font=self._font())
        self.entry_bicicleta.pack(pady=8)

        self.entry_mecanic = ctk.CTkEntry(frame, placeholder_text="Mecanic (nume)",
                                          width=600, height=35, font=self._font())
        self.entry_mecanic.pack(pady=8)

        ctk.CTkLabel(frame, text="Reparatii solicitate / Defectiuni semnalate:",
                     font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(30, 10))

        self.defectiuni_container = ctk.CTkFrame(frame)
        self.defectiuni_container.pack(fill="x", pady=0)

        header_def = ctk.CTkFrame(self.defectiuni_container, fg_color="gray25", height=35)
        header_def.pack(fill="x", pady=0)
        header_def.pack_propagate(False)
        ctk.CTkLabel(header_def, text="Descriere defectiune / reparatie solicitata",
                     width=700, font=self._font(-1, bold=True)).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header_def, text="", width=60).pack(side="left", padx=5)

        self.defectiuni_list_frame = ctk.CTkFrame(self.defectiuni_container, fg_color="transparent")
        self._defectiuni_list_packed = False

        ctk.CTkButton(frame, text="+ Adauga defectiune", width=220, height=35,
                      font=self._font(),
                      command=self.adauga_rand_defectiune).pack(pady=(8, 10))

        # Manopera
        ctk.CTkLabel(frame, text="Manopera:",
                     font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(30, 10))

        self.manopera_container = ctk.CTkFrame(frame)
        self.manopera_container.pack(fill="x", pady=0)

        header_m = ctk.CTkFrame(self.manopera_container, fg_color="gray25", height=35)
        header_m.pack(fill="x", pady=0)
        header_m.pack_propagate(False)
        for text, w in [("Serviciu (manopera)", 400),
                        (f"Pret cu TVA {settings['tva_procent']:g}%", 160),
                        ("din care TVA", 130),
                        ("Fara TVA", 130),
                        ("", 60)]:
            ctk.CTkLabel(header_m, text=text, width=w,
                         font=self._font(-1, bold=True)).pack(side="left", padx=5, pady=5)

        self.manopera_list_frame = ctk.CTkFrame(self.manopera_container, fg_color="transparent")
        self._manopera_list_packed = False

        ctk.CTkButton(frame, text="+ Adauga manopera", width=220, height=35,
                      font=self._font(),
                      command=self.adauga_rand_manopera).pack(pady=(8, 10))

        self.lbl_total_manopera = ctk.CTkLabel(frame, text="Total manopera (cu TVA): 0.00 LEI",
                                               font=self._font(1, bold=True), text_color="lightgreen")
        self.lbl_total_manopera.pack(anchor="e", padx=50, pady=(0, 10))

        # Piese
        ctk.CTkLabel(frame, text="Piese:",
                     font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(30, 10))

        self.piese_container = ctk.CTkFrame(frame)
        self.piese_container.pack(fill="x", pady=0)

        header_p = ctk.CTkFrame(self.piese_container, fg_color="gray25", height=35)
        header_p.pack(fill="x", pady=0)
        header_p.pack_propagate(False)
        for text, w in [("Piesa", 400),
                        (f"Pret cu TVA {settings['tva_procent']:g}%", 160),
                        ("din care TVA", 130),
                        ("Fara TVA", 130),
                        ("", 60)]:
            ctk.CTkLabel(header_p, text=text, width=w,
                         font=self._font(-1, bold=True)).pack(side="left", padx=5, pady=5)

        self.piese_list_frame = ctk.CTkFrame(self.piese_container, fg_color="transparent")
        self._piese_list_packed = False

        ctk.CTkButton(frame, text="+ Adauga piesa", width=220, height=35,
                      font=self._font(),
                      command=self.adauga_rand_piesa).pack(pady=(8, 10))

        self.lbl_total_piese = ctk.CTkLabel(frame, text="Total piese (cu TVA): 0.00 LEI",
                                            font=self._font(1, bold=True), text_color="lightgreen")
        self.lbl_total_piese.pack(anchor="e", padx=50, pady=(0, 10))

        self.lbl_total_general = ctk.CTkLabel(frame, text="TOTAL GENERAL: 0.00 LEI",
                                              font=self._font(5, bold=True), text_color="lightgreen")
        self.lbl_total_general.pack(pady=25)

        # Poze Primire - OPTIONALE
        ctk.CTkLabel(frame, text="Poze la primirea bicicletei (optionale, max 3):",
                     font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(25, 10))

        poze_primire_frame = ctk.CTkFrame(frame, fg_color="transparent")
        poze_primire_frame.pack(pady=10)

        self.btn_primire_1 = ctk.CTkButton(poze_primire_frame, text="Poza Primire 1", width=180, height=35,
                                           font=self._font(),
                                           command=lambda: self.incarca_poza_primire(1))
        self.btn_primire_1.grid(row=0, column=0, padx=10)

        self.btn_primire_2 = ctk.CTkButton(poze_primire_frame, text="Poza Primire 2", width=180, height=35,
                                           font=self._font(),
                                           command=lambda: self.incarca_poza_primire(2))
        self.btn_primire_2.grid(row=0, column=1, padx=10)

        self.btn_primire_3 = ctk.CTkButton(poze_primire_frame, text="Poza Primire 3", width=180, height=35,
                                           font=self._font(),
                                           command=lambda: self.incarca_poza_primire(3))
        self.btn_primire_3.grid(row=0, column=2, padx=10)

        self.lbl_poze_primire_status = ctk.CTkLabel(frame, text="Poze primire: 0/3 incarcate (optional)",
                                                    text_color="gray", font=self._font(-1))
        self.lbl_poze_primire_status.pack(pady=15)

        self.btn_salveaza = ctk.CTkButton(frame, text="Salveaza Deviz & Genereaza PDF",
                                          font=self._font(2, bold=True), height=50, width=350,
                                          command=self.salveaza_deviz)
        self.btn_salveaza.pack(pady=30)

    def adauga_rand_defectiune(self):
        if not self._defectiuni_list_packed:
            self.defectiuni_list_frame.pack(fill="x", pady=0)
            self._defectiuni_list_packed = True

        row = ctk.CTkFrame(self.defectiuni_list_frame)
        row.pack(fill="x", pady=5)

        entry_desc = ctk.CTkEntry(row, width=700, height=35,
                                  placeholder_text="Ex: Frana spate nu tine",
                                  font=self._font())
        entry_desc.pack(side="left", padx=10)

        def sterge():
            row.destroy()
            self.defectiuni_rows = [r for r in self.defectiuni_rows if r["row_frame"] != row]
            if not self.defectiuni_rows:
                self.defectiuni_list_frame.pack_forget()
                self._defectiuni_list_packed = False

        ctk.CTkButton(row, text="X", width=50, height=35, fg_color="darkred", hover_color="red",
                      font=self._font(),
                      command=sterge).pack(side="left", padx=5)

        self.defectiuni_rows.append({"row_frame": row, "entry_desc": entry_desc})

    def adauga_rand_manopera(self):
        if not self._manopera_list_packed:
            self.manopera_list_frame.pack(fill="x", pady=0)
            self._manopera_list_packed = True

        row = ctk.CTkFrame(self.manopera_list_frame)
        row.pack(fill="x", pady=5)

        entry_nume = ctk.CTkEntry(row, width=400, height=35,
                                  placeholder_text="Ex: Schimb lant", font=self._font())
        entry_nume.pack(side="left", padx=5)

        entry_pret = ctk.CTkEntry(row, width=160, height=35,
                                  placeholder_text="Suma cu TVA", font=self._font())
        entry_pret.pack(side="left", padx=5)

        lbl_tva = ctk.CTkLabel(row, text="0.00", width=130, font=self._font())
        lbl_tva.pack(side="left", padx=5)

        lbl_total = ctk.CTkLabel(row, text="0.00", width=130,
                                 text_color="lightgreen", font=self._font())
        lbl_total.pack(side="left", padx=5)

        def sterge():
            row.destroy()
            self.manopera_rows = [r for r in self.manopera_rows if r["row_frame"] != row]
            self.recalculeaza_total()
            if not self.manopera_rows:
                self.manopera_list_frame.pack_forget()
                self._manopera_list_packed = False

        ctk.CTkButton(row, text="X", width=50, height=35, fg_color="darkred", hover_color="red",
                      font=self._font(),
                      command=sterge).pack(side="left", padx=5)

        def recalculeaza_rand(_=None):
            suma = _to_float(entry_pret.get().replace(",", "."))
            baza, tva, total = _extrage_tva(suma, settings['tva_procent'])
            lbl_tva.configure(text=f"{tva:.2f}")
            lbl_total.configure(text=f"{baza:.2f}")
            self.recalculeaza_total()

        entry_pret.bind("<KeyRelease>", recalculeaza_rand)

        self.manopera_rows.append({
            "row_frame": row,
            "entry_nume": entry_nume,
            "entry_pret": entry_pret,
            "lbl_tva": lbl_tva,
            "lbl_total": lbl_total,
        })
        self.recalculeaza_total()

    def adauga_rand_piesa(self):
        if not self._piese_list_packed:
            self.piese_list_frame.pack(fill="x", pady=0)
            self._piese_list_packed = True

        row = ctk.CTkFrame(self.piese_list_frame)
        row.pack(fill="x", pady=5)

        entry_nume = ctk.CTkEntry(row, width=400, height=35,
                                  placeholder_text="Ex: Lant Shimano", font=self._font())
        entry_nume.pack(side="left", padx=5)

        entry_pret = ctk.CTkEntry(row, width=160, height=35,
                                  placeholder_text="Suma cu TVA", font=self._font())
        entry_pret.pack(side="left", padx=5)

        lbl_tva = ctk.CTkLabel(row, text="0.00", width=130, font=self._font())
        lbl_tva.pack(side="left", padx=5)

        lbl_total = ctk.CTkLabel(row, text="0.00", width=130,
                                 text_color="lightgreen", font=self._font())
        lbl_total.pack(side="left", padx=5)

        def sterge():
            row.destroy()
            self.piese_rows = [r for r in self.piese_rows if r["row_frame"] != row]
            self.recalculeaza_total()
            if not self.piese_rows:
                self.piese_list_frame.pack_forget()
                self._piese_list_packed = False

        ctk.CTkButton(row, text="X", width=50, height=35, fg_color="darkred", hover_color="red",
                      font=self._font(),
                      command=sterge).pack(side="left", padx=5)

        def recalculeaza_rand(_=None):
            suma = _to_float(entry_pret.get().replace(",", "."))
            baza, tva, total = _extrage_tva(suma, settings['tva_procent'])
            lbl_tva.configure(text=f"{tva:.2f}")
            lbl_total.configure(text=f"{baza:.2f}")
            self.recalculeaza_total()

        entry_pret.bind("<KeyRelease>", recalculeaza_rand)

        self.piese_rows.append({
            "row_frame": row,
            "entry_nume": entry_nume,
            "entry_pret": entry_pret,
            "lbl_tva": lbl_tva,
            "lbl_total": lbl_total,
        })
        self.recalculeaza_total()

    def recalculeaza_total(self):
        total_manopera = 0.0
        for r in self.manopera_rows:
            suma = _to_float(r["entry_pret"].get().replace(",", "."))
            total_manopera += suma

        total_piese = 0.0
        for r in self.piese_rows:
            suma = _to_float(r["entry_pret"].get().replace(",", "."))
            total_piese += suma

        self.lbl_total_manopera.configure(text=f"Total manopera (cu TVA): {total_manopera:.2f} LEI")
        self.lbl_total_piese.configure(text=f"Total piese (cu TVA): {total_piese:.2f} LEI")
        self.lbl_total_general.configure(text=f"TOTAL GENERAL: {total_manopera + total_piese:.2f} LEI")

    def incarca_poza_primire(self, index):
        cale = filedialog.askopenfilename(
            title=f"Selecteaza poza primire {index}",
            filetypes=[("Imagini", "*.jpg *.jpeg *.png")]
        )
        if not cale:
            return

        hash_nou = _file_hash(cale)
        existente = []
        if index != 1 and self.poza_primire_1:
            existente.append(("Poza Primire 1", self.poza_primire_1))
        if index != 2 and self.poza_primire_2:
            existente.append(("Poza Primire 2", self.poza_primire_2))
        if index != 3 and self.poza_primire_3:
            existente.append(("Poza Primire 3", self.poza_primire_3))

        for nume_existent, cale_existenta in existente:
            if os.path.exists(cale_existenta) and _file_hash(cale_existenta) == hash_nou:
                messagebox.showerror(
                    "Eroare",
                    f"Aceasta poza este identica cu {nume_existent}.\n"
                    f"Pozele de la primire trebuie sa fie diferite intre ele!"
                )
                return

        nume = f"deviz_{settings['next_invoice']}_primire_{index}_{os.path.basename(cale)}"
        destinatie = os.path.join(POZE_DIR, nume)
        shutil.copy(cale, destinatie)

        if index == 1:
            self.poza_primire_1 = destinatie
            self.btn_primire_1.configure(fg_color="green", hover_color="darkgreen")
        elif index == 2:
            self.poza_primire_2 = destinatie
            self.btn_primire_2.configure(fg_color="green", hover_color="darkgreen")
        elif index == 3:
            self.poza_primire_3 = destinatie
            self.btn_primire_3.configure(fg_color="green", hover_color="darkgreen")

        count = sum(1 for p in [self.poza_primire_1, self.poza_primire_2, self.poza_primire_3] if p)
        self.lbl_poze_primire_status.configure(
            text=f"Poze primire: {count}/3 incarcate (optional)",
            text_color="green" if count > 0 else "gray"
        )

    def salveaza_deviz(self):
        nume = self.entry_nume.get().strip()
        email = self.entry_email.get().strip()
        telefon = self.entry_telefon.get().strip()
        bicicleta = self.entry_bicicleta.get().strip()
        mecanic = self.entry_mecanic.get().strip()

        if not all([nume, email, telefon, bicicleta]):
            messagebox.showerror("Eroare", "Completeaza toate campurile obligatorii!")
            return

        if not mecanic:
            messagebox.showerror("Eroare", "Completeaza numele mecanicului!")
            return

        # POZELE SUNT OPTIONALE - verificam doar duplicatele intre cele incarcate
        poze_incarcate = [p for p in [self.poza_primire_1, self.poza_primire_2, self.poza_primire_3] if p]
        hashes = []
        for p in poze_incarcate:
            if os.path.exists(p):
                hashes.append(_file_hash(p))
        if len(hashes) != len(set(hashes)):
            messagebox.showerror("Eroare", "Pozele de la primire trebuie sa fie diferite intre ele!")
            return

        if not self.manopera_rows and not self.piese_rows:
            messagebox.showerror("Eroare", "Adauga cel putin o manopera sau o piesa!")
            return

        defectiuni = []
        for r in self.defectiuni_rows:
            desc = r["entry_desc"].get().strip()
            if desc:
                defectiuni.append(desc)
        reparatii_text = "\n".join(defectiuni)

        servicii = []
        total_general = 0.0
        tva_procent = _to_float(settings.get('tva_procent', 19), 19.0)

        for r in self.manopera_rows:
            nume_s = r["entry_nume"].get().strip()
            if not nume_s:
                messagebox.showerror("Eroare", "Fiecare rand de manopera trebuie sa aiba un nume!")
                return
            suma = _to_float(r["entry_pret"].get().replace(",", "."))
            baza, tva, _ = _extrage_tva(suma, tva_procent)
            total_general += suma
            servicii.append({"nume": nume_s, "manopera": baza, "piese": 0.0})

        for r in self.piese_rows:
            nume_s = r["entry_nume"].get().strip()
            if not nume_s:
                messagebox.showerror("Eroare", "Fiecare rand de piesa trebuie sa aiba un nume!")
                return
            suma = _to_float(r["entry_pret"].get().replace(",", "."))
            baza, tva, _ = _extrage_tva(suma, tva_procent)
            total_general += suma
            servicii.append({"nume": nume_s, "manopera": 0.0, "piese": baza})

        if total_general <= 0:
            messagebox.showerror("Eroare", "Totalul devizului trebuie sa fie mai mare decat 0!")
            return

        # Pozele sunt optionale - salvam None daca nu au fost incarcate
        data = {
            "numar_deviz": settings['next_invoice'],
            "data_primire": datetime.now().strftime("%Y-%m-%d"),
            "nume_client": nume,
            "email_client": email,
            "telefon": telefon,
            "bicicleta": bicicleta,
            "reparatii": reparatii_text,
            "piese_manopera": "",
            "servicii_json": json.dumps(servicii, ensure_ascii=False),
            "tva_procent": tva_procent,
            "total_lei": total_general,
            "mecanic_creare": mecanic,
            "mecanic_aprobare": "",
            "poza_bicicleta": os.path.basename(self.poza_primire_1) if self.poza_primire_1 else None,
            "poza_defectiune": os.path.basename(self.poza_primire_2) if self.poza_primire_2 else None,
            "poza_reparatie": os.path.basename(self.poza_primire_3) if self.poza_primire_3 else None,
        }

        deviz_id = database.adauga_deviz(data)
        deviz_complet = database.get_deviz_by_id(deviz_id)
        pdf_path = pdf_generator.genereaza_pdf(deviz_complet)
        database.actualizeaza_pdf_path(deviz_id, pdf_path)

        settings['next_invoice'] += 1
        save_settings(settings)

        messagebox.showinfo("Succes",
                            f"Deviz #{data['numar_deviz']} salvat!\nPDF: {pdf_path}")
        self.reset_formular()

    def reset_formular(self):
        self.poza_primire_1 = None
        self.poza_primire_2 = None
        self.poza_primire_3 = None
        self.entry_nume.delete(0, "end")
        self.entry_email.delete(0, "end")
        self.entry_telefon.delete(0, "end")
        self.entry_bicicleta.delete(0, "end")
        self.entry_mecanic.delete(0, "end")

        for r in self.defectiuni_rows:
            r["row_frame"].destroy()
        self.defectiuni_rows = []
        self.defectiuni_list_frame.pack_forget()
        self._defectiuni_list_packed = False

        for r in self.manopera_rows:
            r["row_frame"].destroy()
        self.manopera_rows = []
        self.manopera_list_frame.pack_forget()
        self._manopera_list_packed = False

        for r in self.piese_rows:
            r["row_frame"].destroy()
        self.piese_rows = []
        self.piese_list_frame.pack_forget()
        self._piese_list_packed = False

        self.recalculeaza_total()

        self.btn_primire_1.configure(fg_color="#3B8ED0", hover_color="#36719F")
        self.btn_primire_2.configure(fg_color="#3B8ED0", hover_color="#36719F")
        self.btn_primire_3.configure(fg_color="#3B8ED0", hover_color="#36719F")

        self.lbl_poze_primire_status.configure(text="Poze primire: 0/3 incarcate (optional)",
                                               text_color="gray")
        self.lbl_numar.configure(text=f"Numar Deviz curent: {settings['next_invoice']}")
        self.refresh_istoric()

    # ============================================================
    # TAB 2 - ISTORIC
    # ============================================================
    def build_tab_istoric(self):
        container = ctk.CTkFrame(self.tab_istoric)
        container.pack(fill="both", expand=True, padx=10, pady=10)

        top = ctk.CTkFrame(container, height=45)
        top.pack(fill="x", pady=(0, 10))
        top.pack_propagate(False)

        ctk.CTkLabel(top, text="Devize din ultimele 30 de zile",
                     font=self._font(3, bold=True)).pack(side="left", padx=10)

        ctk.CTkButton(top, text="Reincarca", width=120, height=35,
                      font=self._font(),
                      command=self.refresh_istoric).pack(side="right", padx=10)

        self.tabel = ctk.CTkScrollableFrame(container)
        self.tabel.pack(fill="both", expand=True)

        self.refresh_istoric()

    def refresh_istoric(self):
        if not hasattr(self, "tabel") or not self.tabel.winfo_exists():
            return

        self._inchide_dropdown()

        for widget in self.tabel.winfo_children():
            widget.destroy()

        header = ctk.CTkFrame(self.tabel, fg_color="gray25", height=40)
        header.pack(fill="x", pady=(0, 5))
        header.pack_propagate(False)

        coloane = [
            ("Nr.", 60, False),
            ("Data", 110, False),
            ("Client", 200, True),
            ("Bicicleta", 200, True),
            ("Total", 100, False),
            ("Status", 110, False),
            ("Actiuni", 160, False),
        ]
        for text, width, expand in coloane:
            ctk.CTkLabel(header, text=text, width=width,
                         font=self._font(-1, bold=True)
                         ).pack(side="left", padx=5, pady=5,
                                expand=expand, fill="x" if expand else "none")

        rows = database.get_devize_istoric(max_gata=5)
        if not rows:
            ctk.CTkLabel(self.tabel, text="Nu exista devize in ultimele 30 de zile.",
                         font=self._font()).pack(pady=40)
            return

        for row in rows:
            deviz_id = row.get("id")
            numar = row.get("numar_deviz")
            data_p = row.get("data_primire")
            nume = row.get("nume_client")
            email = row.get("email_client")
            bicicleta = row.get("bicicleta")
            total = row.get("total_lei")
            status = row.get("status")

            status_normalizat = "Gata" if str(status).strip().lower() == "gata" else "In lucru"
            total_float = _to_float(total)

            rand = ctk.CTkFrame(self.tabel, height=40)
            rand.pack(fill="x", pady=2)
            rand.pack_propagate(False)

            ctk.CTkLabel(rand, text=str(numar), width=60,
                         font=self._font()).pack(side="left", padx=5, pady=5)

            ctk.CTkLabel(rand, text=data_p, width=110,
                         font=self._font()).pack(side="left", padx=5, pady=5)

            ctk.CTkLabel(rand, text=nume, width=200, font=self._font(),
                         anchor="w").pack(side="left", padx=5, pady=5, expand=True, fill="x")

            ctk.CTkLabel(rand, text=bicicleta, width=200, font=self._font(),
                         anchor="w").pack(side="left", padx=5, pady=5, expand=True, fill="x")

            ctk.CTkLabel(rand, text=f"{total_float:.2f}", width=100,
                         font=self._font()).pack(side="left", padx=5, pady=5)

            ctk.CTkLabel(rand, text=status_normalizat, width=110,
                         font=self._font(),
                         text_color="green" if status_normalizat == "Gata" else "white"
                         ).pack(side="left", padx=5, pady=5)

            actiuni_frame = ctk.CTkFrame(rand, fg_color="transparent", width=160)
            actiuni_frame.pack(side="left", padx=5)
            actiuni_frame.pack_propagate(False)

            optiuni = [
                ("Deschide PDF", lambda d_id=deviz_id: self.genereaza_pdf_existent(d_id), None),
                ("Editeaza", lambda d_id=deviz_id: self.editeaza_deviz(d_id), "orange"),
                ("Trimite email", lambda d_id=deviz_id: self.trimite_deviz_email(d_id), None),
            ]

            if status_normalizat != "Gata":
                optiuni.append((
                    "Marcheaza GATA",
                    lambda d_id=deviz_id, e=email, n=nume, t=total_float:
                    self.marcheaza_gata(d_id, e, n, t),
                    "#4CAF50"
                ))

            optiuni.append((
                "Sterge",
                lambda d_id=deviz_id, n=nume, nr=numar:
                self.sterge_deviz(d_id, n, nr),
                "#E53935"
            ))

            if status_normalizat == "Gata":
                culoare_btn = "green"
                culoare_hover = "darkgreen"
            else:
                culoare_btn = "#3B8ED0"
                culoare_hover = "#36719F"

            btn_dropdown = ctk.CTkButton(
                actiuni_frame, text="Actiuni ▼", width=140, height=30,
                font=self._font(-1, bold=True),
                fg_color=culoare_btn,
                hover_color=culoare_hover,
                command=lambda b=None, o=optiuni: None
            )
            btn_dropdown.configure(
                command=lambda b=btn_dropdown, o=optiuni: self._deschide_dropdown(b, o)
            )
            btn_dropdown.pack(side="left", padx=2)

    def sterge_deviz(self, deviz_id, nume, numar):
        confirm = messagebox.askyesno(
            "Confirmare stergere",
            f"Sigur stergi devizul #{numar} pentru clientul {nume}?\n\n"
            f"Aceasta actiune este ireversibila si va sterge si PDF-ul + pozele asociate."
        )
        if not confirm:
            return

        deviz = database.get_deviz_by_id(deviz_id)
        if deviz:
            poze = [
                rezolva_cale_poza(deviz.get("poza_bicicleta")),
                rezolva_cale_poza(deviz.get("poza_defectiune")),
                rezolva_cale_poza(deviz.get("poza_reparatie")),
                rezolva_cale_pdf(deviz.get("pdf_path")),
            ]
            for p in poze:
                try:
                    if p and isinstance(p, str) and os.path.exists(p):
                        os.remove(p)
                except Exception as e:
                    print(f"Nu s-a putut sterge fisierul {p}: {e}")

            for f in os.listdir(POZE_DIR):
                if f.startswith(f"deviz_{deviz_id}_gata_"):
                    try:
                        os.remove(os.path.join(POZE_DIR, f))
                    except Exception as e:
                        print(f"Nu s-a putut sterge fisierul {f}: {e}")

        database.sterge_deviz(deviz_id)
        messagebox.showinfo("Succes", f"Devizul #{numar} a fost sters.")
        self.refresh_istoric()

    def genereaza_pdf_existent(self, deviz_id):
        deviz = database.get_deviz_by_id(deviz_id)
        pdf_path = pdf_generator.genereaza_pdf(deviz)

        if not os.path.exists(pdf_path):
            messagebox.showerror("Eroare", f"PDF-ul nu a putut fi generat:\n{pdf_path}")
            return

        database.actualizeaza_pdf_path(deviz_id, pdf_path)
        try:
            if os.name == "nt":
                os.startfile(pdf_path)
            else:
                os.system(f'xdg-open "{pdf_path}"')
        except Exception as e:
            messagebox.showinfo("PDF generat",
                                f"PDF salvat la:\n{pdf_path}\n\n(Nu s-a putut deschide automat: {e})")

    def trimite_deviz_email(self, deviz_id):
        if not settings.get('gmail_user') or not settings.get('gmail_pass'):
            messagebox.showerror("Eroare", "Seteaza credentialele Gmail in tab-ul Setari!")
            return

        deviz = database.get_deviz_by_id(deviz_id)
        numar = deviz.get("numar_deviz")
        nume = deviz.get("nume_client")
        email = deviz.get("email_client")

        pdf_path = pdf_generator.genereaza_pdf(deviz)
        database.actualizeaza_pdf_path(deviz_id, pdf_path)

        try:
            email_sender.trimite_email(
                destinatar=email,
                subiect=f"Deviz Service #{numar} - BikeCenter",
                corp_mesaj=f"Salut {nume},\n\nAtasat gasesti devizul service pentru bicicleta ta.\n\nO zi buna!\nEchipa BikeCenter",
                cale_pdf=pdf_path,
                gmail_user=settings['gmail_user'],
                gmail_pass=settings['gmail_pass']
            )
            messagebox.showinfo("Succes", f"Email trimis catre {email}!")
        except Exception as e:
            messagebox.showerror("Eroare trimitere", str(e))

    def marcheaza_gata(self, deviz_id, email, nume, total):
        total = _to_float(total)
        self._deschide_fereastra_poze_gata(deviz_id, email, nume, total)

    def _deschide_fereastra_poze_gata(self, deviz_id, email, nume, total):
        win = ctk.CTkToplevel(self)
        win.title(f"Poze predare - Deviz #{deviz_id}")
        win.geometry("700x750")
        win.grab_set()

        frame = ctk.CTkScrollableFrame(win)
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(frame, text=f"Incarca poze la predarea bicicletei (optionale, max 3)\nDeviz client: {nume}",
                     font=self._font(2, bold=True)).pack(pady=15)

        ctk.CTkLabel(frame, text="Mecanic (aprobare):", font=self._font(1, bold=True)).pack(pady=(10, 2))
        entry_mecanic_aprob = ctk.CTkEntry(frame, width=400, height=35, font=self._font(),
                                           placeholder_text="Nume mecanic care aproba")
        entry_mecanic_aprob.pack(pady=5)

        poze_gata = {"1": None, "2": None, "3": None}
        butoane_gata = {}

        status_lbl = ctk.CTkLabel(frame, text="Poze predare: 0/3 incarcate (optional)",
                                  text_color="gray", font=self._font())
        status_lbl.pack(pady=5)

        def incarca(index):
            cale = filedialog.askopenfilename(
                title=f"Selecteaza poza predare {index}",
                filetypes=[("Imagini", "*.jpg *.jpeg *.png")]
            )
            if not cale:
                return

            hash_nou = _file_hash(cale)
            for k, v in poze_gata.items():
                if k != str(index) and v and os.path.exists(v):
                    if _file_hash(v) == hash_nou:
                        messagebox.showerror(
                            "Eroare",
                            f"Aceasta poza este identica cu Poza Gata {k}.\n"
                            f"Pozele de predare trebuie sa fie diferite intre ele!"
                        )
                        return

            nume_f = f"deviz_{deviz_id}_gata_{index}_{os.path.basename(cale)}"
            destinatie = os.path.join(POZE_DIR, nume_f)
            shutil.copy(cale, destinatie)
            poze_gata[str(index)] = destinatie

            butoane_gata[index].configure(fg_color="green", hover_color="darkgreen")

            count = sum(1 for v in poze_gata.values() if v)
            status_lbl.configure(
                text=f"Poze predare: {count}/3 incarcate (optional)",
                text_color="green" if count > 0 else "gray"
            )

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=15)

        for i in (1, 2, 3):
            b = ctk.CTkButton(btn_frame, text=f"Poza Gata {i}", width=170, height=40,
                              font=self._font(),
                              command=lambda idx=i: incarca(idx))
            b.grid(row=0, column=i-1, padx=10)
            butoane_gata[i] = b

        def confirma():
            # POZELE SUNT OPTIONALE - verificam doar duplicatele intre cele incarcate
            poze_incarcate = [v for v in poze_gata.values() if v]
            hashes = []
            for v in poze_incarcate:
                if os.path.exists(v):
                    hashes.append(_file_hash(v))
            if len(hashes) != len(set(hashes)):
                messagebox.showerror("Eroare", "Pozele de predare trebuie sa fie diferite intre ele!")
                return

            mecanic_aprob = entry_mecanic_aprob.get().strip()
            if not mecanic_aprob:
                messagebox.showerror("Eroare", "Completeaza numele mecanicului care aproba!")
                return

            confirm = messagebox.askyesno("Confirmare",
                                          f"Marchezi devizul ca GATA si trimiti email clientului?\n\nClient: {nume}\nEmail: {email}")
            if not confirm:
                return

            database.actualizeaza_status(deviz_id, "Gata", mecanic_aprob)

            deviz = database.get_deviz_by_id(deviz_id)
            pdf_path = pdf_generator.genereaza_pdf(deviz)
            database.actualizeaza_pdf_path(deviz_id, pdf_path)

            arhiva_folder = ""
            try:
                data_azi = datetime.now().strftime("%Y-%m-%d")
                nume_folder = f"{nume.replace(' ', '_')}_{data_azi}"
                arhiva_folder = os.path.join(ARHIVA_DIR, nume_folder)
                os.makedirs(arhiva_folder, exist_ok=True)

                if pdf_path and os.path.exists(pdf_path):
                    shutil.copy(pdf_path, os.path.join(arhiva_folder, os.path.basename(pdf_path)))

                # Copiem doar pozele de primire care exista
                poze_primire_dir = os.path.join(arhiva_folder, "poze_primire")
                os.makedirs(poze_primire_dir, exist_ok=True)
                for key in ["poza_bicicleta", "poza_defectiune", "poza_reparatie"]:
                    p = rezolva_cale_poza(deviz.get(key))
                    if p and os.path.exists(p):
                        shutil.copy(p, os.path.join(poze_primire_dir, os.path.basename(p)))

                # Copiem doar pozele de predare care exista
                poze_predare_dir = os.path.join(arhiva_folder, "poze_predare")
                os.makedirs(poze_predare_dir, exist_ok=True)
                for k, v in poze_gata.items():
                    if v and os.path.exists(v):
                        shutil.copy(v, os.path.join(poze_predare_dir, os.path.basename(v)))

                print(f"[ARHIVA] Deviz salvat in: {arhiva_folder}")
            except Exception as e:
                print(f"[ARHIVA] Eroare la crearea arhivei: {e}")
                messagebox.showwarning("Atentie",
                                       f"Devizul a fost marcat GATA, dar arhiva nu a putut fi creata:\n{e}")

            if not settings.get('gmail_user') or not settings.get('gmail_pass'):
                messagebox.showwarning("Atentie",
                                       "Deviz marcat GATA, dar credentialele Gmail lipsesc. Email netrimis.")
                win.destroy()
                self.refresh_istoric()
                return

            try:
                email_sender.trimite_email(
                    destinatar=email,
                    subiect="Bicicleta ta este GATA - BikeCenter",
                    corp_mesaj=(
                        f"Salut {nume},\n\n"
                        f"Bicicleta ta este gata de preluat!\n"
                        f"Cost total: {total:.2f} LEI\n\n"
                        f"Te asteptam la sediul nostru.\n\n"
                        f"O zi buna!\nEchipa BikeCenter"
                    ),
                    cale_pdf=pdf_path,
                    gmail_user=settings['gmail_user'],
                    gmail_pass=settings['gmail_pass']
                )
                messagebox.showinfo("Succes",
                                    f"Deviz marcat GATA!\nArhiva: {arhiva_folder}\nEmail trimis!")
            except Exception as e:
                messagebox.showwarning("Atentie",
                                       f"Deviz marcat GATA si arhivat, dar emailul nu a putut fi trimis:\n{e}")

            win.destroy()
            self.refresh_istoric()

        ctk.CTkButton(frame, text="Confirma GATA + Trimite Email", width=320, height=45,
                      font=self._font(1, bold=True), fg_color="green", hover_color="darkgreen",
                      command=confirma).pack(pady=25)

    def editeaza_deviz(self, deviz_id):
        deviz = database.get_deviz_by_id(deviz_id)
        if not deviz:
            messagebox.showerror("Eroare", "Devizul nu exista!")
            return

        win = ctk.CTkToplevel(self)
        win.title(f"Editeaza Deviz #{deviz.get('numar_deviz')}")
        win.geometry("850x800")
        win.grab_set()

        frame = ctk.CTkScrollableFrame(win)
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(frame, text=f"Editare Deviz #{deviz.get('numar_deviz')}",
                     font=self._font(3, bold=True)).pack(pady=10)

        ctk.CTkLabel(frame, text="Nume client:", font=self._font()).pack(anchor="w", pady=(10, 2))
        entry_nume = ctk.CTkEntry(frame, width=600, height=35, font=self._font())
        entry_nume.insert(0, deviz.get("nume_client", "") or "")
        entry_nume.pack(pady=5)

        ctk.CTkLabel(frame, text="Email client:", font=self._font()).pack(anchor="w", pady=(10, 2))
        entry_email = ctk.CTkEntry(frame, width=600, height=35, font=self._font())
        entry_email.insert(0, deviz.get("email_client", "") or "")
        entry_email.pack(pady=5)

        ctk.CTkLabel(frame, text="Telefon:", font=self._font()).pack(anchor="w", pady=(10, 2))
        entry_telefon = ctk.CTkEntry(frame, width=600, height=35, font=self._font())
        entry_telefon.insert(0, deviz.get("telefon", "") or "")
        entry_telefon.pack(pady=5)

        ctk.CTkLabel(frame, text="Bicicleta:", font=self._font()).pack(anchor="w", pady=(10, 2))
        entry_bicicleta = ctk.CTkEntry(frame, width=600, height=35, font=self._font())
        entry_bicicleta.insert(0, deviz.get("bicicleta", "") or "")
        entry_bicicleta.pack(pady=5)

        ctk.CTkLabel(frame, text="Mecanic (creare):", font=self._font()).pack(anchor="w", pady=(10, 2))
        entry_mecanic = ctk.CTkEntry(frame, width=600, height=35, font=self._font())
        entry_mecanic.insert(0, deviz.get("mecanic_creare", "") or "")
        entry_mecanic.pack(pady=5)

        ctk.CTkLabel(frame, text="Reparatii solicitate / Defectiuni:", font=self._font()).pack(anchor="w", pady=(15, 2))
        text_reparatii = ctk.CTkTextbox(frame, width=750, height=80, font=self._font())
        text_reparatii.insert("1.0", deviz.get("reparatii", "") or "")
        text_reparatii.pack(pady=5)

        servicii_existente = []
        try:
            servicii_existente = json.loads(deviz.get("servicii_json") or "[]")
        except Exception:
            servicii_existente = []

        tva_procent = _to_float(deviz.get("tva_procent", 19), 19.0)

        manopera_existenta = [s for s in servicii_existente if _to_float(s.get("manopera", 0)) > 0]
        piese_existente = [s for s in servicii_existente if _to_float(s.get("piese", 0)) > 0]

        manopera_rows = []
        piese_rows = []

        lbl_total_manopera = ctk.CTkLabel(frame, text="Total manopera (cu TVA): 0.00 LEI",
                                          font=self._font(1, bold=True), text_color="lightgreen")
        lbl_total_manopera.pack(anchor="e", padx=50, pady=(5, 5))

        lbl_total_piese = ctk.CTkLabel(frame, text="Total piese (cu TVA): 0.00 LEI",
                                       font=self._font(1, bold=True), text_color="lightgreen")
        lbl_total_piese.pack(anchor="e", padx=50, pady=(5, 5))

        lbl_total_general = ctk.CTkLabel(frame, text="TOTAL GENERAL: 0.00 LEI",
                                         font=self._font(3, bold=True), text_color="lightgreen")
        lbl_total_general.pack(pady=15)

        def recalculeaza_total_edit():
            total_m = 0.0
            for r in manopera_rows:
                suma = _to_float(r["entry_pret"].get().replace(",", "."))
                total_m += suma
            total_p = 0.0
            for r in piese_rows:
                suma = _to_float(r["entry_pret"].get().replace(",", "."))
                total_p += suma
            lbl_total_manopera.configure(text=f"Total manopera (cu TVA): {total_m:.2f} LEI")
            lbl_total_piese.configure(text=f"Total piese (cu TVA): {total_p:.2f} LEI")
            lbl_total_general.configure(text=f"TOTAL GENERAL: {total_m + total_p:.2f} LEI")

        ctk.CTkLabel(frame, text="Manopera:", font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(20, 5))

        manopera_frame = ctk.CTkFrame(frame)
        manopera_frame.pack(fill="x", pady=5)

        manopera_list = ctk.CTkFrame(manopera_frame, fg_color="transparent")
        manopera_list.pack(fill="x")

        def adauga_manopera(nume="", suma_cu_tva=""):
            row = ctk.CTkFrame(manopera_list)
            row.pack(fill="x", pady=3)

            entry_n = ctk.CTkEntry(row, width=380, height=35, font=self._font(),
                                   placeholder_text="Ex: Schimb lant")
            entry_n.insert(0, nume)
            entry_n.pack(side="left", padx=5)

            entry_p = ctk.CTkEntry(row, width=130, height=35, font=self._font(),
                                   placeholder_text="Suma cu TVA")
            entry_p.insert(0, suma_cu_tva)
            entry_p.pack(side="left", padx=5)

            lbl_t = ctk.CTkLabel(row, text="0.00", width=110, font=self._font())
            lbl_t.pack(side="left", padx=5)

            lbl_b = ctk.CTkLabel(row, text="0.00", width=110, font=self._font(),
                                 text_color="lightgreen")
            lbl_b.pack(side="left", padx=5)

            def sterge():
                row.destroy()
                manopera_rows[:] = [r for r in manopera_rows if r["row_frame"] != row]
                recalculeaza_total_edit()

            ctk.CTkButton(row, text="X", width=50, height=35, fg_color="darkred", hover_color="red",
                          font=self._font(), command=sterge).pack(side="left", padx=5)

            def recalc(_=None):
                suma = _to_float(entry_p.get().replace(",", "."))
                baza, tva, _ = _extrage_tva(suma, tva_procent)
                lbl_t.configure(text=f"{tva:.2f}")
                lbl_b.configure(text=f"{baza:.2f}")
                recalculeaza_total_edit()

            entry_p.bind("<KeyRelease>", recalc)

            manopera_rows.append({"row_frame": row, "entry_nume": entry_n, "entry_pret": entry_p})
            recalc()

        ctk.CTkButton(frame, text="+ Adauga manopera", width=200, height=35,
                      font=self._font(), command=adauga_manopera).pack(pady=5)

        for s in manopera_existenta:
            baza = _to_float(s.get("manopera", 0))
            suma_cu_tva = baza * (1 + tva_procent / 100.0)
            adauga_manopera(s.get("nume", ""), f"{suma_cu_tva:.2f}")

        ctk.CTkLabel(frame, text="Piese:", font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(20, 5))

        piese_frame = ctk.CTkFrame(frame)
        piese_frame.pack(fill="x", pady=5)

        piese_list = ctk.CTkFrame(piese_frame, fg_color="transparent")
        piese_list.pack(fill="x")

        def adauga_piesa(nume="", suma_cu_tva=""):
            row = ctk.CTkFrame(piese_list)
            row.pack(fill="x", pady=3)

            entry_n = ctk.CTkEntry(row, width=380, height=35, font=self._font(),
                                   placeholder_text="Ex: Lant Shimano")
            entry_n.insert(0, nume)
            entry_n.pack(side="left", padx=5)

            entry_p = ctk.CTkEntry(row, width=130, height=35, font=self._font(),
                                   placeholder_text="Suma cu TVA")
            entry_p.insert(0, suma_cu_tva)
            entry_p.pack(side="left", padx=5)

            lbl_t = ctk.CTkLabel(row, text="0.00", width=110, font=self._font())
            lbl_t.pack(side="left", padx=5)

            lbl_b = ctk.CTkLabel(row, text="0.00", width=110, font=self._font(),
                                 text_color="lightgreen")
            lbl_b.pack(side="left", padx=5)

            def sterge():
                row.destroy()
                piese_rows[:] = [r for r in piese_rows if r["row_frame"] != row]
                recalculeaza_total_edit()

            ctk.CTkButton(row, text="X", width=50, height=35, fg_color="darkred", hover_color="red",
                          font=self._font(), command=sterge).pack(side="left", padx=5)

            def recalc(_=None):
                suma = _to_float(entry_p.get().replace(",", "."))
                baza, tva, _ = _extrage_tva(suma, tva_procent)
                lbl_t.configure(text=f"{tva:.2f}")
                lbl_b.configure(text=f"{baza:.2f}")
                recalculeaza_total_edit()

            entry_p.bind("<KeyRelease>", recalc)

            piese_rows.append({"row_frame": row, "entry_nume": entry_n, "entry_pret": entry_p})
            recalc()

        ctk.CTkButton(frame, text="+ Adauga piesa", width=200, height=35,
                      font=self._font(), command=adauga_piesa).pack(pady=5)

        for s in piese_existente:
            baza = _to_float(s.get("piese", 0))
            suma_cu_tva = baza * (1 + tva_procent / 100.0)
            adauga_piesa(s.get("nume", ""), f"{suma_cu_tva:.2f}")

        recalculeaza_total_edit()

        ctk.CTkLabel(frame, text="Poze (optional - poti inlocui):", font=self._font(1, bold=True), text_color="lightblue").pack(anchor="w", pady=(15, 5))

        poze_noi = {
            "bicicleta": deviz.get("poza_bicicleta"),
            "defectiune": deviz.get("poza_defectiune"),
            "reparatie": deviz.get("poza_reparatie"),
        }

        poze_frame = ctk.CTkFrame(frame, fg_color="transparent")
        poze_frame.pack(pady=5)

        lbl_poze_status = ctk.CTkLabel(frame, text="", font=self._font(-1), text_color="gray")
        lbl_poze_status.pack(pady=5)

        def incarca_poza_edit(tip):
            cale = filedialog.askopenfilename(
                title=f"Inlocuieste poza ({tip})",
                filetypes=[("Imagini", "*.jpg *.jpeg *.png")]
            )
            if not cale:
                return
            nume_f = f"deviz_{deviz_id}_{tip}_edit_{os.path.basename(cale)}"
            destinatie = os.path.join(POZE_DIR, nume_f)
            shutil.copy(cale, destinatie)
            poze_noi[tip] = destinatie
            lbl_poze_status.configure(text=f"Poza {tip} a fost inlocuita.", text_color="green")

        for i, tip in enumerate(["poza 1", "poza 2", "poza 3"]):
            ctk.CTkButton(poze_frame, text=f"Inlocuieste {tip}", width=200, height=35,
                          font=self._font(),
                          command=lambda t=tip: incarca_poza_edit(t)
                          ).grid(row=0, column=i, padx=10)

        def salveaza():
            nume = entry_nume.get().strip()
            email = entry_email.get().strip()
            telefon = entry_telefon.get().strip()
            bicicleta = entry_bicicleta.get().strip()
            mecanic = entry_mecanic.get().strip()
            reparatii_text = text_reparatii.get("1.0", "end").strip()

            if not all([nume, email, telefon, bicicleta]):
                messagebox.showerror("Eroare", "Completeaza toate campurile obligatorii!")
                return

            servicii = []
            total_general = 0.0

            for r in manopera_rows:
                nume_s = r["entry_nume"].get().strip()
                if not nume_s:
                    continue
                suma = _to_float(r["entry_pret"].get().replace(",", "."))
                baza, tva, _ = _extrage_tva(suma, tva_procent)
                total_general += suma
                servicii.append({"nume": nume_s, "manopera": baza, "piese": 0.0})

            for r in piese_rows:
                nume_s = r["entry_nume"].get().strip()
                if not nume_s:
                    continue
                suma = _to_float(r["entry_pret"].get().replace(",", "."))
                baza, tva, _ = _extrage_tva(suma, tva_procent)
                total_general += suma
                servicii.append({"nume": nume_s, "manopera": 0.0, "piese": baza})

            if total_general <= 0:
                messagebox.showerror("Eroare", "Totalul devizului trebuie sa fie mai mare decat 0!")
                return

            # Pozele sunt optionale - salvam None daca nu exista
            data_edit = {
                "nume_client": nume,
                "email_client": email,
                "telefon": telefon,
                "bicicleta": bicicleta,
                "reparatii": reparatii_text,
                "servicii_json": json.dumps(servicii, ensure_ascii=False),
                "tva_procent": tva_procent,
                "total_lei": total_general,
                "mecanic_creare": mecanic,
                "poza_bicicleta": os.path.basename(poze_noi["bicicleta"]) if poze_noi["bicicleta"] else None,
                "poza_defectiune": os.path.basename(poze_noi["defectiune"]) if poze_noi["defectiune"] else None,
                "poza_reparatie": os.path.basename(poze_noi["reparatie"]) if poze_noi["reparatie"] else None,
            }

            database.actualizeaza_deviz(deviz_id, data_edit)

            deviz_updated = database.get_deviz_by_id(deviz_id)
            pdf_path = pdf_generator.genereaza_pdf(deviz_updated)
            database.actualizeaza_pdf_path(deviz_id, pdf_path)

            messagebox.showinfo("Succes", "Devizul a fost actualizat!")
            win.destroy()
            self.refresh_istoric()

        ctk.CTkButton(frame, text="Salveaza Modificari", width=300, height=45,
                      font=self._font(2, bold=True), fg_color="green", hover_color="darkgreen",
                      command=salveaza).pack(pady=20)

    # ============================================================
    # TAB 3 - SETARI
    # ============================================================
    def build_tab_setari(self):
        frame = ctk.CTkFrame(self.tab_setari)
        frame.pack(fill="both", expand=True, padx=30, pady=30)

        ctk.CTkLabel(frame, text="Setari Aplicatie",
                     font=self._font(5, bold=True)).pack(pady=20)

        ctk.CTkLabel(frame, text="Urmatorul numar de deviz:",
                     font=self._font()).pack(pady=(20, 5))
        self.entry_numar_setari = ctk.CTkEntry(frame, width=250, height=35, font=self._font())
        self.entry_numar_setari.insert(0, str(settings['next_invoice']))
        self.entry_numar_setari.pack(pady=8)

        ctk.CTkButton(frame, text="Actualizeaza numarul", width=220, height=35,
                      font=self._font(),
                      command=self.actualizeaza_numar).pack(pady=10)

        ctk.CTkLabel(frame, text="-" * 70).pack(pady=25)

        ctk.CTkLabel(frame, text="Procent TVA (%):",
                     font=self._font()).pack(pady=(10, 5))
        self.entry_tva = ctk.CTkEntry(frame, width=250, height=35, font=self._font())
        self.entry_tva.insert(0, str(settings.get('tva_procent', 19)))
        self.entry_tva.pack(pady=8)

        ctk.CTkButton(frame, text="Salveaza TVA", width=220, height=35,
                      font=self._font(),
                      command=self.salveaza_tva).pack(pady=10)

        ctk.CTkLabel(frame, text="-" * 70).pack(pady=25)

        ctk.CTkLabel(frame, text="Adresa Gmail (expeditor):",
                     font=self._font()).pack(pady=(10, 5))
        self.entry_gmail_user = ctk.CTkEntry(frame, width=450, height=35, font=self._font())
        self.entry_gmail_user.insert(0, settings.get('gmail_user', ''))
        self.entry_gmail_user.pack(pady=8)

        ctk.CTkLabel(frame, text="Parola de aplicatie Gmail (16 caractere):",
                     font=self._font()).pack(pady=(10, 5))
        self.entry_gmail_pass = ctk.CTkEntry(frame, width=450, height=35, show="*", font=self._font())
        self.entry_gmail_pass.insert(0, settings.get('gmail_pass', ''))
        self.entry_gmail_pass.pack(pady=8)

        ctk.CTkLabel(
            frame,
            text="Activeaza 2FA pe contul Google si genereaza o 'App Password' din myaccount.google.com/apppasswords",
            font=self._font(-2), text_color="gray"
        ).pack(pady=10)

        ctk.CTkButton(frame, text="Salveaza credentiale Gmail", width=250, height=40,
                      font=self._font(1, bold=True),
                      command=self.salveaza_gmail).pack(pady=20)
        ctk.CTkLabel(frame, text="-" * 70).pack(pady=25)

        ctk.CTkButton(frame, text="Deschide folderul Arhiva", width=250, height=40,
                      font=self._font(1, bold=True),
                      command=self.deschide_arhiva).pack(pady=10)

    def deschide_arhiva(self):
        try:
            if os.name == "nt":
                os.startfile(ARHIVA_DIR)
            else:
                os.system(f'xdg-open "{ARHIVA_DIR}"')
        except Exception as e:
            messagebox.showerror("Eroare", f"Nu s-a putut deschide folderul:\n{e}")

    def actualizeaza_numar(self):
        try:
            nou = int(self.entry_numar_setari.get().strip())
            settings['next_invoice'] = nou
            save_settings(settings)
            self.lbl_numar.configure(text=f"Numar Deviz curent: {nou}")
            messagebox.showinfo("Succes", f"Numarul a fost setat la {nou}.")
        except ValueError:
            messagebox.showerror("Eroare", "Introdu un numar valid!")

    def salveaza_tva(self):
        try:
            tva = float(self.entry_tva.get().replace(",", ".").strip())
            if tva < 0 or tva > 100:
                raise ValueError
            settings['tva_procent'] = tva
            save_settings(settings)
            messagebox.showinfo("Succes", f"TVA setat la {tva}%.")
            self.tabview.delete("Deviz Nou")
            self.tab_nou = self.tabview.add("Deviz Nou")
            self.build_tab_nou()
        except ValueError:
            messagebox.showerror("Eroare", "Introdu un procent valid intre 0 si 100!")

    def salveaza_gmail(self):
        settings['gmail_user'] = self.entry_gmail_user.get().strip()
        settings['gmail_pass'] = self.entry_gmail_pass.get().strip()
        save_settings(settings)
        messagebox.showinfo("Succes", "Credentialele Gmail au fost salvate!")


if __name__ == "__main__":
    app = BikeApp()
    app.mainloop()