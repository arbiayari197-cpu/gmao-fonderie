import json
import re
import urllib.parse
import uuid
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

import pandas as pd
import qrcode
import streamlit as st
from supabase import Client, create_client

st.set_page_config(
    page_title="MAINTEX ",
    page_icon="🛠️",
    layout="wide",
)

TUNIS_TZ = ZoneInfo("Africa/Tunis")

POSTE_OPTIONS = [
    "Poste 1",
    "Poste 2",
    "Poste 3",
    "Régime journalier",
]

POSTE_QR_CODES = [
    ("POSTE1", "Poste 1"),
    ("POSTE2", "Poste 2"),
    ("POSTE3", "Poste 3"),
]

SPECIALITE_OPTIONS = [
    "Mécanique",
    "Électrique",
    "Responsable Maintenance",
]

DEFAULT_CONFIG = {
    "app_url": "https://maintex-dqtlhvuptbdrcfduvhqfb4.streamlit.app",
    "machines": [
        {"nom": "Presse Hydraulique 01", "etat": "Actif", "etat_prod": "En production"},
        {"nom": "Presse Hydraulique 02", "etat": "Actif", "etat_prod": "En production"},
        {"nom": "Presse Hydraulique 03", "etat": "Actif", "etat_prod": "En production"},
        {"nom": "Presse Hydraulique 04", "etat": "Actif", "etat_prod": "En production"},
        {"nom": "Presse Hydraulique 05", "etat": "Actif", "etat_prod": "En production"},
    ],
    "types_panne": [
        {"libelle": "Hydraulique (fuite / pression)", "statut": "Actif"},
        {"libelle": "Électrique / Automate", "statut": "Actif"},
        {"libelle": "Mécanique / Vérin / Moule", "statut": "Actif"},
        {"libelle": "Sécurité / Capteur", "statut": "Actif"},
        {"libelle": "Autre", "statut": "Actif"},
    ],
    "administrateurs": [
        {
            "nom": "Administrateur Principal",
            "pin": "1234",
            "contact": "",
            "statut": "Actif",
        }
    ],
    "demandeurs": [
        {"nom": "Chef d'équipe poste 1", "pin": "1111", "contact": "", "poste": "Poste 1", "statut": "Actif"},
        {"nom": "Responsable production poste 1", "pin": "1121", "contact": "", "poste": "Poste 1", "statut": "Actif"},
        {"nom": "Chef d'équipe poste 2", "pin": "1112", "contact": "", "poste": "Poste 2", "statut": "Actif"},
        {"nom": "Responsable production poste 2", "pin": "1122", "contact": "", "poste": "Poste 2", "statut": "Actif"},
        {"nom": "Chef d'équipe poste 3", "pin": "1113", "contact": "", "poste": "Poste 3", "statut": "Actif"},
        {"nom": "Responsable production poste 3", "pin": "1123", "contact": "", "poste": "Poste 3", "statut": "Actif"},
    ],
    "intervenants": [
        {"nom": "Mécanicien poste 1", "pin": "2111", "contact": "", "poste": "Poste 1", "specialite": "Mécanique", "taux_horaire": 5.0, "statut": "Actif"},
        {"nom": "Électricien poste 1", "pin": "2121", "contact": "", "poste": "Poste 1", "specialite": "Électrique", "taux_horaire": 5.0, "statut": "Actif"},
        {"nom": "Mécanicien poste 2", "pin": "2112", "contact": "", "poste": "Poste 2", "specialite": "Mécanique", "taux_horaire": 5.0, "statut": "Actif"},
        {"nom": "Électricien poste 2", "pin": "2122", "contact": "", "poste": "Poste 2", "specialite": "Électrique", "taux_horaire": 5.0, "statut": "Actif"},
        {"nom": "Mécanicien poste 3", "pin": "2113", "contact": "", "poste": "Poste 3", "specialite": "Mécanique", "taux_horaire": 5.0, "statut": "Actif"},
        {"nom": "Électricien poste 3", "pin": "2123", "contact": "", "poste": "Poste 3", "specialite": "Électrique", "taux_horaire": 5.0, "statut": "Actif"},
        {
            "nom": "Responsable Maintenance",
            "pin": "2000",
            "contact": "",
            "poste": "Régime journalier",
            "specialite": "Responsable Maintenance",
            "taux_horaire": 8.0,
            "statut": "Actif",
        },
    ],
    "magasin_pr": [
        {"nom": "Magasinier PR poste 1", "pin": "3111", "contact": "", "poste": "Poste 1", "statut": "Actif"},
        {"nom": "Magasinier PR poste 2", "pin": "3112", "contact": "", "poste": "Poste 2", "statut": "Actif"},
        {"nom": "Magasinier PR poste 3", "pin": "3113", "contact": "", "poste": "Poste 3", "statut": "Actif"},
        {"nom": "Responsable MPR", "pin": "3000", "contact": "", "poste": "Régime journalier", "statut": "Actif"},
    ],
    "personnes_a_informer": [
        {"nom": "Responsable Général Production", "contact": "", "statut": "Actif"},
        {"nom": "Responsable Maintenance Général", "contact": "", "statut": "Actif"},
        {"nom": "Directeur de Maintenance", "contact": "", "statut": "Actif"},
        {"nom": "Directeur de Production", "contact": "", "statut": "Actif"},
    ],
}

TICKET_COLUMNS = [
    "id",
    "date_creation",
    "date_intervention",
    "demandeur",
    "poste_demandeur",
    "quart_scan",
    "machine",
    "etat_machine_decl",
    "debut_arret",
    "fin_arret",
    "duree_arret_heures",
    "type_panne",
    "urgence",
    "mode_notification",
    "destinataires_office",
    "destinataires_informes",
    "statut",
    "intervenant_nom",
    "duree_mo_minutes",
    "duree_heures",
    "cout_main_oeuvre",
    "piece_rechange",
    "cout_pieces",
    "commentaire",
]


@st.cache_resource
def get_supabase() -> Client:
    url = st.secrets["supabase"]["url"]
    key = st.secrets["supabase"]["key"]
    return create_client(url, key)


def now_tunis() -> datetime:
    return datetime.now(TUNIS_TZ)


def determiner_quart_actuel() -> tuple[str, str]:
    maintenant = now_tunis()
    heure = maintenant.hour
    date_jour = maintenant.date().isoformat()
    if 5 <= heure < 13:
        return date_jour, "06-14"
    elif 13 <= heure < 21:
        return date_jour, "14-22"
    else:
        return date_jour, "22-06"


def poste_label_from_code(code: str) -> str:
    mapping = {
        "POSTE1": "Poste 1",
        "POSTE2": "Poste 2",
        "POSTE3": "Poste 3",
    }
    return mapping.get((code or "").strip().upper(), "")


def poste_code_from_label(label: str) -> str:
    mapping = {
        "Poste 1": "POSTE1",
        "Poste 2": "POSTE2",
        "Poste 3": "POSTE3",
    }
    return mapping.get((label or "").strip(), "POSTE1")


def enregistrer_prise_de_poste(
    sb: Client,
    poste_code: str,
    demandeur_nom: str,
    role_val: str = "Demandeurs",
    specialite_val: str = "",
) -> tuple[bool, str, str]:
    date_jour, quart = determiner_quart_actuel()
    try:
        sb.table("prises_de_poste").upsert(
            {
                "date_jour": date_jour,
                "poste_code": poste_code.upper(),
                "quart": quart,
                "role": role_val,
                "specialite": specialite_val,
                "demandeur_nom": demandeur_nom,
                "heure_scan": now_tunis().isoformat(),
            },
            on_conflict="date_jour,poste_code,quart,role,specialite",
        ).execute()
        return True, date_jour, quart
    except Exception as exc:
        st.error(f"Erreur enregistrement prise de poste : {exc}")
        return False, date_jour, quart


def get_active_scans_for_poste(sb: Client, poste_label: str) -> list[dict]:
    date_jour, quart = determiner_quart_actuel()
    poste_code = poste_code_from_label(poste_label)
    try:
        res = (
            sb.table("prises_de_poste")
            .select("*")
            .eq("date_jour", date_jour)
            .eq("poste_code", poste_code)
            .eq("quart", quart)
            .execute()
        )
        return res.data or []
    except Exception:
        return []


def get_active_demandeur_for_poste(sb: Client, poste_label: str) -> dict | None:
    scans = get_active_scans_for_poste(sb, poste_label)
    for sc in scans:
        if sc.get("role") == "Demandeurs":
            return sc
    return scans[0] if scans else None


def compute_duree_arret_heures(debut_str: str, fin_str: str) -> float:
    if not debut_str or not fin_str:
        return 0.0
    dt1 = None
    dt2 = None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt1 = datetime.strptime(debut_str.strip(), fmt)
            break
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt2 = datetime.strptime(fin_str.strip(), fmt)
            break
        except ValueError:
            pass
    if dt1 and dt2 and dt2 >= dt1:
        return round((dt2 - dt1).total_seconds() / 3600.0, 2)
    return 0.0


def infer_poste_from_label(label: str) -> str | None:
    txt = (label or "").lower()
    if re.search(r"\bposte\s*1\b", txt):
        return "Poste 1"
    if re.search(r"\bposte\s*2\b", txt):
        return "Poste 2"
    if re.search(r"\bposte\s*3\b", txt):
        return "Poste 3"
    if "journalier" in txt or "responsable maintenance" in txt or "responsable mpr" in txt:
        return "Régime journalier"
    return None


def resolve_poste(poste_val: str, name_val: str = "", fallback: str = "Poste 1") -> str:
    val = (poste_val or "").strip()
    if val in POSTE_OPTIONS:
        return val
    inferred = infer_poste_from_label(name_val)
    if inferred in POSTE_OPTIONS:
        return inferred
    return fallback


def infer_specialite(spec_val: str, name_val: str) -> str:
    if spec_val in SPECIALITE_OPTIONS:
        return spec_val
    low = (name_val or "").lower()
    if "responsable" in low:
        return "Responsable Maintenance"
    if "electr" in low or "électr" in low:
        return "Électrique"
    return "Mécanique"


