"""
init_base_donnees.py
────────────────────
Outil de migration et de maintenance de la base de données SQLite
pour le Quiz des Plantes.

Usage :
  python init_base_donnees.py [--images DIR] [--data DIR] [--db CHEMIN]
  python init_base_donnees.py           (utilise les dossiers par défaut)

Fonctions :
  • Crée la base SQLite si elle n'existe pas
  • Importe tous les JSON présents dans donnees_plantes/
  • Détecte les nouveaux JSON non encore dans la base et les ajoute
  • Affiche un rapport de migration
  • Lance une interface tkinter si aucun argument fourni
"""

import sqlite3, json, os, sys, re, argparse, datetime

# ────────────────────────────────────────────────────────────
#  Schéma de la base
# ────────────────────────────────────────────────────────────
SCHEMA = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS especes (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    nom_scientifique          TEXT    UNIQUE NOT NULL,
    nom_scientifique_complet  TEXT    DEFAULT '',
    auteur                    TEXT    DEFAULT '',
    genre                     TEXT    DEFAULT '',
    famille                   TEXT    DEFAULT '',
    noms_communs              TEXT    DEFAULT '[]',   -- JSON array
    description_wiki          TEXT    DEFAULT ''
);

CREATE TABLE IF NOT EXISTS images (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    fichier        TEXT    UNIQUE NOT NULL,
    espece_id      INTEGER REFERENCES especes(id),
    score_ia       REAL    DEFAULT 0,
    organe         TEXT    DEFAULT '',
    impressions    INTEGER DEFAULT 0,
    favori         INTEGER DEFAULT 0,
    difficulte     INTEGER DEFAULT 0,
    signal         INTEGER DEFAULT 0,
    confusions     TEXT    DEFAULT '{}',              -- JSON dict
    choix_manuel   INTEGER DEFAULT 0,
    version_api    TEXT    DEFAULT '',
    date_ajout     TEXT    DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS resultats_ia (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id   INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    rang       INTEGER NOT NULL,
    espece_id  INTEGER REFERENCES especes(id),
    score      REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_images_fichier   ON images(fichier);
CREATE INDEX IF NOT EXISTS idx_images_espece    ON images(espece_id);
CREATE INDEX IF NOT EXISTS idx_resultats_image  ON resultats_ia(image_id);
CREATE INDEX IF NOT EXISTS idx_resultats_espece ON resultats_ia(espece_id);
"""


# ────────────────────────────────────────────────────────────
#  Classe de gestion de la base
# ────────────────────────────────────────────────────────────
class BasePlantes:

    def __init__(self, db_path: str, dossier_data: str, dossier_images: str = ""):
        self.db_path        = db_path
        self.dossier_data   = dossier_data
        self.dossier_images = dossier_images
        self._con = sqlite3.connect(db_path)
        self._con.row_factory = sqlite3.Row
        self._con.executescript(SCHEMA)
        self._con.commit()

    def close(self):
        self._con.close()

    # ── Espèces ──────────────────────────────────────────────
    def _upsert_espece(self, sp: dict, desc_wiki: str = "") -> int:
        """Insère ou retrouve une espèce ; retourne son id."""
        nom_sci = sp.get('scientificNameWithoutAuthor', '').strip()
        if not nom_sci:
            return None

        row = self._con.execute(
            "SELECT id FROM especes WHERE nom_scientifique = ?", (nom_sci,)
        ).fetchone()
        if row:
            esp_id = row['id']
            # Mettre à jour noms communs si la ligne actuelle est vide
            existing = self._con.execute(
                "SELECT noms_communs, description_wiki FROM especes WHERE id=?", (esp_id,)
            ).fetchone()
            noms_json = json.loads(existing['noms_communs'] or '[]')
            new_noms  = sp.get('commonNames', [])
            if not noms_json and new_noms:
                self._con.execute(
                    "UPDATE especes SET noms_communs=? WHERE id=?",
                    (json.dumps(new_noms, ensure_ascii=False), esp_id)
                )
            if desc_wiki and not existing['description_wiki']:
                self._con.execute(
                    "UPDATE especes SET description_wiki=? WHERE id=?", (desc_wiki, esp_id)
                )
            return esp_id

        genre   = sp.get('genus',  {}).get('scientificNameWithoutAuthor', '')
        famille = sp.get('family', {}).get('scientificNameWithoutAuthor', '')
        auteur  = sp.get('scientificNameAuthorship', '')
        nom_complet = sp.get('scientificName', nom_sci)
        noms_communs = json.dumps(sp.get('commonNames', []), ensure_ascii=False)

        cur = self._con.execute("""
            INSERT INTO especes
              (nom_scientifique, nom_scientifique_complet, auteur,
               genre, famille, noms_communs, description_wiki)
            VALUES (?,?,?,?,?,?,?)
        """, (nom_sci, nom_complet, auteur, genre, famille, noms_communs, desc_wiki))
        return cur.lastrowid

    # ── Import d'un fichier JSON ──────────────────────────────
    def importer_json(self, json_path: str, fichier_image: str) -> bool:
        """
        Importe un fichier JSON PlantNet dans la base.
        fichier_image : nom du fichier image (sans chemin).
        Retourne True si inseré, False si déjà présent ou erreur.
        """
        # Vérifier si déjà dans la base
        row = self._con.execute(
            "SELECT id FROM images WHERE fichier=?", (fichier_image,)
        ).fetchone()
        if row:
            return False   # déjà importé

        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            print(f"  ⚠  Lecture JSON échouée : {json_path} — {e}")
            return False

        results = data.get('results', [])
        if not results:
            return False

        # Description wiki (champ optionnel)
        desc_wiki = data.get('infos_botaniques', {}).get('description_wiki', '')

        # Espèce principale (results[0])
        sp_top    = results[0].get('species', {})
        score_top = results[0].get('score', 0)
        esp_top_id = self._upsert_espece(sp_top, desc_wiki)

        # Organe prédit
        organe = ''
        preds  = data.get('predictedOrgans', [])
        if preds:
            organe = preds[0].get('organ', '')

        # Stats de jeu (migration depuis JSON)
        impressions  = data.get('impressions',  0)
        favori       = data.get('favori',       0)
        difficulte   = data.get('difficulte',   0)
        signal       = data.get('signal',       0)
        confusions   = json.dumps(data.get('confusions', {}), ensure_ascii=False)
        choix_manuel = data.get('choix_manuel', 0)
        version_api  = data.get('version', '')

        # Insérer l'image
        cur = self._con.execute("""
            INSERT INTO images
              (fichier, espece_id, score_ia, organe,
               impressions, favori, difficulte, signal,
               confusions, choix_manuel, version_api)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, (fichier_image, esp_top_id, score_top, organe,
              impressions, favori, difficulte, signal,
              confusions, choix_manuel, version_api))
        image_id = cur.lastrowid

        # Insérer tous les résultats
        for rang, res in enumerate(results[:20]):
            sp = res.get('species', {})
            esp_id = self._upsert_espece(sp)
            self._con.execute("""
                INSERT INTO resultats_ia (image_id, rang, espece_id, score)
                VALUES (?,?,?,?)
            """, (image_id, rang, esp_id, res.get('score', 0)))

        self._con.commit()
        return True

    # ── Mise à jour d'un JSON existant (description wiki, etc.) ─
    def mettre_a_jour_espece(self, nom_sci: str, description_wiki: str = None,
                              noms_communs: list = None):
        """Met à jour les champs d'une espèce existante."""
        row = self._con.execute(
            "SELECT id FROM especes WHERE nom_scientifique=?", (nom_sci,)
        ).fetchone()
        if not row: return
        esp_id = row['id']
        if description_wiki is not None:
            self._con.execute(
                "UPDATE especes SET description_wiki=? WHERE id=?", (description_wiki, esp_id))
        if noms_communs is not None:
            self._con.execute(
                "UPDATE especes SET noms_communs=? WHERE id=?",
                (json.dumps(noms_communs, ensure_ascii=False), esp_id))
        self._con.commit()

    # ── Scan dossier : nouveaux JSON ──────────────────────────
    def scanner_nouveaux(self, extensions=('.jpg','.jpeg','.png','.webp')) -> dict:
        """
        Scanne dossier_data pour trouver les JSON sans image correspondante en base.
        Retourne {json_path: fichier_image_probable}.
        """
        # Fichiers déjà en base
        en_base = {r[0] for r in self._con.execute("SELECT fichier FROM images")}

        nouveaux = {}
        if not os.path.exists(self.dossier_data):
            return nouveaux

        for fname in os.listdir(self.dossier_data):
            if not fname.endswith('.json') or fname.startswith('_'):
                continue
            stem = os.path.splitext(fname)[0]
            # Chercher le fichier image correspondant
            image_trouvee = None
            for ext in extensions:
                candidat = stem + ext
                # Vérifier dans le dossier images
                if self.dossier_images and os.path.exists(
                        os.path.join(self.dossier_images, candidat)):
                    image_trouvee = candidat
                    break
                # Même sans le fichier physique, si pas en base on l'importe quand même
                if candidat not in en_base:
                    image_trouvee = candidat
                    break

            if image_trouvee and image_trouvee not in en_base:
                nouveaux[os.path.join(self.dossier_data, fname)] = image_trouvee

        return nouveaux

    # ── Import complet d'un dossier ───────────────────────────
    def importer_dossier(self, callback=None) -> tuple:
        """
        Importe tous les JSON du dossier data non encore en base.
        callback(message, pct) : optionnel, pour la barre de progression.
        Retourne (nb_importes, nb_erreurs, nb_deja_presents).
        """
        nouveaux = self.scanner_nouveaux()
        total    = len(nouveaux)
        importes = 0; erreurs = 0; deja = 0

        for i, (json_path, fichier_img) in enumerate(nouveaux.items()):
            if callback:
                pct = int((i / max(total, 1)) * 100)
                callback(f"Importation : {os.path.basename(fichier_img)}", pct)

            ok = self.importer_json(json_path, fichier_img)
            if ok:   importes += 1
            else:    erreurs  += 1

        if callback: callback("Terminé", 100)
        return importes, erreurs, deja

    # ── Lecture pour le cache de l'application ────────────────
    def charger_index(self) -> dict:
        """
        Retourne un dict {fichier: entry} compatible avec le format
        _index du quiz (clés : nom_commun, nom_latin, autres_noms,
        score_ia, impressions, favori, difficulte, signal, confusions).
        """
        idx = {}
        rows = self._con.execute("""
            SELECT
                img.fichier,
                e.noms_communs,
                e.nom_scientifique    AS nom_latin,
                img.score_ia,
                img.impressions, img.favori, img.difficulte, img.signal,
                img.confusions,  img.choix_manuel
            FROM images img
            LEFT JOIN especes e ON e.id = img.espece_id
        """).fetchall()

        for r in rows:
            noms = json.loads(r['noms_communs'] or '[]')
            conf = json.loads(r['confusions']   or '{}')
            idx[r['fichier']] = {
                'nom_commun'  : noms[0] if noms else r['nom_latin'] or '',
                'nom_latin'   : r['nom_latin'] or '',
                'autres_noms' : noms[1:8],
                'score_ia'    : r['score_ia'] or 0,
                'impressions' : r['impressions'] or 0,
                'favori'      : r['favori']      or 0,
                'difficulte'  : r['difficulte']  or 0,
                'signal'      : r['signal']      or 0,
                'confusions'  : conf,
                'choix_manuel': r['choix_manuel'] or 0,
            }
        return idx

    # ── Statistiques globales ─────────────────────────────────
    def stats_globales(self) -> dict:
        """Retourne des statistiques globales sur la base."""
        r = {}
        r['nb_images']  = self._con.execute("SELECT COUNT(*) FROM images").fetchone()[0]
        r['nb_especes'] = self._con.execute("SELECT COUNT(*) FROM especes").fetchone()[0]
        r['nb_favoris'] = self._con.execute(
            "SELECT COUNT(*) FROM images WHERE favori>0").fetchone()[0]
        r['nb_signalees'] = self._con.execute(
            "SELECT COUNT(*) FROM images WHERE signal>0").fetchone()[0]
        r['vues_total']   = self._con.execute(
            "SELECT SUM(impressions) FROM images").fetchone()[0] or 0
        r['score_ia_moy'] = self._con.execute(
            "SELECT AVG(score_ia) FROM images WHERE score_ia>0").fetchone()[0] or 0
        top = self._con.execute(
            """SELECT e.nom_scientifique, COUNT(*) as nb
               FROM images i JOIN especes e ON e.id=i.espece_id
               GROUP BY e.nom_scientifique ORDER BY nb DESC LIMIT 5"""
        ).fetchall()
        r['top_especes'] = [(t['nom_scientifique'], t['nb']) for t in top]
        return r

    # ── Mise à jour depuis le quiz ────────────────────────────
    def incrementer_stat(self, fichier: str, cle: str):
        """Incrémente une colonne entière pour une image donnée."""
        cols = ('impressions', 'favori', 'difficulte', 'signal')
        if cle not in cols:
            return
        self._con.execute(
            f"UPDATE images SET {cle}={cle}+1 WHERE fichier=?", (fichier,))
        self._con.commit()

    def maj_confusions(self, fichier: str, confusions: dict):
        """Sauvegarde le dict confusions d'une image."""
        self._con.execute(
            "UPDATE images SET confusions=? WHERE fichier=?",
            (json.dumps(confusions, ensure_ascii=False), fichier))
        self._con.commit()

    def resultats_image(self, fichier: str) -> list:
        """Retourne tous les résultats PlantNet pour une image (pour show_info)."""
        rows = self._con.execute("""
            SELECT
                r.rang, r.score,
                e.nom_scientifique, e.nom_scientifique_complet,
                e.genre, e.famille, e.noms_communs, e.description_wiki
            FROM resultats_ia r
            JOIN images img ON img.id = r.image_id
            JOIN especes e  ON e.id  = r.espece_id
            WHERE img.fichier = ?
            ORDER BY r.rang
        """, (fichier,)).fetchall()
        return [dict(r) for r in rows]

    def infos_image(self, fichier: str) -> dict:
        """Retourne toutes les infos d'une image (pour show_info)."""
        row = self._con.execute("""
            SELECT img.*, e.nom_scientifique, e.nom_scientifique_complet,
                   e.genre, e.famille, e.noms_communs, e.description_wiki
            FROM images img
            LEFT JOIN especes e ON e.id = img.espece_id
            WHERE img.fichier = ?
        """, (fichier,)).fetchone()
        return dict(row) if row else {}


# ────────────────────────────────────────────────────────────
#  Interface graphique (lancée sans arguments)
# ────────────────────────────────────────────────────────────
def lancer_interface():
    import tkinter as tk
    from tkinter import ttk, filedialog, scrolledtext

    root = tk.Tk()
    root.title("🌿 Gestionnaire de base de données — PlantNet")
    root.geometry("820x640")
    root.configure(bg="#0a1a0a")
    root.resizable(True, True)

    # ── Variables ──
    var_images = tk.StringVar(value=_default_path("images_identifiees"))
    var_data   = tk.StringVar(value=_default_path("donnees_plantes"))
    var_db     = tk.StringVar(value=_default_path("plantes.db"))

    # ── Styles ──
    s = ttk.Style(); s.theme_use('clam')
    s.configure("TProgressbar", troughcolor="#1a2a1a",
                background="#2E7D32", thickness=16)

    # ── Header ──
    tk.Label(root, text="🌿  Gestionnaire de Base de Données PlantNet",
             font=("Segoe UI", 14, "bold"), bg="#0a1a0a", fg="white",
             pady=12).pack(fill="x")

    # ── Sélection chemins ──
    frame_chemins = tk.Frame(root, bg="#0d1a0d"); frame_chemins.pack(fill="x", padx=14, pady=4)

    def ligne_chemin(parent, label, var, type_="dir"):
        r = tk.Frame(parent, bg="#0d1a0d"); r.pack(fill="x", pady=2)
        tk.Label(r, text=label, bg="#0d1a0d", fg="#7aaa7a",
                 font=("Segoe UI", 9), width=18, anchor="e").pack(side="left")
        tk.Entry(r, textvariable=var, bg="#1a2a1a", fg="white",
                 insertbackground="white", relief="flat",
                 highlightthickness=1, highlightbackground="#3a5a3a"
                 ).pack(side="left", fill="x", expand=True, ipady=3)
        def browse():
            if type_ == "dir":
                d = filedialog.askdirectory()
                if d: var.set(d)
            else:
                f = filedialog.asksaveasfilename(
                    defaultextension=".db",
                    filetypes=[("SQLite", "*.db"), ("Tous", "*.*")])
                if f: var.set(f)
        tk.Button(r, text="…", command=browse, bg="#2a4a2a", fg="#aaffaa",
                  relief="flat", padx=6, cursor="hand2").pack(side="left", padx=4)

    ligne_chemin(frame_chemins, "Dossier images :", var_images)
    ligne_chemin(frame_chemins, "Dossier données :", var_data)
    ligne_chemin(frame_chemins, "Fichier base (.db) :", var_db, "file")

    # ── Barre de progression ──
    prog_var = tk.DoubleVar(value=0)
    tk.Label(root, text="", bg="#0a1a0a", fg="#7aaa7a",
             font=("Segoe UI", 8)).pack()
    prog = ttk.Progressbar(root, variable=prog_var, maximum=100,
                           style="TProgressbar", length=400)
    prog.pack(pady=6)

    lbl_status = tk.Label(root, text="Prêt.", font=("Segoe UI", 9),
                          bg="#0a1a0a", fg="#5a8a5a")
    lbl_status.pack()

    # ── Journal ──
    log = scrolledtext.ScrolledText(root, bg="#0d1a0d", fg="#cceecc",
                                    font=("Consolas", 9), relief="flat",
                                    height=14, highlightthickness=0)
    log.pack(fill="both", expand=True, padx=14, pady=6)
    log.tag_configure("ok",   foreground="#66ff88")
    log.tag_configure("warn", foreground="#ffcc44")
    log.tag_configure("err",  foreground="#ff6666")
    log.tag_configure("info", foreground="#88aaff")
    log.tag_configure("dim",  foreground="#3a5a3a")

    def ajouter_log(msg, tag=""):
        log.config(state="normal")
        log.insert("end", msg + "\n", tag)
        log.see("end"); log.config(state="disabled")
        root.update_idletasks()

    def set_status(msg): lbl_status.config(text=msg); root.update_idletasks()

    # ── Actions ──
    def _creer_base():
        db = BasePlantes(var_db.get(), var_data.get(), var_images.get())
        ajouter_log(f"✅  Base créée / ouverte : {var_db.get()}", "ok")
        ajouter_log(f"    {db.stats_globales()['nb_images']} images  |  "
                    f"{db.stats_globales()['nb_especes']} espèces", "info")
        db.close()

    def _importer_tout():
        def cb(msg, pct):
            prog_var.set(pct); set_status(msg)
        db = BasePlantes(var_db.get(), var_data.get(), var_images.get())
        ajouter_log("──── Import en cours…", "dim")
        imp, err, deja = db.importer_dossier(callback=cb)
        ajouter_log(f"✅  Importés  : {imp}", "ok")
        if err:   ajouter_log(f"⚠  Erreurs   : {err}", "warn")
        if deja:  ajouter_log(f"ℹ  Déjà présents : {deja}", "info")
        st = db.stats_globales()
        ajouter_log(f"📊  Total base : {st['nb_images']} images, {st['nb_especes']} espèces", "info")
        db.close()
        prog_var.set(0)

    def _scanner():
        db = BasePlantes(var_db.get(), var_data.get(), var_images.get())
        nouveaux = db.scanner_nouveaux()
        if not nouveaux:
            ajouter_log("✅  Aucun nouveau JSON à importer.", "ok")
        else:
            ajouter_log(f"🔍  {len(nouveaux)} nouveau(x) JSON détecté(s) :", "warn")
            for jp, fi in list(nouveaux.items())[:20]:
                ajouter_log(f"    + {fi}", "")
            if len(nouveaux) > 20:
                ajouter_log(f"    … et {len(nouveaux)-20} autres", "dim")
        db.close()

    def _stats():
        try:
            db = BasePlantes(var_db.get(), var_data.get(), var_images.get())
            st = db.stats_globales()
            ajouter_log("──── Statistiques ────────────────────", "dim")
            ajouter_log(f"  Images      : {st['nb_images']}", "info")
            ajouter_log(f"  Espèces     : {st['nb_especes']}", "info")
            ajouter_log(f"  Favoris     : {st['nb_favoris']}", "info")
            ajouter_log(f"  Signalées   : {st['nb_signalees']}", "info")
            ajouter_log(f"  Vues total  : {st['vues_total']}", "info")
            ajouter_log(f"  Score IA moy: {st['score_ia_moy']:.1%}", "info")
            if st['top_especes']:
                ajouter_log("  Top espèces :", "info")
                for nom, nb in st['top_especes']:
                    ajouter_log(f"    {nb}×  {nom}", "")
            db.close()
        except Exception as e:
            ajouter_log(f"❌  {e}", "err")

    # ── Boutons ──
    btns = tk.Frame(root, bg="#0a1a0a"); btns.pack(pady=6)

    def _btn(txt, cmd, bg, fg):
        return tk.Button(btns, text=txt, command=cmd, bg=bg, fg=fg, relief="flat",
                         font=("Segoe UI", 9, "bold"), padx=14, pady=5, cursor="hand2")

    _btn("🗄  Créer / Ouvrir base",   _creer_base,   "#1a4a1a", "#aaffaa").pack(side="left", padx=5)
    _btn("📥  Importer tous les JSON", _importer_tout,"#2E7D32",  "white" ).pack(side="left", padx=5)
    _btn("🔍  Détecter nouveaux JSON", _scanner,      "#1a3a4a", "#aaddff").pack(side="left", padx=5)
    _btn("📊  Statistiques",           _stats,        "#3a3a10", "#ffee88").pack(side="left", padx=5)

    ajouter_log("Bienvenue. Sélectionnez vos dossiers puis cliquez sur un bouton.", "dim")
    root.mainloop()


def _default_path(name):
    base = os.path.dirname(sys.executable) if getattr(sys,'frozen',False) \
           else os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)


