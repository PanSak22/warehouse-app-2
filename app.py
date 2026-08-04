"""
Χρωματισμός Ομαδικών Εντολών (APF) ανά στάδιο παραγωγής.

Εκτέλεση:
    pip install -r requirements.txt
    streamlit run app.py
"""

import re
from collections import Counter
from pathlib import Path

import fitz  # PyMuPDF
import streamlit as st

# ── Ρυθμίσεις ────────────────────────────────────────────────────────────────

# Η γραμμή διαδρομής: κεφαλαία τμήματα χωρισμένα με " - ", π.χ.
# FINISHED_GOODS - PAINTSHOP - SUBLIMATION - THERMOBLOCK - WRAPPING
ROUTE_RE = re.compile(r"^[A-Z][A-Z_]*(?: - [A-Z][A-Z_]*)+$", re.MULTILINE)

# Προτεινόμενα χρώματα ανά στάδιο. Ό,τι δεν υπάρχει εδώ ξεκινά με ουδέτερο.
DEFAULT_COLORS = {
    "THERMOBLOCK": "#FBD0E0",
    "SUBLIMATION": "#FFE9A8",
    "ALM_ANODIZING": "#CFE6FF",
    "DRILLING": "#D6F5D6",
}
FALLBACK_COLOR = "#E4E4E7"

st.set_page_config(page_title="Χρωματισμός Ομαδικών Εντολών", page_icon="🎨", layout="wide")


# ── Λογική PDF ───────────────────────────────────────────────────────────────

def hex_to_rgb(value: str):
    v = value.lstrip("#")
    return tuple(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4))