def get_intervenant_taux_horaire(config: dict, intervenant_nom: str) -> float:
    for iv in config.get("intervenants", []):
        if iv.get("nom", "").strip().lower() == (intervenant_nom or "").strip().lower():
            try:
                return float(iv.get("taux_horaire", 0.0) or 0.0)
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def find_contact_in_config(config: dict, nom: str) -> str:
    low = (nom or "").strip().lower()
    for section in ("demandeurs", "intervenants", "magasin_pr", "administrateurs", "personnes_a_informer"):
        for item in config.get(section, []):
            if item.get("nom", "").strip().lower() == low:
                return (item.get("contact") or "").strip()
    return ""


def normalize_config(loaded: dict) -> dict:
    merged = json.loads(json.dumps(DEFAULT_CONFIG))
    if not loaded:
        return merged

    if "app_url" in loaded and loaded["app_url"]:
        merged["app_url"] = loaded["app_url"]

    if "machines" in loaded and isinstance(loaded["machines"], list):
        norm_m = []
        for m in loaded["machines"]:
            if isinstance(m, str) and m.strip():
                norm_m.append({"nom": m.strip(), "etat": "Actif", "etat_prod": "En production"})
            elif isinstance(m, dict) and m.get("nom", "").strip():
                etat = m.get("etat", "Actif")
                if etat not in ("Actif", "Inactif"):
                    etat = "Actif"
                etat_prod = m.get("etat_prod", "En production")
                if etat_prod not in ("En production", "En arrêt"):
                    etat_prod = "En production"
                norm_m.append({"nom": m["nom"].strip(), "etat": etat, "etat_prod": etat_prod})
        if norm_m:
            merged["machines"] = norm_m

    if "types_panne" in loaded and isinstance(loaded["types_panne"], list):
        norm_t = []
        for t in loaded["types_panne"]:
            if isinstance(t, str) and t.strip():
                norm_t.append({"libelle": t.strip(), "statut": "Actif"})
            elif isinstance(t, dict) and t.get("libelle", "").strip():
                st_val = t.get("statut", "Actif")
                norm_t.append({"libelle": t["libelle"].strip(), "statut": st_val if st_val in ("Actif", "Inactif") else "Actif"})
        if norm_t:
            merged["types_panne"] = norm_t

    if "administrateurs" in loaded and isinstance(loaded["administrateurs"], list) and loaded["administrateurs"]:
        norm_adm = []
        for a in loaded["administrateurs"]:
            if isinstance(a, dict) and a.get("nom", "").strip():
                norm_adm.append(
                    {
                        "nom": a["nom"].strip(),
                        "pin": str(a.get("pin", "1234")).strip() or "1234",
                        "contact": str(a.get("contact", "")).strip(),
                        "statut": a.get("statut", "Actif") if a.get("statut") in ("Actif", "Inactif") else "Actif",
                    }
                )
        if norm_adm:
            merged["administrateurs"] = norm_adm
    elif "admin_nom" in loaded or "admin_pin" in loaded:
        merged["administrateurs"] = [
            {
                "nom": str(loaded.get("admin_nom", "Administrateur Principal")).strip(),
                "pin": str(loaded.get("admin_pin", "1234")).strip(),
                "contact": "",
                "statut": "Actif",
            }
        ]

    dem_src = loaded.get("demandeurs") or loaded.get("equipe_production")
    if isinstance(dem_src, list) and dem_src:
        norm_dem = []
        for d in dem_src:
            if isinstance(d, dict) and d.get("nom", "").strip():
                nom = d["nom"].strip()
                norm_dem.append(
                    {
                        "nom": nom,
                        "pin": str(d.get("pin", "1111")).strip() or "1111",
                        "contact": str(d.get("contact", "")).strip(),
                        "poste": resolve_poste(d.get("poste", ""), nom, fallback="Poste 1"),
                        "statut": d.get("statut", "Actif") if d.get("statut") in ("Actif", "Inactif") else "Actif",
                    }
                )
        if norm_dem:
            merged["demandeurs"] = norm_dem

    if "intervenants" in loaded and isinstance(loaded["intervenants"], list) and loaded["intervenants"]:
        norm_int = []
        for iv in loaded["intervenants"]:
            if isinstance(iv, dict) and iv.get("nom", "").strip():
                nom = iv["nom"].strip()
                try:
                    taux = float(iv.get("taux_horaire", 0.0) or 0.0)
                except (TypeError, ValueError):
                    taux = 0.0
                norm_int.append(
                    {
                        "nom": nom,
                        "pin": str(iv.get("pin", "2222")).strip() or "2222",
                        "contact": str(iv.get("contact", "")).strip(),
                        "poste": resolve_poste(iv.get("poste", ""), nom, fallback="Poste 1"),
                        "specialite": infer_specialite(iv.get("specialite", ""), nom),
                        "taux_horaire": taux,
                        "statut": iv.get("statut", "Actif") if iv.get("statut") in ("Actif", "Inactif") else "Actif",
                    }
                )
        if norm_int:
            merged["intervenants"] = norm_int

    if "magasin_pr" in loaded and isinstance(loaded["magasin_pr"], list) and loaded["magasin_pr"]:
        norm_pr = []
        for pr in loaded["magasin_pr"]:
            if isinstance(pr, dict) and pr.get("nom", "").strip():
                nom = pr["nom"].strip()
                norm_pr.append(
                    {
                        "nom": nom,
                        "pin": str(pr.get("pin", "3333")).strip() or "3333",
                        "contact": str(pr.get("contact", "")).strip(),
                        "poste": resolve_poste(pr.get("poste", ""), nom, fallback="Poste 1"),
                        "statut": pr.get("statut", "Actif") if pr.get("statut") in ("Actif", "Inactif") else "Actif",
                    }
                )
        if norm_pr:
            merged["magasin_pr"] = norm_pr

    if "personnes_a_informer" in loaded and isinstance(loaded["personnes_a_informer"], list):
        excluded_keywords = ("mécanicien", "mecanicien", "electricien", "électricien", "magasinier", "responsable mpr", "responsable maintenance fonderie")
        norm_inf = []
        for p in loaded["personnes_a_informer"]:
            if isinstance(p, dict) and p.get("nom", "").strip():
                nom = p["nom"].strip()
                if any(k in nom.lower() for k in excluded_keywords):
                    continue
                norm_inf.append(
                    {
                        "nom": nom,
                        "contact": str(p.get("contact", "")).strip(),
                        "statut": p.get("statut", "Actif") if p.get("statut") in ("Actif", "Inactif") else "Actif",
                    }
                )
        if norm_inf:
            merged["personnes_a_informer"] = norm_inf

    return merged


def load_config(sb: Client) -> dict:
    try:
        res = sb.table("app_config").select("data").eq("id", "default").execute()
        if res.data and len(res.data) > 0:
            raw = res.data[0].get("data")
            loaded = json.loads(raw) if isinstance(raw, str) else (raw or {})
            return normalize_config(loaded)
    except Exception as exc:
        st.warning(f"Lecture configuration Supabase : {exc}")
    save_config(sb, DEFAULT_CONFIG)
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(sb: Client, config: dict) -> bool:
    try:
        sb.table("app_config").upsert(
            {
                "id": "default",
                "data": config,
                "updated_at": now_tunis().isoformat(),
            }
        ).execute()
        return True
    except Exception as exc:
        st.error(f"Échec sauvegarde configuration : {exc}")
        return False


def set_machine_etat_prod(sb: Client, config: dict, machine_nom: str, nouvel_etat_prod: str) -> None:
    changed = False
    for m in config.get("machines", []):
        if m.get("nom") == machine_nom and m.get("etat_prod") != nouvel_etat_prod:
            m["etat_prod"] = nouvel_etat_prod
            changed = True
    if changed:
        save_config(sb, config)


def sync_machine_etat_from_tickets(sb: Client, config: dict, machine_nom: str, exclude_ticket_id: str | None = None) -> None:
    try:
        res = sb.table("tickets").select("id,statut,etat_machine_decl").eq("machine", machine_nom).execute()
        rows = res.data or []
        has_active_stop = any(
            r.get("id") != exclude_ticket_id
            and r.get("statut") not in ("Clôturée", "Annulée")
            and r.get("etat_machine_decl") == "En arrêt"
            for r in rows
        )
        set_machine_etat_prod(sb, config, machine_nom, "En arrêt" if has_active_stop else "En production")
    except Exception:
        pass


def is_ticket_unprocessed(row: pd.Series) -> bool:
    statut = str(row.get("statut") or "")
    intervenant = str(row.get("intervenant_nom") or "").strip()
    piece = str(row.get("piece_rechange") or "").strip()
    duree_mo = float(row.get("duree_mo_minutes") or 0.0)
    cout_mo = float(row.get("cout_main_oeuvre") or 0.0)
    cout_pr = float(row.get("cout_pieces") or 0.0)
    return (
        statut == "Ouverte"
        and not intervenant
        and not piece
        and duree_mo == 0.0
        and cout_mo == 0.0
        and cout_pr == 0.0
    )


def load_tickets(sb: Client) -> pd.DataFrame:
    try:
        res = sb.table("tickets").select("*").order("date_creation", desc=True).execute()
        rows = res.data or []
        if not rows:
            return pd.DataFrame(columns=TICKET_COLUMNS)
        df = pd.DataFrame(rows)
        for col in TICKET_COLUMNS:
            if col not in df.columns:
                df[col] = 0 if col in ("urgence", "duree_arret_heures", "duree_mo_minutes", "duree_heures", "cout_main_oeuvre", "cout_pieces") else ""
        for num_col in ("urgence", "duree_arret_heures", "duree_mo_minutes", "duree_heures", "cout_main_oeuvre", "cout_pieces"):
            df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0)
        df["poste_demandeur"] = df.apply(
            lambda r: resolve_poste(str(r.get("poste_demandeur", "")), str(r.get("demandeur", "")), fallback="Poste 1"),
            axis=1,
        )
        return df[TICKET_COLUMNS]
    except Exception as exc:
        st.error(f"Erreur chargement tickets Supabase : {exc}")
        return pd.DataFrame(columns=TICKET_COLUMNS)


