import streamlit as st
import pandas as pd
import fitz # PyMuPDF
import io
import re
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak

# --- Configuration ---
st.set_page_config(
    page_title="Σχεδιασμός Συλλογής Αποθήκης",
    page_icon="▮",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Οπτική ταυτότητα: βιομηχανική σήμανση αποθήκης — ψυχρά γκρι αλουμινίου,
# κίτρινο ασφαλείας για ενέργεια, κόκκινο σήματος για αναπλήρωση.
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');

:root {
  --ink:#14181D; --steel:#2A313A; --alu:#C8CDD3;
  --paper:#F2F4F6; --hivis:#F2A900; --signal:#C1272D; --go:#1E7F4F;
}

.stApp { background: var(--paper); }

html, body, [class*="css"] { font-family:'Inter',system-ui,sans-serif; color:var(--ink); }

h1,h2,h3,h4 { font-family:'Barlow Condensed',sans-serif !important;
  letter-spacing:.02em; text-transform:uppercase; color:var(--ink); }

/* Πινακίδα κεφαλίδας */
.rack-header {
  background:var(--ink); color:#fff; padding:22px 26px; margin-bottom:22px;
  border-left:10px solid var(--hivis);
}
.rack-header .title {
  font-family:'Barlow Condensed',sans-serif; font-size:2.5rem; font-weight:700;
  line-height:1; text-transform:uppercase; letter-spacing:.03em; margin:0;
}
.rack-header .sub {
  font-family:'IBM Plex Mono',monospace; font-size:.74rem; color:var(--alu);
  letter-spacing:.16em; text-transform:uppercase; margin-top:8px;
}

/* Σειρά προτεραιότητας κτιρίων — πραγματική ακολουθία, όχι διακόσμηση */
.bld-rail { display:flex; gap:6px; align-items:center; flex-wrap:wrap; margin-top:14px; }
.bld { font-family:'IBM Plex Mono',monospace; font-size:.78rem; font-weight:500;
  background:var(--hivis); color:var(--ink); padding:3px 11px; }
.bld-arrow { color:var(--alu); font-size:.72rem; }

/* Βήματα φόρτωσης */
.step { display:flex; align-items:center; gap:10px; padding:9px 0;
  border-bottom:1px solid rgba(200,205,211,.35); }
.step-num { font-family:'IBM Plex Mono',monospace; font-size:.72rem; font-weight:500;
  width:24px; height:24px; display:flex; align-items:center; justify-content:center;
  border:1px solid var(--alu); color:var(--alu); flex:none; }
.step-num.done { background:var(--go); border-color:var(--go); color:#fff; }
.step-label { font-size:.85rem; color:var(--ink); }
.step-label.pending { color:#8A9099; }

section[data-testid="stSidebar"] { background:#fff; border-right:1px solid var(--alu); }
section[data-testid="stSidebar"] h2 { font-size:1.15rem; }

.stButton>button {
  font-family:'Barlow Condensed',sans-serif; text-transform:uppercase;
  letter-spacing:.06em; font-size:1.05rem; font-weight:600;
  background:var(--hivis); color:var(--ink); border:none; border-radius:0;
  padding:.7rem 1rem; transition:transform .12s ease, background .12s ease;
}
.stButton>button:hover { background:#FFBE1A; color:var(--ink); transform:translateY(-1px); }
.stButton>button:disabled { background:var(--alu); color:#6C737C; }
.stButton>button:focus-visible { outline:3px solid var(--ink); outline-offset:2px; }

.stDownloadButton>button {
  font-family:'Barlow Condensed',sans-serif; text-transform:uppercase;
  letter-spacing:.06em; font-weight:600; border-radius:0;
  background:var(--ink); color:#fff; border:none; padding:.7rem 1.2rem;
}
.stDownloadButton>button:hover { background:var(--steel); color:#fff; }

[data-testid="stMetric"] {
  background:#fff; border:1px solid var(--alu); border-top:3px solid var(--steel);
  padding:14px 16px;
}
[data-testid="stMetricValue"] { font-family:'IBM Plex Mono',monospace; font-size:1.65rem; }
[data-testid="stMetricLabel"] { text-transform:uppercase; letter-spacing:.08em; font-size:.68rem; }

[data-testid="stMetric"].alert { border-top-color:var(--signal); }

div[data-testid="stFileUploader"] section { border:1px dashed var(--alu); border-radius:0; background:#FAFBFC; }

@media (prefers-reduced-motion: reduce) {
  .stButton>button { transition:none; }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="rack-header">
  <p class="title">Σχεδιασμός Συλλογής Αποθήκης</p>
  <div class="sub">Έκδοση 22.1 · Άμεση συλλογή &amp; αναπληρώσεις</div>
  <div class="bld-rail">
    <span style="font-family:'IBM Plex Mono',monospace;font-size:.7rem;color:#C8CDD3;
                 letter-spacing:.14em;margin-right:6px;">ΠΡΟΤΕΡΑΙΟΤΗΤΑ ΚΤΙΡΙΩΝ</span>
    <span class="bld">41</span><span class="bld-arrow">▸</span>
    <span class="bld">39</span><span class="bld-arrow">▸</span>
    <span class="bld">38</span><span class="bld-arrow">▸</span>
    <span class="bld">4</span><span class="bld-arrow">▸</span>
    <span class="bld">3</span>
  </div>
</div>
""", unsafe_allow_html=True)

def load_data(file):
    try:
        # Φόρτωση ως String για την προστασία των SSCC (18 ψηφία)
        df = pd.read_csv(file, sep=';', encoding='utf-8-sig', engine='python', skip_blank_lines=True, dtype=str)
    except UnicodeDecodeError:
        file.seek(0)
        df = pd.read_csv(file, sep=';', encoding='cp1253', engine='python', dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    return df

def extract_strict_id(raw_text):
    if pd.isna(raw_text) or not raw_text:
        return ""
    text = str(raw_text).strip().replace('*', '')
    match = re.search(r"(\d{10}R\d{1,2})", text)
    return match.group(1) if match else text

def format_sscc(val):
    if pd.isna(val) or str(val).strip() in ["", "-", "nan", "NaN", "0"]:
        return ""
    return str(val).split('.')[0].strip()

def find_column(df, keywords, exact_first=None):
    """
    exact_first: λίστα με ακριβή ονόματα στηλών που ελέγχονται ΠΡΩΤΑ,
    πριν το fuzzy matching (αποφεύγει σύγχυση π.χ. ΜΗΚΟΣ vs ΜΗΚΟΣ ΑΠΟΘΕΜΑΤΟΣ)
    """
    if exact_first:
        for name in exact_first:
            if name in df.columns:
                return name
    for kw in keywords:
        for col in df.columns:
            if kw.lower() in col.lower():
                return col
    return None

# --- Analytics Engine (v22.0 - διορθωμένη λογική Direct Picking) ---
def process_warehouse_data(stock, lines):
    stock_id_col = find_column(stock, ['ΠΑΡΑΓΓΕΛΙΑ', 'ORDER'])
    lines_id_col = find_column(lines, ['Order', 'Logistics Unit', 'ΕΝΤΟΛΗ'])
    list_id_col = find_column(lines, ['Κωδικός λίστας', 'ΛΙΣΤΑ', 'LIST'])

    # Διαχωρισμός ΜΗΚΟΣ παραγγελίας από ΜΗΚΟΣ ΑΠΟΘΕΜΑΤΟΣ
    order_len_col = find_column(stock, ['ΜΗΚΟΣ'], exact_first=['ΜΗΚΟΣ'])
    stock_len_col = find_column(stock, ['ΜΗΚΟΣ ΑΠΟΘΕΜΑΤΟΣ'], exact_first=['ΜΗΚΟΣ ΑΠΟΘΕΜΑΤΟΣ'])
    lines_len_col = find_column(lines, ['ΜΗΚΟΣ', 'LENGTH'])

    # Σωστή στήλη ελεύθερης ποσότητας (όχι συνολική ποσότητα θέσης)
    free_qty_col = find_column(stock, ['ΕΛΕΥΘΕΡΗ ΠΟΣΟΤΗΤΑ'], exact_first=['ΕΛΕΥΘΕΡΗ ΠΟΣΟΤΗΤΑ'])
    requested_qty_col = find_column(stock, ['ΑΡΧΙΚΑ ΤΜΧ'])
    building_col = find_column(stock, ['Building', 'Κτίριο'])

    stock['STRICT_ID'] = stock[stock_id_col].astype(str).apply(extract_strict_id)
    lines['STRICT_ID'] = lines[lines_id_col].astype(str).apply(extract_strict_id)

    # Έλεγχος κενού SSCC για σήμανση Αναπλήρωσης
    lines['CLEAN_SSCC'] = lines['SSCC'].apply(format_sscc)
    lines['STATUS'] = lines['CLEAN_SSCC'].apply(lambda x: "REPLENISH" if x == "" else "READY")

    meta_map = {
        'customer': find_column(stock, ['ΠΕΛΑΤΗΣ', 'ΕΠΩΝΥΜΙΑ']),
        'stock_len': stock_len_col,
        'lines_len': lines_len_col,
        'stock_avail': free_qty_col,
    }

    # ΣΗΜΑΝΤΙΚΟ: στο Stock η στήλη ΠΡΟΙΟΝ ξεκινά με τον ΑΡΙΘΜΗΤΙΚΟ κωδικό είδους
    # (π.χ. "430544 - S371 AB X-0000 ...") που αντιστοιχεί στη στήλη 'Είδος' των
    # λιστών συλλογής -- ΟΧΙ στο πρώτο token της 'Περιγραφή' (π.χ. "S371").
    # Η παλιά σύγκριση δεν ταίριαζε ποτέ, οπότε δεν εξαιρούνταν τίποτα.
    lines_key_col = 'Είδος' if 'Είδος' in lines.columns else 'Περιγραφή'
    lines['PROD_KEY'] = lines[lines_key_col].astype(str).str.split(' ').str[0].str.strip()
    active_pairs = set(zip(lines['STRICT_ID'], lines['PROD_KEY']))

    candidates = stock.copy()
    candidates['PROD_KEY'] = candidates['ΠΡΟΙΟΝ'].astype(str).str.split(' ').str[0].str.strip()

    # Μόνο όσες γραμμές ΔΕΝ είναι ήδη σε λίστα συλλογής
    pair_series = pd.Series(list(zip(candidates['STRICT_ID'], candidates['PROD_KEY'])), index=candidates.index)
    not_in_list = ~pair_series.isin(active_pairs)

    # Αυστηρός έλεγχος ισότητας μήκους παραγγελίας / αποθέματος
    order_len_num = pd.to_numeric(candidates[order_len_col], errors='coerce')
    stock_len_num = pd.to_numeric(candidates[stock_len_col], errors='coerce')
    length_match = (order_len_num == stock_len_num)

    # Φίλτρο ελεύθερης ποσότητας > 0
    free_num = pd.to_numeric(candidates[free_qty_col], errors='coerce').fillna(0)
    has_free_stock = free_num > 0

    direct_stock = candidates[not_in_list & length_match & has_free_stock].copy()
    direct_stock['FREE_NUM'] = free_num[direct_stock.index]

    # Το export περιέχει ορισμένες πανομοιότυπες γραμμές. Κρατάμε μία ανά δέμα
    # ώστε να μη δεσμεύουν θέσεις στις 5 εναλλακτικές.
    dedup_keys = [c for c in ['STRICT_ID', 'PROD_KEY', 'SSCC', 'ΘΕΣΗ ΑΠΟΘΕΜΑΤΟΣ']
                  if c in direct_stock.columns]
    if dedup_keys:
        direct_stock = direct_stock.drop_duplicates(subset=dedup_keys)

    # Κανόνας κάλυψης ζήτησης: προτίμηση σε πλήρη κάλυψη, αλλιώς συνδυαστική
    if requested_qty_col:
        requested_num = pd.to_numeric(direct_stock[requested_qty_col], errors='coerce').fillna(0)
        direct_stock['FULL_COVER'] = direct_stock['FREE_NUM'] >= requested_num
    else:
        direct_stock['FULL_COVER'] = True

    # Σειρά προτεραιότητας κτιρίων: 41 > 39 > 38 > 4 > 3
    p_map = {41: 0, 39: 1, 38: 2, 4: 3, 3: 4}
    if building_col:
        direct_stock['Rank_Val'] = pd.to_numeric(direct_stock[building_col], errors='coerce').fillna(-1).astype(int)
        direct_stock['Rank'] = direct_stock['Rank_Val'].map(p_map)
        direct_stock['Rank'] = direct_stock['Rank'].fillna(99)
    else:
        direct_stock['Rank'] = 99

    # ΣΗΜΕΙΩΣΗ: ΔΕΝ χρησιμοποιούμε groupby().apply() γιατί στην pandas 3.x
    # αφαιρεί τις στήλες ομαδοποίησης (STRICT_ID, PROD_KEY) από το αποτέλεσμα,
    # κάτι που προκαλούσε KeyError / κενά αποτελέσματα.
    if not direct_stock.empty:
        grp = ['STRICT_ID', 'PROD_KEY']

        # Αν η ομάδα έχει έστω μία εγγραφή πλήρους κάλυψης, κρατάμε μόνο αυτές.
        direct_stock['ANY_FULL'] = direct_stock.groupby(grp)['FULL_COVER'].transform('any')
        direct_stock = direct_stock[(~direct_stock['ANY_FULL']) | (direct_stock['FULL_COVER'])]

        # Ταξινόμηση: πρώτα κτίριο κατά προτεραιότητα, μετά μεγαλύτερη ελεύθερη ποσότητα
        direct_stock = direct_stock.sort_values(
            grp + ['Rank', 'FREE_NUM'],
            ascending=[True, True, True, False]
        )

        # Top 5 εναλλακτικές ΑΝΑ ΕΙΔΟΣ (ανά παραγγελία)
        direct_final = direct_stock[direct_stock.groupby(grp).cumcount() < 5]
    else:
        direct_final = direct_stock

    return lines, direct_final, meta_map, list_id_col


# --- Κεντρικός Πίνακας "Παραγγελίες προς εκτέλεση" ---

# Κωδικοί τύπου παραγγελίας όπως έρχονται από το Mantis.
# Αν αλλάξει η αντιστοίχιση, επεξεργαστείτε μόνο αυτό το λεξικό.
ORDER_TYPE_LABELS = {'31': 'P1', '32': 'P2'}

# Καταστάσεις γραμμής που θεωρούνται ενεργές (προς διεκπεραίωση, κιβωτιοποίηση,
# φόρτωση). Το export περιέχει σήμερα μόνο τον κωδικό 1· προσθέστε κωδικούς εδώ
# όταν επιβεβαιωθούν οι υπόλοιποι.
ACTIVE_STATUS_CODES = {'1'}

# Τιμές που θεωρούνται καταφατικές στη στήλη Διχρωμία της Εκτύπωσης Ομαδικών.
TRUTHY = {'YES', 'Y', 'TRUE', 'ΝΑΙ', 'NAI', '1', 'X', 'ΝΑΙ.'}

FULL_ID_RE = re.compile(r"(\d{10}R\d{1,2})([AB])?")

# Ετικέτες και χρώματα της στήλης "Συνοδευτικό"
DOC_WHITE = "Α"
DOC_GREEN = "Β"
DOC_PINK = "Α · διχρωμία"
DOC_BLUE = "Β · διχρωμία"
DOC_COLORS = {
    DOC_WHITE: "#FFFFFF",
    DOC_GREEN: "#86D8A5",
    DOC_PINK: "#F9A8C6",
    DOC_BLUE: "#7FB3E8",
}


def extract_full_id(raw_text):
    """Κωδικός παραγγελίας μαζί με το επίθεμα Α/Β (π.χ. 1600003285R1A)."""
    if pd.isna(raw_text) or not raw_text:
        return ""
    text = str(raw_text).strip().replace('*', '')
    m = FULL_ID_RE.search(text)
    return (m.group(1) + (m.group(2) or "")) if m else text


MINIMAL_STYLES = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="1"><fill><patternFill patternType="none"/></fill></fills>
<borders count="1"><border/></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>
</styleSheet>"""


def _read_excel_tolerant(file):
    """
    Διαβάζει xlsx ακόμη κι όταν το αρχείο έχει ελαττωματικό stylesheet, όπως
    συμβαίνει συχνά με εξαγωγές από συστήματα αναφορών. Δοκιμάζει με τη σειρά:
    κανονική ανάγνωση, εναλλακτική μηχανή, και τέλος επιδιόρθωση του αρχείου
    αντικαθιστώντας το προβληματικό styles.xml.
    """
    raw = file.read()
    file.seek(0)

    try:
        return pd.read_excel(io.BytesIO(raw), dtype=str)
    except Exception:
        pass

    try:
        return pd.read_excel(io.BytesIO(raw), dtype=str, engine="calamine")
    except Exception:
        pass

    # Επιδιόρθωση: ξαναγράφουμε το αρχείο με έγκυρο, ελάχιστο stylesheet
    import zipfile
    fixed = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as zin:
        with zipfile.ZipFile(fixed, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == 'xl/styles.xml':
                    data = MINIMAL_STYLES
                zout.writestr(item, data)
    fixed.seek(0)
    return pd.read_excel(fixed, dtype=str)


def load_apf_export(file):
    """
    Διαβάζει την εξαγωγή της φόρμας "Εκτύπωση Ομαδικών" του APF.
    Επιστρέφει (dichromia_ids, aa_map) — σύνολο παραγγελιών με Διχρωμία=Yes
    και αντιστοίχιση παραγγελίας -> Α/Α. Δέχεται xlsx, csv ή txt.
    """
    name = (getattr(file, "name", "") or "").lower()
    if name.endswith((".xlsx", ".xls")):
        df = _read_excel_tolerant(file)
    else:
        raw = file.read()
        file.seek(0)
        for enc in ("utf-8-sig", "cp1253"):
            for sep in (";", "\t", ","):
                try:
                    cand = pd.read_csv(io.BytesIO(raw), sep=sep, encoding=enc,
                                       engine="python", dtype=str)
                    if cand.shape[1] > 1:
                        df = cand
                        raise StopIteration
                except StopIteration:
                    break
                except Exception:
                    continue
            else:
                continue
            break
        else:
            return set(), {}

    df.columns = [str(c).strip() for c in df.columns]
    order_col = find_column(df, ['ΠΑΡΑΓΓΕΛΙΑ', 'ORDER'])
    dixr_col = find_column(df, ['ΔΙΧΡΩΜ', 'DICHROM', 'DUAL'])
    aa_col = find_column(df, ['Α/Α', 'A/A', 'ΑΑ'])
    if not order_col:
        return set(), {}

    ids = df[order_col].apply(extract_full_id)
    dichromia = set()
    if dixr_col:
        flag = df[dixr_col].astype(str).str.strip().str.upper().isin(TRUTHY)
        dichromia = set(ids[flag]) - {""}

    aa_map = {}
    if aa_col:
        for oid, aa in zip(ids, df[aa_col]):
            if oid and pd.notna(aa) and str(aa).strip():
                aa_map.setdefault(oid, str(aa).strip())
    return dichromia, aa_map


PRE_ANODIZED_COLOUR = "X-PRE-ANODIZED"


def _page_colour(text):
    """
    Ο κωδικός χρώματος της σελίδας. Διαβάζουμε τη γραμμή X-... που ακολουθεί τη
    γραμμή ροής εργασιών — όχι τον μεγάλο τίτλο, που συχνά κόβεται σε δύο
    γραμμές και θα έδινε ψευδή διχρωμία.
    """
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    for i, l in enumerate(lines):
        if 'WRAPPING' in l or 'FINISHED_GOODS' in l:
            for nxt in lines[i + 1:i + 3]:
                if nxt.startswith('X-'):
                    return nxt
    return None


def parse_dichromia_from_pdf(pdf_bytes):
    """
    Εντοπίζει διχρωμίες απευθείας από την ομαδική εντολή, με δύο τρόπους:

    1. ΠΡΟΑΝΟΔΙΩΣΗ — ανοδίωση με χρώμα μαζί.
    2. Δύο διαφορετικοί κωδικοί χρώματος για την ίδια παραγγελία (πούδρα).

    Στο PDF ο κωδικός δεν φέρει επίθεμα Α/Β, οπότε επιστρέφουμε τη βάση.
    """
    ids, colours = set(), {}
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception:
        return ids
    for page in doc:
        text = page.get_text()
        m = re.search(r"(\d{10}R\d{1,2})", text)
        if not m:
            continue
        oid = m.group(1)
        if "ΠΡΟΑΝΟΔΙΩΣΗ" in text.upper():
            ids.add(oid)
        colour = _page_colour(text)
        if colour and colour != PRE_ANODIZED_COLOUR:
            colours.setdefault(oid, set()).add(colour)
    doc.close()
    ids |= {oid for oid, cs in colours.items() if len(cs) > 1}
    return ids


def build_dashboard(stock, lines, direct_final, list_col_name,
                    dichromia_ids=None, aa_map=None):
    """Μία γραμμή ανά παραγγελία, με τους μετρητές και τις ενδείξεις χρώματος."""
    dichromia_ids = dichromia_ids or set()
    aa_map = aa_map or {}
    stock = stock.copy()
    lines = lines.copy()
    stock['FULL_ID'] = stock['ΠΑΡΑΓΓΕΛΙΑ'].apply(extract_full_id)
    lines['FULL_ID'] = lines['Order'].apply(extract_full_id)

    direct = direct_final.copy()
    if not direct.empty and 'ΠΑΡΑΓΓΕΛΙΑ' in direct.columns:
        direct['FULL_ID'] = direct['ΠΑΡΑΓΓΕΛΙΑ'].apply(extract_full_id)
    else:
        direct = pd.DataFrame(columns=['FULL_ID', 'ΠΡΟΙΟΝ'])

    status_col = find_column(stock, ['STATUS'])
    type_col = find_column(stock, ['ΤΥΠΟΣ ΠΑΡΑΓΓΕΛΙΑΣ'])
    date_col = find_column(stock, ['ΗΜΕΡ/ΝΙΑ ΠΑΡΑΓΓΕΛΙΑΣ'])
    user_col = find_column(lines, ['Δημιουργήθηκε από'])

    # Μόνο ενεργές γραμμές παραγγελίας
    if status_col:
        stock = stock[stock[status_col].astype(str).str.strip().isin(ACTIVE_STATUS_CODES)]

    rows = []
    for full_id, grp in stock.groupby('FULL_ID', sort=True):
        if not full_id:
            continue

        lst = lines[lines['FULL_ID'] == full_id]
        list_id = str(lst.iloc[0].get(list_col_name, '')) if not lst.empty else ""
        replenish = int((lst['STATUS'] == "REPLENISH").sum()) if not lst.empty else 0
        picker = str(lst.iloc[0].get(user_col, '')) if (not lst.empty and user_col) else ""

        dsub = direct[direct['FULL_ID'] == full_id] if not direct.empty else direct
        direct_items = int(dsub['ΠΡΟΙΟΝ'].nunique()) if not dsub.empty else 0

        type_code = str(grp.iloc[0].get(type_col, '')).strip() if type_col else ""
        wms_date = str(grp.iloc[0].get(date_col, '')).split(' ')[0] if date_col else ""

        # Συνοδευτικό: λευκό Α / πράσινο Β· με Διχρωμία γίνονται ροζ και μπλε.
        # Ο κωδικός ελέγχεται και χωρίς επίθεμα, γιατί στο PDF δεν φέρει Α/Β.
        suffix = full_id[-1] if full_id[-1] in ('A', 'B') else ""
        base_id = full_id[:-1] if suffix else full_id
        has_dixr = (full_id in dichromia_ids) or (base_id in dichromia_ids)
        if suffix == 'A':
            doc_flag = DOC_PINK if has_dixr else DOC_WHITE
        elif suffix == 'B':
            doc_flag = DOC_BLUE if has_dixr else DOC_GREEN
        else:
            doc_flag = "—"

        rows.append({
            'Α/Α': aa_map.get(full_id, ""),
            'Παραγγελία': full_id,
            'Τύπος': ORDER_TYPE_LABELS.get(type_code, type_code),
            'WMS Date': wms_date,
            'Λίστα συλλογής': list_id or "—",
            'Είδη λίστας': len(lst),
            'Αναπληρώσεις': replenish,
            'Άμεση συλλογή': direct_items,
            'Χρήστης λίστας': picker or "—",
            'Ανατροφοδοσία': "Εκκρεμεί" if replenish else "Καμία",
            'Συνοδευτικό': doc_flag,
            '_type_code': type_code,
        })

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    # Πρώτα όσες έχουν λίστα, μετά όσες έχουν αναπληρώσεις
    df = df.sort_values(
        ['Λίστα συλλογής', 'Αναπληρώσεις'],
        ascending=[True, False],
        kind='stable',
    ).reset_index(drop=True)

    # Αν δεν ήρθε Α/Α από το APF, αριθμούμε σειριακά
    if not aa_map:
        df['Α/Α'] = range(1, len(df) + 1)
    return df


def style_dashboard(df):
    """Χρωματίζει τα κελιά ανατροφοδοσίας και συνοδευτικού."""
    def color_doc(v):
        bg = DOC_COLORS.get(v)
        if not bg:
            return ""
        border = "border:1px solid #C8CDD3;" if bg == "#FFFFFF" else ""
        return f"background-color:{bg};color:#14181D;{border}"

    def color_repl(v):
        if v == "Εκκρεμεί":
            return "background-color:#FFD966;color:#14181D;"
        if v == "Καμία":
            return "background-color:#86D8A5;color:#14181D;"
        return ""

    styler = df.style
    if 'Συνοδευτικό' in df.columns:
        styler = styler.map(color_doc, subset=['Συνοδευτικό'])
    if 'Ανατροφοδοσία' in df.columns:
        styler = styler.map(color_repl, subset=['Ανατροφοδοσία'])
    return styler

# --- Summary Dashboard ---
def create_summary_page(summary_data):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=50)
    styles = getSampleStyleSheet()
    elements = [Paragraph("ΚΕΝΤΡΙΚΟΣ ΠΙΝΑΚΑΣ ΕΚΤΕΛΕΣΗΣ & ΑΝΑΠΛΗΡΩΣΕΩΝ", styles['Heading1']), Spacer(1, 20)]

    data = [['ΠΑΡΑΓΓΕΛΙΑ', 'ΛΙΣΤΑ', 'ΕΙΔΗ ΛΙΣΤΑΣ', 'ΑΝΑΠΛΗΡΩΣΗ', 'DIRECT (DISTINCT)']]
    style_cmds = [
        ('BACKGROUND', (0,0), (-1,0), colors.darkblue),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTSIZE', (0,0), (-1,0), 9),
        ('BACKGROUND', (3,1), (3,-1), colors.lavender)
    ]

    for i, row in enumerate(summary_data):
        data.append([row['order_id'], row['list_id'], row['list_count'], row['replenish_count'], row['direct_distinct_count']])
        # LOGIC: "All Clear" -> Highlight order ID in Light Sky Blue
        if row['replenish_count'] == 0 and row['direct_distinct_count'] == 0:
            style_cmds.append(('BACKGROUND', (0, i+1), (0, i+1), colors.lightskyblue))
            style_cmds.append(('FONTNAME', (0, i+1), (0, i+1), 'Helvetica-Bold'))

    t = Table(data, colWidths=[110, 110, 100, 100, 120])
    t.setStyle(TableStyle(style_cmds))
    elements.append(t)
    doc.build(elements)
    buffer.seek(0)
    return buffer

def create_annotated_overlay(page_doc, list_id, needs_replenish=False):
    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=A4)
    page_w, page_h = A4

    is_thermo = "THERMOBLOCK" in page_doc.get_text().upper()

    # Απόχρωση σελίδας: κίτρινη όταν εκκρεμεί αναπλήρωση (η παραγγελία δεν
    # μπορεί να συλλεχθεί), ροζ όταν περνά από THERMOBLOCK. Αν ισχύουν και τα
    # δύο, υπερισχύει το κίτρινο και το THERMOBLOCK κρατά τη δική του σήμανση.
    if needs_replenish:
        can.saveState()
        can.setFillColorRGB(1.0, 0.85, 0.25)
        can.setFillAlpha(0.22)
        can.rect(0, 0, page_w, page_h, fill=1, stroke=0)
        can.setFillAlpha(1)

        # Ταινία και ένδειξη στη δεξιά ακμή, ώστε να μη συγκρούεται με το ροζ
        can.setFillColorRGB(0.86, 0.62, 0.05)
        can.rect(page_w - 12, 0, 12, page_h, fill=1, stroke=0)
        can.setFont("Helvetica-Bold", 10)
        can.saveState()
        can.translate(page_w - 20, page_h * 0.42)
        can.rotate(90)
        can.drawString(0, 0, "ΑΝΑΠΛΗΡΩΣΗ")
        can.restoreState()
        can.restoreState()
    elif is_thermo:
        can.saveState()
        can.setFillColorRGB(0.96, 0.60, 0.76)
        can.setFillAlpha(0.20)
        can.rect(0, 0, page_w, page_h, fill=1, stroke=0)
        can.setFillAlpha(1)
        can.restoreState()

    if is_thermo:
        can.saveState()
        # Συμπαγής ροζ ταινία στην αριστερή ακμή, ορατή και σε στοιβαγμένα φύλλα
        can.setFillColorRGB(0.85, 0.24, 0.52)
        can.rect(0, 0, 12, page_h, fill=1, stroke=0)

        can.setFont("Helvetica-Bold", 10)
        can.saveState()
        # Κενή περιοχή στο μεσαίο-αριστερό τμήμα της σελίδας
        can.translate(24, page_h * 0.42)
        can.rotate(90)
        can.drawString(0, 0, "THERMOBLOCK")
        can.restoreState()
        can.restoreState()

    search_results = page_doc.search_for("ΛΙΣΤΑ")
    if search_results:
        rect = search_results[0]
        can.setFont("Helvetica-Bold", 16)
        can.setFillColor(colors.red)
        # COORDINATES CONFIRMED BY USER
        can.drawString(rect.x0 + 35, rect.y0 - 420, str(list_id))
    can.save()
    packet.seek(0)
    return packet

# --- Correlated Report ---
def create_correlated_report(order_id, list_id, active_df, direct_df, meta_map, source_stock):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=20, leftMargin=20, topMargin=70, bottomMargin=20)
    elements = []
    styles = getSampleStyleSheet()

    strict_match = extract_strict_id(order_id)
    match_stock = source_stock[source_stock['STRICT_ID'] == strict_match]
    cust_val = match_stock[meta_map['customer']].iloc[0] if meta_map['customer'] and not match_stock.empty else "N/A"

    def my_header(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica-Bold', 14)
        canvas.setFillColor(colors.navy)
        canvas.drawString(20, 560, f"STRATEGIC PICKING | ORDER: {order_id} | LIST: {list_id}")
        canvas.setFont('Helvetica', 10)
        canvas.setFillColor(colors.black)
        canvas.drawString(20, 545, f"CUSTOMER: {cust_val}")
        canvas.line(20, 540, 820, 540)
        canvas.restoreState()

    sec_1, sec_2 = active_df[active_df['STRICT_ID'] == strict_match], direct_df[direct_df['STRICT_ID'] == strict_match]

    for section, df_sec, color in [("1. ASSIGNED LISTS (CHECK STATUS)", sec_1, colors.whitesmoke), ("2. DIRECT PICKING (STOCK AVAILABLE)", sec_2, colors.lightgreen)]:
        if not df_sec.empty:
            elements.append(Paragraph(section, styles['Heading3']))
            if "ASSIGNED" in section:
                data, col_widths = [['Product', 'Length', 'Qty', 'Location', 'SSCC', 'STATUS', 'Bld']], [190, 50, 45, 90, 185, 90, 40]
            else:
                data, col_widths = [['Product', 'Length', 'Req', 'Stock', 'Location', 'SSCC', 'Bld']], [180, 50, 55, 65, 80, 210, 45]

            len_col, avail_col = (meta_map['lines_len'] if "ASSIGNED" in section else meta_map['stock_len']), meta_map['stock_avail']

            for _, r in df_sec.iterrows():
                p_name = r.get('Περιγραφή', r.get('Είδος', r.get('ΠΡΟΙΟΝ', '-')))
                sscc_val = format_sscc(r.get('SSCC', '-'))
                row = [str(p_name)[:40], r.get(len_col, '-'), r.get('Ποσότητα', r.get('ΑΡΧΙΚΑ ΤΜΧ', '-'))]
                if "DIRECT" in section:
                    row.append(r.get(avail_col, '-'))
                row.extend([r.get('Θεση εναρξης', r.get('ΘΕΣΗ ΑΠΟΘΕΜΑΤΟΣ', '-')), sscc_val])
                if "ASSIGNED" in section:
                    row.append(r.get('STATUS', 'READY'))
                row.append(r.get('Building', '-'))
                data.append(row)

            t = Table(data, colWidths=col_widths, repeatRows=1)
            style_cmds = [('BACKGROUND', (0,0), (-1,0), color), ('GRID', (0,0), (-1,-1), 0.5, colors.grey), ('FONTSIZE', (0,0), (-1,-1), 8), ('VALIGN', (0,0), (-1,-1), 'MIDDLE')]
            if "ASSIGNED" in section:
                for i, row in enumerate(data):
                    if row[5] == "REPLENISH":
                        style_cmds.append(('TEXTCOLOR', (5, i), (5, i), colors.red))
                        style_cmds.append(('FONTNAME', (5, i), (5, i), 'Helvetica-Bold'))
            t.setStyle(TableStyle(style_cmds))
            elements.append(t)
            elements.append(Spacer(1, 15))

    doc.build(elements, onFirstPage=my_header, onLaterPages=my_header)
    buffer.seek(0)
    return buffer

# --- Main UI ---
with st.sidebar:
    st.header("Αρχεία εισόδου")
    f_stock = st.file_uploader(
        "1 · Απόθεμα παραγγελιών",
        type=['txt'],
        help="Γραμμές παραγγελιών με απόθεμα (TXT, διαχωρισμός με ;)",
    )
    f_lines = st.file_uploader(
        "2 · Λίστες συλλογής",
        type=['txt'],
        help="Γραμμές λιστών συλλογής (TXT, διαχωρισμός με ;)",
    )
    f_pdf = st.file_uploader(
        "3 · Ομαδική εντολή",
        type="pdf",
        help="Το PDF picking list. Κάθε σελίδα φέρει κωδικό μορφής 0000000000R0.",
    )
    f_apf = st.file_uploader(
        "4 · Εκτύπωση ομαδικών APF (προαιρετικό)",
        type=['xlsx', 'xls', 'csv', 'txt'],
        help="Δίνει τη στήλη Διχρωμία (ροζ/μπλε στο συνοδευτικό) και τα Α/Α.",
    )

    steps = [
        ("Απόθεμα παραγγελιών", f_stock is not None),
        ("Λίστες συλλογής", f_lines is not None),
        ("Ομαδική εντολή (PDF)", f_pdf is not None),
    ]
    rows = "".join(
        f'''<div class="step">
             <span class="step-num {"done" if ok else ""}">{i}</span>
             <span class="step-label {"" if ok else "pending"}">{name}</span>
           </div>'''
        for i, (name, ok) in enumerate(steps, start=1)
    )
    st.markdown(f"<div style='margin-top:18px'>{rows}</div>", unsafe_allow_html=True)

ready = bool(f_stock and f_lines and f_pdf)

if not ready:
    missing = 3 - sum(x is not None for x in (f_stock, f_lines, f_pdf))
    st.subheader("Ξεκινήστε ανεβάζοντας τα αρχεία")
    st.write(
        f"Απομένουν **{missing}** από 3 αρχεία. Χρησιμοποιήστε το πλαϊνό μενού. "
        "Μόλις φορτωθούν και τα τρία, θα δείτε σύνοψη και θα μπορείτε να παράγετε το σχέδιο."
    )
    st.caption(
        "Το σχέδιο σημειώνει τον κωδικό λίστας σε κάθε σελίδα, προσθέτει κεντρικό "
        "πίνακα εκτέλεσης και μία σελίδα στρατηγικής ανά παραγγελία."
    )
else:
    stock, lines = load_data(f_stock), load_data(f_lines)
    active_picks, direct_final, meta_map, list_col_name = process_warehouse_data(stock, lines)

    dichromia_ids, aa_map = (set(), {})
    if f_apf is not None:
        try:
            dichromia_ids, aa_map = load_apf_export(f_apf)
        except Exception as e:
            st.warning(f"Δεν διαβάστηκε η εκτύπωση ομαδικών: {e}")

    # Διχρωμίες που ανιχνεύονται απευθείας από την ομαδική εντολή:
    # προανοδίωση, ή δύο διαφορετικά χρώματα στην ίδια παραγγελία (πούδρα)
    pdf_dixr_ids = parse_dichromia_from_pdf(f_pdf.getvalue())
    f_pdf.seek(0)
    dichromia_ids = set(dichromia_ids) | pdf_dixr_ids

    dashboard = build_dashboard(stock, active_picks, direct_final, list_col_name,
                                dichromia_ids, aa_map)

    active_picks['FULL_ID'] = active_picks['Order'].apply(extract_full_id)
    if not direct_final.empty and 'ΠΑΡΑΓΓΕΛΙΑ' in direct_final.columns:
        direct_final = direct_final.copy()
        direct_final['FULL_ID'] = direct_final['ΠΑΡΑΓΓΕΛΙΑ'].apply(extract_full_id)

    replenish_lines = int((active_picks['STATUS'] == "REPLENISH").sum())
    orders_with_direct = int((dashboard['Άμεση συλλογή'] > 0).sum()) if not dashboard.empty else 0
    orders_with_list = int((dashboard['Λίστα συλλογής'] != "—").sum()) if not dashboard.empty else 0

    def gr(n):
        return f"{n:,}".replace(",", ".")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Παραγγελίες", gr(len(dashboard)))
    c2.metric("Με λίστα συλλογής", gr(orders_with_list))
    c3.metric("Γραμμές προς αναπλήρωση", gr(replenish_lines))
    c4.metric("Με άμεση συλλογή", gr(orders_with_direct))

    tab_board, tab_order, tab_pdf = st.tabs(
        ["Παραγγελίες προς εκτέλεση", "Ανάλυση παραγγελίας", "Σχέδιο συλλογής"]
    )

    # --- 1. Κεντρικός πίνακας ---
    with tab_board:
        if dashboard.empty:
            st.write("Καμία ενεργή παραγγελία στο αρχείο αποθέματος.")
        else:
            fc1, fc2, fc3 = st.columns([2, 2, 3])
            types = sorted(dashboard['Τύπος'].unique())
            sel_types = fc1.multiselect("Τύπος παραγγελίας", types, default=types)
            view = fc2.selectbox(
                "Προβολή",
                ["Όλες", "Μόνο με λίστα συλλογής", "Μόνο με αναπληρώσεις", "Μόνο με άμεση συλλογή"],
            )
            search = fc3.text_input("Αναζήτηση παραγγελίας ή λίστας", placeholder="π.χ. 1000105425 ή L15448")

            view_df = dashboard[dashboard['Τύπος'].isin(sel_types)]
            if view == "Μόνο με λίστα συλλογής":
                view_df = view_df[view_df['Λίστα συλλογής'] != "—"]
            elif view == "Μόνο με αναπληρώσεις":
                view_df = view_df[view_df['Αναπληρώσεις'] > 0]
            elif view == "Μόνο με άμεση συλλογή":
                view_df = view_df[view_df['Άμεση συλλογή'] > 0]
            if search.strip():
                q = search.strip().upper()
                view_df = view_df[
                    view_df['Παραγγελία'].str.upper().str.contains(q, na=False)
                    | view_df['Λίστα συλλογής'].str.upper().str.contains(q, na=False)
                ]

            st.dataframe(
                style_dashboard(view_df.drop(columns=['_type_code'])),
                use_container_width=True,
                hide_index=True,
                height=460,
            )
            legend = (
                f"{len(view_df)} από {len(dashboard)} παραγγελίες  ·  "
                "Ανατροφοδοσία: πράσινο καμία, κίτρινο εκκρεμεί  ·  "
                "Συνοδευτικό: λευκό Α, πράσινο Β, ροζ Α με διχρωμία, μπλε Β με διχρωμία"
            )
            st.caption(legend)

            if pdf_dixr_ids:
                st.caption(
                    f"Εντοπίστηκαν {len(pdf_dixr_ids)} διχρωμίες απευθείας από την "
                    "ομαδική εντολή (προανοδίωση ή δύο χρώματα στην ίδια παραγγελία)."
                )
            if f_apf is None:
                st.caption(
                    "Για διχρωμίες που δεν αφήνουν ίχνος στην ομαδική εντολή, "
                    "ανεβάστε την εκτύπωση ομαδικών του APF (αρχείο 4)."
                )
            st.caption(
                "Ο χρήστης είναι αυτός που δημιούργησε τη λίστα, όχι ο τελευταίος που συνέλεξε."
            )

    # --- 2. Ανάλυση μεμονωμένης παραγγελίας ---
    with tab_order:
        if dashboard.empty:
            st.write("Δεν υπάρχουν παραγγελίες προς ανάλυση.")
        else:
            labels = {
                f"{r['Παραγγελία']}  ·  λίστα {r['Λίστα συλλογής']}  ·  "
                f"{r['Αναπληρώσεις']} αναπλ. / {r['Άμεση συλλογή']} άμεσα": r['Παραγγελία']
                for _, r in dashboard.iterrows()
            }
            choice = st.selectbox("Παραγγελία", list(labels.keys()))
            oid = labels[choice]
            row = dashboard[dashboard['Παραγγελία'] == oid].iloc[0]

            m1, m2, m3 = st.columns(3)
            m1.metric("Λίστα συλλογής", row['Λίστα συλλογής'])
            m2.metric("Είδη στη λίστα", int(row['Είδη λίστας']))
            m3.metric("Προς αναπλήρωση", int(row['Αναπληρώσεις']))

            st.subheader("Είδη στη λίστα συλλογής")
            lst = active_picks[active_picks['FULL_ID'] == oid]
            if lst.empty:
                st.write("Η παραγγελία δεν έχει ενεργή λίστα συλλογής στο Mantis.")
            else:
                dest_col = find_column(lst, ['θεση προορισμού', 'Θέση προορισμού'])
                cols = [c for c in [list_col_name, 'Περιγραφή', 'Ποσότητα', dest_col,
                                    'Θεση εναρξης', 'CLEAN_SSCC', 'STATUS'] if c and c in lst.columns]
                st.dataframe(
                    lst[cols].rename(columns={dest_col: "Location (τελική θέση)",
                                              'CLEAN_SSCC': 'SSCC'}),
                    use_container_width=True, hide_index=True,
                )

            st.subheader("Άμεση συλλογή — διαθέσιμο απόθεμα")
            dsub = direct_final[direct_final['FULL_ID'] == oid] if ('FULL_ID' in direct_final.columns and not direct_final.empty) else direct_final.head(0)
            if dsub.empty:
                st.write("Καμία γραμμή δεν πληροί τα κριτήρια άμεσης συλλογής.")
                st.caption(
                    "Κριτήρια: το είδος δεν βρίσκεται ήδη σε λίστα, το μήκος αποθέματος "
                    "ταυτίζεται με το μήκος παραγγελίας και υπάρχει ελεύθερη ποσότητα. "
                    "Ταξινόμηση κατά κτίριο 41 ▸ 39 ▸ 38 ▸ 4 ▸ 3, έως 5 εναλλακτικές ανά είδος."
                )
            else:
                cols = [c for c in ['ΠΡΟΙΟΝ', 'ΜΗΚΟΣ', 'ΑΡΧΙΚΑ ΤΜΧ', 'ΕΛΕΥΘΕΡΗ ΠΟΣΟΤΗΤΑ',
                                    'ΘΕΣΗ ΑΠΟΘΕΜΑΤΟΣ', 'SSCC', 'Building'] if c in dsub.columns]
                st.dataframe(dsub[cols], use_container_width=True, hide_index=True)

    # --- 3. Δημιουργία PDF ---
    with tab_pdf:
        st.write(
            "Το σχέδιο περιλαμβάνει τον κεντρικό πίνακα εκτέλεσης, το συνοδευτικό κάθε "
            "παραγγελίας με σημειωμένο τον κωδικό λίστας, και μία σελίδα στρατηγικής ανά παραγγελία."
        )
        if replenish_lines:
            st.warning(
                f"{replenish_lines} γραμμές λιστών δεν έχουν SSCC και απαιτούν αναπλήρωση. "
                "Επισημαίνονται με κόκκινο στο τελικό PDF."
            )

        if st.button("Δημιουργία σχεδίου συλλογής", type="primary", use_container_width=True):
            progress = st.progress(0.0, text="Ανάγνωση PDF…")

            doc = fitz.open(stream=f_pdf.read(), filetype="pdf")
            f_pdf.seek(0)
            reader = PdfReader(f_pdf)
            order_pages, unique_orders_summary = [], {}

            total_pages = max(len(doc), 1)
            for i in range(len(doc)):
                page_text = doc[i].get_text()
                match = re.search(r"(\d{10}R\d{1,2})", page_text)
                if match:
                    pdf_id = match.group(1)
                    strict_id = extract_strict_id(pdf_id)
                    list_match = active_picks[active_picks['STRICT_ID'] == strict_id]
                    list_id = str(list_match.iloc[0].get(list_col_name, 'N/A')) if not list_match.empty else "N/A"
                    priority = 1 if list_id != "N/A" else 0

                    order_pages.append({'idx': i, 'id': pdf_id, 'strict': strict_id,
                                        'list_id': list_id, 'priority': priority,
                                        'needs_replenish': bool(
                                            not list_match.empty
                                            and (list_match['STATUS'] == "REPLENISH").any()
                                        )})

                    if strict_id not in unique_orders_summary:
                        direct_subset = direct_final[direct_final['STRICT_ID'] == strict_id]
                        unique_orders_summary[strict_id] = {
                            'order_id': pdf_id,
                            'list_id': list_id,
                            'priority': priority,
                            'list_count': len(list_match),
                            'replenish_count': len(list_match[list_match['STATUS'] == "REPLENISH"]),
                            'direct_distinct_count': direct_subset['ΠΡΟΙΟΝ'].nunique() if not direct_subset.empty else 0
                        }
                else:
                    order_pages.append({'idx': i, 'id': None, 'strict': None,
                                        'list_id': "N/A", 'priority': -1,
                                        'needs_replenish': False})

                progress.progress(0.45 * (i + 1) / total_pages, text=f"Σάρωση σελίδων… {i + 1}/{total_pages}")

            order_pages.sort(key=lambda x: x['priority'], reverse=True)
            sorted_summary = sorted(unique_orders_summary.values(), key=lambda x: x['priority'], reverse=True)

            progress.progress(0.5, text="Σύνταξη κεντρικού πίνακα…")
            writer = PdfWriter()
            writer.add_page(PdfReader(create_summary_page(sorted_summary)).pages[0])

            processed_strategies = set()
            total_out = max(len(order_pages), 1)
            for n, page_info in enumerate(order_pages, start=1):
                idx = page_info['idx']
                orig_page = reader.pages[idx]
                if page_info['id']:
                    overlay = create_annotated_overlay(doc[idx], page_info['list_id'],
                                                       page_info.get('needs_replenish', False))
                    orig_page.merge_page(PdfReader(overlay).pages[0])
                    writer.add_page(orig_page)

                    if page_info['strict'] not in processed_strategies:
                        strategy_pdf = create_correlated_report(page_info['id'], page_info['list_id'], active_picks, direct_final, meta_map, stock)
                        for p in PdfReader(strategy_pdf).pages:
                            writer.add_page(p)
                        processed_strategies.add(page_info['strict'])
                else:
                    writer.add_page(orig_page)

                progress.progress(0.5 + 0.5 * n / total_out, text=f"Σύνθεση σελίδων… {n}/{total_out}")

            final_out = io.BytesIO()
            writer.write(final_out)
            progress.empty()

            st.success(
                f"Το σχέδιο δημιουργήθηκε: {len(sorted_summary)} παραγγελίες, "
                f"{len(writer.pages)} σελίδες."
            )
            st.download_button(
                "Λήψη σχεδίου συλλογής (PDF)",
                final_out.getvalue(),
                "Σχέδιο_Συλλογής.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