# ────────────────────────────────────────────────────────────
#  CLI
# ────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Gestion BDD PlantNet")
    parser.add_argument("--images", default="images_identifiees")
    parser.add_argument("--data",   default="donnees_plantes")
    parser.add_argument("--db",     default="plantes.db")
    parser.add_argument("--action", default="import",
                        choices=["import","scan","stats","create"])
    args = parser.parse_args()

    db = BasePlantes(args.db, args.data, args.images)

    if args.action == "create":
        print(f"✅  Base créée : {args.db}")

    elif args.action == "scan":
        nouveaux = db.scanner_nouveaux()
        print(f"🔍  {len(nouveaux)} nouveau(x) JSON")
        for jp, fi in nouveaux.items():
            print(f"  + {fi}")

    elif args.action == "import":
        def cb(msg, pct): print(f"  [{pct:3d}%] {msg}")
        imp, err, _ = db.importer_dossier(callback=cb)
        print(f"\n✅  Importés: {imp}   Erreurs: {err}")
        st = db.stats_globales()
        print(f"📊  Base : {st['nb_images']} images, {st['nb_especes']} espèces")

    elif args.action == "stats":
        st = db.stats_globales()
        for k, v in st.items():
            print(f"  {k:<20} : {v}")

    db.close()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        lancer_interface()
    else:
        main()