def create_ticket(sb: Client, payload: dict) -> bool:
    try:
        sb.table("tickets").insert(payload).execute()
        return True
    except Exception as exc:
        st.error(f"Erreur création ticket : {exc}")
        return False


def update_ticket(sb: Client, ticket_id: str, updates: dict) -> bool:
    try:
        sb.table("tickets").update(updates).eq("id", ticket_id).execute()
        return True
    except Exception as exc:
        st.error(f"Erreur mise à jour ticket : {exc}")
        return False


def delete_ticket(sb: Client, ticket_id: str) -> bool:
    try:
        sb.table("tickets").delete().eq("id", ticket_id).execute()
        return True
    except Exception as exc:
        st.error(f"Erreur suppression ticket : {exc}")
        return False


def make_qr_bytes(url: str) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def get_all_machine_names(config: dict) -> list[str]:
    return [m.get("nom", "").strip() for m in config.get("machines", []) if m.get("nom", "").strip()]


def get_active_machine_names(config: dict) -> list[str]:
    return [
        m.get("nom", "").strip()
        for m in config.get("machines", [])
        if m.get("nom", "").strip() and m.get("etat", "Actif") == "Actif"
    ]


def get_active_types_panne(config: dict) -> list[str]:
    return [
        t.get("libelle", "").strip()
        for t in config.get("types_panne", [])
        if t.get("libelle", "").strip() and t.get("statut", "Actif") == "Actif"
    ]


def get_auto_recipients(
    config: dict,
    user_poste: str,
    type_panne: str,
    scans_actifs: list[dict] | None = None,
) -> list[dict]:
    recipients = []
    seen = set()
    panne_low = (type_panne or "").lower()
    is_elec = "electr" in panne_low or "électr" in panne_low or "automate" in panne_low
    is_meca = "mecan" in panne_low or "mécan" in panne_low or "hydraul" in panne_low or "vérin" in panne_low or "moule" in panne_low

    def add_rec(nom: str, contact: str, role_cible: str, user_target: str):
        key = nom.lower().strip()
        if key and key not in seen:
            seen.add(key)
            recipients.append(
                {
                    "nom": nom.strip(),
                    "contact": (contact or "").strip(),
                    "role_cible": role_cible,
                    "user_target": user_target.strip(),
                }
            )

    scans = scans_actifs or []
    scanned_int_meca = []
    scanned_int_elec = []
    scanned_int_any = []
    scanned_pr = []

    for sc in scans:
        nom_sc = (sc.get("demandeur_nom") or "").strip()
        role_sc = (sc.get("role") or "").strip()
        spec_sc = infer_specialite(sc.get("specialite", ""), nom_sc)
        if not nom_sc:
            continue
        if role_sc == "Intervenants":
            scanned_int_any.append((nom_sc, spec_sc))
            if spec_sc == "Mécanique":
                scanned_int_meca.append(nom_sc)
            elif spec_sc == "Électrique":
                scanned_int_elec.append(nom_sc)
        elif role_sc == "Magasin PR":
            scanned_pr.append(nom_sc)

    added_scanned_int = False
    if is_elec and not is_meca and scanned_int_elec:
        for nom_sc in scanned_int_elec:
            add_rec(nom_sc, find_contact_in_config(config, nom_sc), "Intervenants", nom_sc)
            added_scanned_int = True
    elif is_meca and not is_elec and scanned_int_meca:
        for nom_sc in scanned_int_meca:
            add_rec(nom_sc, find_contact_in_config(config, nom_sc), "Intervenants", nom_sc)
            added_scanned_int = True
    elif not is_elec and not is_meca and scanned_int_any:
        for nom_sc, _ in scanned_int_any:
            add_rec(nom_sc, find_contact_in_config(config, nom_sc), "Intervenants", nom_sc)
            added_scanned_int = True

    for iv in config.get("intervenants", []):
        if iv.get("statut", "Actif") != "Actif":
            continue
        nom = iv.get("nom", "").strip()
        poste = resolve_poste(iv.get("poste", ""), nom, fallback="Poste 1")
        spec = infer_specialite(iv.get("specialite", ""), nom)

        if spec == "Responsable Maintenance" or poste == "Régime journalier":
            add_rec(nom, iv.get("contact", ""), "Intervenants", nom)
            continue

        if added_scanned_int:
            continue

        if poste != user_poste:
            continue

        if is_elec and not is_meca:
            if spec == "Électrique":
                add_rec(nom, iv.get("contact", ""), "Intervenants", nom)
        elif is_meca and not is_elec:
            if spec == "Mécanique":
                add_rec(nom, iv.get("contact", ""), "Intervenants", nom)
        else:
            add_rec(nom, iv.get("contact", ""), "Intervenants", nom)

    if scanned_pr:
        for nom_sc in scanned_pr:
            add_rec(nom_sc, find_contact_in_config(config, nom_sc), "Magasin PR", nom_sc)

    for pr in config.get("magasin_pr", []):
        if pr.get("statut", "Actif") != "Actif":
            continue
        nom = pr.get("nom", "").strip()
        poste = resolve_poste(pr.get("poste", ""), nom, fallback="Poste 1")
        if poste == "Régime journalier" or (not scanned_pr and poste == user_poste):
            add_rec(nom, pr.get("contact", ""), "Magasin PR", nom)

    return recipients


def get_optional_personnes_a_informer(config: dict) -> list[dict]:
    result = []
    for idx, p in enumerate(config.get("personnes_a_informer", [])):
        if p.get("statut", "Actif") != "Actif":
            continue
        nom = p.get("nom", "").strip()
        if not nom:
            continue
        result.append(
            {
                "key": f"chk_opt_inf_{idx}_{nom}",
                "nom": nom,
                "contact": p.get("contact", "").strip(),
                "role_cible": "Personne à informer",
                "user_target": nom,
            }
        )
    return result


def clean_phone_for_wa(contact: str) -> str:
    return re.sub(r"\D", "", contact or "")


def extract_ticket_id_from_text(text: str) -> str:
    m = re.search(r"\bTCK-[A-Z0-9]{4,12}\b", (text or "").upper())
    return m.group(0) if m else ""


def build_ticket_action_url(config: dict, ticket_id: str, role_cible: str, user_target: str) -> str:
    base_url = (config.get("app_url") or "").strip().rstrip("/")
    role_slug = {
        "Intervenants": "intervenants",
        "Magasin PR": "magasin_pr",
        "Personne à informer": "intervenants",
    }.get(role_cible, "intervenants")
    params = urllib.parse.urlencode({"ticket": ticket_id, "role": role_slug, "user": user_target})
    if base_url.startswith("http://") or base_url.startswith("https://"):
        sep = "&" if "?" in base_url else "?"
        return f"{base_url}{sep}{params}"
    return f"?{params}"


def build_whatsapp_message(ticket: dict, config: dict, role_cible: str, user_target: str) -> str:
    action_url = build_ticket_action_url(config, ticket["id"], role_cible, user_target)
    etat_mach = ticket.get("etat_machine_decl", "En production")
    lines = [
        f"🚨 *DEMANDE D'INTERVENTION — {ticket['id']}*",
        f"• *Machine :* {ticket['machine']} ({etat_mach})",
        f"• *Type de panne :* {ticket['type_panne']}",
        f"• *Urgence :* {ticket['urgence']}/5",
        f"• *Demandeur :* {ticket['demandeur']} ({ticket.get('poste_demandeur', '')})",
        f"• *Date :* {ticket['date_creation']}",
    ]
    if ticket.get("commentaire"):
        lines.append(f"• *Description :* {ticket['commentaire']}")
    lines.append(f"• *Accès direct ticket ({user_target}) :* {action_url}")
    return "\n".join(lines)


def build_whatsapp_links(ticket: dict, recipients: list[dict], config: dict) -> list[dict]:
    links = []
    for item in recipients:
        nom = item["nom"]
        role_cible = item["role_cible"]
        user_target = item.get("user_target", nom)
        encoded = urllib.parse.quote(build_whatsapp_message(ticket, config, role_cible, user_target))
        digits = clean_phone_for_wa(item.get("contact", ""))
        if len(digits) >= 8:
            url = f"https://wa.me/{digits}?text={encoded}"
            has_phone = True
        else:
            url = f"https://wa.me/?text={encoded}"
            has_phone = False
        links.append(
            {
                "nom": nom,
                "role_cible": role_cible,
                "url": url,
                "has_phone": has_phone,
            }
        )
    return links


# --- Vérification des secrets ---
if "supabase" not in st.secrets or not st.secrets["supabase"].get("url") or not st.secrets["supabase"].get("key"):
    st.error("Configuration manquante dans `.streamlit/secrets.toml` : ajoutez `[supabase]`, `url` et `key`.")
    st.stop()

supabase = get_supabase()
config = load_config(supabase)
df_tickets = load_tickets(supabase)

query_machine = st.query_params.get("machine", "")
query_ticket = extract_ticket_id_from_text(st.query_params.get("ticket", ""))
query_role_param = (st.query_params.get("role", "") or "").strip().lower()
query_user_param = (st.query_params.get("user", "") or "").strip()
query_prise_poste = (st.query_params.get("prise_poste", "") or "").strip().upper()

# --- État de session ---
if "role" not in st.session_state:
    st.session_state.role = None
if "user_name" not in st.session_state:
    st.session_state.user_name = ""
if "user_poste" not in st.session_state:
    st.session_state.user_poste = "Poste 1"
if "user_quart" not in st.session_state:
    st.session_state.user_quart = ""
if "user_specialite" not in st.session_state:
    st.session_state.user_specialite = ""
if "last_wa_ticket" not in st.session_state:
    st.session_state.last_wa_ticket = None
if "active_ticket_id" not in st.session_state:
    st.session_state.active_ticket_id = query_ticket

if query_ticket and not st.session_state.active_ticket_id:
    st.session_state.active_ticket_id = query_ticket

# --- Barre latérale : Connexion ---
st.sidebar.title("🏭 MAINTEX")

