import tkinter as tk
from tkinter import ttk, filedialog
from PIL import Image, ImageTk, ImageOps
import os, random, re, json, sys, ctypes, datetime, sqlite3
# Import de la couche base de données (même dossier)
try:
    from init_base_donnees import BasePlantes
except ImportError:
    BasePlantes = None   # Mode dégradé JSON si module absent

try:
    myappid = 'mon.quizz.botanique.pro.1'
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except:
    pass

def resource_path(p):
    base = os.path.dirname(sys.executable) if getattr(sys,'frozen',False) \
           else os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, p)


# ══════════════════════════════════════════════════════════════
#  BOUTON TEXTE (mode classique)
# ══════════════════════════════════════════════════════════════
class BoutonReponse(tk.Frame):
    BG_N="#2a2a2a"; BG_H="#3a4a3a"; BG_OK="#27AE60"; BG_KO="#C0392B"
    FG_N="#DDFFDD"; FG_S="#7a9a7a"; FG_A="#FFFFFF"; BG_D="#1e1e1e"; FG_D="#555555"

    def __init__(self, parent, index, cb):
        super().__init__(parent, bg=self.BG_N, cursor="hand2",
                         highlightthickness=1, highlightbackground="#3a5a3a")
        self.index=index; self._cb=cb; self.valeur=None; self._actif=True
        self.lbl_com = tk.Label(self, text="", bg=self.BG_N, fg=self.FG_N,
                                justify="center", wraplength=250)
        self.lbl_com.pack(pady=(10,2), padx=12)
        self.lbl_sci = tk.Label(self, text="", bg=self.BG_N, fg=self.FG_S,
                                font=("Georgia",8,"italic"),
                                justify="center", wraplength=250)
        self.lbl_sci.pack(pady=(0,10), padx=12)
        for w in (self, self.lbl_com, self.lbl_sci):
            w.bind("<Button-1>", lambda e: self._clic())
            w.bind("<Enter>",    lambda e: self._hover(True))
            w.bind("<Leave>",    lambda e: self._hover(False))

    def _clic(self):
        if self._actif: self._cb(self.index)
    def _hover(self, on):
        if self._actif and self.cget("bg") not in (self.BG_OK, self.BG_KO):
            self._setbg(self.BG_H if on else self.BG_N)
    def _setbg(self, bg, fg_c=None, fg_s=None):
        self.config(bg=bg)
        self.lbl_com.config(bg=bg, **({"fg":fg_c} if fg_c else {}))
        self.lbl_sci.config(bg=bg, **({"fg":fg_s} if fg_s else {}))
    # Attribut de classe partagé — mis à jour par QuizzPlantes
    sci_only = False

    def set(self, nom_com, nom_sci=""):
        if self.sci_only and nom_sci:
            # Afficher uniquement le nom scientifique
            text = nom_sci
            size = 9 if len(text)>32 else (10 if len(text)>26 else 11)
            self.lbl_com.config(text=text, font=("Georgia",size,"italic"))
            self.lbl_sci.config(text="")
        else:
            text = nom_com if not self.sci_only else (nom_sci or nom_com)
            size = 9 if len(text)>32 else (10 if len(text)>22 else 11)
            self.lbl_com.config(text=text, font=("Segoe UI",size,"bold"))
            self.lbl_sci.config(text=f"({nom_sci})" if nom_sci and not self.sci_only else "")
        self.valeur = nom_com
    def reset(self):
        self._actif=True; self._setbg(self.BG_N, self.FG_N, self.FG_S)
        self.config(highlightbackground="#3a5a3a")
    def marquer_ok(self):
        self._actif=False; self._setbg(self.BG_OK, self.FG_A, self.FG_A)
        self.config(highlightbackground=self.BG_OK)
    def marquer_ko(self):
        self._setbg(self.BG_KO, self.FG_A, self.FG_A)
        self.config(highlightbackground=self.BG_KO)
    def desactiver(self):
        self._actif=False; self._setbg(self.BG_D, self.FG_D, self.FG_D)
        self.config(highlightbackground="#222")


