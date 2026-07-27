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

def create_annotated_overlay(page_doc, list_id):
    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=A4)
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

    replenish_lines = int((active_picks['STATUS'] == "REPLENISH").sum())
    direct_lines = len(direct_final)
    orders_with_direct = direct_final['STRICT_ID'].nunique() if not direct_final.empty else 0

    st.subheader("Σύνοψη")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Γραμμές λιστών", f"{len(active_picks):,}".replace(",", "."))
    c2.metric("Προς αναπλήρωση", f"{replenish_lines:,}".replace(",", "."))
    c3.metric("Γραμμές άμεσης συλλογής", f"{direct_lines:,}".replace(",", "."))
    c4.metric("Παραγγελίες με άμεση συλλογή", f"{orders_with_direct:,}".replace(",", "."))

    if replenish_lines:
        st.warning(
            f"{replenish_lines} γραμμές λιστών δεν έχουν SSCC και απαιτούν αναπλήρωση. "
            "Επισημαίνονται με κόκκινο στο τελικό PDF."
        )

    tab_direct, tab_lists = st.tabs(["Άμεση συλλογή", "Λίστες συλλογής"])

    with tab_direct:
        if direct_final.empty:
            st.write("Καμία γραμμή δεν πληροί τα κριτήρια άμεσης συλλογής.")
            st.caption(
                "Κριτήρια: το είδος δεν βρίσκεται ήδη σε λίστα, το μήκος αποθέματος "
                "ταυτίζεται με το μήκος παραγγελίας και υπάρχει ελεύθερη ποσότητα."
            )
        else:
            show = [c for c in ['STRICT_ID', 'ΠΡΟΙΟΝ', 'ΜΗΚΟΣ', 'ΑΡΧΙΚΑ ΤΜΧ',
                                'ΕΛΕΥΘΕΡΗ ΠΟΣΟΤΗΤΑ', 'ΘΕΣΗ ΑΠΟΘΕΜΑΤΟΣ', 'SSCC', 'Building']
                    if c in direct_final.columns]
            st.dataframe(direct_final[show], use_container_width=True, height=340)

    with tab_lists:
        show = [c for c in ['STRICT_ID', list_col_name, 'Περιγραφή', 'Ποσότητα',
                            'Θεση εναρξης', 'CLEAN_SSCC', 'STATUS']
                if c and c in active_picks.columns]
        st.dataframe(active_picks[show], use_container_width=True, height=340)

    st.divider()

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

                order_pages.append({'idx': i, 'id': pdf_id, 'strict': strict_id, 'list_id': list_id, 'priority': priority})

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
                order_pages.append({'idx': i, 'id': None, 'strict': None, 'list_id': "N/A", 'priority': -1})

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
                overlay = create_annotated_overlay(doc[idx], page_info['list_id'])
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