if query_prise_poste in ("POSTE1", "POSTE2", "POSTE3") and st.session_state.role is None:
    date_j, quart_j = determiner_quart_actuel()
    poste_lbl = poste_label_from_code(query_prise_poste)
    st.warning(f"📍 **Prise de poste détectée : {poste_lbl}** — Date : **{date_j}** | Quart détecté : **{quart_j}**")
    st.info("Choisissez votre profil, votre nom et saisissez votre code PIN pour vous affecter à ce poste sur ce quart (y compris en cas de permutation ou renfort journalier).")

    role_qr = st.selectbox("Votre profil", ["Demandeurs", "Intervenants", "Magasin PR"], key="qr_role_select")
    if role_qr == "Demandeurs":
        liste_qr = [d for d in config.get("demandeurs", []) if d.get("statut", "Actif") == "Actif"]
    elif role_qr == "Intervenants":
        liste_qr = [iv for iv in config.get("intervenants", []) if iv.get("statut", "Actif") == "Actif"]
    else:
        liste_qr = [pr for pr in config.get("magasin_pr", []) if pr.get("statut", "Actif") == "Actif"]

    if liste_qr:
        with st.form("form_prise_poste_qr"):
            nom_qr = st.selectbox("Votre nom / fonction", [u["nom"] for u in liste_qr])
            pin_qr = st.text_input("Votre code PIN", type="password")
            if st.form_submit_button("✅ Valider ma prise de poste", type="primary"):
                rec = next((u for u in liste_qr if u["nom"] == nom_qr), None)
                if rec and pin_qr == str(rec.get("pin", "")):
                    spec_qr = infer_specialite(rec.get("specialite", ""), nom_qr) if role_qr == "Intervenants" else ""
                    ok, dj, qj = enregistrer_prise_de_poste(supabase, query_prise_poste, nom_qr, role_qr, spec_qr)
                    if ok:
                        st.session_state.role = role_qr
                        st.session_state.user_name = nom_qr
                        st.session_state.user_poste = poste_lbl
                        st.session_state.user_quart = qj
                        st.session_state.user_specialite = spec_qr
                        st.success(f"Prise de poste validée pour **{nom_qr}** ({role_qr}) sur **{poste_lbl}** ({qj}).")
                        st.rerun()
                else:
                    st.error("Code PIN incorrect.")
    else:
        st.warning(f"Aucun utilisateur actif dans le profil {role_qr}.")
    st.stop()

if st.session_state.role is None:
    st.sidebar.subheader("Connexion")
    role_options = [
        "Demandeurs",
        "Intervenants",
        "Magasin PR",
        "Administrateur",
    ]
    default_role_idx = 0
    if query_role_param in ("intervenants", "maintenance"):
        default_role_idx = 1
    elif query_role_param == "magasin_pr":
        default_role_idx = 2
    elif query_role_param == "administrateur":
        default_role_idx = 3

    role_choice = st.sidebar.selectbox("Profil d'accès", role_options, index=default_role_idx)

    selected_user_label = ""
    selected_user_poste = "Poste 1"
    selected_user_spec = ""
    expected_pin = ""

    if role_choice == "Administrateur":
        admins = [a for a in config.get("administrateurs", []) if a.get("statut", "Actif") == "Actif"]
        if not admins:
            st.sidebar.error("Aucun administrateur actif.")
            st.stop()
        noms_adm = [a["nom"] for a in admins]
        selected_user_label = st.sidebar.selectbox("Administrateur", noms_adm)
        for a in admins:
            if a["nom"] == selected_user_label:
                expected_pin = str(a["pin"])
                selected_user_poste = "Régime journalier"
                break

    elif role_choice == "Demandeurs":
        dems = [d for d in config.get("demandeurs", []) if d.get("statut", "Actif") == "Actif"]
        if not dems:
            st.sidebar.warning("Aucun demandeur actif.")
            st.stop()
        noms_dem = [d["nom"] for d in dems]
        selected_user_label = st.sidebar.selectbox("Demandeur", noms_dem)
        for d in dems:
            if d["nom"] == selected_user_label:
                expected_pin = str(d["pin"])
                selected_user_poste = resolve_poste(d.get("poste", ""), selected_user_label, fallback="Poste 1")
                break

    elif role_choice == "Intervenants":
        ints = [iv for iv in config.get("intervenants", []) if iv.get("statut", "Actif") == "Actif"]
        if not ints:
            st.sidebar.warning("Aucun intervenant actif.")
            st.stop()
        noms_int = [iv["nom"] for iv in ints]
        def_i = noms_int.index(query_user_param) if query_user_param in noms_int else 0
        selected_user_label = st.sidebar.selectbox("Intervenant", noms_int, index=def_i)
        for iv in ints:
            if iv["nom"] == selected_user_label:
                expected_pin = str(iv["pin"])
                selected_user_poste = resolve_poste(iv.get("poste", ""), selected_user_label, fallback="Poste 1")
                selected_user_spec = infer_specialite(iv.get("specialite", ""), selected_user_label)
                break
        wa_ref_input = st.sidebar.text_input(
            "Ticket WhatsApp (optionnel)",
            value=st.session_state.active_ticket_id or query_ticket,
            placeholder="TCK-XXXXXX",
        )
        tid = extract_ticket_id_from_text(wa_ref_input)
        if tid:
            st.session_state.active_ticket_id = tid

    elif role_choice == "Magasin PR":
        prs = [pr for pr in config.get("magasin_pr", []) if pr.get("statut", "Actif") == "Actif"]
        if not prs:
            st.sidebar.warning("Aucun membre actif dans Magasin PR.")
            st.stop()
        noms_pr = [pr["nom"] for pr in prs]
        def_p = noms_pr.index(query_user_param) if query_user_param in noms_pr else 0
        selected_user_label = st.sidebar.selectbox("Magasin PR", noms_pr, index=def_p)
        for pr in prs:
            if pr["nom"] == selected_user_label:
                expected_pin = str(pr["pin"])
                selected_user_poste = resolve_poste(pr.get("poste", ""), selected_user_label, fallback="Poste 1")
                break
        wa_ref_input = st.sidebar.text_input(
            "Ticket WhatsApp (optionnel)",
            value=st.session_state.active_ticket_id or query_ticket,
            placeholder="TCK-XXXXXX",
        )
        tid = extract_ticket_id_from_text(wa_ref_input)
        if tid:
            st.session_state.active_ticket_id = tid

    pin_input = st.sidebar.text_input("Code PIN", type="password")
    if st.sidebar.button("Se connecter", use_container_width=True):
        if pin_input == expected_pin:
            st.session_state.role = role_choice
            st.session_state.user_name = selected_user_label
            st.session_state.user_poste = selected_user_poste
            st.session_state.user_specialite = selected_user_spec
            st.session_state.user_quart = ""
            st.rerun()
        else:
            st.sidebar.error("Code PIN incorrect.")
    st.info("Connectez-vous via le menu de gauche (ou scannez le QR code de votre poste) pour accéder à votre espace.")
    st.stop()

role = st.session_state.role
is_resp_maintenance = (
    role == "Intervenants"
    and (
        st.session_state.user_specialite == "Responsable Maintenance"
        or st.session_state.user_poste == "Régime journalier"
    )
)
can_delete_ticket = (role == "Administrateur") or is_resp_maintenance

st.sidebar.success(f"Connecté : **{role}** — {st.session_state.user_name}")
if role != "Administrateur":
    quart_txt = f" | Quart : **{st.session_state.user_quart}**" if st.session_state.user_quart else ""
    st.sidebar.caption(f"Poste / Régime : **{st.session_state.user_poste}**{quart_txt}")
if st.session_state.active_ticket_id and role in ("Intervenants", "Magasin PR"):
    st.sidebar.caption(f"Ticket lié : **{st.session_state.active_ticket_id}**")

if st.sidebar.button("Déconnexion", use_container_width=True):
    st.session_state.role = None
    st.session_state.user_name = ""
    st.session_state.user_poste = "Poste 1"
    st.session_state.user_quart = ""
    st.session_state.user_specialite = ""
    st.session_state.last_wa_ticket = None
    st.rerun()

# --- Menus par rôle ---
if role == "Demandeurs":
    menus = ["Nouvelle demande", "Suivi demande"]
elif role == "Intervenants":
    if is_resp_maintenance:
        menus = [
            "Tableau de bord",
            "Traitement des tickets",
            "Historique par machine",
            "Gestion (Mini-Admin)",
        ]
    else:
        menus = ["Traitement des tickets", "Historique par machine"]
elif role == "Magasin PR":
    menus = ["Pièces de rechange (Ticket)", "Historique par machine"]
else:
    menus = [
        "Tableau de bord",
        "Traitement des tickets",
        "Historique par machine",
        "Nouvelle demande",
        "QR Codes machines",
        "QR Codes postes",
        "Administration",
    ]

page = st.sidebar.radio("Navigation", menus)

