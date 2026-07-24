import sys
import os
import winreg
import tkinter as tk
from tkinter import ttk, colorchooser, font, messagebox, filedialog
from PIL import Image, ImageTk, ImageDraw, ImageFont, ImageEnhance, ImageFilter, ImageOps
import piexif

def obtenir_donnees_exif(chemin_image):
    """Extrait et formate les données EXIF d'une photo."""
    exif_data = {
        "camera": "", "lens": "", "focal": "",
        "aperture": "", "speed": "", "iso": "", "date": ""
    }
    
    try:
        raw_exif = piexif.load(chemin_image)
        
        make = raw_exif["0th"].get(piexif.ImageIFD.Make, b"").decode('utf-8', errors='ignore').strip()
        model = raw_exif["0th"].get(piexif.ImageIFD.Model, b"").decode('utf-8', errors='ignore').strip()
        if model:
            exif_data["camera"] = model if not make or make in model else f"{make} {model}"
            
        if "Exif" in raw_exif:
            exif_ifd = raw_exif["Exif"]
            lens = exif_ifd.get(piexif.ExifIFD.LensModel, b"").decode('utf-8', errors='ignore').strip()
            if lens: exif_data["lens"] = lens
                
            focal_tuple = exif_ifd.get(piexif.ExifIFD.FocalLength)
            if focal_tuple and focal_tuple[1] != 0:
                focal_val = focal_tuple[0] / focal_tuple[1]
                exif_data["focal"] = f"{int(focal_val)}mm" if focal_val.is_integer() else f"{focal_val:.1f}mm"
                
            fn_tuple = exif_ifd.get(piexif.ExifIFD.FNumber)
            if fn_tuple and fn_tuple[1] != 0:
                fn_val = fn_tuple[0] / fn_tuple[1]
                exif_data["aperture"] = f"f/{fn_val:.1f}".rstrip('0').rstrip('.')
                
            exp_tuple = exif_ifd.get(piexif.ExifIFD.ExposureTime)
            if exp_tuple and exp_tuple[1] != 0:
                n, d = exp_tuple
                if n >= d:
                    exif_data["speed"] = f"{n/d:.1f}s".rstrip('0').rstrip('.')
                else:
                    exif_data["speed"] = f"1/{int(d/n)}s"
                    
            iso_val = exif_ifd.get(piexif.ExifIFD.ISOSpeedRatings)
            if iso_val: exif_data["iso"] = f"ISO {iso_val}"
                
            date_str = exif_ifd.get(piexif.ExifIFD.DateTimeOriginal, b"").decode('utf-8', errors='ignore').strip()
            if date_str:
                parts = date_str.split(" ")[0].split(":")
                if len(parts) == 3:
                    exif_data["date"] = f"{parts[2]}/{parts[1]}/{parts[0]}"
                    
    except Exception:
        pass
        
    return exif_data

def formater_texte_dynamique(texte_patron, infos_exif):
    """Remplace les balises {camera}, {iso}, etc. par leurs valeurs réelles."""
    res = texte_patron
    res = res.replace("{camera}", infos_exif.get("camera", ""))
    res = res.replace("{lens}", infos_exif.get("lens", ""))
    res = res.replace("{focal}", infos_exif.get("focal", ""))
    res = res.replace("{aperture}", infos_exif.get("aperture", ""))
    res = res.replace("{speed}", infos_exif.get("speed", ""))
    res = res.replace("{iso}", infos_exif.get("iso", ""))
    res = res.replace("{date}", infos_exif.get("date", ""))
    return " ".join(res.split())