# ══════════════════════════════════════════════════════════════
#  BOUTON PHOTO (mode inversé)
# ══════════════════════════════════════════════════════════════
class BoutonPhoto(tk.Frame):
    BG_N="#1a2a1a"; BG_H="#2a4a2a"; BG_OK="#27AE60"; BG_KO="#C0392B"

    def __init__(self, parent, index, cb):
        super().__init__(parent, bg=self.BG_N, cursor="hand2",
                         highlightthickness=2, highlightbackground="#2a5a2a")
        self.index=index; self._cb=cb; self.valeur=None; self._actif=True
        self._pil_zoom=None   # image PIL haute-res pour le popup de zoom
        self._zoom_win=None
        self.lbl_img = tk.Label(self, bg=self.BG_N, bd=0)
        self.lbl_img.pack(expand=True, fill="both", padx=4, pady=4)
        for w in (self, self.lbl_img):
            w.bind("<Button-1>", lambda e: self._clic())
            w.bind("<Enter>",    lambda e: self._on_enter())
            w.bind("<Leave>",    lambda e: self._on_leave())

    def _clic(self):
        if self._actif: self._cb(self.index)

    def _on_enter(self):
        if self._actif and self.cget("bg") not in (self.BG_OK, self.BG_KO):
            self.config(bg=self.BG_H); self.lbl_img.config(bg=self.BG_H)
        self._show_zoom()

    def _on_leave(self):
        if self._actif and self.cget("bg") not in (self.BG_OK, self.BG_KO):
            self.config(bg=self.BG_N); self.lbl_img.config(bg=self.BG_N)
        self._hide_zoom()

    def _show_zoom(self):
        if not self._pil_zoom: return
        if self._zoom_win: return
        self.update_idletasks()
        bx=self.winfo_rootx(); by=self.winfo_rooty()
        bw=self.winfo_width();  bh=self.winfo_height()
        sw=self.winfo_screenwidth(); sh=self.winfo_screenheight()
        zw, zh = 600, 500
        zx = bx + bw + 8
        if zx + zw > sw: zx = bx - zw - 8
        zy = max(10, by + bh//2 - zh//2)
        if zy + zh > sh: zy = sh - zh - 10
        self._zoom_win = tk.Toplevel()
        self._zoom_win.overrideredirect(True)
        self._zoom_win.attributes("-topmost", True)
        self._zoom_win.geometry(f"{zw}x{zh}+{zx}+{zy}")
        self._zoom_win.configure(bg="#0a1a0a")
        img = self._pil_zoom.copy()
        img.thumbnail((zw-8, zh-8), Image.LANCZOS)
        self._zph = ImageTk.PhotoImage(img)
        tk.Label(self._zoom_win, image=self._zph, bg="#0a1a0a",
                 highlightthickness=1, highlightbackground="#3a8a3a"
                 ).pack(expand=True)

    def _hide_zoom(self):
        if self._zoom_win:
            try: self._zoom_win.destroy()
            except: pass
            self._zoom_win=None

    def set_image(self, photo, fichier, pil_zoom=None):
        self.lbl_img.config(image=photo); self.lbl_img.image=photo
        self.valeur=fichier
        self._pil_zoom=pil_zoom

    def reset(self):
        self._actif=True; self._hide_zoom()
        self.config(bg=self.BG_N, highlightbackground="#2a5a2a")
        self.lbl_img.config(bg=self.BG_N)
    def marquer_ok(self):
        self._actif=False; self._hide_zoom()
        self.config(bg=self.BG_OK, highlightbackground=self.BG_OK)
        self.lbl_img.config(bg=self.BG_OK)
    def marquer_ko(self):
        self._hide_zoom()
        self.config(bg=self.BG_KO, highlightbackground=self.BG_KO)
        self.lbl_img.config(bg=self.BG_KO)
    def desactiver(self):
        self._actif=False; self._hide_zoom()
        self.config(bg="#111", highlightbackground="#1a1a1a")
        self.lbl_img.config(bg="#111")


# ══════════════════════════════════════════════════════════════
#  APPLICATION
# ══════════════════════════════════════════════════════════════
class QuizzPlantes:
    VERSION = "0.13"

    def __init__(self, root):
        self.root = root
        self.root.title("Quiz Des Plantes")
        self._centrer_fenetre(root, 1000, 800)
        self.root.configure(bg="#141414")
        self.root.resizable(True, True)
        self.root.minsize(720, 680)

        self.dossier_images = resource_path("images_identifiees")
        self.dossier_data   = resource_path("donnees_plantes")

        # ── Mode ──
        self.mode_jeu = "classique"  # "classique" | "inverse"

        # ── Scores ──
        self.score_1er_coup  = 0
        self.total_questions = 0
        self.points          = 0.0

        # ── État jeu ──
        self.fichier_actuel    = None
        self.fichier_precedent = None
        self.bonne_rep_clean   = ""
        self.nom_latin         = ""
        self._erreurs_tour     = 0
        self._deja_compte      = False
        self._after_id         = None

        # ── Cache image / zoom ──
        self.img_originale = None
        self._img_rotated  = None
        self._angle_cached = None
        self._hq_after_id  = None
        self.zoom_level    = 1.0
        self.angle_actuel  = 0
        self._offset_x     = 0
        self._offset_y     = 0
        self._pan_start_x  = 0
        self._pan_start_y  = 0

        # ── Historique ──
        self._historique = []
        self._hist_idx   = -1
        self._en_revue   = False

        # ── Filtres ──
        self.filtre_vues_max       = 50
        self.var_diff_min          = tk.IntVar(value=0)    # gardé pour compatibilité
        self.var_diff_max          = tk.IntVar(value=100)  # gardé pour compatibilité
        self.var_diff_mode         = tk.StringVar(value='tout')
        self.var_fav_only          = tk.BooleanVar(value=False)
        self.var_ia_min            = tk.IntVar(value=0)
        self.var_afficher_pct      = tk.BooleanVar(value=True)
        self.var_max_vues          = tk.IntVar(value=self.filtre_vues_max)
        self.nombre_rep            = tk.IntVar(value=4)
        self.var_exclure_signalees = tk.BooleanVar(value=False)
        self.var_similaires        = tk.BooleanVar(value=False)
        self.var_saisie_libre        = tk.BooleanVar(value=False)
        self._saisie_active          = False
        self.var_revision_only       = tk.BooleanVar(value=False)   # filtre révision
        self.var_distracteurs_tous   = tk.BooleanVar(value=True)    # distracteurs = toute la base
        self.var_sci_only            = tk.BooleanVar(value=False)   # afficher nom sci uniquement
        self.var_date_min_y          = tk.IntVar(value=2000)        # filtre date : année min
        self.var_date_min_m          = tk.IntVar(value=1)           # filtre date : mois min
        # ── Révision Anki ──
        self._revision_queue  = []   # [(fichier, intervalle_jours)]
        self._rev_due_date    = {}   # fichier → datetime prochaine révision
        self._rev_en_cours    = False

        # ── Style ttk ──
        s = ttk.Style(); s.theme_use('clam')
        for w in ("TCheckbutton","TRadiobutton"):
            s.configure(w, background="#141414", foreground="#aaddaa",
                        font=("Segoe UI",9), focuscolor="#141414")
            s.map(w, background=[("active","#141414")],
                     foreground=[("active","#ccffcc")])
        s.configure("TScale", background="#141414", troughcolor="#2a4a2a",
                    sliderlength=14)

        self._index  = {}   # cache en mémoire (alimenté par la DB)
        self._db     = None  # instance BasePlantes
        self.db_path = resource_path('plantes.db')
        self._charger_fichiers()

        # ── Construire les écrans ──
        self._build_menu()
        self._build_jeu()
        self._build_stats_frame()
        self._build_encyclopedie()

        # ── Afficher le menu ──
        self._show_menu()

    # ──────────────────────────────────────────────────────────
    #  Utilitaire fenêtre
    # ──────────────────────────────────────────────────────────
    def _centrer_fenetre(self, fen, w, h):
        x = fen.winfo_screenwidth()//2  - w//2
        y = fen.winfo_screenheight()//2 - h//2
        fen.geometry(f"{w}x{h}+{x}+{y}")

    # ──────────────────────────────────────────────────────────
    #  ÉCRAN MENU
    # ──────────────────────────────────────────────────────────
    def _build_menu(self):
        self.frame_menu = tk.Frame(self.root, bg="#0d180d")

        # Titre
        tk.Label(self.frame_menu, text="🌿", font=("Segoe UI",52),
                 bg="#0d180d", fg="#4CAF50").pack(pady=(40,4))
        tk.Label(self.frame_menu, text="Quiz des Plantes",
                 font=("Segoe UI",30,"bold"), bg="#0d180d", fg="white").pack()
        tk.Label(self.frame_menu, text="Testez votre connaissance botanique",
                 font=("Segoe UI",11,"italic"), bg="#0d180d", fg="#5a8a5a").pack(pady=(2,40))

        # Cartes de mode
        for icon, titre, desc, mode, couleur in [
            ("📷", "Mode Classique",  "Photo → Identifier le nom de la plante",  "classique", "#2E7D32"),
            ("🔍", "Mode Inversé",    "Nom → Retrouver la bonne photo",           "inverse",   "#1565C0"),
        ]:
            self._carte_menu(self.frame_menu, icon, titre, desc, mode, couleur)

        # Séparateur
        tk.Frame(self.frame_menu, bg="#1a2a1a", height=1
                 ).pack(fill="x", padx=80, pady=20)

        # Révision
        self._carte_menu(self.frame_menu, "🔖", "Mode Révision",
                         "Quiz ciblé sur vos plantes marquées — système Anki",
                         "revision", "#2a1a4a")

        # Encyclopédie
        self._carte_menu(self.frame_menu, "📖", "Encyclopédie Botanique",
                         "Parcourez et recherchez toutes les plantes de la base",
                         "encyclopedie", "#1a4a3a")

        # Statistiques
        self._carte_menu(self.frame_menu, "📊", "Statistiques & Crédits",
                         "Infos sur la base de données et le programme",
                         "stats", "#4a3a10")

        # Dossier
        tk.Button(self.frame_menu, text="📁  Changer le dossier d'images",
                  command=self._choisir_dossier_menu,
                  bg="#1a2a1a", fg="#88aa88", relief="flat",
                  font=("Segoe UI",9), padx=14, pady=6, cursor="hand2"
                  ).pack(pady=(20,6))

        self.lbl_menu_info = tk.Label(self.frame_menu, text="",
                  font=("Segoe UI",9), bg="#0d180d", fg="#4a7a4a")
        self.lbl_menu_info.pack()

    def _carte_menu(self, parent, icon, titre, desc, action, couleur):
        f = tk.Frame(parent, bg=couleur, cursor="hand2")
        f.pack(fill="x", padx=100, pady=6, ipady=8)
        fi = tk.Frame(f, bg=couleur)
        fi.pack(expand=True)
        tk.Label(fi, text=icon, font=("Segoe UI",22),
                 bg=couleur, fg="white").pack(side="left", padx=(16,10))
        ft = tk.Frame(fi, bg=couleur)
        ft.pack(side="left", pady=6)
        tk.Label(ft, text=titre, font=("Segoe UI",14,"bold"),
                 bg=couleur, fg="white", anchor="w").pack(anchor="w")
        tk.Label(ft, text=desc, font=("Segoe UI",9),
                 bg=couleur, fg="#cceecc", anchor="w").pack(anchor="w")

        def _click(e=None):
            if action == "stats":          self._show_stats()
            elif action == "encyclopedie": self._show_encyclopedie()
            elif action == "revision":     self._demarrer_revision()
            else:                           self._demarrer_mode(action)

        for w in (f, fi, ft) + tuple(fi.winfo_children()) + tuple(ft.winfo_children()):
            try: w.bind("<Button-1>", _click)
            except: pass
        f.bind("<Button-1>", _click)
        # Hover
        def _h(on, w=f, c=couleur):
            darker = "#1a5c1a" if couleur=="#2E7D32" else \
                     "#0d3a6a" if couleur=="#1565C0" else "#2a1a00"
            w.config(bg=darker if on else c)
        f.bind("<Enter>", lambda e: _h(True))
        f.bind("<Leave>", lambda e: _h(False))

    def _show_menu(self):
        """Affiche le menu, cache le jeu et les stats."""
        if hasattr(self, 'frame_jeu'):          self.frame_jeu.pack_forget()
        if hasattr(self, 'frame_stats'):         self.frame_stats.pack_forget()
        if hasattr(self, 'frame_encyclopedie'):  self.frame_encyclopedie.pack_forget()
        if hasattr(self, 'frame_revision_ui'):   self.frame_revision_ui.pack_forget()
        self.lbl_menu_info.config(
            text=f"{len(self._tous)} image(s) chargée(s) — {self.dossier_images}")
        self.frame_menu.pack(fill="both", expand=True)

    def _demarrer_mode(self, mode):
        """Lance le jeu dans le mode choisi."""
        self.mode_jeu = mode
        self.frame_menu.pack_forget()
        if hasattr(self,'frame_stats'): self.frame_stats.pack_forget()
        self.frame_jeu.pack(fill="both", expand=True)
        # Configurer l'affichage selon le mode
        self._configurer_mode()
        self.root.update_idletasks()
        self.nouvelle_question()

    def _retour_menu(self):
        if self._after_id:
            self.root.after_cancel(self._after_id); self._after_id = None
        self.frame_jeu.pack_forget()
        self._show_menu()

    def _choisir_dossier_menu(self):
        d = filedialog.askdirectory(title="Choisir le dossier d'images")
        if not d: return
        self.dossier_images = d
        for nom in ("donnees_plantes","data","json"):
            c = os.path.join(os.path.dirname(d), nom)
            if os.path.exists(c): self.dossier_data=c; break
        self._index  = {}   # cache en mémoire (alimenté par la DB)
        self._db     = None  # instance BasePlantes
        self.db_path = resource_path('plantes.db')
        self._charger_fichiers()
        self.lbl_menu_info.config(
            text=f"✓  {len(self._tous)} images chargées depuis {os.path.basename(d)}")

    # ──────────────────────────────────────────────────────────
    #  ÉCRAN STATS
    # ──────────────────────────────────────────────────────────
    def _build_stats_frame(self):
        self.frame_stats = tk.Frame(self.root, bg="#0d180d")

    # ──────────────────────────────────────────────────────────
    #  ENCYCLOPÉDIE
    # ──────────────────────────────────────────────────────────
    def _build_encyclopedie(self):
        """Construit l'écran encyclopédie (structure permanente)."""
        self.frame_encyclopedie = tk.Frame(self.root, bg="#0a0f0a")
        f = self.frame_encyclopedie

        # ── Barre du haut ──
        top = tk.Frame(f, bg="#1B5E20"); top.pack(fill="x")
        tk.Button(top, text="◀  Menu", command=self._show_menu,
                  bg="#0a3a10", fg="#aaffaa", relief="flat",
                  font=("Segoe UI",9,"bold"), padx=10, pady=4, cursor="hand2"
                  ).pack(side="left", padx=10, pady=6)
        tk.Label(top, text="📖  Encyclopédie Botanique",
                 font=("Segoe UI",14,"bold"), bg="#1B5E20", fg="white"
                 ).pack(side="left", padx=10)
        self.lbl_enc_count = tk.Label(top, text="",
                 font=("Segoe UI",9), bg="#1B5E20", fg="#88dd88")
        self.lbl_enc_count.pack(side="left", padx=10)

        # ── Barre de recherche ──
        bar = tk.Frame(f, bg="#0d1a0d"); bar.pack(fill="x", padx=10, pady=6)
        self._enc_search_var = tk.StringVar()
        self._enc_search_var.trace_add("write", lambda *_: self._enc_filtrer())
        tk.Label(bar, text="🔍", font=("Segoe UI",12), bg="#0d1a0d", fg="#aaddaa"
                 ).pack(side="left", padx=(0,6))
        self._enc_entry = tk.Entry(bar, textvariable=self._enc_search_var,
                  font=("Segoe UI",12), bg="#1e2e1e", fg="white",
                  insertbackground="white", relief="flat",
                  highlightthickness=1, highlightbackground="#3a6a3a")
        self._enc_entry.pack(side="left", fill="x", expand=True, ipady=5)
        tk.Button(bar, text="✕", command=lambda: self._enc_search_var.set(""),
                  bg="#1e2e1e", fg="#888", relief="flat", font=("Segoe UI",10),
                  cursor="hand2", padx=8).pack(side="left")

        # ── Filtres encyclopédie ──
        filt = tk.Frame(f, bg="#0d1a0d"); filt.pack(fill="x", padx=10, pady=(0,4))

        def lf(p,t):
            return tk.Label(p, text=t, bg="#0d1a0d", fg="#7aaa7a", font=("Segoe UI",8))

        lf(filt,"Score IA ≥").pack(side="left")
        self._enc_ia_var = tk.IntVar(value=0)
        self._enc_ia_lbl = tk.Label(filt, text=" 0%", bg="#0d1a0d", fg="white",
                                    font=("Segoe UI",8,"bold"), width=4)
        self._enc_ia_lbl.pack(side="left")
        ttk.Scale(filt, from_=0, to=100, orient="horizontal", length=100,
                  variable=self._enc_ia_var,
                  command=lambda v: [self._enc_ia_lbl.config(text=f"{int(float(v))}%"),
                                     self._enc_filtrer()]).pack(side="left")

        lf(filt,"  Diff :").pack(side="left", padx=(8,2))
        self._enc_diff_var = tk.StringVar(value="tout")
        for val,lab in [("tout","Tout"),("facile","Facile"),("moyen","Moyen"),("difficile","Difficile")]:
            ttk.Radiobutton(filt, text=lab, variable=self._enc_diff_var, value=val,
                            command=self._enc_filtrer).pack(side="left", padx=3)

        lf(filt,"  Trier :").pack(side="left", padx=(8,2))
        self._enc_tri_var = tk.StringVar(value="pertinence")
        for val,lab in [("pertinence","Pertinence"),("nom","Nom"),
                        ("vues","Vues"),("difficulte","Difficulté"),("score_ia","Score IA")]:
            ttk.Radiobutton(filt, text=lab, variable=self._enc_tri_var, value=val,
                            command=self._enc_filtrer).pack(side="left", padx=2)

        # ── Corps : liste à gauche, détail à droite ──
        corps = tk.Frame(f, bg="#0a0f0a"); corps.pack(fill="both", expand=True, padx=8, pady=4)
        corps.grid_columnconfigure(0, weight=1)   # liste
        corps.grid_columnconfigure(1, weight=3)   # détail
        corps.grid_rowconfigure(0, weight=1)

        # Liste résultats
        frame_liste = tk.Frame(corps, bg="#0d1a0d"); frame_liste.grid(row=0,column=0,sticky="nsew",padx=(0,6))
        sb_l = tk.Scrollbar(frame_liste, bg="#141414")
        self._enc_listbox = tk.Listbox(frame_liste, yscrollcommand=sb_l.set,
                  bg="#111811", fg="#cceecc", selectbackground="#2E7D32",
                  selectforeground="white", font=("Segoe UI",10),
                  relief="flat", highlightthickness=0, activestyle="none",
                  borderwidth=0)
        sb_l.config(command=self._enc_listbox.yview)
        sb_l.pack(side="right", fill="y")
        self._enc_listbox.pack(fill="both", expand=True)
        self._enc_listbox.bind("<<ListboxSelect>>", self._enc_on_select)
        self._enc_fichiers = []   # ordre des fichiers affichés dans la liste

        # Panneau détail
        frame_detail = tk.Frame(corps, bg="#0d1a0d"); frame_detail.grid(row=0,column=1,sticky="nsew")
        frame_detail.grid_rowconfigure(1, weight=1)
        frame_detail.grid_columnconfigure(0, weight=1)

        # Image
        self._enc_canvas = tk.Canvas(frame_detail, bg="#0f1a0f", highlightthickness=0, cursor="fleur")
        self._enc_canvas.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        self._enc_canvas.bind("<MouseWheel>",      self._enc_zoom_evt)
        self._enc_canvas.bind("<Button-4>",        self._enc_zoom_evt)
        self._enc_canvas.bind("<Button-5>",        self._enc_zoom_evt)
        self._enc_canvas.bind("<ButtonPress-1>",   self._enc_pan_start)
        self._enc_canvas.bind("<B1-Motion>",       self._enc_pan_move)
        self._enc_canvas.bind("<Double-Button-1>", lambda e: self._enc_zoom_reset())
        self._enc_canvas.bind("<Configure>",       lambda e: self._enc_render())

        # Texte info
        self._enc_txt = tk.Text(frame_detail, bg="#0d1a0d", fg="#cceecc",
                  font=("Segoe UI",9), wrap="word", relief="flat",
                  padx=10, pady=8, highlightthickness=0, height=14)
        self._enc_txt.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0,4))
        self._enc_txt.tag_configure("h1",  font=("Segoe UI",13,"bold"), foreground="white")
        self._enc_txt.tag_configure("sci", font=("Georgia",10,"italic"), foreground="#99ddbb")
        self._enc_txt.tag_configure("h2",  font=("Segoe UI",9,"bold"),  foreground="#77dd99")
        self._enc_txt.tag_configure("v",   foreground="#cceecc")
        self._enc_txt.tag_configure("dim", foreground="#2a5a2a")

        # Zoom/pan encyclopédie
        self._enc_img_pil    = None
        self._enc_zoom       = 1.0
        self._enc_off_x      = 0
        self._enc_off_y      = 0
        self._enc_pan_sx     = 0
        self._enc_pan_sy     = 0
        self._enc_photo      = None

    def _show_encyclopedie(self):
        self.frame_menu.pack_forget()
        if hasattr(self,'frame_jeu'):    self.frame_jeu.pack_forget()
        if hasattr(self,'frame_stats'):  self.frame_stats.pack_forget()
        self.frame_encyclopedie.pack(fill="both", expand=True)
        self._enc_entry.focus_set()
        self._enc_filtrer()

    # ── Recherche & filtres ──
    def _enc_score_pertinence(self, f, query_mots):
        """Score de pertinence pour un fichier selon les mots cherchés."""
        if not query_mots: return 0
        d = self._index.get(f, {})
        cibles = [
            (d.get('nom_commun','').lower(),     10),
            (d.get('nom_latin','').lower(),       8),
            (self.nettoyer_nom(f).lower(),        9),
            (' '.join(d.get('autres_noms',[])).lower(), 4),
        ]
        # Extraire famille et genre depuis nom_latin
        lat_parts = d.get('nom_latin','').split()
        genre  = lat_parts[0].lower() if len(lat_parts)>=1 else ''
        espece = lat_parts[1].lower() if len(lat_parts)>=2 else ''
        cibles += [(genre, 7), (espece, 5)]

        score = 0
        for mot in query_mots:
            for texte, poids in cibles:
                if mot == texte: score += poids * 2        # exact
                elif texte.startswith(mot): score += poids  # préfixe
                elif mot in texte: score += poids // 2      # contenu
        return score

    def _enc_filtrer(self):
        query = self._enc_search_var.get().strip().lower()
        import unicodedata as _ud
        def _norm(t):
            t = _ud.normalize('NFD', t)
            return ''.join(c for c in t if _ud.category(c)!='Mn').lower()
        query_mots = [_norm(m) for m in query.split() if m]

        ia_min    = self._enc_ia_var.get() / 100
        diff_mode = self._enc_diff_var.get()
        tri       = self._enc_tri_var.get()

        resultats = []
        for f in self._tous:
            d = self._index.get(f, {})
            # Filtres
            if d.get('score_ia', 0) < ia_min: continue
            imp = d.get('impressions', 0); dif = d.get('difficulte', 0)
            ratio = dif/imp if imp>0 else 0.0
            if diff_mode == 'facile'    and ratio > 0.15: continue
            if diff_mode == 'moyen'     and not (0.10 < ratio <= 0.40): continue
            if diff_mode == 'difficile' and ratio <= 0.35: continue

            # Score pertinence
            if query_mots:
                champ = _norm(' '.join([
                    d.get('nom_commun',''), d.get('nom_latin',''),
                    self.nettoyer_nom(f),
                    ' '.join(d.get('autres_noms',[])),
                ]))
                if not any(m in champ for m in query_mots): continue
                pert = self._enc_score_pertinence(f, query_mots)
            else:
                pert = 0

            resultats.append((f, pert, d))

        # Tri
        if tri == 'pertinence' and query_mots:
            resultats.sort(key=lambda x: -x[1])
        elif tri == 'nom':
            resultats.sort(key=lambda x: self.nettoyer_nom(x[0]).lower())
        elif tri == 'vues':
            resultats.sort(key=lambda x: -x[2].get('impressions',0))
        elif tri == 'difficulte':
            resultats.sort(key=lambda x: -(x[2].get('difficulte',0)/max(1,x[2].get('impressions',1))))
        elif tri == 'score_ia':
            resultats.sort(key=lambda x: -x[2].get('score_ia',0))
        else:
            resultats.sort(key=lambda x: self.nettoyer_nom(x[0]).lower())

        self._enc_fichiers = [r[0] for r in resultats]
        self.lbl_enc_count.config(text=f"{len(resultats)} plante(s)")

        self._enc_listbox.delete(0, "end")
        for f, pert, d in resultats:
            nom = d.get('nom_commun','') or self.nettoyer_nom(f)
            lat = d.get('nom_latin','')
            label = f"  {nom}"
            if lat: label += f"  ({lat.split()[0] if lat else ''})"
            self._enc_listbox.insert("end", label)

        # Sélectionner le premier si pertinent
        if self._enc_fichiers:
            self._enc_listbox.selection_set(0)
            self._enc_afficher(self._enc_fichiers[0])

    def _enc_on_select(self, event):
        sel = self._enc_listbox.curselection()
        if not sel: return
        idx = sel[0]
        if idx < len(self._enc_fichiers):
            self._enc_afficher(self._enc_fichiers[idx])

    def _enc_afficher(self, fichier):
        """Affiche l'image et les infos d'une plante dans le panneau détail."""
        chemin = os.path.join(self.dossier_images, fichier)
        try:
            img = Image.open(chemin); img = ImageOps.exif_transpose(img)
            self._enc_img_pil = img
            self._enc_zoom = 1.0; self._enc_off_x = 0; self._enc_off_y = 0
            self._enc_render()
        except:
            self._enc_img_pil = None; self._enc_canvas.delete("all")

        txt = self._enc_txt
        txt.config(state="normal"); txt.delete("1.0", "end")
        d   = self._index.get(fichier, {})
        nom = d.get("nom_commun","") or self.nettoyer_nom(fichier)
        lat = d.get("nom_latin","")
        txt.insert("end", nom + "\n", "h1")
        if lat:
            txt.insert("end", lat + "\n", "sci")

        autres = d.get("autres_noms", [])
        if autres:
            txt.insert("end", "\nNoms communs\n", "h2")
            txt.insert("end", "  " + ", ".join(autres[:6]) + "\n", "v")

        lat_parts = lat.split() if lat else []
        if len(lat_parts) >= 1:
            txt.insert("end", "\nGenre\n", "h2")
            txt.insert("end", "  " + lat_parts[0] + "\n", "v")
        if len(lat_parts) >= 2:
            txt.insert("end", "Espèce\n", "h2")
            txt.insert("end", "  " + lat_parts[1] + "\n", "v")

        txt.insert("end", "\n" + "─"*28 + "\n", "dim")
        imp   = d.get("impressions", 0); dif = d.get("difficulte", 0)
        fav   = d.get("favori", 0);      sig = d.get("signal", 0)
        sia   = d.get("score_ia", 0)
        ratio = dif / imp * 100 if imp > 0 else 0
        for label, val in [
            ("Score IA",     f"{sia:.1%}"),
            ("Vues",         str(imp)),
            ("Favoris",      str(fav)),
            ("Signalements", str(sig)),
            ("Difficulté",   f"{ratio:.1f}%"),
        ]:
            txt.insert("end", label + " : ", "h2")
            txt.insert("end", val + "\n", "v")

        cj = os.path.join(self.dossier_data, os.path.splitext(fichier)[0] + ".json")
        if os.path.exists(cj):
            try:
                with open(cj, "r", encoding="utf-8") as fj: jdata = json.load(fj)
                desc = jdata.get("infos_botaniques", {}).get("description_wiki", "")
                if desc:
                    txt.insert("end", "\nDescription\n", "h2")
                    txt.insert("end", "  " + desc[:600] + ("…" if len(desc)>600 else "") + "\n", "v")
                conf = d.get("confusions", {})
                if conf:
                    txt.insert("end", "\nConfusions fréquentes\n", "h2")
                    for cn, ct in sorted(conf.items(), key=lambda x: -x[1])[:4]:
                        txt.insert("end", f"  • {cn} ({ct}×)\n", "v")
            except:
                pass

        txt.config(state="disabled")

        # ── Zoom/pan encyclopédie ──
    def _enc_toggle_revision(self, fichier):
        if not fichier: return
        etat = self._index.get(fichier, {}).get('revision', False)
        self.set_revision_bool(fichier, not etat)
        # Mettre à jour l'affichage
        self._enc_afficher(fichier)

    def _enc_render(self):
        if not self._enc_img_pil: return
        cw = self._enc_canvas.winfo_width(); ch = self._enc_canvas.winfo_height()
        if cw < 10 or ch < 10: return
        img = self._enc_img_pil; iw,ih = img.size
        base = min(cw/iw, ch/ih); scale = base * self._enc_zoom
        img_left = cw/2 + self._enc_off_x - iw*scale/2
        img_top  = ch/2 + self._enc_off_y - ih*scale/2
        vis_l = max(0.0, img_left);        vis_t = max(0.0, img_top)
        vis_r = min(float(cw), img_left+iw*scale); vis_b = min(float(ch), img_top+ih*scale)
        if vis_r<=vis_l or vis_b<=vis_t: self._enc_canvas.delete("all"); return
        src_l=(vis_l-img_left)/scale; src_t=(vis_t-img_top)/scale
        src_r=(vis_r-img_left)/scale; src_b=(vis_b-img_top)/scale
        src_l=max(0.0,src_l); src_t=max(0.0,src_t)
        src_r=min(float(iw),src_r); src_b=min(float(ih),src_b)
        crop = img.crop((int(src_l),int(src_t),int(src_r),int(src_b)))
        out_w = max(1,int(vis_r-vis_l)); out_h = max(1,int(vis_b-vis_t))
        img_r = crop.resize((out_w,out_h), Image.BILINEAR)
        self._enc_photo = ImageTk.PhotoImage(img_r)
        self._enc_canvas.delete("all")
        self._enc_canvas.create_image(int(vis_l),int(vis_t),anchor="nw",image=self._enc_photo)

    def _enc_zoom_evt(self, event):
        up = getattr(event,'delta',0)>0 or event.num==4
        self._enc_zoom = max(0.2, min(12.0, self._enc_zoom*(1.15 if up else 1/1.15)))
        self._enc_render()
    def _enc_zoom_reset(self):
        self._enc_zoom=1.0; self._enc_off_x=0; self._enc_off_y=0; self._enc_render()
    def _enc_pan_start(self, event):
        self._enc_pan_sx=event.x-self._enc_off_x; self._enc_pan_sy=event.y-self._enc_off_y
    def _enc_pan_move(self, event):
        self._enc_off_x=event.x-self._enc_pan_sx; self._enc_off_y=event.y-self._enc_pan_sy
        self._enc_render()

    def _show_stats(self):
        self.frame_menu.pack_forget()
        if hasattr(self,'frame_jeu'): self.frame_jeu.pack_forget()

        # Reconstruire à chaque affichage (données à jour)
        for w in self.frame_stats.winfo_children(): w.destroy()

        # ── Barre du haut ──
        top = tk.Frame(self.frame_stats, bg="#1B5E20")
        top.pack(fill="x")
        tk.Button(top, text="◀  Menu", command=self._show_menu,
                  bg="#0a3a10", fg="#aaffaa", relief="flat",
                  font=("Segoe UI",9,"bold"), padx=10, pady=4, cursor="hand2"
                  ).pack(side="left", padx=10, pady=6)
        tk.Label(top, text="📊  Statistiques & Crédits",
                 font=("Segoe UI",14,"bold"), bg="#1B5E20", fg="white"
                 ).pack(side="left", padx=20)

        # ── Zone de texte scrollable ──
        txt = tk.Text(self.frame_stats, bg="#0d1a0d", fg="#cceecc",
                      font=("Segoe UI",10), wrap="word", relief="flat",
                      padx=28, pady=16, highlightthickness=0)
        txt.pack(fill="both", expand=True, padx=0, pady=0)

        sb = tk.Scrollbar(self.frame_stats, command=txt.yview, bg="#141414")
        txt.config(yscrollcommand=sb.set)

        txt.tag_configure("h1",  font=("Segoe UI",16,"bold"), foreground="white",
                          spacing3=8)
        txt.tag_configure("h2",  font=("Segoe UI",11,"bold"), foreground="#77dd99",
                          spacing1=10, spacing3=4)
        txt.tag_configure("v",   foreground="#cceecc", lmargin1=20, lmargin2=20)
        txt.tag_configure("dim", foreground="#2a5a2a")
        txt.tag_configure("accent", foreground="#88ffaa", font=("Segoe UI",10,"bold"))

        def h1(t): txt.insert("end", t+"\n", "h1")
        def h2(t): txt.insert("end", t+"\n", "h2")
        def v(t):  txt.insert("end", t+"\n", "v")
        def sep():
            txt.insert("end", "─"*48+"\n\n", "dim")

        # ── Infos programme ──
        h1("🌿 Quiz des Plantes")
        v(f"  Version {self.VERSION}   •   {datetime.date.today().strftime('%Y')}")
        v("  Développé en Python avec tkinter & PIL")
        v("  Identification botanique via API PlantNet")
        txt.insert("end", "\n")
        sep()

        # ── Base de données ──
        h2("📁  Base de données")
        n_total = len(self._tous)
        n_json  = 0; n_fav=0; n_sig=0; n_diff_tot=0; n_imp_tot=0; scores=[]
        for f in self._tous:
            cj = os.path.join(self.dossier_data, os.path.splitext(f)[0]+".json")
            if os.path.exists(cj):
                try:
                    with open(cj,'r',encoding='utf-8') as fj: d=json.load(fj)
                    n_json  += 1
                    n_fav   += 1 if d.get('favori',0)>0  else 0
                    n_sig   += 1 if d.get('signal',0)>0  else 0
                    n_imp_tot += d.get('impressions',0)
                    n_diff_tot += d.get('difficulte',0)
                    if d.get('results'):
                        scores.append(d['results'][0].get('score',0))
                except: pass

        v(f"  Images totales          : ")
        txt.insert("end", str(n_total)+"\n", "accent")
        v(f"  Avec données JSON       : {n_json}  ({n_json/n_total*100:.0f}%)" if n_total else "  Avec données JSON : 0")
        v(f"  ⭐ Favoris              : {n_fav}")
        v(f"  🚩 Signalées            : {n_sig}")
        v(f"  Score IA moyen         : {sum(scores)/len(scores):.1%}" if scores else "  Score IA moyen : N/A")
        v(f"  Vues totales (toutes)  : {n_imp_tot}")
        ratio_glob = n_diff_tot/n_imp_tot*100 if n_imp_tot else 0
        v(f"  Difficulté globale     : {ratio_glob:.1f}%")
        txt.insert("end", "\n")
        sep()

        # ── Dossiers ──
        h2("📂  Chemins")
        v(f"  Images  : {self.dossier_images}")
        v(f"  Données : {self.dossier_data}")
        txt.insert("end", "\n")
        sep()

        # ── Session ──
        h2("🎮  Session en cours")
        if self.total_questions > 0:
            pct = self.score_1er_coup/self.total_questions*100
            v(f"  Questions posées       : {self.total_questions}")
            v(f"  Bonnes du 1er coup     : {self.score_1er_coup} ({pct:.0f}%)")
            signe = "+" if self.points>=0 else ""
            v(f"  Points pondérés        : {signe}{self.points:.1f}")
        else:
            v("  Aucune question jouée dans cette session.")
        txt.insert("end", "\n")
        sep()

        # ── Crédits ──
        h2("ℹ️  Crédits")
        v("  • identification automatique des plantes : PlantNet — https://plantnet.org")
        v("  • derniere mise a jour : 11/06/2026")
        v("  • version 13")
        v("  • Auteur : Paul Lorthioir")

        txt.config(state="disabled")
        tk.Button(self.frame_stats, text="🔄  Reconstruire la base",
                  command=lambda: [self._reconstruire_index(),
                                   self._show_stats()],
                  bg="#1a3a1a", fg="#88ffaa", relief="flat",
                  font=("Segoe UI",9), padx=14, pady=4, cursor="hand2"
                  ).pack(pady=4)
        self.frame_stats.pack(fill="both", expand=True)

    # ──────────────────────────────────────────────────────────
    #  ÉCRAN JEU
    # ──────────────────────────────────────────────────────────
    def _build_jeu(self):
        self.frame_jeu = tk.Frame(self.root, bg="#141414")

        # ── Barre du haut ──
        top = tk.Frame(self.frame_jeu, bg="#1B5E20")
        top.pack(fill="x")
        self.frame_top_jeu = top   # référence pour l'ordre de pack des filtres

        tk.Button(top, text="◀ Menu", command=self._retour_menu,
                  bg="#0a3a10", fg="#aaffaa", relief="flat",
                  font=("Segoe UI",9,"bold"), padx=8, pady=3, cursor="hand2"
                  ).pack(side="left", padx=6)

        frame_s1 = tk.Frame(top, bg="#1B5E20")
        frame_s1.pack(side="left", padx=10)
        tk.Label(frame_s1, text="1er coup", font=("Segoe UI",8),
                 bg="#1B5E20", fg="#88dd88").pack()
        self.lbl_score = tk.Label(frame_s1, text="0 / 0",
            font=("Segoe UI",14,"bold"), bg="#1B5E20", fg="white")
        self.lbl_score.pack()

        tk.Frame(top, bg="#2E7D32", width=1).pack(side="left", fill="y", padx=4, pady=4)

        frame_s2 = tk.Frame(top, bg="#1B5E20")
        frame_s2.pack(side="left", padx=10)
        tk.Label(frame_s2, text="Points", font=("Segoe UI",8),
                 bg="#1B5E20", fg="#88dd88").pack()
        self.lbl_points = tk.Label(frame_s2, text="0.0",
            font=("Segoe UI",14,"bold"), bg="#1B5E20", fg="white")
        self.lbl_points.pack()

        self.lbl_filtre_badge = tk.Label(top, text="",
            font=("Segoe UI",8), bg="#1B5E20", fg="#66bb66")
        self.lbl_filtre_badge.pack(side="left", padx=6)

        self.lbl_mode_badge = tk.Label(top, text="",
            font=("Segoe UI",9,"bold"), bg="#1B5E20", fg="#aaddff")
        self.lbl_mode_badge.pack(side="left", padx=6)

        tk.Button(top, text="⚙ Filtres", command=self._toggle_filtres,
            bg="#0a3a10", fg="#aaffaa", relief="flat",
            font=("Segoe UI",9,"bold"), padx=10, pady=3, cursor="hand2"
        ).pack(side="right", padx=10)
        tk.Button(top, text="📁 Dossier", command=self._choisir_dossier,
            bg="#0a3a10", fg="#aaffaa", relief="flat",
            font=("Segoe UI",9,"bold"), padx=10, pady=3, cursor="hand2"
        ).pack(side="right", padx=4)

        # ── Filtres (masqués) ──
        self.frame_filtres = tk.Frame(self.frame_jeu, bg="#0d1f0d", pady=6)
        self._build_filtres(self.frame_filtres)

        # ══════ ZONE CLASSIQUE : canvas image ══════
        self.frame_zone_classique = tk.Frame(self.frame_jeu, bg="#141414")
        self.canvas = tk.Canvas(self.frame_zone_classique, bg="#1a1a1a",
                                highlightthickness=0, cursor="fleur")
        self.canvas.pack(fill="both", expand=True, padx=14, pady=4)
        tk.Label(self.frame_zone_classique,
            text="🔍 Molette : zoom   Glisser : déplacer   Double-clic : réinitialiser",
            bg="#141414", fg="#2a4a2a", font=("Segoe UI",7)).pack()
        self.canvas.bind("<Configure>",       self._on_canvas_resize)
        self.canvas.bind("<MouseWheel>",      self._zoom_evt)
        self.canvas.bind("<Button-4>",        self._zoom_evt)
        self.canvas.bind("<Button-5>",        self._zoom_evt)
        self.canvas.bind("<ButtonPress-1>",   self._pan_start)
        self.canvas.bind("<B1-Motion>",       self._pan_move)
        self.canvas.bind("<Double-Button-1>", lambda e: self._zoom_reset())

        # ══════ ZONE INVERSÉE : affichage du nom ══════
        self.frame_zone_inverse = tk.Frame(self.frame_jeu, bg="#0d1a0d")
        tk.Label(self.frame_zone_inverse, text="Trouvez la photo de :",
                 font=("Segoe UI",10,"italic"), bg="#0d1a0d", fg="#5a8a5a"
                 ).pack(pady=(20,4))
        self.lbl_q_nom = tk.Label(self.frame_zone_inverse, text="",
            font=("Segoe UI",30,"bold"), bg="#0d1a0d", fg="white",
            wraplength=800)
        self.lbl_q_nom.pack(pady=(0,2))
        self.lbl_q_sci = tk.Label(self.frame_zone_inverse, text="",
            font=("Georgia",14,"italic"), bg="#0d1a0d", fg="#88bb99")
        self.lbl_q_sci.pack(pady=(0,16))

        # ── Barre d'outils ──
        barre = tk.Frame(self.frame_jeu, bg="#141414")
        barre.pack(pady=3)

        def _btn(txt, cmd, bg="#242424", fg="#aaaaaa"):
            return tk.Button(barre, text=txt, command=cmd, font=("Segoe UI",9),
                             bg=bg, fg=fg, relief="flat", padx=9, pady=3, cursor="hand2")

        # Outils zoom (classique uniquement)
        self.frame_outils_zoom = tk.Frame(barre, bg="#141414")
        self.frame_outils_zoom.pack(side="left")
        for txt, cmd in [("↺", lambda: self.pivoter(-90)), ("↻", lambda: self.pivoter(90)),
                         ("🔍×", self._zoom_reset)]:
            tk.Button(self.frame_outils_zoom, text=txt, command=cmd,
                      font=("Segoe UI",9), bg="#242424", fg="#aaaaaa",
                      relief="flat", padx=9, pady=3, cursor="hand2"
                      ).pack(side="left", padx=2)

        tk.Frame(barre, bg="#2a4a2a", width=1).pack(side="left", fill="y", padx=6, pady=2)

        _btn("⚠ Signaler",  self.signaler_erreur,   "#3a1515","#ff9999").pack(side="left", padx=2)
        _btn("🔥 Difficile", self.marquer_difficile, "#2a1500","#ffaa55").pack(side="left", padx=2)
        _btn("⭐ Like",      self.favori,              "#0a1a10","#88ffaa").pack(side="left", padx=2)
        self.btn_revision = tk.Button(barre, text="🔖 Révision",
            command=self.toggle_revision, font=("Segoe UI",9),
            bg="#1a0a2a", fg="#bb88ff", relief="flat", padx=9, pady=3, cursor="hand2")
        self.btn_revision.pack(side="left", padx=2)
        _btn("ℹ Info",       self.show_info,           "#0a1020","#88aaff").pack(side="left", padx=2)

        tk.Frame(barre, bg="#2a4a2a", width=1).pack(side="left", fill="y", padx=6, pady=2)

        self.btn_nav_prev = _btn("◀ Préc.", self._go_prev, "#0a1a10","#77bb77")
        self.btn_nav_prev.pack(side="left", padx=2)
        self.btn_nav_prev.config(state="disabled")
        self.btn_nav_next = _btn("Suiv. ▶", self._go_next, "#0a1a10","#77bb77")
        self.btn_nav_next.pack(side="left", padx=2)
        self.btn_nav_next.config(state="disabled")
        self.btn_nav_cur  = _btn("⏎ Actuelle", self._go_actuelle, "#0a0a1a","#aaaaff")
        self.btn_nav_cur.pack(side="left", padx=2)
        self.btn_nav_cur.config(state="disabled")

        # ── Feedback ──
        fbk = tk.Frame(self.frame_jeu, bg="#141414")
        fbk.pack(pady=2)
        self.lbl_indice = tk.Label(fbk, text="", font=("Segoe UI",9),
            bg="#141414", fg="#556655"); self.lbl_indice.pack()
        self.lbl_feedback = tk.Label(fbk, text="",
            font=("Segoe UI",12,"italic"), bg="#141414", fg="#aaccaa")
        self.lbl_feedback.pack()

        # ══════ RÉPONSES MODE CLASSIQUE : boutons texte ══════
        self.frame_btns = tk.Frame(self.frame_jeu, bg="#141414")
        self.boutons = []
        self._rebuild_boutons()

        # ══════ SAISIE LIBRE ══════
        self.frame_saisie = tk.Frame(self.frame_jeu, bg="#141414")
        tk.Label(self.frame_saisie, text="Écrivez le nom de cette plante :",
                 font=("Segoe UI",11,"italic"), bg="#141414", fg="#aaccaa"
                 ).pack(pady=(8,4))
        self._saisie_var = tk.StringVar()
        self._entry_saisie = tk.Entry(self.frame_saisie, textvariable=self._saisie_var,
                 font=("Segoe UI",14), bg="#2a2a2a", fg="white",
                 insertbackground="white", relief="flat",
                 highlightthickness=1, highlightbackground="#3a6a3a",
                 width=32)
        self._entry_saisie.pack(pady=4)
        self._entry_saisie.bind("<Return>", lambda e: self._valider_saisie())
        self.btn_valider_saisie = tk.Button(self.frame_saisie,
                 text="✓  Valider", command=self._valider_saisie,
                 bg="#2E7D32", fg="white", relief="flat",
                 font=("Segoe UI",11,"bold"), padx=20, pady=6, cursor="hand2")
        self.btn_valider_saisie.pack(pady=4)
        self.lbl_saisie_hint = tk.Label(self.frame_saisie, text="",
                 font=("Segoe UI",9,"italic"), bg="#141414", fg="#7a9a7a")
        self.lbl_saisie_hint.pack(pady=2)

        # ══════ RÉPONSES MODE INVERSÉ : boutons photo ══════
        self.frame_btns_photo = tk.Frame(self.frame_jeu, bg="#141414")
        self.boutons_photo = []

        self.lbl_sci_result = tk.Label(self.frame_jeu, text="",
            font=("Georgia",12,"italic"), bg="#141414", fg="#88bb99")
        self.lbl_sci_result.pack(pady=3)

    def _configurer_mode(self):
        """Affiche/cache les zones selon le mode de jeu actuel."""
        self.frame_saisie.pack_forget()
        self._saisie_active = False
        if self.mode_jeu == "classique":
            self.frame_zone_inverse.pack_forget()
            self.frame_btns_photo.pack_forget()
            self.frame_zone_classique.pack(fill="both", expand=True)
            self.frame_outils_zoom.pack(side="left")
            self.frame_btns.pack(pady=6)
            badge = "📷 Classique"
            if self.var_saisie_libre.get(): badge += "  ✍"
            self.lbl_mode_badge.config(text=badge)
        else:
            self.frame_zone_classique.pack_forget()
            self.frame_btns.pack_forget()
            self.frame_saisie.pack_forget()
            self.frame_zone_inverse.pack(fill="x")
            self.frame_outils_zoom.pack_forget()
            self.frame_btns_photo.pack(fill="both", expand=True, pady=4)
            self.lbl_mode_badge.config(text="🔍 Inversé")


    # ──────────────────────────────────────────────────────────
    #  MODE RÉVISION (type Anki)
    # ──────────────────────────────────────────────────────────
    def _demarrer_revision(self):
        """Démarre le mode révision avec les images marquées."""
        marquees = [f for f in self._tous
                    if self._index.get(f, {}).get('revision', False)]
        if not marquees:
            from tkinter import messagebox
            messagebox.showinfo("Révision",
                "Aucune image marquée pour révision.\n\n"
                "Marquez des images avec le bouton 🔖 Révision pendant le quiz.")
            return

        # Charger les intervalles Anki depuis l'index
        import datetime as _dt
        self._rev_en_cours = True
        self._rev_due_date = {}
        self._rev_intervalle = {}  # fichier → nb de jours avant prochaine révision
        now = _dt.datetime.now()

        queue = []
        for f in marquees:
            d = self._index.get(f, {})
            intervalle = d.get('revision_intervalle', 1)    # jours
            derniere   = d.get('revision_derniere', None)   # ISO str
            if derniere:
                try:
                    due = _dt.datetime.fromisoformat(derniere) + _dt.timedelta(days=intervalle)
                    overdue = (now - due).total_seconds() / 3600  # heures de retard
                except:
                    due = now; overdue = 999
            else:
                due = now; overdue = 999  # jamais révisé = priorité max
            queue.append((overdue, f))
            self._rev_intervalle[f] = intervalle
            self._rev_due_date[f]   = due

        # Trier : les plus en retard d'abord
        queue.sort(key=lambda x: -x[0])
        self._revision_queue = [f for _, f in queue]
        self._rev_idx = 0

        # Configurer le quiz
        self.mode_jeu = "classique"
        self.frame_menu.pack_forget()
        if hasattr(self,'frame_stats'):  self.frame_stats.pack_forget()
        self.frame_jeu.pack(fill="both", expand=True)
        self._configurer_mode()

        # Remplacer les boutons habituels par les boutons Anki
        self._build_anki_buttons()
        self.root.update_idletasks()
        self._prochaine_revision()

    def _build_anki_buttons(self):
        """Crée/affiche le panneau de boutons Anki sous l'image."""
        if not hasattr(self, 'frame_anki'):
            self.frame_anki = tk.Frame(self.frame_jeu, bg="#141414")
            self.lbl_anki_prog = tk.Label(self.frame_anki, text="",
                font=("Segoe UI",9), bg="#141414", fg="#5a7a9a")
            self.lbl_anki_prog.pack(pady=(4,2))

            barre_anki = tk.Frame(self.frame_anki, bg="#141414")
            barre_anki.pack()

            self.btn_anki_dur   = tk.Button(barre_anki, text="😓  Difficile\n<1 jour",
                command=lambda: self._anki_reponse("dur"),
                font=("Segoe UI",10,"bold"), bg="#5a1515", fg="white",
                relief="flat", padx=20, pady=10, cursor="hand2", width=12)
            self.btn_anki_dur.pack(side="left", padx=6)

            self.btn_anki_ok    = tk.Button(barre_anki, text="🙂  Bien\n3 jours",
                command=lambda: self._anki_reponse("ok"),
                font=("Segoe UI",10,"bold"), bg="#2E7D32", fg="white",
                relief="flat", padx=20, pady=10, cursor="hand2", width=12)
            self.btn_anki_ok.pack(side="left", padx=6)

            self.btn_anki_fac   = tk.Button(barre_anki, text="😄  Facile\n7 jours",
                command=lambda: self._anki_reponse("fac"),
                font=("Segoe UI",10,"bold"), bg="#1a3a7a", fg="white",
                relief="flat", padx=20, pady=10, cursor="hand2", width=12)
            self.btn_anki_fac.pack(side="left", padx=6)

            self.btn_anki_maitrise = tk.Button(barre_anki, text="🎓  Maîtrisé\nRetirer",
                command=lambda: self._anki_reponse("maitrise"),
                font=("Segoe UI",10,"bold"), bg="#3a1a5a", fg="#ddaaff",
                relief="flat", padx=20, pady=10, cursor="hand2", width=12)
            self.btn_anki_maitrise.pack(side="left", padx=6)

            tk.Button(barre_anki, text="✕ Quitter révision",
                command=self._quitter_revision,
                font=("Segoe UI",8), bg="#1a1a1a", fg="#888",
                relief="flat", padx=10, pady=5, cursor="hand2"
                ).pack(side="left", padx=10)

        self.frame_btns.pack_forget()
        self.frame_anki.pack(pady=6)

    def _prochaine_revision(self):
        """Affiche la prochaine image de révision."""
        if self._rev_idx >= len(self._revision_queue):
            self._fin_revision()
            return

        fichier = self._revision_queue[self._rev_idx]
        self.fichier_actuel  = fichier
        self.bonne_rep_clean = self.nettoyer_nom(fichier)
        self.nom_latin       = self.recuperer_nom_latin(fichier)
        self.angle_actuel    = 0; self._img_rotated = None
        self.lbl_sci_result.config(text="")
        self.lbl_feedback.config(text="Quelle est cette plante ?", fg="#aaccaa")

        chemin = os.path.join(self.dossier_images, fichier)
        try:
            img = Image.open(chemin); img = ImageOps.exif_transpose(img)
            self.img_originale = img; self.afficher_image(reset_view=True)
        except Exception as e:
            print(f"Révision image: {e}"); self._rev_idx += 1; self._prochaine_revision(); return

        # Mettre à jour le label de progression et les boutons
        n    = len(self._revision_queue)
        idx  = self._rev_idx
        inv  = self._rev_intervalle.get(fichier, 1)
        import datetime as _dt
        due  = self._rev_due_date.get(fichier, _dt.datetime.now())
        retard = max(0, (_dt.datetime.now() - due).days)
        self.lbl_anki_prog.config(
            text=f"Révision {idx+1}/{n}  —  intervalle actuel : {inv}j"
                 + (f"  (retard : {retard}j)" if retard > 0 else ""))

        # Adapter les labels des boutons à l'intervalle actuel
        nouv_dur = max(1, inv // 2)
        nouv_ok  = max(inv + 1, int(inv * 2.5))
        nouv_fac = max(inv + 3, inv * 4)
        self.btn_anki_dur.config(text=f"😓  Difficile\n{nouv_dur}j")
        self.btn_anki_ok.config( text=f"🙂  Bien\n{nouv_ok}j")
        self.btn_anki_fac.config(text=f"😄  Facile\n{nouv_fac}j")

        rev = self._index.get(fichier, {}).get('revision', True)
        if hasattr(self, 'btn_revision'):
            self.btn_revision.config(bg='#4a1a7a', fg='#ddaaff')
        self.maj_affichage_indice()
        self.update_stats(fichier, "impressions")

    def _anki_reponse(self, niveau):
        """Traite la réponse Anki et met à jour l'intervalle."""
        import datetime as _dt
        fichier = self.fichier_actuel
        inv     = self._rev_intervalle.get(fichier, 1)

        if niveau == "dur":
            nouv_inv = max(1, inv // 2)
            # Remettre en queue (plus tôt)
            self._revision_queue.append(fichier)
            self.lbl_feedback.config(
                text=f"😓  Revu dans {nouv_inv}j — remis en file", fg="#ff8888")
        elif niveau == "ok":
            nouv_inv = max(inv + 1, int(inv * 2.5))
            self.lbl_feedback.config(
                text=f"🙂  Bien ! Prochaine révision dans {nouv_inv}j", fg="#88ff88")
        elif niveau == "fac":
            nouv_inv = max(inv + 3, inv * 4)
            self.lbl_feedback.config(
                text=f"😄  Excellent ! Prochaine révision dans {nouv_inv}j", fg="#88aaff")
        else:  # maitrise
            nouv_inv = inv
            self.set_revision_bool(fichier, False)  # retirer de la révision
            self.lbl_feedback.config(
                text="🎓  Maîtrisé — retiré de la liste de révision !", fg="#ddaaff")
            if hasattr(self,'btn_revision'):
                self.btn_revision.config(bg='#1a0a2a', fg='#bb88ff')

        # Sauvegarder le nouvel intervalle et la date
        self._rev_intervalle[fichier] = nouv_inv
        if fichier in self._index:
            self._index[fichier]['revision_intervalle'] = nouv_inv
            self._index[fichier]['revision_derniere']   = _dt.datetime.now().isoformat()
        self._ecrire_json_stat(fichier, 'revision_intervalle', nouv_inv)
        self._ecrire_json_stat(fichier, 'revision_derniere',
                               _dt.datetime.now().isoformat())
        if self._db:
            try:
                self._db._con.execute(
                    "UPDATE images SET revision_intervalle=?, revision_derniere=? WHERE fichier=?",
                    (nouv_inv, _dt.datetime.now().isoformat(), fichier))
                self._db._con.commit()
            except: pass

        # Afficher brièvement la bonne réponse
        self.lbl_sci_result.config(
            text=f"{self.bonne_rep_clean}  ({self.nom_latin})" if self.nom_latin
                 else self.bonne_rep_clean)
        self._rev_idx += 1
        self.root.after(1200, self._prochaine_revision)

    def _fin_revision(self):
        from tkinter import messagebox
        self._rev_en_cours = False
        if hasattr(self,'frame_anki'): self.frame_anki.pack_forget()
        self.frame_btns.pack(pady=6)
        reste = [f for f in self._tous if self._index.get(f,{}).get('revision',False)]
        messagebox.showinfo("Révision terminée !",
            f"Session terminée !\n\n"
            f"Images encore en révision : {len(reste)}\n"
            "Revenez demain pour la prochaine session.")
        self._retour_menu()

    def _quitter_revision(self):
        self._rev_en_cours = False
        if hasattr(self,'frame_anki'): self.frame_anki.pack_forget()
        self.frame_btns.pack(pady=6)
        self._retour_menu()

    # ──────────────────────────────────────────────────────────
    #  Filtres
    # ──────────────────────────────────────────────────────────
    def _build_filtres(self, parent):
        def row():
            r = tk.Frame(parent, bg="#0d1f0d"); r.pack(fill="x", padx=14, pady=2); return r
        def lbl(p, t):
            return tk.Label(p, text=t, bg="#0d1f0d", fg="#7aaa7a", font=("Segoe UI",9))

        r1 = row()
        lbl(r1,"Difficulté :").pack(side="left", padx=(0,8))
        for val, label, color in [
            ('tout',     'Tout',      '#4a8a4a'),
            ('facile',   'Facile',    '#2a6a8a'),
            ('moyen',    'Moyen',     '#8a7a2a'),
            ('difficile','Difficile', '#8a3a2a'),
        ]:
            ttk.Radiobutton(r1, text=label, variable=self.var_diff_mode,
                            value=val).pack(side="left", padx=6)

        r2 = row()
        lbl(r2,"Score IA min :").pack(side="left")
        self.lbl_ia_v = tk.Label(r2, text=" 0%", bg="#0d1f0d", fg="white",
                                 font=("Segoe UI",9,"bold"), width=5)
        self.lbl_ia_v.pack(side="left")
        ttk.Scale(r2, from_=0, to=100, orient="horizontal", length=140,
                  variable=self.var_ia_min,
                  command=lambda v: self.lbl_ia_v.config(text=f"{int(float(v))}%")).pack(side="left")
        ttk.Checkbutton(r2, text="⭐ Favoris uniquement",
                        variable=self.var_fav_only).pack(side="left", padx=14)
        ttk.Checkbutton(r2, text="Afficher % IA",
                        variable=self.var_afficher_pct,
                        command=self.maj_affichage_indice).pack(side="left", padx=8)

        r3 = row()
        lbl(r3,"Vues max :").pack(side="left")
        self.lbl_vues_v = tk.Label(r3, text="  ∞", bg="#0d1f0d", fg="white",
                                   font=("Segoe UI",9,"bold"), width=5)
        self.lbl_vues_v.pack(side="left")
        ttk.Scale(r3, from_=0, to=self.filtre_vues_max, orient="horizontal", length=140,
                  variable=self.var_max_vues,
                  command=lambda v: self.lbl_vues_v.config(
                      text=f" {int(float(v))}" if int(float(v))<self.filtre_vues_max else " ∞")
                  ).pack(side="left")
        lbl(r3,"  Choix :").pack(side="left")
        self.lbl_nombre_rep = tk.Label(r3, text="  4", bg="#0d1f0d", fg="white",
                                       font=("Segoe UI",9,"bold"), width=4)
        self.lbl_nombre_rep.pack(side="left")
        ttk.Scale(r3, from_=2, to=8, orient="horizontal", length=90,
                  variable=self.nombre_rep,
                  command=lambda v: self.lbl_nombre_rep.config(text=f" {int(float(v))}")
                  ).pack(side="left")
        ttk.Checkbutton(r3, text="🚫 Exclure signalées",
                        variable=self.var_exclure_signalees).pack(side="left", padx=10)
        ttk.Checkbutton(r3, text="🌿 Choix similaires",
                        variable=self.var_similaires).pack(side="left", padx=6)
        ttk.Checkbutton(r3, text="✍ Saisie libre",
                        variable=self.var_saisie_libre).pack(side="left", padx=6)
        ttk.Checkbutton(r3, text="🔖 Révision uniquement",
                        variable=self.var_revision_only).pack(side="left", padx=6)

        r4 = row()
        lbl(r4,"Distracteurs :").pack(side="left")
        ttk.Radiobutton(r4, text="Toute la base", variable=self.var_distracteurs_tous,
                        value=True).pack(side="left", padx=8)
        ttk.Radiobutton(r4, text="Images filtrées seulement", variable=self.var_distracteurs_tous,
                        value=False).pack(side="left", padx=4)
        ttk.Checkbutton(r4, text="🔬 Noms scientifiques uniquement",
                        variable=self.var_sci_only,
                        command=self._update_sci_only).pack(side="left", padx=10)

        r5 = row()
        lbl(r5,"Photos après :").pack(side="left")
        # Sélecteur année
        ANNEES = ['Tout'] + [str(y) for y in range(2010, datetime.date.today().year+2)]
        self._date_annee_var = tk.StringVar(value='Tout')
        cb_an = ttk.Combobox(r5, textvariable=self._date_annee_var,
            values=ANNEES, width=6, state='readonly', font=('Segoe UI',9))
        cb_an.pack(side='left', padx=4)
        # Sélecteur mois
        MOIS = ['01','02','03','04','05','06','07','08','09','10','11','12']
        self._date_mois_var = tk.StringVar(value='01')
        cb_mo = ttk.Combobox(r5, textvariable=self._date_mois_var,
            values=MOIS, width=4, state='readonly', font=('Segoe UI',9))
        cb_mo.pack(side='left', padx=2)
        lbl(r5, '  (filtre sur la date EXIF de la photo)').pack(side='left')

        tk.Button(r5, text="✓ Appliquer", command=self._appliquer_filtres,
                  bg="#2E7D32", fg="white", relief="flat",
                  font=("Segoe UI",9,"bold"), padx=10, pady=2, cursor="hand2"
                  ).pack(side="right", padx=6)

    def _update_sci_only(self):
        """Propage le mode sci_only à tous les boutons texte."""
        BoutonReponse.sci_only = self.var_sci_only.get()
        # Mode inversé : mettre à jour les labels de question
        if self.mode_jeu == 'inverse' and self.fichier_actuel:
            if self.var_sci_only.get():
                self.lbl_q_nom.config(text=self.nom_latin or self.bonne_rep_clean)
                self.lbl_q_sci.config(text="")
            else:
                self.lbl_q_nom.config(text=self.bonne_rep_clean)
                self.lbl_q_sci.config(text=f"({self.nom_latin})" if self.nom_latin else "")

    def _toggle_filtres(self):
        if self.frame_filtres.winfo_ismapped():
            self.frame_filtres.pack_forget()
        else:
            # after= garantit que les filtres s'insèrent juste sous la barre du haut
            self.frame_filtres.pack(fill="x", after=self.frame_top_jeu)

    # ──────────────────────────────────────────────────────────
    #  Boutons réponse (mode classique)
    # ──────────────────────────────────────────────────────────
    def _rebuild_boutons(self):
        n = self.nombre_rep.get()
        for b in self.boutons: b.destroy()
        self.boutons = []
        for c in range(4): self.frame_btns.grid_columnconfigure(c, weight=0)
        ncols = 2 if n<=4 else (3 if n<=6 else 4)
        for i in range(n):
            b = BoutonReponse(self.frame_btns, i, self.verifier_reponse)
            b.grid(row=i//ncols, column=i%ncols, padx=8, pady=5,
                   ipadx=6, ipady=3, sticky="nsew")
            self.boutons.append(b)
        for c in range(ncols):
            self.frame_btns.grid_columnconfigure(c, weight=1, uniform="col")

    def _calc_thumb_size(self, n):
        """Calcule la taille des vignettes selon l'espace réellement disponible."""
        self.root.update_idletasks()
        ncols = 2 if n<=4 else (3 if n<=6 else 4)
        nrows = (n + ncols - 1) // ncols
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        # Espace fixe estimé : haut + zone_inverse header + toolbar + feedback
        avail_w = max(300, w - 40)
        avail_h = max(200, h - 290)
        tw = max(130, avail_w // ncols - 20)
        th = max(100, avail_h // nrows - 20)
        return tw, th

    def _rebuild_boutons_photo(self, n):
        """Crée N boutons photo pour le mode inversé."""
        for b in self.boutons_photo: b.destroy()
        self.boutons_photo = []
        for c in range(4): self.frame_btns_photo.grid_columnconfigure(c, weight=0)
        ncols = 2 if n<=4 else (3 if n<=6 else 4)
        nrows = (n + ncols - 1) // ncols
        tw, th = self._calc_thumb_size(n)
        self._thumb_size = (tw, th)
        for i in range(n):
            b = BoutonPhoto(self.frame_btns_photo, i, self.verifier_reponse)
            b.grid(row=i//ncols, column=i%ncols, padx=6, pady=4, sticky="nsew")
            self.boutons_photo.append(b)
        for c in range(ncols):
            self.frame_btns_photo.grid_columnconfigure(c, weight=1, uniform="pcol")
        for r in range(nrows):
            self.frame_btns_photo.grid_rowconfigure(r, weight=1)

    # ──────────────────────────────────────────────────────────
    #  Distracteurs
    # ──────────────────────────────────────────────────────────
    def _premier_mot(self, nom):
        mots = nom.split(); return mots[0].lower() if mots else ""

    def _get_confusions(self, fichier):
        return self._index.get(fichier, {}).get('confusions', {})

    def update_confusion(self, fichier_cible, nom_mauvais):
        """Enregistre une confusion dans DB + cache."""
        if not fichier_cible or not nom_mauvais: return
        if fichier_cible in self._index:
            conf = self._index[fichier_cible].get('confusions', {})
            conf[nom_mauvais] = conf.get(nom_mauvais, 0) + 1
            self._index[fichier_cible]['confusions'] = conf
        else:
            conf = {nom_mauvais: 1}
        if self._db:
            try: self._db.maj_confusions(fichier_cible, conf)
            except Exception as e: print(f"DB confusion: {e}")
        else:
            cj = os.path.join(self.dossier_data, os.path.splitext(fichier_cible)[0]+".json")
            if os.path.exists(cj):
                try:
                    with open(cj,'r+',encoding='utf-8') as fj:
                        data=json.load(fj); data["confusions"]=conf
                        fj.seek(0); json.dump(data,fj,indent=4,ensure_ascii=False); fj.truncate()
                except Exception as e: print(f"JSON confusion: {e}")

    def _genre_latin(self, fichier):
        """Retourne le premier mot du nom scientifique (genre)."""
        lat = self._index.get(fichier, {}).get('nom_latin', '')
        parts = lat.split()
        return parts[0].lower() if parts else ''

    def _get_distracteurs(self, n):
        # Pool source : toute la base ou seulement les images filtrées
        source = self._tous if self.var_distracteurs_tous.get() else self.fichiers_images
        noms_vus = {self.bonne_rep_clean}
        candidats = list(source); random.shuffle(candidats)
        pool = []
        for f in candidats:
            nom = self.nettoyer_nom(f)
            if nom not in noms_vus:
                noms_vus.add(nom); pool.append(f)
        if not pool: return []
        if not self.var_similaires.get():
            return random.sample(pool, min(n,len(pool)))
        confusions  = self._get_confusions(self.fichier_actuel)
        genre_cible = self._genre_latin(self.fichier_actuel)   # ex: 'quercus'
        def _score(f):
            nom = self.nettoyer_nom(f); s = 0
            if nom in confusions: s += 10 + confusions[nom]   # confusion mémorisée
            if genre_cible and self._genre_latin(f) == genre_cible: s += 6  # même genre
            return s
        pool_s = sorted(pool, key=lambda f: (-_score(f), random.random()))
        return pool_s[:min(n, len(pool_s))]


    # ──────────────────────────────────────────────────────────
    #  Saisie libre
    # ──────────────────────────────────────────────────────────
    def _normaliser(self, texte):
        """Minuscules, sans accents, sans ponctuation superflue."""
        import unicodedata
        texte = texte.lower().strip()
        texte = unicodedata.normalize('NFD', texte)
        texte = ''.join(c for c in texte if unicodedata.category(c) != 'Mn')
        texte = re.sub(r'[^a-z0-9 ]', ' ', texte)
        return re.sub(r'\s+', ' ', texte).strip()

    def _get_noms_acceptes(self, fichier):
        """Tous les noms acceptés, depuis l'index."""
        noms = [self._normaliser(self.bonne_rep_clean)]
        if self.nom_latin: noms.append(self._normaliser(self.nom_latin))
        d = self._index.get(fichier, {})
        for n in d.get('autres_noms', []):
            noms.append(self._normaliser(n))
        return noms

    def _valider_saisie(self):
        """Valide la saisie libre."""
        if not self._saisie_active: return
        saisie = self._normaliser(self._saisie_var.get())
        if not saisie:
            # Champ vide → afficher les boutons sans pénalité
            self._saisie_active=False
            self.frame_saisie.pack_forget()
            if len(self.boutons)!=self.nombre_rep.get(): self._rebuild_boutons()
            self.frame_btns.pack(pady=6)
            for b,f in zip(self.boutons,self._choix_courants):
                b.reset(); b.set(self.nettoyer_nom(f),self.recuperer_nom_latin(f))
            return

        noms = self._get_noms_acceptes(self.fichier_actuel)
        r = self._get_diff_ratio(self.fichier_actuel)

        # Vérification : parfait / partiel / faux
        parfait  = saisie in noms
        partiel  = (not parfait) and len(saisie) >= 3 and any(
            saisie in n or n.startswith(saisie) or saisie.startswith(n.split()[0])
            for n in noms if len(n) >= 3
        )

        if parfait or partiel:
            self._saisie_active = False
            self.frame_saisie.pack_forget()
            # Afficher la bonne réponse en vert dans les boutons (feedback visuel)
            if len(self.boutons) != self.nombre_rep.get(): self._rebuild_boutons()
            self.frame_btns.pack(pady=6)
            for b, f in zip(self.boutons, self._choix_courants):
                b.reset()
                nom = self.nettoyer_nom(f)
                b.set(nom, self.recuperer_nom_latin(f))
                if nom == self.bonne_rep_clean: b.marquer_ok()
                else: b.desactiver()

            if not self._deja_compte: self.total_questions+=1; self._deja_compte=True
            if self._erreurs_tour == 0: self.score_1er_coup+=1

            if parfait:
                mult = 2.0
                self.lbl_feedback.config(text="✨  Parfait ! Double points !",fg="#44ffaa")
            else:
                mult = 1.5
                self.lbl_feedback.config(
                    text=f"✓  Proche ! Vous avez écrit « {self._saisie_var.get().strip()} » → {self.bonne_rep_clean}  (×1.5 pts)",fg="#ffcc44")

            pts = (1.0 + r * 0.5) * mult
            self.points += round(pts, 1)
            if self.nom_latin:
                self.lbl_sci_result.config(text=f"({self.nom_latin})")
            self._maj_scores()
            self._after_id = self.root.after(1800, self.nouvelle_question)

        else:
            # Faux : incrémenter les erreurs et passer en mode boutons
            self._erreurs_tour += 1
            if not self._deja_compte: self.total_questions+=1; self._deja_compte=True
            self.update_stats(self.fichier_actuel,"difficulte")
            self.update_confusion(self.fichier_actuel, self._saisie_var.get().strip().title())
            pts_perdus = -(1.0 + r * 2.0)
            self.points += round(pts_perdus, 1)
            self._maj_scores()

            # Afficher les boutons pour continuer
            self._saisie_active = False
            self.frame_saisie.pack_forget()
            if len(self.boutons) != self.nombre_rep.get(): self._rebuild_boutons()
            self.frame_btns.pack(pady=6)
            for b, f in zip(self.boutons, self._choix_courants):
                b.reset(); b.set(self.nettoyer_nom(f), self.recuperer_nom_latin(f))
            self.lbl_feedback.config(
                text=f"❌  « {self._saisie_var.get().strip()} » est faux — choisissez parmi les propositions",fg="#ff6666")

    # ──────────────────────────────────────────────────────────
    #  Chargement & filtres
    # ──────────────────────────────────────────────────────────
    def _charger_fichiers(self):
        """Charge les fichiers images ET initialise la base SQLite."""
        self._tous = []
        if os.path.exists(self.dossier_images):
            self._tous = [f for f in os.listdir(self.dossier_images)
                          if f.lower().endswith(('.png','.jpg','.jpeg','.webp'))]
        self.fichiers_images = list(self._tous)
        self._ouvrir_base()

    def _ouvrir_base(self):
        """Ouvre/crée la base SQLite et synchronise les nouveaux JSON."""
        if BasePlantes is None:
            # Mode dégradé : reconstruire depuis JSON
            print("⚠  Module init_base_donnees absent — mode JSON de secours")
            self._reconstruire_index_json()
            return
        try:
            if self._db:
                try: self._db.close()
                except: pass
            self._db = BasePlantes(self.db_path, self.dossier_data, self.dossier_images)
            # Synchroniser les nouveaux JSON non encore dans la base
            nouveaux = self._db.scanner_nouveaux()
            if nouveaux:
                for json_path, fichier_img in nouveaux.items():
                    self._db.importer_json(json_path, fichier_img)
                print(f"  ↳ {len(nouveaux)} nouveau(x) JSON importé(s)")
            # Charger le cache en mémoire
            self._index = self._db.charger_index()
            # Ajouter les images sans JSON (sans entrée DB) avec entrée vide
            for f in self._tous:
                if f not in self._index:
                    self._index[f] = {
                        'nom_commun':'','nom_latin':'','autres_noms':[],
                        'score_ia':0,'impressions':0,'favori':0,
                        'difficulte':0,'signal':0,'confusions':{},'choix_manuel':0
                    }
        except Exception as e:
            print(f"Erreur base SQLite : {e} — bascule mode JSON")
            self._db = None
            self._reconstruire_index_json()

    def _reconstruire_index_json(self):
        """Fallback : construit _index depuis les JSON individuels (mode sans DB)."""
        idx = {}
        for f in self._tous:
            cj = os.path.join(self.dossier_data, os.path.splitext(f)[0]+'.json')
            entry = {'nom_commun':'','nom_latin':'','autres_noms':[],'score_ia':0,
                     'impressions':0,'favori':0,'difficulte':0,'signal':0,'confusions':{}}
            if os.path.exists(cj):
                try:
                    with open(cj,'r',encoding='utf-8') as fj: data=json.load(fj)
                    if data.get('results'):
                        sp=data['results'][0].get('species',{})
                        noms=sp.get('commonNames',[])
                        entry['nom_commun'] = noms[0] if noms else sp.get('scientificNameWithoutAuthor','')
                        entry['nom_latin']  = sp.get('scientificNameWithoutAuthor','')
                        entry['autres_noms']= noms[1:8]
                        entry['score_ia']   = data['results'][0].get('score',0)
                    for k in ('impressions','favori','difficulte','signal','confusions'):
                        entry[k]=data.get(k, {} if k=='confusions' else 0)
                except: pass
            idx[f]=entry
        self._index=idx

    def _reconstruire_index(self):
        """Reconstruit la base SQLite complète depuis les JSON (bouton stats)."""
        if self._db:
            try: self._db.importer_dossier()
            except Exception as e: print(f"Rebuild DB: {e}")
            self._index = self._db.charger_index()
        else:
            self._reconstruire_index_json()

    def _sauver_index(self):
        """Sauvegarde ciblée : ne fait rien, la DB est la source de vérité."""
        pass   # obsolète, conservé pour compatibilité

    def _appliquer_filtres(self, silent=False):
        idx       = self._index
        diff_mode = self.var_diff_mode.get()
        ia_min    = self.var_ia_min.get() / 100
        fav       = self.var_fav_only.get()
        max_vues  = self.var_max_vues.get()
        ex_sig    = self.var_exclure_signalees.get()
        rev_only  = self.var_revision_only.get()
        result = []
        # Pré-calculer filtre date une seule fois
        _date_filtre = False
        _date_annee = _date_mois = 0
        if hasattr(self,'_date_annee_var') and self._date_annee_var.get() != 'Tout':
            _date_filtre = True
            _date_annee = int(self._date_annee_var.get())
            _date_mois  = int(self._date_mois_var.get())

        for f in self._tous:
            d = idx.get(f, {})
            if not d:
                if not fav and ia_min==0 and diff_mode=='tout' and not ex_sig \
                        and not rev_only and not _date_filtre:
                    result.append(f)
                continue
            if d.get('score_ia', 0) < ia_min: continue
            if fav and d.get('favori', 0) == 0: continue
            if ex_sig and d.get('signal', 0) > 0: continue
            if rev_only and not d.get('revision', False): continue
            # Filtre date EXIF
            if _date_filtre:
                date_photo = d.get('date_prise')
                if not date_photo: continue
                try:
                    dp = datetime.datetime.fromisoformat(date_photo)
                    if (dp.year, dp.month) < (_date_annee, _date_mois): continue
                except: continue
            imp = d.get('impressions', 0); dif = d.get('difficulte', 0)
            ratio = dif / imp if imp > 0 else 0.0
            # Filtre 4 modes difficulté
            if diff_mode == 'facile'    and ratio > 0.15: continue
            if diff_mode == 'moyen'     and not (0.10 < ratio <= 0.40): continue
            if diff_mode == 'difficile' and ratio <= 0.35: continue
            if max_vues < self.filtre_vues_max and imp > max_vues: continue
            result.append(f)
        if max_vues > 0 and max_vues < self.filtre_vues_max:
            result.sort(key=lambda f: self._index.get(f,{}).get('impressions',0))
        n_min=self.nombre_rep.get()
        if len(result)<n_min:
            if not silent:
                self.lbl_feedback.config(text=f"⚠  {len(result)} image(s) — filtres ignorés.",fg="#ffaaaa")
            self.fichiers_images=list(self._tous); self.lbl_filtre_badge.config(text="")
        else:
            self.fichiers_images=result
            self.lbl_filtre_badge.config(text=f"[{len(result)} filtrées]")
            if not silent:
                self.lbl_feedback.config(text=f"✓  {len(result)} images sélectionnées.",fg="#88ffaa")

    def _choisir_dossier(self):
        d=filedialog.askdirectory(title="Choisir le dossier d'images")
        if not d: return
        self.dossier_images=d
        for nom in ("donnees_plantes","data","json"):
            c=os.path.join(os.path.dirname(d),nom)
            if os.path.exists(c): self.dossier_data=c; break
        self._index  = {}   # cache en mémoire (alimenté par la DB)
        self._db     = None  # instance BasePlantes
        self.db_path = resource_path('plantes.db')
        self._charger_fichiers()
        self.lbl_feedback.config(text=f"✓  {len(self._tous)} images chargées.",fg="#88ffaa")
        self.nouvelle_question()

    # ──────────────────────────────────────────────────────────
    #  Image : cache, zoom, pan
    # ──────────────────────────────────────────────────────────
    def _get_rotated(self):
        if self._angle_cached!=self.angle_actuel or self._img_rotated is None:
            self._img_rotated=self.img_originale.rotate(self.angle_actuel,expand=True)
            self._angle_cached=self.angle_actuel
        return self._img_rotated

    def _render(self, hq=False):
        if not self.img_originale or self.mode_jeu=="inverse": return
        cw=self.canvas.winfo_width(); ch=self.canvas.winfo_height()
        if cw<10 or ch<10: return
        img=self._get_rotated(); iw,ih=img.size
        base=min(cw/iw,ch/ih); scale=base*self.zoom_level
        img_left=cw/2+self._offset_x-iw*scale/2
        img_top =ch/2+self._offset_y-ih*scale/2
        vis_l=max(0.0,img_left); vis_t=max(0.0,img_top)
        vis_r=min(float(cw),img_left+iw*scale); vis_b=min(float(ch),img_top+ih*scale)
        if vis_r<=vis_l or vis_b<=vis_t: self.canvas.delete("all"); return
        src_l=(vis_l-img_left)/scale; src_t=(vis_t-img_top)/scale
        src_r=(vis_r-img_left)/scale; src_b=(vis_b-img_top)/scale
        src_l=max(0.0,src_l); src_t=max(0.0,src_t)
        src_r=min(float(iw),src_r); src_b=min(float(ih),src_b)
        if src_r<=src_l or src_b<=src_t: self.canvas.delete("all"); return
        crop=img.crop((int(src_l),int(src_t),int(src_r),int(src_b)))
        out_w=max(1,int(vis_r-vis_l)); out_h=max(1,int(vis_b-vis_t))
        img_r=crop.resize((out_w,out_h), Image.LANCZOS if hq else Image.BILINEAR)
        self.photo=ImageTk.PhotoImage(img_r)
        self.canvas.delete("all")
        self.canvas.create_image(int(vis_l),int(vis_t),anchor="nw",image=self.photo)

    def _render_fast(self):
        self._render(hq=False)
        if self._hq_after_id: self.root.after_cancel(self._hq_after_id)
        self._hq_after_id=self.root.after(180, lambda: self._render(hq=True))

    def afficher_image(self, reset_view=False):
        if not self.img_originale or self.mode_jeu=="inverse": return
        w=self.canvas.winfo_width(); h=self.canvas.winfo_height()
        if w<10 or h<10:
            self.root.after(50, lambda: self.afficher_image(reset_view)); return
        if reset_view: self.zoom_level=1.0; self._offset_x=self._offset_y=0
        self._render(hq=True)

    def _on_canvas_resize(self, event): self._render(hq=True)
    def pivoter(self, angle):
        self.angle_actuel=(self.angle_actuel+angle)%360
        self._img_rotated=None; self._render(hq=True)
    def _zoom_evt(self, event):
        up=getattr(event,'delta',0)>0 or event.num==4
        self.zoom_level=max(0.2,min(14.0,self.zoom_level*(1.12 if up else 1/1.12)))
        self._render_fast()
    def _zoom_reset(self):
        self.zoom_level=1.0; self._offset_x=self._offset_y=0; self._render(hq=True)
    def _pan_start(self, event):
        self._pan_start_x=event.x-self._offset_x; self._pan_start_y=event.y-self._offset_y
    def _pan_move(self, event):
        self._offset_x=event.x-self._pan_start_x; self._offset_y=event.y-self._pan_start_y
        self._render_fast()

    # ──────────────────────────────────────────────────────────
    #  Scores
    # ──────────────────────────────────────────────────────────
    def _get_diff_ratio(self, fichier):
        d = self._index.get(fichier, {})
        imp=d.get('impressions',0); dif=d.get('difficulte',0)
        return min(1.0,dif/imp) if imp>0 else 0.0

    def _maj_scores(self):
        if self.total_questions>0:
            pct=round(self.score_1er_coup/self.total_questions*100)
            self.lbl_score.config(text=f"{self.score_1er_coup}/{self.total_questions} ({pct}%)")
        else: self.lbl_score.config(text="0 / 0")
        signe="+" if self.points>=0 else ""
        couleur="#66ff99" if self.points>=0 else "#ff6666"
        self.lbl_points.config(text=f"{signe}{self.points:.1f}", fg=couleur)

    # ──────────────────────────────────────────────────────────
    #  Jeu — nouvelle question
    # ──────────────────────────────────────────────────────────
    def _fermer_zooms(self):
        """Ferme tous les popups de zoom des boutons photo."""
        for b in self.boutons_photo:
            try: b._hide_zoom()
            except: pass

    def nouvelle_question(self):
        # Réappliquer les filtres dynamiques silencieusement
        self._appliquer_filtres(silent=True)
        self._fermer_zooms()   # fermer popups zoom restants
        n=self.nombre_rep.get()
        if len(self.fichiers_images)<n:
            self.lbl_feedback.config(
                text=f"⚠  Moins de {n} images — ajustez les filtres.",fg="#ffaaaa"); return
        if self._after_id: self.root.after_cancel(self._after_id); self._after_id=None
        self._en_revue=False; self._erreurs_tour=0; self._deja_compte=False
        self.angle_actuel=0; self._img_rotated=None
        self.lbl_sci_result.config(text="")
        self.lbl_feedback.config(
            text="Quel est ce nom ?" if self.mode_jeu=="inverse" else "Quelle est cette plante ?",
            fg="#aaccaa")
        if self.fichier_actuel: self.fichier_precedent=self.fichier_actuel

        self.fichier_actuel  = random.choice(self.fichiers_images)
        self.bonne_rep_clean = self.nettoyer_nom(self.fichier_actuel)
        self.nom_latin       = self.recuperer_nom_latin(self.fichier_actuel)
        self.update_stats(self.fichier_actuel,"impressions")

        n_mauvais=n-1
        choix=self._get_distracteurs(n_mauvais)
        choix.append(self.fichier_actuel)
        random.shuffle(choix)

        if self.mode_jeu=="classique":
            self._nq_classique(choix)
        else:
            self._nq_inverse(choix)

        self._historique.append({
            'fichier': self.fichier_actuel,
            'choix'  : choix,
            'bonne'  : self.bonne_rep_clean,
            'latin'  : self.nom_latin,
            'mode'   : self.mode_jeu,
        })
        self._hist_idx=len(self._historique)-1
        self._update_nav(); self.maj_affichage_indice()

    def _nq_classique(self, choix):
        """Setup mode classique : image + boutons texte (ou saisie libre)."""
        chemin=os.path.join(self.dossier_images,self.fichier_actuel)
        try:
            img=Image.open(chemin); self.img_originale=ImageOps.exif_transpose(img)
        except Exception as e: print(f"Chargement: {e}"); return
        self.afficher_image(reset_view=True)
        if self.var_saisie_libre.get():
            # Mode saisie libre : cacher les boutons, afficher le champ
            self.frame_btns.pack_forget()
            self._saisie_var.set("")
            self.lbl_saisie_hint.config(text="")
            self.frame_saisie.pack(pady=6)
            self._saisie_active = True
            # Stocker les choix pour les afficher si réponse fausse
            self._choix_courants = choix
            self._entry_saisie.focus_set()
        else:
            self.frame_saisie.pack_forget()
            self._saisie_active = False
            if len(self.boutons)!=self.nombre_rep.get(): self._rebuild_boutons()
            self.frame_btns.pack(pady=6)
            for b,f in zip(self.boutons,choix):
                b.reset(); b.set(self.nettoyer_nom(f),self.recuperer_nom_latin(f))

    def _nq_inverse(self, choix):
        """Setup mode inversé : pré-charge toutes les images, puis affiche tout d'un coup."""
        import threading as _thr
        tw, th = self._calc_thumb_size(self.nombre_rep.get())
        self._thumb_size = (tw, th)
        # Pré-charger toutes les vignettes en mémoire (hors thread UI)
        resultats = [None] * len(choix)   # (photo_tk, pil_zoom, fichier)
        def _charger(i, f):
            try:
                chemin = os.path.join(self.dossier_images, f)
                img = Image.open(chemin); img = ImageOps.exif_transpose(img)
                iz = img.copy(); iz.thumbnail((800,660), Image.LANCZOS)
                it = img.copy(); it.thumbnail((tw, th), Image.LANCZOS)
                resultats[i] = (it, iz, f)
            except Exception as e:
                print(f"Vignette {f}: {e}")
                resultats[i] = None
        # Lancer tous les chargements en parallèle
        threads = [_thr.Thread(target=_charger, args=(i,f), daemon=True)
                   for i,f in enumerate(choix)]
        for t in threads: t.start()
        for t in threads: t.join(timeout=8)   # attendre max 8s
        # Afficher nom ET photos simultanément
        if self.var_sci_only.get():
            self.lbl_q_nom.config(text=self.nom_latin or self.bonne_rep_clean)
            self.lbl_q_sci.config(text="")
        else:
            self.lbl_q_nom.config(text=self.bonne_rep_clean)
            self.lbl_q_sci.config(text=f"({self.nom_latin})" if self.nom_latin else "")
        self._rebuild_boutons_photo(self.nombre_rep.get())
        for i, (b, data) in enumerate(zip(self.boutons_photo, resultats)):
            b.reset()
            if data:
                it, iz, f = data
                ph = ImageTk.PhotoImage(it)
                b.set_image(ph, f, pil_zoom=iz)
            # Si chargement échoué, bouton reste vide

    # ──────────────────────────────────────────────────────────
    #  Vérification réponse
    # ──────────────────────────────────────────────────────────
    def verifier_reponse(self, index):
        if self.mode_jeu=="classique":
            bts=self.boutons; val=bts[index].valeur
            correct=(val==self.bonne_rep_clean)
        else:
            bts=self.boutons_photo; val=bts[index].valeur
            correct=(val==self.fichier_actuel)

        if correct:
            bts[index].marquer_ok()
            for j,b in enumerate(bts):
                if j!=index: b.desactiver()
            r=self._get_diff_ratio(self.fichier_actuel)
            if not self._deja_compte: self.total_questions+=1; self._deja_compte=True
            if self._erreurs_tour==0:
                self.score_1er_coup+=1
                self.lbl_feedback.config(text="✨  Bravo, du premier coup !",fg="#66ff99")
            else:
                self.lbl_feedback.config(
                    text=f"✓  Trouvé en {self._erreurs_tour+1} essais",fg="#ffcc44")
            pts=1.0+r*0.5; self.points+=round(pts,1)
            if self.nom_latin and self.mode_jeu=="classique":
                self.lbl_sci_result.config(text=f"({self.nom_latin})")
            self._maj_scores()
            self._after_id=self.root.after(1700,self.nouvelle_question)
        else:
            bts[index].marquer_ko()
            if not self._deja_compte: self.total_questions+=1; self._deja_compte=True
            self._erreurs_tour+=1
            self.update_stats(self.fichier_actuel,"difficulte")
            if self.mode_jeu=="classique": self.update_confusion(self.fichier_actuel, val)
            r=self._get_diff_ratio(self.fichier_actuel)
            self.points+=round(-(1.0+r*2.0),1)
            if self.mode_jeu=="inverse":
                # Montrer quel nom correspond à la photo cliquée
                nom_clique=self.nettoyer_nom(val) if val else "?"
                self.lbl_feedback.config(
                    text=f"❌  Cette photo est '{nom_clique}' — réessaie !",fg="#ff6666")
            else:
                self.lbl_feedback.config(text="❌  Ce n'est pas ça, réessaie !",fg="#ff6666")
            self._maj_scores()

    # ──────────────────────────────────────────────────────────
    #  Navigation historique
    # ──────────────────────────────────────────────────────────
    def _update_nav(self):
        self.btn_nav_prev.config(state="normal" if self._hist_idx>0 else "disabled")
        self.btn_nav_next.config(
            state="normal" if self._hist_idx<len(self._historique)-1 else "disabled")
        self.btn_nav_cur.config(state="normal" if self._en_revue else "disabled")

    def _go_prev(self):
        # Masquer la saisie libre si active
        self.frame_saisie.pack_forget(); self._saisie_active=False
        if self._after_id: self.root.after_cancel(self._after_id); self._after_id=None
        if self._hist_idx>0: self._hist_idx-=1; self._afficher_entree(self._hist_idx)

    def _go_next(self):
        if self._hist_idx<len(self._historique)-1:
            self._hist_idx+=1
            # Si on revient sur la question en cours → mode interactif
            if self._hist_idx==len(self._historique)-1:
                self._go_actuelle()
            else:
                self._afficher_entree(self._hist_idx)

    def _go_actuelle(self):
        # Masquer la saisie libre
        self.frame_saisie.pack_forget(); self._saisie_active=False
        self._hist_idx=len(self._historique)-1
        e=self._historique[self._hist_idx]
        self._en_revue=False
        self.fichier_actuel=e['fichier']; self.bonne_rep_clean=e['bonne']
        self.nom_latin=e.get('latin',''); self.angle_actuel=0; self._img_rotated=None
        self.lbl_sci_result.config(text="")
        m=e.get('mode','classique')
        lbl="Quel est ce nom ?" if m=="inverse" else "Quelle est cette plante ?"
        self.lbl_feedback.config(text=lbl,fg="#aaccaa")
        if m=="classique":
            try:
                img=Image.open(os.path.join(self.dossier_images,self.fichier_actuel))
                self.img_originale=ImageOps.exif_transpose(img); self.afficher_image(reset_view=True)
            except: pass
            if len(self.boutons)!=len(e['choix']): self._rebuild_boutons()
            for b,f in zip(self.boutons,e['choix']):
                b.reset(); b.set(self.nettoyer_nom(f),self.recuperer_nom_latin(f))
        else:
            self.lbl_q_nom.config(text=self.bonne_rep_clean)
            self.lbl_q_sci.config(text=f"({self.nom_latin})" if self.nom_latin else "")
            self._rebuild_boutons_photo(len(e['choix']))
            tw,th=self._thumb_size
            for b,f in zip(self.boutons_photo,e['choix']):
                b.reset()
                try:
                    img_o=Image.open(os.path.join(self.dossier_images,f))
                    img_o=ImageOps.exif_transpose(img_o)
                    iz=img_o.copy(); iz.thumbnail((800,660),Image.LANCZOS)
                    it=img_o.copy(); it.thumbnail((tw,th),Image.LANCZOS)
                    ph=ImageTk.PhotoImage(it); b.set_image(ph,f,pil_zoom=iz)
                except: pass
        self.maj_affichage_indice(); self._update_nav()

    def _afficher_entree(self, idx):
        # Toujours masquer la saisie libre quand on navigue
        self.frame_saisie.pack_forget(); self._saisie_active=False
        self.frame_btns.pack(pady=6)
        self._en_revue=True
        e=self._historique[idx]
        self.fichier_actuel=e['fichier']; self.bonne_rep_clean=e['bonne']
        self.nom_latin=e.get('latin',''); self.angle_actuel=0; self._img_rotated=None
        m=e.get('mode','classique')

        if m=="classique":
            try:
                img=Image.open(os.path.join(self.dossier_images,self.fichier_actuel))
                self.img_originale=ImageOps.exif_transpose(img); self.afficher_image(reset_view=True)
            except: pass
            if len(self.boutons)!=len(e['choix']): self._rebuild_boutons()
            for b,f in zip(self.boutons,e['choix']):
                b.reset(); nom=self.nettoyer_nom(f)
                b.set(nom,self.recuperer_nom_latin(f))
                if nom==self.bonne_rep_clean: b.marquer_ok()
                else: b.desactiver()
        else:
            self.lbl_q_nom.config(text=self.bonne_rep_clean)
            self.lbl_q_sci.config(text=f"({self.nom_latin})" if self.nom_latin else "")
            self._rebuild_boutons_photo(len(e['choix']))
            tw,th=self._thumb_size
            for b,f in zip(self.boutons_photo,e['choix']):
                b.reset()
                try:
                    img_o=Image.open(os.path.join(self.dossier_images,f))
                    img_o=ImageOps.exif_transpose(img_o)
                    iz=img_o.copy(); iz.thumbnail((800,660),Image.LANCZOS)
                    it=img_o.copy(); it.thumbnail((tw,th),Image.LANCZOS)
                    ph=ImageTk.PhotoImage(it); b.set_image(ph,f,pil_zoom=iz)
                except: pass
                if f==self.fichier_actuel: b.marquer_ok()
                else: b.desactiver()

        self.lbl_feedback.config(
            text=f"◀  [{idx+1}/{len(self._historique)}] — {self.bonne_rep_clean}",fg="#88aaff")
        self.lbl_sci_result.config(text=f"({self.nom_latin})" if self.nom_latin and m=="classique" else "")
        self.maj_affichage_indice(); self._update_nav()

    # ──────────────────────────────────────────────────────────
    #  Actions
    # ──────────────────────────────────────────────────────────
    def signaler_erreur(self):
        self.update_stats(self.fichier_actuel,"signal")
        self.lbl_feedback.config(text="⚠️  Image signalée.",fg="#ff9944")
    def marquer_difficile(self):
        self.update_stats(self.fichier_actuel,"difficulte")
        self.lbl_feedback.config(text="🔥  Difficulté augmentée.",fg="#ffaa55")
    def favori(self):
        self.update_stats(self.fichier_actuel,"favori")
        self.lbl_feedback.config(text="⭐  Ajouté aux favoris.",fg="#88ffaa")

    def set_revision_bool(self, fichier, valeur: bool):
        """Définit la clé 'revision' d'une image (True/False) dans cache+DB+JSON."""
        if not fichier: return
        if fichier in self._index:
            self._index[fichier]['revision'] = valeur
        else:
            self._index[fichier] = {'revision': valeur}
        # DB
        if self._db:
            try:
                self._db._con.execute(
                    "UPDATE images SET revision=? WHERE fichier=?",
                    (1 if valeur else 0, fichier))
                self._db._con.commit()
            except Exception as e: print(f"DB revision: {e}")
        # JSON
        self._ecrire_json_stat(fichier, 'revision', valeur)

    def toggle_revision(self):
        """Bascule l'indicateur révision de l'image actuelle."""
        if not self.fichier_actuel: return
        etat = self._index.get(self.fichier_actuel, {}).get('revision', False)
        nouvel_etat = not etat
        self.set_revision_bool(self.fichier_actuel, nouvel_etat)
        if nouvel_etat:
            self.btn_revision.config(bg='#4a1a7a', fg='#ddaaff')
            self.lbl_feedback.config(text='🔖  Marqué pour révision.', fg='#bb88ff')
        else:
            self.btn_revision.config(bg='#1a0a2a', fg='#bb88ff')
            self.lbl_feedback.config(text='🔖  Retiré des révisions.', fg='#7a5a9a')

    def show_info(self):
        if not self.fichier_actuel: return
        pop=tk.Toplevel(self.root)
        pop.title(f"🌿 {self.bonne_rep_clean}")
        pop.configure(bg="#0a1f0d"); pop.geometry("480x560"); pop.resizable(False,True)
        txt=tk.Text(pop,bg="#0d1a0d",fg="#cceecc",font=("Segoe UI",10),
                    wrap="word",relief="flat",padx=14,pady=10,highlightthickness=0)
        txt.pack(fill="both",expand=True,padx=8,pady=8)
        txt.tag_configure("h1", font=("Segoe UI",14,"bold"),foreground="white")
        txt.tag_configure("sci",font=("Georgia",11,"italic"),foreground="#99ddbb")
        txt.tag_configure("h2", font=("Segoe UI",10,"bold"),foreground="#77dd99")
        txt.tag_configure("v",  foreground="#cceecc")
        txt.tag_configure("dim",foreground="#2a4a2a")
        txt.insert("end", self.bonne_rep_clean+"\n", "h1")
        txt.insert("end", self.nom_latin+"\n\n" if self.nom_latin else "\n", "sci")
        # Lecture depuis la DB (ou fallback JSON)
        if self._db:
            try:
                infos    = self._db.infos_image(self.fichier_actuel)
                resultats = self._db.resultats_image(self.fichier_actuel)
                if infos:
                    for label, val in [
                        ("Nom scientifique", infos.get("nom_scientifique_complet","N/A")),
                        ("Famille",          infos.get("famille","N/A")),
                        ("Genre",            infos.get("genre","N/A")),
                        ("Score IA",         f"{infos.get('score_ia',0):.1%}"),
                    ]:
                        txt.insert("end", label+"\n", "h2")
                        txt.insert("end", "  "+str(val)+"\n\n", "v")
                    noms = json.loads(infos.get("noms_communs","[]") or "[]")
                    if noms:
                        txt.insert("end","Noms communs\n","h2")
                        txt.insert("end","  "+", ".join(noms[:6])+"\n\n","v")
                    desc = infos.get("description_wiki","")
                    if desc:
                        txt.insert("end","Description\n","h2")
                        txt.insert("end","  "+desc+"\n\n","v")
                if len(resultats) > 1:
                    txt.insert("end","Autres suggestions PlantNet\n","h2")
                    for r in resultats[1:4]:
                        txt.insert("end", f"  • {r['nom_scientifique']}  ({r['score']:.1%})\n","v")
                    txt.insert("end","\n")
                # ── EXIF ──────────────────────────────────────────
                date_p   = infos.get('date_prise')
                gps_lat  = infos.get('gps_lat')
                gps_lon  = infos.get('gps_lon')
                altitude = infos.get('altitude')
                appareil = infos.get('appareil','')
                has_exif = any([date_p, gps_lat, appareil])
                if has_exif:
                    txt.insert('end','─'*30+'\n\n','dim')
                    txt.insert('end','Données de la photo\n','h2')
                    if date_p:
                        try:
                            dt = datetime.datetime.fromisoformat(date_p)
                            txt.insert('end',f'  📅 Prise le : {dt.strftime("%d/%m/%Y à %H:%M")}\n','v')
                        except:
                            txt.insert('end',f'  📅 Date : {date_p}\n','v')
                    if gps_lat is not None and gps_lon is not None:
                        maps_url = f'https://maps.google.com/?q={gps_lat},{gps_lon}'
                        alt_txt = f'  (altitude : {altitude:.0f} m)' if altitude else ''
                        txt.insert('end',f'  📍 GPS : {gps_lat:.5f}, {gps_lon:.5f}{alt_txt}\n','v')
                        txt.insert('end',f'     → {maps_url}\n','v')
                    if appareil:
                        txt.insert('end',f'  📷 Appareil : {appareil}\n','v')
                    txt.insert('end','\n','')
                d = self._index.get(self.fichier_actuel, {})
                imp = d.get("impressions",0); dif = d.get("difficulte",0)
                txt.insert("end","─"*30+"\n\n","dim")
                txt.insert("end","Statistiques de jeu\n","h2")
                for cle,lab in [("impressions","Vues"),("difficulte","Diff."),
                                 ("favori","Likes"),("signal","Signalements")]:
                    txt.insert("end",f"  {lab} : {d.get(cle,0)}\n","v")
                if imp>0:
                    txt.insert("end",f"\n  Indice difficulté : {dif/imp*100:.1f}%\n","v")
                conf = d.get("confusions",{})
                if conf:
                    txt.insert("end","\nConfusions fréquentes\n","h2")
                    for nom,cnt in sorted(conf.items(),key=lambda x:-x[1])[:6]:
                        txt.insert("end",f"  • {nom}  ({cnt}×)\n","v")
            except Exception as e:
                txt.insert("end", f"Erreur DB : {e}")
        else:
            cj = os.path.join(self.dossier_data, os.path.splitext(self.fichier_actuel)[0]+".json")
            if not os.path.exists(cj):
                txt.insert("end","Aucune donnée pour cette image.")
            else:
                try:
                    with open(cj,"r",encoding="utf-8") as fj: data=json.load(fj)
                    if data.get("results"):
                        r0=data["results"][0]; sp=r0.get("species",{})
                        for label,val in [
                            ("Nom scientifique",sp.get("scientificName","N/A")),
                            ("Famille",sp.get("family",{}).get("scientificNameWithoutAuthor","N/A")),
                            ("Genre",sp.get("genus",{}).get("scientificNameWithoutAuthor","N/A")),
                            ("Score IA",f"{r0.get('score',0):.1%}"),
                        ]:
                            txt.insert("end",label+"\n","h2"); txt.insert("end","  "+val+"\n\n","v")
                except Exception as e: txt.insert("end",f"Erreur JSON : {e}")
        txt.config(state="disabled")
        tk.Button(pop,text="Fermer",command=pop.destroy,bg="#2E7D32",fg="white",
                  relief="flat",padx=20,pady=4,cursor="hand2",font=("Segoe UI",10)
                  ).pack(pady=6)

    # ──────────────────────────────────────────────────────────
    #  Helpers données
    # ──────────────────────────────────────────────────────────
    def nettoyer_nom(self, f):
        """Retourne le nom commun : DB en priorité, sinon déduit du nom de fichier."""
        nom_db = self._index.get(f, {}).get('nom_commun', '')
        if nom_db:
            return nom_db.strip().title()
        # Fallback : déduire depuis le nom de fichier
        nom = os.path.splitext(f)[0]
        nom = re.sub(r'_\d+(\.\d+)?%', '', nom)
        nom = re.sub(r'_\d+$', '', nom)
        return nom.replace("_", " ").strip().title()

    def recuperer_nom_latin(self, f):
        """Lit le nom latin depuis le cache (alimenté par la DB)."""
        return self._index.get(f, {}).get('nom_latin', '')

    def _ecrire_json_stat(self, f, key, value):
        """Écrit une clé/valeur dans le JSON individuel si présent."""
        cj = os.path.join(self.dossier_data, os.path.splitext(f)[0]+".json")
        if not os.path.exists(cj): return
        try:
            with open(cj,'r+',encoding='utf-8') as fj:
                data=json.load(fj); data[key]=value
                fj.seek(0); json.dump(data,fj,indent=4,ensure_ascii=False); fj.truncate()
        except Exception as e: print(f"JSON write {key}: {e}")

    def update_stats(self, f, cle):
        """Incrémente une stat — écrit dans DB ET JSON si les deux existent."""
        if not f: return
        new_val = self._index.get(f, {}).get(cle, 0) + 1
        if f in self._index: self._index[f][cle] = new_val
        # DB
        if self._db:
            try: self._db.incrementer_stat(f, cle)
            except Exception as e: print(f"DB stat ({cle}): {e}")
        # JSON (sync si présent, DB ou pas)
        self._ecrire_json_stat(f, cle, new_val)

    def maj_affichage_indice(self):
        if not self.fichier_actuel or not self.var_afficher_pct.get():
            self.lbl_indice.config(text=""); return
        score = self._index.get(self.fichier_actuel, {}).get('score_ia', None)
        if score is not None:
            self.lbl_indice.config(text=f"Fiabilité IA : {score:.1%}")
        else:
            self.lbl_indice.config(text="Fiabilité IA : N/A")


# ══════════════════════════════════════════════════════════════
if __name__=="__main__":
    root=tk.Tk()
    try:
        icon_path=resource_path("icone_quizz_plantes.ico")
        if os.path.exists(icon_path):
            root.iconbitmap(icon_path)
            img=Image.open(icon_path); ph=ImageTk.PhotoImage(img)
            root.wm_iconphoto(True, ph)
    except Exception as e: print(f"Icône: {e}")
    def _on_close():
        if hasattr(app,"_db") and app._db:
            try: app._db.close()
            except: pass
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", _on_close)
    app=QuizzPlantes(root)
    root.mainloop()