# --- Page 1 : Nouvelle demande ---
if page == "Nouvelle demande":
    st.header("🚨 Nouvelle demande d'intervention")
    machines_actives = get_active_machine_names(config)
    types_actifs = get_active_types_panne(config)
    personnes_optionnelles = get_optional_personnes_a_informer(config)

    if not machines_actives:
        st.warning("Aucune machine n'est actuellement à l'état général **Actif**.")
        st.stop()

    if not types_actifs:
        st.warning("Aucun type de panne n'est actuellement à l'état **Actif**.")
        st.stop()

    default_idx = 0
    if query_machine in machines_actives:
        default_idx = machines_actives.index(query_machine)

    poste_cible = resolve_poste(st.session_state.user_poste, st.session_state.user_name, fallback="Poste 1")
    scans_actifs = get_active_scans_for_poste(supabase, poste_cible)
    active_scan = next((sc for sc in scans_actifs if sc.get("role") == "Demandeurs"), None)
    default_demandeur = st.session_state.user_name
    date_jour, quart_actuel = determiner_quart_actuel()
    if active_scan and role == "Demandeurs":
        default_demandeur = active_scan.get("demandeur_nom", st.session_state.user_name)

    col1, col2 = st.columns(2)
    with col1:
        machine = st.selectbox("Machine concernée (Actives)", machines_actives, index=default_idx)
        etat_machine_decl = st.radio(
            "État actuel de la machine",
            ["En production", "En arrêt"],
            horizontal=True,
            help="Si vous choisissez 'En arrêt', le chronomètre d'arrêt démarre automatiquement jusqu'à la remise en production par l'intervenant.",
        )
        type_panne = st.selectbox("Type de panne", types_actifs)
        urgence = st.slider("Niveau d'urgence (1 = faible, 5 = arrêt critique)", 1, 5, 4)
    with col2:
        demandeur = st.text_input("Demandeur", value=default_demandeur)
        st.caption(f"Quart en cours : **{quart_actuel}** ({date_jour}) — Poste : **{poste_cible}**")
        mode_notif = st.selectbox("Mode de notification", ["WhatsApp", "Appel direct", "Tableau GMAO"])

    auto_recipients = get_auto_recipients(config, poste_cible, type_panne, scans_actifs)

    st.markdown("**1. Destinataires informés d'office (automatiques)**")
    if auto_recipients:
        st.info(" • ".join([r["nom"] for r in auto_recipients]))
    else:
        st.caption("Aucun destinataire d'office configuré pour ce poste.")

    st.markdown("**2. Personnes à informer (au choix selon la gravité)**")
    checked_optionals = []
    if personnes_optionnelles:
        chk_cols = st.columns(2)
        for idx, item in enumerate(personnes_optionnelles):
            with chk_cols[idx % 2]:
                if st.checkbox(item["nom"], value=False, key=item["key"]):
                    checked_optionals.append(item)
    else:
        st.caption("Aucune personne optionnelle configurée.")

    commentaire = st.text_area("Description du problème / symptômes observés")

    if st.button("Envoyer la demande", type="primary"):
        now_str = now_tunis().strftime("%Y-%m-%d %H:%M:%S")
        debut_arret_val = now_str if etat_machine_decl == "En arrêt" else ""
        office_names = [x["nom"] for x in auto_recipients]
        opt_names = [x["nom"] for x in checked_optionals]
        all_recipients = auto_recipients + checked_optionals

        new_row = {
            "id": f"TCK-{uuid.uuid4().hex[:6].upper()}",
            "date_creation": now_str,
            "date_intervention": "",
            "demandeur": demandeur.strip() or st.session_state.user_name,
            "poste_demandeur": poste_cible,
            "quart_scan": quart_actuel,
            "machine": machine,
            "etat_machine_decl": etat_machine_decl,
            "debut_arret": debut_arret_val,
            "fin_arret": "",
            "duree_arret_heures": 0.0,
            "type_panne": type_panne,
            "urgence": int(urgence),
            "mode_notification": mode_notif,
            "destinataires_office": ", ".join(office_names),
            "destinataires_informes": ", ".join(opt_names),
            "statut": "Ouverte",
            "intervenant_nom": "",
            "duree_mo_minutes": 0.0,
            "duree_heures": 0.0,
            "cout_main_oeuvre": 0.0,
            "piece_rechange": "",
            "cout_pieces": 0.0,
            "commentaire": commentaire.strip(),
        }
        if create_ticket(supabase, new_row):
            set_machine_etat_prod(supabase, config, machine, etat_machine_decl)
            wa_links = build_whatsapp_links(new_row, all_recipients, config)
            st.session_state.last_wa_ticket = {
                "ticket": new_row,
                "wa_links": wa_links,
            }
            st.rerun()

    if st.session_state.last_wa_ticket:
        last_info = st.session_state.last_wa_ticket
        t_data = last_info["ticket"]
        wa_links = last_info.get("wa_links", [])
        st.success(f"Demande **{t_data['id']}** enregistrée pour **{t_data['machine']}** ({t_data.get('etat_machine_decl', 'En production')}).")

        if wa_links:
            st.markdown("**Envoyer sur WhatsApp aux personnes ciblées :**")
            btn_cols = st.columns(2)
            for idx, link_info in enumerate(wa_links):
                badge = "" if link_info["has_phone"] else " (choisir contact)"
                with btn_cols[idx % 2]:
                    st.markdown(
                        f'<a href="{link_info["url"]}" target="_blank" style="display:block;margin-bottom:0.5rem;'
                        f'padding:0.55rem 1rem;background-color:#25D366;color:white;font-weight:600;'
                        f'text-decoration:none;border-radius:0.5rem;text-align:center;">'
                        f'📲 {link_info["nom"]}{badge}</a>',
                        unsafe_allow_html=True,
                    )

# --- Page 2 : Suivi demande ---
elif page == "Suivi demande":
    st.header("📋 Suivi de mes demandes")
    user_p = resolve_poste(st.session_state.user_poste, st.session_state.user_name, fallback="Poste 1")
    st.caption(f"Demandeur : **{st.session_state.user_name}** — Poste : **{user_p}**")

    if df_tickets.empty:
        st.info("Aucune demande enregistrée pour le moment.")
    else:
        df_user = df_tickets[df_tickets["poste_demandeur"] == user_p].copy()
        if df_user.empty:
            st.info(f"Aucune demande enregistrée pour **{user_p}**.")
        else:
            st.dataframe(df_user, use_container_width=True, hide_index=True)

            cancelable_ids = [
                str(r["id"])
                for _, r in df_user.iterrows()
                if is_ticket_unprocessed(r)
            ]
            if cancelable_ids:
                st.subheader("Annuler une demande non traitée")
                st.caption("Seules les demandes encore **Ouverte** et non prises en charge (ni intervenant, ni Magasin PR) peuvent être annulées.")
                sel_cancel = st.selectbox("Demande à annuler", cancelable_ids, key="sel_cancel_dem")
                if st.button("🚫 Annuler la demande", type="secondary"):
                    row_c = df_user[df_user["id"] == sel_cancel].iloc[0]
                    now_str = now_tunis().strftime("%Y-%m-%d %H:%M:%S")
                    fin_arret_c = now_str if str(row_c.get("debut_arret") or "") else ""
                    ok = update_ticket(
                        supabase,
                        sel_cancel,
                        {
                            "statut": "Annulée",
                            "etat_machine_decl": "En production",
                            "fin_arret": fin_arret_c,
                            "duree_arret_heures": 0.0,
                            "duree_heures": 0.0,
                        },
                    )
                    if ok:
                        sync_machine_etat_from_tickets(supabase, config, str(row_c["machine"]), exclude_ticket_id=sel_cancel)
                        st.success(f"Demande **{sel_cancel}** annulée.")
                        st.rerun()
            else:
                st.caption("Aucune demande éligible à l'annulation (les demandes déjà traitées ou annulées sont verrouillées).")

# --- Page 3 : Traitement des tickets ---
elif page == "Traitement des tickets":
    st.header("🛠️ Traitement des tickets d'intervention")

    if df_tickets.empty:
        st.info("Aucun ticket enregistré pour le moment.")
    else:
        wa_msg_box = st.text_input(
            "Référence ou message WhatsApp du ticket",
            value=st.session_state.active_ticket_id or "",
            placeholder="Collez le message WhatsApp ou saisissez TCK-XXXXXX",
        )
        extracted_id = extract_ticket_id_from_text(wa_msg_box)
        if extracted_id:
            st.session_state.active_ticket_id = extracted_id

        if role == "Intervenants" and not is_resp_maintenance:
            df_visible = df_tickets[df_tickets["poste_demandeur"] == st.session_state.user_poste].copy()
            if st.session_state.user_specialite == "Électrique":
                df_visible = df_visible[
                    ~df_visible["type_panne"].str.lower().str.contains("mécan|mecan|hydraul", na=False)
                ]
            elif st.session_state.user_specialite == "Mécanique":
                df_visible = df_visible[
                    ~df_visible["type_panne"].str.lower().str.contains("électr|electr|automate", na=False)
                ]
        else:
            df_visible = df_tickets.copy()

        if df_visible.empty:
            st.info("Aucun ticket correspondant à votre poste / spécialité.")
        else:
            st.dataframe(df_visible, use_container_width=True, hide_index=True)

            ticket_ids = df_visible["id"].tolist()
            default_t_idx = ticket_ids.index(st.session_state.active_ticket_id) if st.session_state.active_ticket_id in ticket_ids else 0
            selected_id = st.selectbox("Sélectionner le ticket à traiter", ticket_ids, index=default_t_idx)
            st.session_state.active_ticket_id = selected_id
            current = df_visible[df_visible["id"] == selected_id].iloc[0]

            st.subheader(f"Intervention — Ticket {selected_id}")
            intervenants_actifs = [iv["nom"] for iv in config.get("intervenants", []) if iv.get("statut", "Actif") == "Actif"]
            default_int_nom = str(current.get("intervenant_nom") or "")
            if not default_int_nom and role == "Intervenants":
                default_int_nom = st.session_state.user_name
            int_idx = intervenants_actifs.index(default_int_nom) if default_int_nom in intervenants_actifs else 0

            with st.form("form_update_ticket"):
                c1, c2, c3 = st.columns(3)
                with c1:
                    statut_opts = ["Ouverte", "En cours", "Clôturée", "Annulée"]
                    s_idx = statut_opts.index(current["statut"]) if current["statut"] in statut_opts else 0
                    statut = st.selectbox("Statut du ticket", statut_opts, index=s_idx)
                    etat_cur = str(current.get("etat_machine_decl") or "En production")
                    etat_opts = ["En production", "En arrêt"]
                    e_idx = etat_opts.index(etat_cur) if etat_cur in etat_opts else 0
                    nouvel_etat_machine = st.selectbox("État de la machine après intervention", etat_opts, index=e_idx)
                    date_interv = st.text_input(
                        "Date d'intervention",
                        value=str(current["date_intervention"] or now_tunis().strftime("%Y-%m-%d %H:%M:%S")),
                    )
                with c2:
                    if intervenants_actifs:
                        intervenant_choisi = st.selectbox("Intervenant", intervenants_actifs, index=int_idx)
                    else:
                        intervenant_choisi = st.text_input("Intervenant", value=st.session_state.user_name)
                    taux_h = get_intervenant_taux_horaire(config, intervenant_choisi)
                    duree_mo_min = st.number_input(
                        "Temps passé main-d'œuvre (minutes)",
                        min_value=0.0,
                        step=5.0,
                        value=float(current.get("duree_mo_minutes") or 0.0),
                    )
                    cout_mo_calc = round((duree_mo_min / 60.0) * taux_h, 3)
                    st.caption(f"Taux horaire : **{taux_h:.3f} DT/h** → Coût MO calculé : **{cout_mo_calc:.3f} DT**")
                with c3:
                    st.text_input("Pièce de rechange (Magasin PR)", value=str(current.get("piece_rechange") or ""), disabled=True)
                    st.number_input("Coût pièces détachées (Magasin PR)", value=float(current["cout_pieces"]), disabled=True)
                    debut_arret_cur = str(current.get("debut_arret") or "")
                    if debut_arret_cur:
                        st.caption(f"⏱ Début d'arrêt : **{debut_arret_cur}**")
                        if current.get("fin_arret"):
                            st.caption(f"⏹ Fin d'arrêt : **{current.get('fin_arret')}** ({float(current.get('duree_arret_heures') or 0):.2f} h)")

                comm_update = st.text_area("Compte rendu / commentaire technique", value=str(current["commentaire"] or ""))
                if st.form_submit_button("Enregistrer l'intervention", type="primary"):
                    debut_arret_val = str(current.get("debut_arret") or "")
                    fin_arret_val = str(current.get("fin_arret") or "")
                    duree_arret_h = float(current.get("duree_arret_heures") or 0.0)

                    if statut == "Annulée":
                        nouvel_etat_machine = "En production"
                        if debut_arret_val and not fin_arret_val:
                            fin_arret_val = now_tunis().strftime("%Y-%m-%d %H:%M:%S")
                        duree_arret_h = 0.0
                    elif debut_arret_val and nouvel_etat_machine == "En production":
                        if not fin_arret_val:
                            fin_arret_val = now_tunis().strftime("%Y-%m-%d %H:%M:%S")
                        duree_arret_h = compute_duree_arret_heures(debut_arret_val, fin_arret_val)
                    elif not debut_arret_val and nouvel_etat_machine == "En arrêt":
                        debut_arret_val = now_tunis().strftime("%Y-%m-%d %H:%M:%S")
                        fin_arret_val = ""
                        duree_arret_h = 0.0

                    ok = update_ticket(
                        supabase,
                        selected_id,
                        {
                            "statut": statut,
                            "etat_machine_decl": nouvel_etat_machine,
                            "debut_arret": debut_arret_val,
                            "fin_arret": fin_arret_val,
                            "duree_arret_heures": float(duree_arret_h),
                            "duree_heures": float(duree_arret_h),
                            "date_intervention": date_interv.strip(),
                            "intervenant_nom": intervenant_choisi,
                            "duree_mo_minutes": float(duree_mo_min),
                            "cout_main_oeuvre": float(cout_mo_calc),
                            "commentaire": comm_update.strip(),
                        },
                    )
                    if ok:
                        sync_machine_etat_from_tickets(supabase, config, str(current["machine"]))
                        st.success(f"Ticket **{selected_id}** mis à jour — Coût MO : **{cout_mo_calc:.3f} DT**.")
                        st.rerun()

            if can_delete_ticket:
                st.divider()
                st.markdown("**Zone sensible — Suppression définitive**")
                confirm_del = st.checkbox(
                    f"Je confirme la suppression définitive du ticket **{selected_id}**",
                    key=f"confirm_del_{selected_id}",
                )
                if st.button("🗑️ Supprimer le ticket", type="secondary", disabled=not confirm_del):
                    mach_name = str(current["machine"])
                    if delete_ticket(supabase, selected_id):
                        if st.session_state.active_ticket_id == selected_id:
                            st.session_state.active_ticket_id = ""
                        sync_machine_etat_from_tickets(supabase, config, mach_name)
                        st.success(f"Ticket **{selected_id}** supprimé.")
                        st.rerun()