def trouver_fichier_police(nom_police):
    """Recherche le fichier .ttf/.otf dans Windows."""
    dossiers_fonts = [
        os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
        os.path.expanduser("~\\AppData\\Local\\Microsoft\\Windows\\Fonts")
    ]
    
    cles_registre = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
    ]
    
    nom_cherche = nom_police.lower().strip()
    
    for hkey, chemin_cle in cles_registre:
        try:
            avec_cle = winreg.OpenKey(hkey, chemin_cle)
            i = 0
            while True:
                try:
                    nom_reg, valeur_reg, _ = winreg.EnumValue(avec_cle, i)
                    nom_propre = nom_reg.replace(" (TrueType)", "").replace(" (OpenType)", "").strip().lower()
                    
                    if nom_cherche == nom_propre or nom_cherche in nom_propre:
                        for dossier in dossiers_fonts:
                            chemin_test = os.path.join(dossier, valeur_reg) if not os.path.isabs(valeur_reg) else valeur_reg
                            if os.path.exists(chemin_test):
                                winreg.CloseKey(avec_cle)
                                return chemin_test
                    i += 1
                except OSError:
                    break
            winreg.CloseKey(avec_cle)
        except Exception:
            pass
            
    for dossier in dossiers_fonts:
        if os.path.exists(dossier):
            for f in os.listdir(dossier):
                if f.lower().startswith(nom_cherche.replace(" ", "")) and f.lower().endswith(('.ttf', '.otf', '.ttc')):
                    return os.path.join(dossier, f)
                    
    return None