@st.cache_data(show_spinner=False)
def analyse(pdf_bytes: bytes):
    """Διαβάζει το PDF μία φορά: επιστρέφει τη διαδρομή κάθε σελίδας."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pages, stage_counts = [], Counter()

    for i, page in enumerate(doc, start=1):
        text = page.get_text()
        routes = ROUTE_RE.findall(text)
        route = routes[0] if routes else ""
        pages.append({"page": i, "route": route, "text": text.upper()})
        for stage in {s.strip() for s in route.split(" - ") if s.strip()}:
            stage_counts[stage] += 1

    total = doc.page_count
    doc.close()
    return pages, dict(stage_counts), total


def match_stage(entry, rules, whole_page):
    """Πρώτος κανόνας που ταιριάζει κερδίζει."""
    haystack = entry["text"] if whole_page else entry["route"].upper()
    for stage, color in rules:
        if stage in haystack:
            return stage, color
    return None, None


@st.cache_data(show_spinner=False)
def colour_pdf(pdf_bytes: bytes, pages, rules_tuple, whole_page: bool):
    """Βάφει τις σελίδες που ταιριάζουν. Το χρώμα μπαίνει ΚΑΤΩ από το περιεχόμενο."""
    rules = list(rules_tuple)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    matched = []

    for entry in pages:
        stage, color = match_stage(entry, rules, whole_page)
        if not stage:
            continue
        page = doc[entry["page"] - 1]
        page.draw_rect(page.rect, color=None, fill=hex_to_rgb(color), overlay=False)
        matched.append({"page": entry["page"], "stage": stage,
                        "color": color, "route": entry["route"]})

    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out, matched


@st.cache_data(show_spinner=False)
def render_page(pdf_bytes: bytes, page_no: int, dpi: int = 90):
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    png = doc[page_no - 1].get_pixmap(dpi=dpi).tobytes("png")
    doc.close()
    return png


# ── Διεπαφή ──────────────────────────────────────────────────────────────────

st.title("🎨 Χρωματισμός Ομαδικών Εντολών")
st.caption(
    "Ανεβάστε το PDF από το APF και δώστε χρώμα στις σελίδες ανά στάδιο παραγωγής. "
    "Το χρώμα μπαίνει κάτω από το περιεχόμενο, οπότε τυπώνεται ως μελάνι — "
    "δεν εξαρτάται από τη ρύθμιση «Γραφικά φόντου» του εκτυπωτή."
)

uploaded = st.file_uploader("Αρχείο Ομαδικής Εντολής", type="pdf")

if not uploaded:
    st.info("Επιλέξτε ένα PDF για να ξεκινήσετε.")
    st.stop()

pdf_bytes = uploaded.getvalue()

try:
    pages, stage_counts, total = analyse(pdf_bytes)
except Exception as exc:
    st.error(f"Το αρχείο δεν διαβάστηκε: {exc}")
    st.stop()

if not stage_counts:
    st.warning(
        "Δεν εντοπίστηκε γραμμή διαδρομής σε καμία σελίδα. "
        "Αν το PDF έχει διαφορετική μορφή, ενεργοποιήστε την αναζήτηση σε όλη τη σελίδα "
        "και γράψτε τη λέξη χειροκίνητα παρακάτω."
    )

st.success(f"**{uploaded.name}** · {total} σελίδες · {len(stage_counts)} στάδια")

# ── Επιλογή σταδίων ──────────────────────────────────────────────────────────
st.subheader("1. Ποια στάδια θέλετε χρωματιστά;")

ordered = sorted(stage_counts.items(), key=lambda kv: -kv[1])
labels = {s: f"{s}  ({n} σελ.)" for s, n in ordered}

default = [s for s, _ in ordered if s == "THERMOBLOCK"]
selected = st.multiselect(
    "Στάδια",
    options=[s for s, _ in ordered],
    default=default,
    format_func=lambda s: labels.get(s, s),
    help="Η σειρά μετράει: αν μια σελίδα περνά από δύο επιλεγμένα στάδια, κερδίζει το πρώτο.",
)

extra = st.text_input(
    "Επιπλέον λέξη-κλειδί (προαιρετικά)",
    placeholder="π.χ. WRAPPING",
    help="Χρήσιμο αν η λέξη δεν εμφανίζεται στη λίστα παραπάνω.",
).strip().upper()
if extra and extra not in selected:
    selected = selected + [extra]

whole_page = st.checkbox(
    "Αναζήτηση σε όλη τη σελίδα, όχι μόνο στη γραμμή διαδρομής",
    value=False,
    help="Ενεργοποιήστε το αν η λέξη εμφανίζεται αλλού, π.χ. στην περιγραφή προφίλ.",
)

if not selected:
    st.info("Διαλέξτε τουλάχιστον ένα στάδιο.")
    st.stop()

# ── Χρώματα ──────────────────────────────────────────────────────────────────
st.subheader("2. Χρώμα ανά στάδιο")

rules = []
for row_start in range(0, len(selected), 4):
    cols = st.columns(4)
    for col, stage in zip(cols, selected[row_start:row_start + 4]):
        with col:
            color = st.color_picker(
                stage,
                value=DEFAULT_COLORS.get(stage, FALLBACK_COLOR),
                key=f"color_{stage}",
            )
            rules.append((stage, color))

st.caption(
    "Ανοιχτές αποχρώσεις κρατούν το κείμενο ευανάγνωστο. "
    "Σε ασπρόμαυρο εκτυπωτή κάθε χρώμα βγαίνει γκρι — προτιμήστε πιο έντονο τόνο."
)

# ── Αποτέλεσμα ───────────────────────────────────────────────────────────────
st.subheader("3. Αποτέλεσμα")

with st.spinner("Επεξεργασία…"):
    out_bytes, matched = colour_pdf(pdf_bytes, pages, tuple(rules), whole_page)

if not matched:
    st.warning("Καμία σελίδα δεν ταιριάζει με τα επιλεγμένα στάδια.")
    st.stop()

per_stage = Counter(m["stage"] for m in matched)
cols = st.columns(min(len(per_stage), 4) or 1)
for col, (stage, n) in zip(cols, per_stage.most_common()):
    col.metric(stage, f"{n} σελ.")

st.download_button(
    "⬇ Λήψη χρωματισμένου PDF",
    data=out_bytes,
    file_name=f"{Path(uploaded.name).stem}_xromata.pdf",
    mime="application/pdf",
    type="primary",
)

left, right = st.columns([3, 2])

with left:
    st.markdown("**Σελίδες που βάφτηκαν**")
    st.dataframe(
        [{"Σελίδα": m["page"], "Στάδιο": m["stage"],
          "Χρώμα": m["color"], "Διαδρομή": m["route"] or "—"} for m in matched],
        use_container_width=True,
        hide_index=True,
    )

with right:
    st.markdown("**Προεπισκόπηση**")
    page_no = st.selectbox(
        "Σελίδα",
        options=[m["page"] for m in matched],
        format_func=lambda p: f"Σελίδα {p}",
        label_visibility="collapsed",
    )
    st.image(render_page(out_bytes, page_no), use_container_width=True)