# --- Page 4 : Magasin PR ---
elif page == "Pièces de rechange (Ticket)":
    st.header("🔩 Magasin PR — Saisie des pièces de rechange")

    if df_tickets.empty:
        st.info("Aucun ticket enregistré pour le moment.")
    else:
        wa_msg_box = st.text_input(
            "Référence ou message WhatsApp du ticket",
            value=st.session_state.active_ticket_id or "",
            placeholder="Collez le message WhatsApp ou saisissez TCK-XXXXXX",
        )
        extracted_id = extract_ticket_id_from_text(wa_msg_box)
        if extracted_id:
            st.session_state.active_ticket_id = extracted_id

        if st.session_state.user_poste == "Régime journalier":
            df_pr = df_tickets.copy()
        else:
            df_pr = df_tickets[df_tickets["poste_demandeur"] == st.session_state.user_poste].copy()

        if df_pr.empty:
            st.info(f"Aucun ticket reçu pour **{st.session_state.user_poste}**.")
        else:
            st.dataframe(df_pr, use_container_width=True, hide_index=True)

            ticket_ids = df_pr["id"].tolist()
            default_t_idx = ticket_ids.index(st.session_state.active_ticket_id) if st.session_state.active_ticket_id in ticket_ids else 0
            selected_id = st.selectbox("Sélectionner le ticket", ticket_ids, index=default_t_idx)
            st.session_state.active_ticket_id = selected_id
            current = df_pr[df_pr["id"] == selected_id].iloc[0]

            st.subheader(f"Pièce de rechange — Ticket {selected_id}")
            st.caption(
                f"Machine : **{current['machine']}** | Panne : **{current['type_panne']}** | "
                f"Demandeur : **{current['demandeur']}** ({current['poste_demandeur']})"
            )
            with st.form("form_magasin_pr"):
                m1, m2 = st.columns([2, 1])
                with m1:
                    piece_nom = st.text_input(
                        "Nom de la pièce de rechange",
                        value=str(current.get("piece_rechange") or ""),
                        placeholder="Ex. Distributeur hydraulique 4/3",
                    )
                with m2:
                    piece_cout = st.number_input(
                        "Coût de la pièce de rechange (DT)",
                        min_value=0.0,
                        step=5.0,
                        value=float(current.get("cout_pieces") or 0.0),
                    )
                if st.form_submit_button("Enregistrer la pièce et son coût", type="primary"):
                    ok = update_ticket(
                        supabase,
                        selected_id,
                        {
                            "piece_rechange": piece_nom.strip(),
                            "cout_pieces": float(piece_cout),
                        },
                    )
                    if ok:
                        st.success(f"Pièce de rechange enregistrée sur **{selected_id}**.")
                        st.rerun()

# --- Page 5 : Tableau de bord ---
elif page == "Tableau de bord":
    st.header("📊 Indicateurs de maintenance")
    total_tickets = len(df_tickets)
    ouverts = int((~df_tickets["statut"].isin(["Clôturée", "Annulée"])).sum()) if not df_tickets.empty else 0
    heures_tot = float(df_tickets["duree_arret_heures"].sum()) if not df_tickets.empty else 0.0
    cout_tot = float((df_tickets["cout_main_oeuvre"] + df_tickets["cout_pieces"]).sum()) if not df_tickets.empty else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tickets enregistrés", total_tickets)
    m2.metric("Tickets actifs / ouverts", ouverts)
    m3.metric("Heures d'arrêt machine", f"{heures_tot:.2f} h")
    m4.metric("Coût total cumulé", f"{cout_tot:,.3f} DT")

    if not df_tickets.empty:
        st.subheader("Coûts et heures par machine")
        summary = (
            df_tickets.groupby("machine", as_index=False)
            .agg(
                nb_tickets=("id", "count"),
                heures_arret=("duree_arret_heures", "sum"),
                minutes_mo=("duree_mo_minutes", "sum"),
                main_oeuvre=("cout_main_oeuvre", "sum"),
                pieces=("cout_pieces", "sum"),
            )
        )
        summary["cout_total"] = summary["main_oeuvre"] + summary["pieces"]
        st.dataframe(summary, use_container_width=True, hide_index=True)

# --- Page 6 : Historique par machine ---
elif page == "Historique par machine":
    st.header("🔎 Historique par machine")
    all_machines = get_all_machine_names(config)
    machine_sel = st.selectbox("Choisir une machine", all_machines)
    m_info = next((m for m in config.get("machines", []) if m.get("nom") == machine_sel), {"etat": "Actif", "etat_prod": "En production"})
    st.caption(
        f"Statut général : **{m_info.get('etat', 'Actif')}** | "
        f"État de fonctionnement : **{m_info.get('etat_prod', 'En production')}**"
    )

    sub = df_tickets[df_tickets["machine"] == machine_sel] if not df_tickets.empty else pd.DataFrame()
    if sub.empty:
        st.info(f"Aucune intervention enregistrée sur **{machine_sel}**.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Interventions", len(sub))
        c2.metric("Arrêt cumulé", f"{sub['duree_arret_heures'].sum():.2f} h")
        c3.metric("Temps MO cumulé", f"{sub['duree_mo_minutes'].sum():.0f} min")
        c4.metric("Coût cumulé", f"{(sub['cout_main_oeuvre'] + sub['cout_pieces']).sum():,.3f} DT")
        st.dataframe(sub, use_container_width=True, hide_index=True)

# --- Page 7 : QR Codes machines ---
elif page == "QR Codes machines":
    st.header("📱 QR Codes par machine")
    base_url = st.text_input("URL de base de l'application", value=config.get("app_url", ""))
    machines_list = config.get("machines", [])
    cols = st.columns(3)
    for idx, m_obj in enumerate(machines_list):
        mach = m_obj.get("nom", "")
        etat = m_obj.get("etat", "Actif")
        etat_prod = m_obj.get("etat_prod", "En production")
        safe_param = mach.replace(" ", "+")
        sep = "&" if "?" in base_url else "?"
        target_url = f"{base_url.rstrip('/')}{sep}machine={safe_param}" if base_url else mach
        with cols[idx % 3]:
            st.image(make_qr_bytes(target_url), caption=f"{mach} [{etat} / {etat_prod}]", width=180)
            st.caption(target_url)