class StudioCadreApp:
    def __init__(self, root, file_paths):
        self.root = root
        self.file_paths = file_paths
        self.current_index = 0
        self.infos_exif_courantes = {}
        
        self.root.title("Studio Cadre V2 — Multi-Bordures, Logo & Ombre Portée")
        self.root.geometry("1280x920")
        self.root.minsize(1000, 720)

        try:
            toutes_polices = list(font.families())
            self.noms_polices = sorted(list(set(toutes_polices)))
        except Exception:
            self.noms_polices = ["Arial", "Georgia", "Times New Roman"]

        # 1. Bordures Multiples
        self.bordures = [
            {"taille": 3, "couleur": "#000000"},
            {"taille": 45, "couleur": "#FFFFFF"}
        ]

        # 2. Ombre Portée
        self.afficher_ombre = tk.BooleanVar(value=False)
        self.flou_ombre = tk.IntVar(value=15)
        self.opacite_ombre = tk.IntVar(value=60)
        self.off_x_ombre = tk.IntVar(value=15)
        self.off_y_ombre = tk.IntVar(value=15)

        # 3. Logo PNG
        self.afficher_logo = tk.BooleanVar(value=False)
        self.chemin_logo = tk.StringVar(value="")
        self.echelle_logo = tk.IntVar(value=12)
        self.opacite_logo = tk.IntVar(value=80)
        self.pos_logo = tk.StringVar(value="SouthEast")
        self.off_x_logo = tk.IntVar(value=15)
        self.off_y_logo = tk.IntVar(value=15)
        self.img_logo_raw = None

        # 4. Texte Libre
        self.afficher_texte = tk.BooleanVar(value=True)
        self.texte_filigrane = tk.StringVar(value="")
        self.couleur_texte = "#000000"
        self.police_texte = tk.StringVar(value="Georgia")
        self.taille_police_texte = tk.IntVar(value=30)
        self.pos_texte = tk.StringVar(value="SouthEast")
        self.off_x_texte = tk.IntVar(value=10)
        self.off_y_texte = tk.IntVar(value=10)

        # 5. EXIF
        self.afficher_exif = tk.BooleanVar(value=True)
        self.patron_exif = tk.StringVar(value="{camera} — {focal} {aperture} {speed} {iso}")
        self.couleur_exif = "#555555"
        self.police_exif = tk.StringVar(value="Arial")
        self.taille_police_exif = tk.IntVar(value=20)
        self.pos_exif = tk.StringVar(value="SouthWest")
        self.off_x_exif = tk.IntVar(value=10)
        self.off_y_exif = tk.IntVar(value=10)

        if "Georgia" in self.noms_polices: self.police_texte.set("Georgia")
        if "Arial" in self.noms_polices: self.police_exif.set("Arial")

        self.setup_ui()
        self.charger_photo_courante()

    def setup_ui(self):
        self.main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        sidebar = ttk.Frame(self.main_paned, width=420)
        self.main_paned.add(sidebar, weight=0)

        # SECTION BORDURES MULTIPLES
        lbl_frame = ttk.LabelFrame(sidebar, text=" Bordures Multiples ", padding=6)
        lbl_frame.pack(fill=tk.X, pady=4)

        self.tree_bordures = ttk.Treeview(lbl_frame, columns=("num", "taille", "couleur"), show="headings", height=3)
        self.tree_bordures.heading("num", text="#")
        self.tree_bordures.heading("taille", text="Épaisseur")
        self.tree_bordures.heading("couleur", text="Couleur")
        
        self.tree_bordures.column("num", width=30, anchor="center")
        self.tree_bordures.column("taille", width=90, anchor="center")
        self.tree_bordures.column("couleur", width=90, anchor="center")
        self.tree_bordures.pack(fill=tk.X, pady=2)
        self.tree_bordures.bind("<<TreeviewSelect>>", self.sur_selection_bordure)

        frame_ctrl_b = ttk.Frame(lbl_frame)
        frame_ctrl_b.pack(fill=tk.X, pady=2)

        ttk.Label(frame_ctrl_b, text="Taille:").grid(row=0, column=0, padx=2)
        self.var_b_taille = tk.IntVar(value=10)
        spin_b = ttk.Spinbox(frame_ctrl_b, from_=0, to=300, textvariable=self.var_b_taille, width=5)
        spin_b.grid(row=0, column=1, padx=2)

        self.btn_b_col = ttk.Button(frame_ctrl_b, text="Couleur", command=self.choisir_couleur_bordure_active)
        self.btn_b_col.grid(row=0, column=2, padx=2)
        self.temp_couleur_b = "#FFFFFF"

        btn_add_b = ttk.Button(frame_ctrl_b, text="+ Add", command=self.ajouter_bordure)
        btn_add_b.grid(row=0, column=3, padx=2)

        btn_del_b = ttk.Button(frame_ctrl_b, text="Del", command=self.supprimer_bordure)
        btn_del_b.grid(row=0, column=4, padx=2)

        self.rafraichir_liste_bordures()

        # Onglets de configuration
        self.notebook = ttk.Notebook(sidebar)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=6)

        positions = [("Bas Droite", "SouthEast"), ("Bas Gauche", "SouthWest"), ("Bas Centre", "South"), ("Haut Droite", "NorthEast"), ("Haut Gauche", "NorthWest")]

        # === TAB 1 : OMBRE PORTÉE ===
        tab_ombre = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab_ombre, text=" Ombre ")

        ttk.Checkbutton(tab_ombre, text="Activer l'Ombre Portée", variable=self.afficher_ombre, command=self.actualiser_apercu).pack(anchor=tk.W, pady=(0,4))

        ttk.Label(tab_ombre, text="Rayon de flou :").pack(anchor=tk.W, pady=(6,0))
        ttk.Scale(tab_ombre, from_=2, to=60, variable=self.flou_ombre, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        ttk.Label(tab_ombre, text="Opacité (%) :").pack(anchor=tk.W, pady=(6,0))
        ttk.Scale(tab_ombre, from_=10, to=100, variable=self.opacite_ombre, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        ttk.Label(tab_ombre, text="Décalage X / Y :").pack(anchor=tk.W, pady=(6,0))
        ttk.Scale(tab_ombre, from_=-100, to=100, variable=self.off_x_ombre, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)
        ttk.Scale(tab_ombre, from_=-100, to=100, variable=self.off_y_ombre, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        # === TAB 2 : LOGO PNG ===
        tab_logo = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab_logo, text=" Logo PNG ")

        ttk.Checkbutton(tab_logo, text="Activer le Logo PNG", variable=self.afficher_logo, command=self.actualiser_apercu).pack(anchor=tk.W, pady=(0,4))

        frame_file_logo = ttk.Frame(tab_logo)
        frame_file_logo.pack(fill=tk.X, pady=4)
        ttk.Entry(frame_file_logo, textvariable=self.chemin_logo, state="readonly").pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0,4))
        ttk.Button(frame_file_logo, text="Parcourir...", command=self.sélectionner_fichier_logo).pack(side=tk.RIGHT)

        ttk.Label(tab_logo, text="Taille du logo (% photo) :").pack(anchor=tk.W, pady=(6,0))
        ttk.Scale(tab_logo, from_=2, to=50, variable=self.echelle_logo, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        ttk.Label(tab_logo, text="Opacité (%) :").pack(anchor=tk.W, pady=(6,0))
        ttk.Scale(tab_logo, from_=10, to=100, variable=self.opacite_logo, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        ttk.Label(tab_logo, text="Position :").pack(anchor=tk.W, pady=(6,0))
        for label, val in positions:
            ttk.Radiobutton(tab_logo, text=label, value=val, variable=self.pos_logo, command=self.actualiser_apercu).pack(anchor=tk.W)

        ttk.Label(tab_logo, text="Décalage X / Y :").pack(anchor=tk.W, pady=(6,0))
        ttk.Scale(tab_logo, from_=-200, to=200, variable=self.off_x_logo, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)
        ttk.Scale(tab_logo, from_=-200, to=200, variable=self.off_y_logo, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        # === TAB 3 : TEXTE ===
        tab_txt = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab_txt, text=" Filigrane Texte ")

        ttk.Checkbutton(tab_txt, text="Activer le texte libre", variable=self.afficher_texte, command=self.actualiser_apercu).pack(anchor=tk.W, pady=(0,4))
        
        ttk.Label(tab_txt, text="Texte :").pack(anchor=tk.W)
        entry_txt = ttk.Entry(tab_txt, textvariable=self.texte_filigrane)
        entry_txt.pack(fill=tk.X, pady=2)
        entry_txt.bind("<KeyRelease>", lambda e: self.actualiser_apercu())

        ttk.Label(tab_txt, text="Police :").pack(anchor=tk.W, pady=(4,0))
        combo_font_txt = ttk.Combobox(tab_txt, textvariable=self.police_texte, values=self.noms_polices, state="readonly")
        combo_font_txt.pack(fill=tk.X, pady=2)
        combo_font_txt.bind("<<ComboboxSelected>>", lambda e: self.actualiser_apercu())

        ttk.Label(tab_txt, text="Taille :").pack(anchor=tk.W, pady=(4,0))
        ttk.Scale(tab_txt, from_=10, to=150, variable=self.taille_police_texte, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        ttk.Button(tab_txt, text="Couleur du Texte", command=self.choisir_couleur_texte).pack(fill=tk.X, pady=4)

        ttk.Label(tab_txt, text="Position :").pack(anchor=tk.W, pady=(4,0))
        for label, val in positions:
            ttk.Radiobutton(tab_txt, text=label, value=val, variable=self.pos_texte, command=self.actualiser_apercu).pack(anchor=tk.W)

        ttk.Label(tab_txt, text="Décalage X / Y :").pack(anchor=tk.W, pady=(4,0))
        ttk.Scale(tab_txt, from_=-200, to=200, variable=self.off_x_texte, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)
        ttk.Scale(tab_txt, from_=-200, to=200, variable=self.off_y_texte, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        # === TAB 4 : EXIF ===
        tab_exif = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab_exif, text=" EXIF ")

        ttk.Checkbutton(tab_exif, text="Afficher les métadonnées EXIF", variable=self.afficher_exif, command=self.actualiser_apercu).pack(anchor=tk.W, pady=(0,4))

        ttk.Label(tab_exif, text="Modèle EXIF :").pack(anchor=tk.W)
        entry_exif = ttk.Entry(tab_exif, textvariable=self.patron_exif)
        entry_exif.pack(fill=tk.X, pady=2)
        entry_exif.bind("<KeyRelease>", lambda e: self.actualiser_apercu())

        frame_tags = ttk.Frame(tab_exif)
        frame_tags.pack(fill=tk.X, pady=4)
        balises = [("+ Boîtier", "{camera}"), ("+ Objectif", "{lens}"), ("+ Focale", "{focal}"), ("+ Ouverture", "{aperture}"), ("+ Vitesse", "{speed}"), ("+ ISO", "{iso}"), ("+ Date", "{date}")]
        for idx, (lib, code) in enumerate(balises):
            r, c = divmod(idx, 2)
            ttk.Button(frame_tags, text=lib, command=lambda cd=code: self.inserer_balise_exif(cd)).grid(row=r, column=c, padx=2, pady=2, sticky="ew")

        ttk.Label(tab_exif, text="Police EXIF :").pack(anchor=tk.W, pady=(4,0))
        combo_font_exif = ttk.Combobox(tab_exif, textvariable=self.police_exif, values=self.noms_polices, state="readonly")
        combo_font_exif.pack(fill=tk.X, pady=2)
        combo_font_exif.bind("<<ComboboxSelected>>", lambda e: self.actualiser_apercu())

        ttk.Label(tab_exif, text="Taille EXIF :").pack(anchor=tk.W, pady=(4,0))
        ttk.Scale(tab_exif, from_=10, to=150, variable=self.taille_police_exif, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        ttk.Button(tab_exif, text="Couleur EXIF", command=self.choisir_couleur_exif).pack(fill=tk.X, pady=4)

        ttk.Label(tab_exif, text="Position EXIF :").pack(anchor=tk.W, pady=(4,0))
        for label, val in positions:
            ttk.Radiobutton(tab_exif, text=label, value=val, variable=self.pos_exif, command=self.actualiser_apercu).pack(anchor=tk.W)

        ttk.Label(tab_exif, text="Décalage X / Y EXIF :").pack(anchor=tk.W, pady=(4,0))
        ttk.Scale(tab_exif, from_=-200, to=200, variable=self.off_x_exif, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)
        ttk.Scale(tab_exif, from_=-200, to=200, variable=self.off_y_exif, command=lambda e: self.actualiser_apercu()).pack(fill=tk.X)

        # Actions
        action_frame = ttk.Frame(sidebar, padding=8)
        action_frame.pack(fill=tk.X, side=tk.BOTTOM)

        btn_passer = tk.Button(action_frame, text="Zapper / Passer ➔", bg="#d9534f", fg="white", font=("Arial", 10, "bold"), command=self.passer_photo)
        btn_passer.pack(fill=tk.X, pady=3)

        btn_valider = tk.Button(action_frame, text="✔ Appliquer & Enregistrer", bg="#5cb85c", fg="white", font=("Arial", 11, "bold"), command=self.appliquer_et_enregistrer)
        btn_valider.pack(fill=tk.X, pady=3)

        self.lbl_compteur = ttk.Label(action_frame, text="", font=("Arial", 9, "italic"))
        self.lbl_compteur.pack(pady=3)

        # Canvas & Bar EXIF
        right_panel = ttk.Frame(self.main_paned)
        self.main_paned.add(right_panel, weight=1)

        self.canvas = tk.Canvas(right_panel, bg="#222222", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda e: self.actualiser_apercu())

        self.lbl_exif_info = ttk.Label(right_panel, text="", font=("Consolas", 9), background="#1a1a1a", foreground="#00ffcc", padding=5)
        self.lbl_exif_info.pack(fill=tk.X, side=tk.BOTTOM)

    # --- GESTION BORDURES ---
    def rafraichir_liste_bordures(self):
        for item in self.tree_bordures.get_children():
            self.tree_bordures.delete(item)
        for idx, b in enumerate(self.bordures, 1):
            self.tree_bordures.insert("", tk.END, values=(idx, f"{b['taille']} px", b["couleur"]))
        self.actualiser_apercu()

    def ajouter_bordure(self):
        t = self.var_b_taille.get()
        c = self.temp_couleur_b
        if t > 0:
            self.bordures.append({"taille": t, "couleur": c})
            self.rafraichir_liste_bordures()

    def supprimer_bordure(self):
        sel = self.tree_bordures.selection()
        if sel:
            idx = self.tree_bordures.index(sel[0])
            del self.bordures[idx]
            self.rafraichir_liste_bordures()

    def sur_selection_bordure(self, event):
        sel = self.tree_bordures.selection()
        if sel:
            idx = self.tree_bordures.index(sel[0])
            b = self.bordures[idx]
            self.var_b_taille.set(b["taille"])
            self.temp_couleur_b = b["couleur"]

    def choisir_couleur_bordure_active(self):
        color = colorchooser.askcolor(initialcolor=self.temp_couleur_b)[1]
        if color:
            self.temp_couleur_b = color
            sel = self.tree_bordures.selection()
            if sel:
                idx = self.tree_bordures.index(sel[0])
                self.bordures[idx]["couleur"] = color
                self.bordures[idx]["taille"] = self.var_b_taille.get()
                self.rafraichir_liste_bordures()

    # --- OMBRE PORTÉE ---
    def appliquer_ombre_portee(self, img_src, ratio=1.0):
        if not self.afficher_ombre.get():
            return img_src

        w, h = img_src.size
        blur_r = max(1, int(self.flou_ombre.get() * ratio))
        off_x = int(self.off_x_ombre.get() * ratio)
        off_y = int(self.off_y_ombre.get() * ratio)
        alpha_val = int((self.opacite_ombre.get() / 100.0) * 255)

        pad_x = abs(off_x) + blur_r * 2
        pad_y = abs(off_y) + blur_r * 2

        tot_w = w + pad_x
        tot_h = h + pad_y

        bg_col = self.bordures[0]["couleur"] if self.bordures else "#FFFFFF"
        canvas = Image.new("RGB", (tot_w, tot_h), bg_col)

        shadow_layer = Image.new("RGBA", (tot_w, tot_h), (0, 0, 0, 0))
        shadow_block = Image.new("RGBA", (w, h), (0, 0, 0, alpha_val))

        pos_shadow = (blur_r + max(0, off_x), blur_r + max(0, off_y))
        shadow_layer.paste(shadow_block, pos_shadow)
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(blur_r))

        canvas.paste(shadow_layer, (0, 0), mask=shadow_layer)
        pos_img = (blur_r - min(0, off_x), blur_r - min(0, off_y))
        
        if img_src.mode == "RGBA":
            canvas.paste(img_src, pos_img, mask=img_src)
        else:
            canvas.paste(img_src, pos_img)

        return canvas

    # --- LOGO PNG ---
    def sélectionner_fichier_logo(self):
        f = filedialog.askopenfilename(filetypes=[("Images PNG/WebP/TIFF", "*.png *.webp *.tif *.tiff"), ("Tous les fichiers", "*.*")])
        if f:
            self.chemin_logo.set(f)
            try:
                self.img_logo_raw = Image.open(f).convert("RGBA")
                self.afficher_logo.set(True)
                self.actualiser_apercu()
            except Exception as e:
                messagebox.showerror("Erreur Logo", f"Impossible d'ouvrir le fichier logo :\n{e}")

    def dessiner_calque_logo(self, img_dest, pad_tot, ratio):
        if not self.img_logo_raw or not self.chemin_logo.get():
            return img_dest

        w_tot, h_tot = img_dest.width, img_dest.height
        pct = max(1, self.echelle_logo.get()) / 100.0
        target_w = max(10, int(w_tot * pct))
        aspect_ratio = self.img_logo_raw.height / self.img_logo_raw.width
        target_h = max(10, int(target_w * aspect_ratio))

        logo_resized = self.img_logo_raw.resize((target_w, target_h), Image.Resampling.LANCZOS)

        opacite_pct = max(0, min(100, self.opacite_logo.get())) / 100.0
        if opacite_pct < 1.0:
            r, g, b, alpha = logo_resized.split()
            alpha = ImageEnhance.Brightness(alpha).enhance(opacite_pct)
            logo_resized = Image.merge("RGBA", (r, g, b, alpha))

        off_x = int(self.off_x_logo.get() * ratio)
        off_y = int(self.off_y_logo.get() * ratio)
        marge = max(5, int(pad_tot / 2)) if pad_tot > 0 else 5

        pos_str = self.pos_logo.get()
        if pos_str == "SouthEast":
            x = w_tot - target_w - marge - off_x
            y = h_tot - target_h - marge - off_y
        elif pos_str == "SouthWest":
            x = marge + off_x
            y = h_tot - target_h - marge - off_y
        elif pos_str == "South":
            x = (w_tot // 2) - (target_w // 2) + off_x
            y = h_tot - target_h - marge - off_y
        elif pos_str == "NorthEast":
            x = w_tot - target_w - marge - off_x
            y = marge + off_y
        elif pos_str == "NorthWest":
            x = marge + off_x
            y = marge + off_y
        else:
            x = w_tot - target_w - marge - off_x
            y = h_tot - target_h - marge - off_y

        img_rgba = img_dest.convert("RGBA")
        calque_logo = Image.new("RGBA", img_rgba.size, (0, 0, 0, 0))
        calque_logo.paste(logo_resized, (x, y), logo_resized)

        img_fused = Image.alpha_composite(img_rgba, calque_logo)
        return img_fused.convert("RGB")

    # --- TEXTE & AUTRES ---
    def inserer_balise_exif(self, balise):
        txt_actuel = self.patron_exif.get()
        if txt_actuel and not txt_actuel.endswith(" "): txt_actuel += " "
        self.patron_exif.set(txt_actuel + balise)
        self.actualiser_apercu()

    def choisir_couleur_texte(self):
        color = colorchooser.askcolor(initialcolor=self.couleur_texte)[1]
        if color: self.couleur_texte = color; self.actualiser_apercu()

    def choisir_couleur_exif(self):
        color = colorchooser.askcolor(initialcolor=self.couleur_exif)[1]
        if color: self.couleur_exif = color; self.actualiser_apercu()

    def charger_photo_courante(self):
        if self.current_index >= len(self.file_paths):
            self.root.destroy()
            return

        self.current_path = self.file_paths[self.current_index]
        self.lbl_compteur.config(text=f"Photo {self.current_index + 1} sur {len(self.file_paths)}")
        
        self.infos_exif_courantes = obtenir_donnees_exif(self.current_path)
        exif_summary = " | ".join([f"{k.upper()}: {v}" for k, v in self.infos_exif_courantes.items() if v])
        self.lbl_exif_info.config(text=f"EXIF Détecté : {exif_summary if exif_summary else 'Aucune métadonnée disponible'}")

        try:
            # CORRECTION A : Transposition auto des données EXIF d'orientation
            img_brute = Image.open(self.current_path)
            self.img_orig = ImageOps.exif_transpose(img_brute)
            self.actualiser_apercu()
        except Exception as e:
            messagebox.showerror("Erreur d'ouverture", f"Impossible d'ouvrir l'image :\n{self.current_path}\n\n{e}")
            self.passer_photo()

    def emboiter_bordures(self, img_base, ratio=1.0):
        img_courante = img_base
        
        if self.afficher_ombre.get():
            img_courante = self.appliquer_ombre_portee(img_courante, ratio=ratio)

        padding_total = 0

        for b in self.bordures:
            t = max(1, int(b["taille"] * ratio)) if b["taille"] > 0 else 0
            if t > 0:
                w_n = img_courante.width + (t * 2)
                h_n = img_courante.height + (t * 2)
                img_nouveau_cadre = Image.new("RGB", (w_n, h_n), b["couleur"])
                img_nouveau_cadre.paste(img_courante, (t, t))
                img_courante = img_nouveau_cadre
                padding_total += t

        return img_courante, padding_total

    def dessiner_calque_texte(self, draw, txt, police_nom, taille_px, couleur, pos_str, off_x_val, off_y_val, large_tot, haut_tot, pad_tot, ratio):
        t_size = max(8, int(taille_px * ratio))
        chemin_ttf = trouver_fichier_police(police_nom)

        try:
            font_obj = ImageFont.truetype(chemin_ttf, t_size) if chemin_ttf else ImageFont.truetype("arial.ttf", t_size)
        except Exception:
            font_obj = ImageFont.load_default()

        off_x = int(off_x_val * ratio)
        off_y = int(off_y_val * ratio)
        marge = max(5, int(pad_tot / 2)) if pad_tot > 0 else 5

        if pos_str == "SouthEast":
            x, y, anchor_pil = large_tot - marge - off_x, haut_tot - marge - off_y, "rs"
        elif pos_str == "SouthWest":
            x, y, anchor_pil = marge + off_x, haut_tot - marge - off_y, "ls"
        elif pos_str == "South":
            x, y, anchor_pil = (large_tot // 2) + off_x, haut_tot - marge - off_y, "ms"
        elif pos_str == "NorthEast":
            x, y, anchor_pil = large_tot - marge - off_x, marge + off_y, "rt"
        elif pos_str == "NorthWest":
            x, y, anchor_pil = marge + off_x, marge + off_y, "lt"
        else:
            x, y, anchor_pil = large_tot - marge - off_x, haut_tot - marge - off_y, "rs"

        draw.text((x, y), txt, fill=couleur, font=font_obj, anchor=anchor_pil)

    def actualiser_apercu(self):
        if not hasattr(self, 'img_orig'): return

        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if cw < 50 or ch < 50: return

        img_temp = self.img_orig.copy()
        img_temp.thumbnail((cw - 60, ch - 60), Image.Resampling.LANCZOS)
        ratio = img_temp.width / self.img_orig.width

        # 1. Bordures + Ombre
        img_preview, pad_tot = self.emboiter_bordures(img_temp, ratio=ratio)

        # 2. Logo PNG
        if self.afficher_logo.get() and self.chemin_logo.get():
            img_preview = self.dessiner_calque_logo(img_preview, pad_tot, ratio)

        draw = ImageDraw.Draw(img_preview)

        # 3. Texte Libre
        if self.afficher_texte.get() and self.texte_filigrane.get().strip():
            self.dessiner_calque_texte(
                draw, self.texte_filigrane.get().strip(),
                self.police_texte.get(), self.taille_police_texte.get(), self.couleur_texte,
                self.pos_texte.get(), self.off_x_texte.get(), self.off_y_texte.get(),
                img_preview.width, img_preview.height, pad_tot, ratio
            )

        # 4. EXIF
        if self.afficher_exif.get() and self.patron_exif.get().strip():
            txt_exif = formater_texte_dynamique(self.patron_exif.get().strip(), self.infos_exif_courantes)
            if txt_exif:
                self.dessiner_calque_texte(
                    draw, txt_exif,
                    self.police_exif.get(), self.taille_police_exif.get(), self.couleur_exif,
                    self.pos_exif.get(), self.off_x_exif.get(), self.off_y_exif.get(),
                    img_preview.width, img_preview.height, pad_tot, ratio
                )

        self.tk_img = ImageTk.PhotoImage(img_preview)
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self.tk_img, anchor=tk.CENTER)

    def passer_photo(self):
        self.current_index += 1
        self.charger_photo_courante()

    def appliquer_et_enregistrer(self):
        """Export HD final avec suffixe pour préserver l'original."""
        try:
            img_hd = ImageOps.exif_transpose(Image.open(self.current_path))

            # 1. Bordures + Ombre HD
            img_finale, pad_tot = self.emboiter_bordures(img_hd, ratio=1.0)

            # 2. Logo HD
            if self.afficher_logo.get() and self.chemin_logo.get():
                img_finale = self.dessiner_calque_logo(img_finale, pad_tot, 1.0)

            draw = ImageDraw.Draw(img_finale)

            # 3. Texte Libre HD
            if self.afficher_texte.get() and self.texte_filigrane.get().strip():
                self.dessiner_calque_texte(
                    draw, self.texte_filigrane.get().strip(),
                    self.police_texte.get(), self.taille_police_texte.get(), self.couleur_texte,
                    self.pos_texte.get(), self.off_x_texte.get(), self.off_y_texte.get(),
                    img_finale.width, img_finale.height, pad_tot, 1.0
                )

            # 4. EXIF HD
            if self.afficher_exif.get() and self.patron_exif.get().strip():
                txt_exif = formater_texte_dynamique(self.patron_exif.get().strip(), self.infos_exif_courantes)
                if txt_exif:
                    self.dessiner_calque_texte(
                        draw, txt_exif,
                        self.police_exif.get(), self.taille_police_exif.get(), self.couleur_exif,
                        self.pos_exif.get(), self.off_x_exif.get(), self.off_y_exif.get(),
                        img_finale.width, img_finale.height, pad_tot, 1.0
                    )

            # Enregistrement sous un sous-dossier ou un fichier préfixé (ex: _cadre.jpg)
            dossier, nom = os.path.split(self.current_path)
            nom_base, ext = os.path.splitext(nom)
            chemin_sortie = os.path.join(dossier, f"{nom_base}_cadre{ext}")

            img_finale.save(chemin_sortie, quality=98)

        except Exception as e:
            messagebox.showerror("Erreur d'enregistrement", f"Impossible d'enregistrer l'image :\n{e}")

        self.current_index += 1
        self.charger_photo_courante()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        files = sys.argv[1:]
        root = tk.Tk()
        app = StudioCadreApp(root, files)
        root.mainloop()