# --- Page 8 : QR Codes postes ---
elif page == "QR Codes postes":
    st.header("📍 QR Codes de prise de poste (3x8)")
    base_url = st.text_input("URL de base de l'application", value=config.get("app_url", ""), key="base_url_postes")
    st.info("Affichez ces 3 QR codes aux postes respectifs. Chaque membre de l'équipe (demandeur, intervenant, magasinier PR ou journalier) qui scanne le QR code à son arrivée est automatiquement affecté au quart détecté (06-14, 14-22 ou 22-06).")
    cols = st.columns(3)
    for idx, (code, label) in enumerate(POSTE_QR_CODES):
        sep = "&" if "?" in base_url else "?"
        target_url = f"{base_url.rstrip('/')}{sep}prise_poste={code}" if base_url else f"?prise_poste={code}"
        with cols[idx]:
            st.image(make_qr_bytes(target_url), caption=label, width=200)
            st.caption(target_url)

# --- Page 9 : Administration / Mini-Admin ---
elif page in ("Administration", "Gestion (Mini-Admin)"):
    is_full_admin = role == "Administrateur"
    st.header("⚙️ Administration complète" if is_full_admin else "⚙️ Gestion Maintenance (Mini-Admin)")

    tab_names = [
        "Machines",
        "Types de panne",
        "Demandeurs",
        "Intervenants",
        "Magasin PR",
        "Personnes à informer",
    ]
    if is_full_admin:
        tab_names.append("Administrateurs & URL")

    tabs = st.tabs(tab_names)

    # --- Onglet 1 : Machines ---
    with tabs[0]:
        st.subheader("Machines (Statut général Actif/Inactif + État En production/En arrêt)")
        machines_list = config.get("machines", [])
        if machines_list:
            st.dataframe(pd.DataFrame(machines_list), use_container_width=True, hide_index=True)

        with st.form("form_add_mach", clear_on_submit=True):
            c1, c2, c3 = st.columns([2.5, 1.2, 1.3])
            with c1:
                m_nom = st.text_input("Nom de la machine")
            with c2:
                m_etat = st.selectbox("Statut général", ["Actif", "Inactif"])
            with c3:
                m_prod = st.selectbox("État fonctionnement", ["En production", "En arrêt"])
            if st.form_submit_button("Ajouter la machine", type="primary"):
                if m_nom.strip():
                    machines_list.append({"nom": m_nom.strip(), "etat": m_etat, "etat_prod": m_prod})
                    config["machines"] = machines_list
                    if save_config(supabase, config):
                        st.success("Machine ajoutée.")
                        st.rerun()

        if machines_list:
            m_names = [m["nom"] for m in machines_list]
            sel_m = st.selectbox("Sélectionner une machine", m_names, key="sel_m_admin")
            idx_m = m_names.index(sel_m)
            cur_m = machines_list[idx_m]
            with st.form("form_edit_mach"):
                ec1, ec2, ec3 = st.columns([2.5, 1.2, 1.3])
                with ec1:
                    em_nom = st.text_input("Nom", value=cur_m["nom"])
                with ec2:
                    em_etat = st.selectbox("Statut général", ["Actif", "Inactif"], index=0 if cur_m.get("etat", "Actif") == "Actif" else 1)
                with ec3:
                    em_prod = st.selectbox("État fonctionnement", ["En production", "En arrêt"], index=0 if cur_m.get("etat_prod", "En production") == "En production" else 1)
                b1, b2 = st.columns(2)
                save_m = b1.form_submit_button("Enregistrer")
                del_m = b2.form_submit_button("Supprimer la machine")
                if save_m and em_nom.strip():
                    machines_list[idx_m] = {"nom": em_nom.strip(), "etat": em_etat, "etat_prod": em_prod}
                    config["machines"] = machines_list
                    if save_config(supabase, config):
                        st.success("Machine modifiée.")
                        st.rerun()
                if del_m:
                    machines_list.pop(idx_m)
                    config["machines"] = machines_list
                    if save_config(supabase, config):
                        st.success("Machine supprimée.")
                        st.rerun()

    # --- Onglet 2 : Types de panne ---
    with tabs[1]:
        st.subheader("Types de panne")
        types_list = config.get("types_panne", [])
        if types_list:
            st.dataframe(pd.DataFrame(types_list), use_container_width=True, hide_index=True)

        with st.form("form_add_tp", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            with c1:
                tp_lib = st.text_input("Intitulé du type de panne")
            with c2:
                tp_st = st.selectbox("Statut", ["Actif", "Inactif"])
            if st.form_submit_button("Ajouter", type="primary"):
                if tp_lib.strip():
                    types_list.append({"libelle": tp_lib.strip(), "statut": tp_st})
                    config["types_panne"] = types_list
                    if save_config(supabase, config):
                        st.success("Type de panne ajouté.")
                        st.rerun()

        if types_list:
            t_names = [t["libelle"] for t in types_list]
            sel_t = st.selectbox("Sélectionner un type de panne", t_names, key="sel_t_admin")
            idx_t = t_names.index(sel_t)
            cur_t = types_list[idx_t]
            with st.form("form_edit_tp"):
                et1, et2 = st.columns([3, 1])
                with et1:
                    et_lib = st.text_input("Intitulé", value=cur_t["libelle"])
                with et2:
                    et_st = st.selectbox("Statut", ["Actif", "Inactif"], index=0 if cur_t["statut"] == "Actif" else 1)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("Enregistrer") and et_lib.strip():
                    types_list[idx_t] = {"libelle": et_lib.strip(), "statut": et_st}
                    config["types_panne"] = types_list
                    if save_config(supabase, config):
                        st.success("Type de panne modifié.")
                        st.rerun()
                if b2.form_submit_button("Supprimer"):
                    types_list.pop(idx_t)
                    config["types_panne"] = types_list
                    if save_config(supabase, config):
                        st.success("Type de panne supprimé.")
                        st.rerun()

    # --- Onglet 3 : Demandeurs ---
    with tabs[2]:
        st.subheader("Demandeurs (Chefs d'équipe & Responsables production)")
        dem_list = config.get("demandeurs", [])
        if dem_list:
            st.dataframe(pd.DataFrame(dem_list), use_container_width=True, hide_index=True)

        with st.form("form_add_dem", clear_on_submit=True):
            c1, c2, c3, c4, c5 = st.columns([2.5, 1.2, 2, 1.6, 1.2])
            d_nom = c1.text_input("Nom / Fonction")
            d_pin = c2.text_input("PIN", value="1114")
            d_tel = c3.text_input("Téléphone WhatsApp")
            d_poste = c4.selectbox("Poste", ["Poste 1", "Poste 2", "Poste 3"])
            d_st = c5.selectbox("Statut", ["Actif", "Inactif"])
            if st.form_submit_button("Ajouter le demandeur", type="primary") and d_nom.strip():
                dem_list.append({"nom": d_nom.strip(), "pin": d_pin.strip() or "1111", "contact": d_tel.strip(), "poste": d_poste, "statut": d_st})
                config["demandeurs"] = dem_list
                if save_config(supabase, config):
                    st.success("Demandeur ajouté.")
                    st.rerun()

        if dem_list:
            d_names = [d["nom"] for d in dem_list]
            sel_d = st.selectbox("Sélectionner un demandeur", d_names, key="sel_d_admin")
            idx_d = d_names.index(sel_d)
            cur_d = dem_list[idx_d]
            with st.form("form_edit_dem"):
                c1, c2, c3, c4, c5 = st.columns([2.5, 1.2, 2, 1.6, 1.2])
                ed_nom = c1.text_input("Nom", value=cur_d["nom"])
                ed_pin = c2.text_input("PIN", value=str(cur_d["pin"]))
                ed_tel = c3.text_input("Téléphone", value=cur_d.get("contact", ""))
                p_opts = ["Poste 1", "Poste 2", "Poste 3"]
                ed_poste = c4.selectbox("Poste", p_opts, index=p_opts.index(cur_d["poste"]) if cur_d["poste"] in p_opts else 0)
                ed_st = c5.selectbox("Statut", ["Actif", "Inactif"], index=0 if cur_d["statut"] == "Actif" else 1)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("Enregistrer") and ed_nom.strip():
                    dem_list[idx_d] = {"nom": ed_nom.strip(), "pin": ed_pin.strip() or "1111", "contact": ed_tel.strip(), "poste": ed_poste, "statut": ed_st}
                    config["demandeurs"] = dem_list
                    if save_config(supabase, config):
                        st.success("Demandeur modifié.")
                        st.rerun()
                if b2.form_submit_button("Supprimer"):
                    dem_list.pop(idx_d)
                    config["demandeurs"] = dem_list
                    if save_config(supabase, config):
                        st.success("Demandeur supprimé.")
                        st.rerun()

    # --- Onglet 4 : Intervenants ---
    with tabs[3]:
        st.subheader("Intervenants (Taux horaire DT/h pour calcul automatique MO)")
        int_list = config.get("intervenants", [])
        if int_list:
            st.dataframe(pd.DataFrame(int_list), use_container_width=True, hide_index=True)

        with st.form("form_add_int", clear_on_submit=True):
            c1, c2, c3, c4, c5, c6, c7 = st.columns([2, 1, 1.6, 1.4, 1.5, 1.2, 1])
            i_nom = c1.text_input("Nom / Fonction")
            i_pin = c2.text_input("PIN", value="2222")
            i_tel = c3.text_input("Téléphone")
            i_poste = c4.selectbox("Poste / Régime", POSTE_OPTIONS)
            i_spec = c5.selectbox("Spécialité", SPECIALITE_OPTIONS)
            i_taux = c6.number_input("Taux horaire (DT/h)", min_value=0.0, step=0.5, value=5.0)
            i_st = c7.selectbox("Statut", ["Actif", "Inactif"])
            if st.form_submit_button("Ajouter l'intervenant", type="primary") and i_nom.strip():
                int_list.append(
                    {
                        "nom": i_nom.strip(),
                        "pin": i_pin.strip() or "2222",
                        "contact": i_tel.strip(),
                        "poste": i_poste,
                        "specialite": i_spec,
                        "taux_horaire": float(i_taux),
                        "statut": i_st,
                    }
                )
                config["intervenants"] = int_list
                if save_config(supabase, config):
                    st.success("Intervenant ajouté.")
                    st.rerun()

        if int_list:
            i_names = [iv["nom"] for iv in int_list]
            sel_i = st.selectbox("Sélectionner un intervenant", i_names, key="sel_i_admin")
            idx_i = i_names.index(sel_i)
            cur_i = int_list[idx_i]
            with st.form("form_edit_int"):
                c1, c2, c3, c4, c5, c6, c7 = st.columns([2, 1, 1.6, 1.4, 1.5, 1.2, 1])
                ei_nom = c1.text_input("Nom", value=cur_i["nom"])
                ei_pin = c2.text_input("PIN", value=str(cur_i["pin"]))
                ei_tel = c3.text_input("Téléphone", value=cur_i.get("contact", ""))
                ei_poste = c4.selectbox("Poste", POSTE_OPTIONS, index=POSTE_OPTIONS.index(cur_i["poste"]) if cur_i["poste"] in POSTE_OPTIONS else 0)
                ei_spec = c5.selectbox("Spécialité", SPECIALITE_OPTIONS, index=SPECIALITE_OPTIONS.index(cur_i["specialite"]) if cur_i["specialite"] in SPECIALITE_OPTIONS else 0)
                ei_taux = c6.number_input("Taux horaire (DT/h)", min_value=0.0, step=0.5, value=float(cur_i.get("taux_horaire", 0.0) or 0.0))
                ei_st = c7.selectbox("Statut", ["Actif", "Inactif"], index=0 if cur_i["statut"] == "Actif" else 1)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("Enregistrer") and ei_nom.strip():
                    int_list[idx_i] = {
                        "nom": ei_nom.strip(),
                        "pin": ei_pin.strip() or "2222",
                        "contact": ei_tel.strip(),
                        "poste": ei_poste,
                        "specialite": ei_spec,
                        "taux_horaire": float(ei_taux),
                        "statut": ei_st,
                    }
                    config["intervenants"] = int_list
                    if save_config(supabase, config):
                        st.success("Intervenant modifié.")
                        st.rerun()
                if b2.form_submit_button("Supprimer"):
                    int_list.pop(idx_i)
                    config["intervenants"] = int_list
                    if save_config(supabase, config):
                        st.success("Intervenant supprimé.")
                        st.rerun()

    # --- Onglet 5 : Magasin PR ---
    with tabs[4]:
        st.subheader("Magasin PR (Magasiniers poste 1/2/3 & Responsable MPR)")
        pr_list = config.get("magasin_pr", [])
        if pr_list:
            st.dataframe(pd.DataFrame(pr_list), use_container_width=True, hide_index=True)

        with st.form("form_add_pr", clear_on_submit=True):
            c1, c2, c3, c4, c5 = st.columns([2.5, 1.2, 2, 1.6, 1.2])
            pr_nom = c1.text_input("Nom / Fonction")
            pr_pin = c2.text_input("PIN", value="3333")
            pr_tel = c3.text_input("Téléphone WhatsApp")
            pr_poste = c4.selectbox("Poste / Régime", POSTE_OPTIONS)
            pr_st = c5.selectbox("Statut", ["Actif", "Inactif"])
            if st.form_submit_button("Ajouter au Magasin PR", type="primary") and pr_nom.strip():
                pr_list.append({"nom": pr_nom.strip(), "pin": pr_pin.strip() or "3333", "contact": pr_tel.strip(), "poste": pr_poste, "statut": pr_st})
                config["magasin_pr"] = pr_list
                if save_config(supabase, config):
                    st.success("Membre Magasin PR ajouté.")
                    st.rerun()

        if pr_list:
            pr_names = [p["nom"] for p in pr_list]
            sel_pr = st.selectbox("Sélectionner un membre Magasin PR", pr_names, key="sel_pr_admin")
            idx_pr = pr_names.index(sel_pr)
            cur_pr = pr_list[idx_pr]
            with st.form("form_edit_pr"):
                c1, c2, c3, c4, c5 = st.columns([2.5, 1.2, 2, 1.6, 1.2])
                epr_nom = c1.text_input("Nom", value=cur_pr["nom"])
                epr_pin = c2.text_input("PIN", value=str(cur_pr["pin"]))
                epr_tel = c3.text_input("Téléphone", value=cur_pr.get("contact", ""))
                epr_poste = c4.selectbox("Poste", POSTE_OPTIONS, index=POSTE_OPTIONS.index(cur_pr["poste"]) if cur_pr["poste"] in POSTE_OPTIONS else 0)
                epr_st = c5.selectbox("Statut", ["Actif", "Inactif"], index=0 if cur_pr["statut"] == "Actif" else 1)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("Enregistrer") and epr_nom.strip():
                    pr_list[idx_pr] = {"nom": epr_nom.strip(), "pin": epr_pin.strip() or "3333", "contact": epr_tel.strip(), "poste": epr_poste, "statut": epr_st}
                    config["magasin_pr"] = pr_list
                    if save_config(supabase, config):
                        st.success("Membre Magasin PR modifié.")
                        st.rerun()
                if b2.form_submit_button("Supprimer"):
                    pr_list.pop(idx_pr)
                    config["magasin_pr"] = pr_list
                    if save_config(supabase, config):
                        st.success("Membre Magasin PR supprimé.")
                        st.rerun()

    # --- Onglet 6 : Personnes à informer ---
    with tabs[5]:
        st.subheader("Personnes à informer (Direction / Responsables généraux)")
        inf_list = config.get("personnes_a_informer", [])
        if inf_list:
            st.dataframe(pd.DataFrame(inf_list), use_container_width=True, hide_index=True)

        with st.form("form_add_inf", clear_on_submit=True):
            c1, c2, c3 = st.columns([3, 2, 1.2])
            inf_nom = c1.text_input("Nom ou fonction (ex. Directeur de Production)")
            inf_tel = c2.text_input("Téléphone WhatsApp")
            inf_st = c3.selectbox("Statut", ["Actif", "Inactif"])
            if st.form_submit_button("Ajouter", type="primary") and inf_nom.strip():
                inf_list.append({"nom": inf_nom.strip(), "contact": inf_tel.strip(), "statut": inf_st})
                config["personnes_a_informer"] = inf_list
                if save_config(supabase, config):
                    st.success("Personne à informer ajoutée.")
                    st.rerun()

        if inf_list:
            inf_names = [p["nom"] for p in inf_list]
            sel_inf = st.selectbox("Sélectionner une personne à informer", inf_names, key="sel_inf_admin")
            idx_inf = inf_names.index(sel_inf)
            cur_inf = inf_list[idx_inf]
            with st.form("form_edit_inf"):
                c1, c2, c3 = st.columns([3, 2, 1.2])
                einf_nom = c1.text_input("Nom", value=cur_inf["nom"])
                einf_tel = c2.text_input("Téléphone", value=cur_inf.get("contact", ""))
                einf_st = c3.selectbox("Statut", ["Actif", "Inactif"], index=0 if cur_inf["statut"] == "Actif" else 1)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("Enregistrer") and einf_nom.strip():
                    inf_list[idx_inf] = {"nom": einf_nom.strip(), "contact": einf_tel.strip(), "statut": einf_st}
                    config["personnes_a_informer"] = inf_list
                    if save_config(supabase, config):
                        st.success("Modifié.")
                        st.rerun()
                if b2.form_submit_button("Supprimer"):
                    inf_list.pop(idx_inf)
                    config["personnes_a_informer"] = inf_list
                    if save_config(supabase, config):
                        st.success("Supprimé.")
                        st.rerun()

    # --- Onglet 7 : Administrateurs & URL ---
    if is_full_admin:
        with tabs[6]:
            st.subheader("Administrateurs (Accès réservé à l'Administrateur)")
            adm_list = config.get("administrateurs", [])
            if adm_list:
                st.dataframe(pd.DataFrame(adm_list), use_container_width=True, hide_index=True)

            with st.form("form_add_adm", clear_on_submit=True):
                c1, c2, c3, c4 = st.columns([2.5, 1.2, 2, 1.2])
                a_nom = c1.text_input("Nom de l'administrateur")
                a_pin = c2.text_input("PIN", value="1234")
                a_tel = c3.text_input("Téléphone")
                a_st = c4.selectbox("Statut", ["Actif", "Inactif"])
                if st.form_submit_button("Ajouter un administrateur", type="primary") and a_nom.strip():
                    adm_list.append({"nom": a_nom.strip(), "pin": a_pin.strip() or "1234", "contact": a_tel.strip(), "statut": a_st})
                    config["administrateurs"] = adm_list
                    if save_config(supabase, config):
                        st.success("Administrateur ajouté.")
                        st.rerun()

            if adm_list:
                a_names = [a["nom"] for a in adm_list]
                sel_a = st.selectbox("Sélectionner un administrateur", a_names, key="sel_a_admin")
                idx_a = a_names.index(sel_a)
                cur_a = adm_list[idx_a]
                with st.form("form_edit_adm"):
                    c1, c2, c3, c4 = st.columns([2.5, 1.2, 2, 1.2])
                    ea_nom = c1.text_input("Nom", value=cur_a["nom"])
                    ea_pin = c2.text_input("PIN", value=str(cur_a["pin"]))
                    ea_tel = c3.text_input("Téléphone", value=cur_a.get("contact", ""))
                    ea_st = c4.selectbox("Statut", ["Actif", "Inactif"], index=0 if cur_a["statut"] == "Actif" else 1)
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("Enregistrer") and ea_nom.strip():
                        adm_list[idx_a] = {"nom": ea_nom.strip(), "pin": ea_pin.strip() or "1234", "contact": ea_tel.strip(), "statut": ea_st}
                        config["administrateurs"] = adm_list
                        if save_config(supabase, config):
                            st.success("Administrateur modifié.")
                            st.rerun()
                    if b2.form_submit_button("Supprimer") and len(adm_list) > 1:
                        adm_list.pop(idx_a)
                        config["administrateurs"] = adm_list
                        if save_config(supabase, config):
                            st.success("Administrateur supprimé.")
                            st.rerun()

            st.markdown("**URL publique de l'application**")
            app_url_input = st.text_input("URL publique", value=config.get("app_url", ""))
            if st.button("Enregistrer l'URL publique"):
                config["app_url"] = app_url_input.strip()
                if save_config(supabase, config):
                    st.success("URL publique enregistrée.")
                    st.rerun()
