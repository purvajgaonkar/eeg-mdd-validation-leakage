import csv
import json
from pathlib import Path
import re
import shutil

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt

ROOT = Path(r"D:\NIT Goa Conference")
TARGET_DOCX = ROOT / "Gaonkar_BeyondPatientVsControl_AIMH_Final.docx"
BACKUP_DOCX = ROOT / "Gaonkar_BeyondPatientVsControl_AIMH_Final_PRE_CAMERAREADY_BACKUP.docx"
REPO_DIR = ROOT / "repo"

SANITY = json.loads((REPO_DIR / "sanity_checks.json").read_text(encoding="utf-8"))
ABLATION_MD = (REPO_DIR / "ABLATION.md").read_text(encoding="utf-8")
SUMMARY_MD = (REPO_DIR / "SUMMARY.md").read_text(encoding="utf-8")

with open(REPO_DIR / "stats_table.csv", encoding="utf-8") as fh:
    STATS_ROWS = {r["model"]: r for r in csv.DictReader(fh)}

CHANGELOG = []
PLACEHOLDERS = []


def log_change(location: str, old_text: str, new_text: str, source: str):
    CHANGELOG.append({
        "location": location,
        "old": old_text,
        "new": new_text,
        "source": source,
    })


def add_highlighted_placeholder(para_or_run_parent, text: str, location: str, insert_before_para=None, style="Normal"):
    if insert_before_para is not None:
        p = insert_before_para.insert_paragraph_before("", style=style)
    else:
        p = para_or_run_parent
    run = p.add_run(text)
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    run.bold = True
    PLACEHOLDERS.append({"location": location, "text": text})
    return p


def set_cell_borders(cell, top=None, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    for existing in tcPr.findall(qn("w:tcBorders")):
        tcPr.remove(existing)
    if top is None and bottom is None:
        return
    tcBorders = OxmlElement("w:tcBorders")
    for side, spec in [("top", top), ("bottom", bottom)]:
        if spec is not None:
            val, sz, color = spec
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), val)
            b.set(qn("w:sz"), str(sz))
            b.set(qn("w:space"), "0")
            b.set(qn("w:color"), color)
            tcBorders.append(b)
    tcPr.append(tcBorders)


def set_cell_width(cell, dxa: int):
    tcPr = cell._tc.get_or_add_tcPr()
    for existing in tcPr.findall(qn("w:tcW")):
        tcPr.remove(existing)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(dxa))
    tcW.set(qn("w:type"), "dxa")
    tcPr.append(tcW)


def style_springer_table(table, col_widths_dxa, headers, rows, font_pt=8.0, group_bottom_rows=None, left_cols=(0,)):
    group_bottom_rows = set(group_bottom_rows or [])
    tbl = table._tbl
    tblPr = tbl.tblPr
    for child in list(tblPr):
        tblPr.remove(child)

    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{sum(col_widths_dxa)}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="center"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblPr.append(parse_xml(
        f'<w:tblCellMar {nsdecls("w")}><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>'
    ))
    tblPr.append(parse_xml(f'<w:tblLook {nsdecls("w")} w:val="0000"/>'))

    tblGrid = tbl.tblGrid
    for child in list(tblGrid):
        tblGrid.remove(child)
    for w in col_widths_dxa:
        gridCol = OxmlElement("w:gridCol")
        gridCol.set(qn("w:w"), str(w))
        tblGrid.append(gridCol)

    all_rows = [headers] + rows
    for r_idx, row_data in enumerate(all_rows):
        row = table.rows[r_idx]
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if r_idx == 0:
            trPr.append(OxmlElement("w:tblHeader"))

        is_header = r_idx == 0
        is_last = r_idx == len(all_rows) - 1
        top_b = ("single", 12, "000000") if is_header else None
        if is_header:
            bot_b = ("single", 6, "000000")
        elif is_last:
            bot_b = ("single", 12, "000000")
        elif (r_idx - 1) in group_bottom_rows:
            bot_b = ("single", 4, "BBBBBB")
        else:
            bot_b = None

        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            set_cell_width(cell, col_widths_dxa[c_idx])
            set_cell_borders(cell, top=top_b, bottom=bot_b)
            p = cell.paragraphs[0]
            p.text = ""
            pPr = p._p.get_or_add_pPr()
            if not is_last:
                pPr.append(OxmlElement("w:keepNext"))
            pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="35" w:after="35"/>'))
            pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:firstLine="0"/>'))
            jc = "left" if c_idx in left_cols else "center"
            pPr.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="{jc}"/>'))

            run = p.add_run(str(val))
            run.font.size = Pt(font_pt)
            if is_header:
                run.bold = True


def add_caption(anchor_p, style_name, label, text):
    p = anchor_p.insert_paragraph_before("", style=style_name)
    r_lbl = p.add_run(label)
    r_lbl.bold = True
    p.add_run(" " + text)
    return p


def parse_ablation_md_rows():
    """Parse exact values from repo/ABLATION.md summary table (Table 1 only)."""
    rows = []
    for line in ABLATION_MD.splitlines():
        if line.startswith("## ") and rows:
            break
        if line.startswith("| ") and not line.startswith("| Condition") and not line.startswith("| :---"):
            parts = [c.strip() for c in line.strip("|").split("|")]
            if len(parts) == 6 and parts[0].startswith(("Original L2", "1.", "2.", "3.", "4.")):
                rows.append({
                    "condition": parts[0],
                    "model": parts[1],
                    "bacc_fold": parts[2],
                    "bacc_oof_ci": parts[3],
                    "auroc_fold": parts[4],
                    "auroc_oof_ci": parts[5],
                })
    return rows


def main():
    if not BACKUP_DOCX.exists():
        shutil.copy2(TARGET_DOCX, BACKUP_DOCX)
        print(f"Created backup -> {BACKUP_DOCX}")
    else:
        # Always start cleanly from the pre-cameraready backup so script is idempotent
        shutil.copy2(BACKUP_DOCX, TARGET_DOCX)
        print(f"Restored clean pre-cameraready base from {BACKUP_DOCX}")

    doc = Document(str(TARGET_DOCX))

    def find_para(prefix):
        for p in doc.paragraphs:
            if p.text.startswith(prefix):
                return p
        raise KeyError(f"Paragraph starting with {prefix!r} not found")

    ab_rows = parse_ablation_md_rows()
    orig_ab = {r["model"]: r for r in ab_rows if r["condition"].startswith("Original L2")}

    # =========================================================================
    # ITEM 8: Abstract (update numbers per Items 1 & 3 + confound placeholder, < 2000 chars)
    # =========================================================================
    p_abs = find_para("Abstract.")
    old_abs = p_abs.text
    prefix_end = "comparable and clinically meaningful."
    kept_body = old_abs.split(prefix_end)[0][len("Abstract. "):] + prefix_end

    perm5a = SANITY["task_5a_perm_null"]
    null_lo = min(perm5a[m]["mean"] * 100 for m in perm5a)
    null_hi = max(perm5a[m]["mean"] * 100 for m in perm5a)
    nb_ci_lo = min(float(STATS_ROWS[m]["delta_bacc_nb_ci95_low"]) * 100 for m in STATS_ROWS)
    nb_ci_hi = max(float(STATS_ROWS[m]["delta_bacc_nb_ci95_high"]) * 100 for m in STATS_ROWS)
    nb_p_lo = min(float(STATS_ROWS[m]["nb_p_val_bacc"]) for m in STATS_ROWS)
    nb_p_hi = max(float(STATS_ROWS[m]["nb_p_val_bacc"]) for m in STATS_ROWS)
    mlp_j = SANITY["task_5c_stability_all_models"]["MLP"]["real_top10_jaccard"]
    mlp_r = SANITY["task_5c_stability_all_models"]["MLP"]["real_spearman_rho"]

    abs_emp = (
        f" We test this on the Mumtaz MDD resting-state EEG dataset (N = 58: 30 MDD, 28 controls; 3,448 EC epochs) "
        f"across four classifiers. Moving from segment-wise (L0: 95.2–98.0% balanced accuracy) to subject-wise "
        f"(L2: 85.0–88.0%) splits yields a 9.45–11.16 pp leakage penalty (Nadeau–Bengio 95% CIs {nb_ci_lo:.2f}–{nb_ci_hi:.2f} pp; "
        f"p = {nb_p_lo:.4f}–{nb_p_hi:.4f}). Under L2, held-out permutation rankings pass 100-perm subject-level checks "
        f"(null {null_lo:.1f}–{null_hi:.1f}%, p = 0.0099) yet show low fold agreement (MLP Top-10 Jaccard "
        f"{mlp_j['mean']:.3f} ± {mlp_j['sd']:.3f}; ρ = {mlp_r['mean']:.3f} ± {mlp_r['sd']:.3f}). "
    )
    abs_placeholder = "[AUTHORS TO WRITE: add one clause on the recording-quality confound, state validation level (L2) explicitly, and tighten wording for concision]"

    p_abs.text = ""
    r_ab = p_abs.add_run("Abstract. ")
    r_ab.bold = True
    p_abs.add_run(kept_body + abs_emp)
    r_ph = p_abs.add_run(abs_placeholder)
    r_ph.font.highlight_color = WD_COLOR_INDEX.YELLOW
    r_ph.bold = True
    PLACEHOLDERS.append({"location": "Abstract (end of P004)", "text": abs_placeholder})

    # Keywords placeholder
    p_kw = find_para("Keywords:")
    old_kw = p_kw.text
    kw_ph = "[AUTHORS TO WRITE: review/refine keywords for camera-ready indexing (e.g., cross-validation, major depressive disorder, reporting checklist)]"
    r_kw = p_kw.add_run(" " + kw_ph)
    r_kw.font.highlight_color = WD_COLOR_INDEX.YELLOW
    r_kw.bold = True
    PLACEHOLDERS.append({"location": "Keywords (P005)", "text": kw_ph})
    log_change("Keywords (P005)", old_kw, p_kw.text, "Item 4 (rev2: keywords placeholder)")

    # Introduction [3–5] sentence placeholder
    p_intro_35 = find_para("Mental disorders are heterogeneous:")
    old_i35 = p_intro_35.text
    ph_35 = "[AUTHORS TO WRITE: qualify the [3–5] claim by specifying/verifying the splitting unit or evaluation level reported in refs [3–5] (consistent with Sec 3.3)]"
    r_35 = p_intro_35.add_run(" " + ph_35)
    r_35.font.highlight_color = WD_COLOR_INDEX.YELLOW
    r_35.bold = True
    PLACEHOLDERS.append({"location": "Introduction [3–5] sentence (P007)", "text": ph_35})
    log_change("Introduction [3–5] sentence (P007)", old_i35, p_intro_35.text, "Item 4 (rev2: [3–5] sentence placeholder)")

    # Introduction clinical-translation citation placeholder
    p_intro_clin = find_para("Despite these headline numbers, EEG-based tools")
    old_iclin = p_intro_clin.text
    split_tok = "EEG-based tools for psychiatry are not used in routine care."
    head_c, tail_c = old_iclin.split(split_tok, 1)
    ph_clin = "[AUTHORS TO WRITE: add citation(s) supporting the lack of routine clinical translation of psychiatric EEG tools]"
    p_intro_clin.text = ""
    p_intro_clin.add_run(head_c + split_tok + " ")
    r_cl = p_intro_clin.add_run(ph_clin)
    r_cl.font.highlight_color = WD_COLOR_INDEX.YELLOW
    r_cl.bold = True
    p_intro_clin.add_run(tail_c)
    PLACEHOLDERS.append({"location": "Introduction clinical-translation sentence (P008)", "text": ph_clin})
    log_change("Introduction clinical-translation sentence (P008)", old_iclin, p_intro_clin.text, "Item 4 (rev2: clinical-translation citation)")

    new_abs_full = p_abs.text
    new_abs_no_label = new_abs_full[len("Abstract. "):]
    print(f"Abstract length (without 'Abstract. '): {len(new_abs_no_label)} chars | (with 'Abstract. '): {len(new_abs_full)} chars")
    assert len(new_abs_full) < 2000, f"Abstract exceeded 2000 chars: {len(new_abs_full)}"
    log_change(
        "Abstract (P004)",
        old_abs,
        new_abs_full,
        "repo/stats_table.csv (delta_bacc_nb_ci95_low/high, nb_p_val_bacc); repo/sanity_checks.json (task_5a_perm_null, task_5c_stability_all_models)",
    )

    # =========================================================================
    # ITEM 10: Consistent "subject-wise" terminology in existing prose
    # =========================================================================
    p30 = find_para("Data leakage occurs when")
    old_p30 = p30.text
    p30.text = p30.text.replace("participant-independent designs [6]", "subject-wise designs [6]")
    log_change("Section 3.3 (Data leakage)", old_p30, p30.text, "Terminology consistency (Item 10)")

    p42 = find_para("Relying on a single train/test split")
    old_p42 = p42.text
    p42.text = p42.text.replace("subject-grouped cross-validation", "subject-wise cross-validation")
    log_change("Section 3.4 (Validation)", old_p42, p42.text, "Terminology consistency (Item 10)")

    # =========================================================================
    # ITEM 10: Fig. 1 caption takeaway placeholder
    # =========================================================================
    p_fig1_cap = find_para("Fig. 1.")
    old_f1c = p_fig1_cap.text
    f1_ph = " [AUTHORS TO WRITE: add a one-sentence takeaway clause to Fig. 1 caption]"
    r_f1 = p_fig1_cap.add_run(f1_ph)
    r_f1.font.highlight_color = WD_COLOR_INDEX.YELLOW
    r_f1.bold = True
    PLACEHOLDERS.append({"location": "Fig. 1 caption", "text": f1_ph.strip()})
    log_change("Fig. 1 caption", old_f1c, p_fig1_cap.text, "Item 10 (caption takeaway)")

    # =========================================================================
    # ITEM 4 (rev2): Sec 3.7 Fairness placeholder (leakage-inflated bias amplification)
    # =========================================================================
    p_37 = find_para("Models trained on skewed clinical samples")
    old_37 = p_37.text
    ph_37 = "[AUTHORS TO WRITE: explain how leakage-inflated models can amplify demographic bias (memorizing spurious site, ancestry, hair/impedance, or sex/age shortcuts that look strong on pooled metrics while degrading on under-represented subgroups)]"
    r_37 = p_37.add_run(" " + ph_37)
    r_37.font.highlight_color = WD_COLOR_INDEX.YELLOW
    r_37.bold = True
    PLACEHOLDERS.append({"location": "Section 3.7 (Fairness, privacy and ethics)", "text": ph_37})
    log_change("Section 3.7 (Fairness, privacy and ethics)", old_37, p_37.text, "Item 4 (rev2: leakage-inflated demographic bias placeholder)")

    # =========================================================================
    # ITEM 10 & rev2 Item 1: End of Sec 3 summary & Start of Sec 4 linking sentence (between Sec 4 heading and 4.1!)
    # =========================================================================
    p_sec4 = find_para("Proposed Framework")
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Add a concise failure-mode summary paragraph closing Section 3, linking task framing, confounding, leakage, validation, attribution instability, calibration, and fairness gaps to Section 4.]",
        "End of Section 3 (before Section 4 heading)",
        insert_before_para=p_sec4,
        style="Normal",
    )
    log_change(
        "End of Section 3 (before Section 4)",
        "(none)",
        PLACEHOLDERS[-1]["text"],
        "Item 10 (failure-mode summary placeholder)",
    )

    p_sec4_1 = [p for p in doc.paragraphs if p.text == "A five-level validation ladder" and p.style.name == "heading2"][0]
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Add a 1–2 sentence linking transition at the start of Section 4 connecting Section 3's failure modes to the validation ladder, reporting checklist, and stability protocol.]",
        "Start of Section 4 (between Section 4 heading and Section 4.1)",
        insert_before_para=p_sec4_1,
        style="p1a",
    )
    log_change(
        "Start of Section 4 (between Sec 4 heading and 4.1)",
        "(none)",
        PLACEHOLDERS[-1]["text"],
        "rev2 Item 1 (moved from Introduction contributions list to start of Section 4)",
    )

    # =========================================================================
    # ITEM 10: Table 1 -> Add "Defensible claim" 4th column
    # =========================================================================
    t1 = doc.tables[0]
    old_t1_hdr = [c.text.strip() for c in t1.rows[0].cells]
    t1.add_column(Cm(3.8))
    t1_widths = [610, 2060, 2060, 2159]  # sum = 6889 dxa
    t1_headers = ["Level", "Evaluation design", "What it can support", "Defensible claim"]
    t1_rows_data = []
    for r_idx in range(1, len(t1.rows)):
        base_cells = [t1.rows[r_idx].cells[c].text.strip() for c in range(3)]
        lvl = base_cells[0]
        ph = f"[AUTHORS TO WRITE: defensible claim for {lvl}]"
        t1_rows_data.append(base_cells + [ph])
        PLACEHOLDERS.append({"location": f"Table 1 row {lvl} ('Defensible claim' column)", "text": ph})

    # Apply Springer formatting to Table 1 while highlighting the 4th column placeholders
    t1_tbl = t1._tbl
    t1_grid = t1_tbl.tblGrid
    for ch in list(t1_grid):
        t1_grid.remove(ch)
    for w in t1_widths:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(w))
        t1_grid.append(gc)

    for r_idx, r_vals in enumerate([t1_headers] + t1_rows_data):
        row = t1.rows[r_idx]
        is_hdr = r_idx == 0
        is_last = r_idx == len(t1_rows_data)
        top_b = ("single", 12, "000000") if is_hdr else None
        bot_b = ("single", 6, "000000") if is_hdr else (("single", 12, "000000") if is_last else None)
        for c_idx, val in enumerate(r_vals):
            cell = row.cells[c_idx]
            set_cell_width(cell, t1_widths[c_idx])
            set_cell_borders(cell, top=top_b, bottom=bot_b)
            p = cell.paragraphs[0]
            p.text = ""
            pPr = p._p.get_or_add_pPr()
            pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="40" w:after="40"/>'))
            pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:firstLine="0"/>'))
            pPr.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="left"/>'))
            rn = p.add_run(val)
            rn.font.size = Pt(8.5)
            if is_hdr:
                rn.bold = True
            elif c_idx == 3:
                rn.font.highlight_color = WD_COLOR_INDEX.YELLOW
                rn.bold = True
    log_change("Table 1", str(old_t1_hdr), str(t1_headers) + " + [AUTHORS TO WRITE] placeholders", "Item 10 (Defensible claim column)")

    # =========================================================================
    # ITEM 10: Table 2 -> Add structural rows for statistical reporting, multiple sessions, confound-only baseline
    # =========================================================================
    t2 = doc.tables[1]
    old_t2_len = len(t2.rows)
    # Clear bottom border on current last row (row 12) before appending rows
    for c_idx in range(3):
        set_cell_borders(t2.rows[-1].cells[c_idx], top=None, bottom=None)

    t2_extra = [
        ("13", "Statistical reporting", "[AUTHORS TO WRITE: specify corrected resampled tests, subject-level bootstrap 95% CIs, and effect-size reporting for dependent CV folds]"),
        ("14", "Multiple sessions", "[AUTHORS TO WRITE: specify explicit grouping of multiple sessions or recordings per subject into a single train/test split]"),
        ("15", "Confound-only baseline", "[AUTHORS TO WRITE: require reporting a metadata/recording-quality confound-only baseline alongside EEG classifiers]"),
    ]
    t2_widths = [342, 1329, 5218]
    for idx_e, (num_s, dom_s, ph_s) in enumerate(t2_extra):
        new_r = t2.add_row()
        is_last_e = idx_e == len(t2_extra) - 1
        bot_b = ("single", 12, "000000") if is_last_e else None
        for c_idx, val in enumerate([num_s, dom_s, ph_s]):
            cell = new_r.cells[c_idx]
            set_cell_width(cell, t2_widths[c_idx])
            set_cell_borders(cell, top=None, bottom=bot_b)
            p = cell.paragraphs[0]
            p.text = ""
            pPr = p._p.get_or_add_pPr()
            pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="40" w:after="40"/>'))
            pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:firstLine="0"/>'))
            pPr.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="left"/>'))
            rn = p.add_run(val)
            rn.font.size = Pt(9.0)
            if c_idx == 2:
                rn.font.highlight_color = WD_COLOR_INDEX.YELLOW
                rn.bold = True
        PLACEHOLDERS.append({"location": f"Table 2 row {num_s} ({dom_s})", "text": ph_s})

    p_t2_cap = find_para("Table 2.")
    t2_cap_ph = " [AUTHORS TO WRITE: update checklist title/count if expanding to 15 items or merge rows 13–15 into items 3, 5, and 9]"
    r_t2c = p_t2_cap.add_run(t2_cap_ph)
    r_t2c.font.highlight_color = WD_COLOR_INDEX.YELLOW
    r_t2c.bold = True
    PLACEHOLDERS.append({"location": "Table 2 caption", "text": t2_cap_ph.strip()})
    log_change("Table 2", f"{old_t2_len} rows (items 1–12)", f"{len(t2.rows)} rows (added placeholder rows 13–15)", "Item 10 (checklist extensions)")

    # =========================================================================
    # ITEM 4 (rev2): Sec 4.3 placeholder (before Empirical Case Study heading)
    # =========================================================================
    p_sec5_head = find_para("Empirical Case Study")
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Clarify what \"passing\" the biomarker-stability protocol means: thresholds for Jaccard overlap and rank correlation must be pre-registered per task/sample size rather than set post-hoc, and emphasize that passing the label-randomisation sanity check is necessary (above random-label null) but not sufficient to establish causal or generalisable biomarker claims.]",
        "End of Section 4.3 (before Section 5)",
        insert_before_para=p_sec5_head,
        style="Normal",
    )
    log_change("Section 4.3", "(none)", PLACEHOLDERS[-1]["text"], "Item 4 (rev2: stability threshold & necessary-vs-sufficient note)")

    # =========================================================================
    # ITEM 6 & rev2 Item 3: Section 5.2 verified reproducibility audit statement (no internal filenames)
    # =========================================================================
    p_52_2 = find_para("We extracted 98 spectral and asymmetry features")
    old_52_2 = p_52_2.text
    audit_stmt = (
        " Consistent with the reproducibility audit in the code repository, StandardScaler is fitted strictly inside each training "
        "fold via scikit-learn Pipeline, filtering (0.5–45 Hz bandpass, 50 Hz notch) and epoch rejection (250 µV "
        "peak-to-peak) are applied independently per recording with fixed parameters, and the 60-epoch cap takes the "
        "first 60 chronologically ordered clean epochs deterministically without random sampling."
    )
    p_52_2.text = old_52_2 + audit_stmt
    log_change("Section 5.2 (second paragraph)", old_52_2, p_52_2.text, "Code repository audit items (a), (b), (c)")

    # =========================================================================
    # ITEM 1 & ITEM 2: Section 5.3, Table 3, and Fig. 2
    # =========================================================================
    p_53 = find_para("Table 3 and Fig. 2 compare L0 and L2")
    old_53 = p_53.text
    nb_clause = (
        "Nadeau–Bengio corrected resampled t-test (df = 24): "
        f"Logistic Regression Δ = +10.21% [95% CI {float(STATS_ROWS['Logistic Regression']['delta_bacc_nb_ci95_low'])*100:.2f}, {float(STATS_ROWS['Logistic Regression']['delta_bacc_nb_ci95_high'])*100:.2f}], t = {float(STATS_ROWS['Logistic Regression']['nb_t_stat_bacc']):.2f}, p = {float(STATS_ROWS['Logistic Regression']['nb_p_val_bacc']):.4f}; "
        f"Random Forest Δ = +9.45% [{float(STATS_ROWS['Random Forest']['delta_bacc_nb_ci95_low'])*100:.2f}, {float(STATS_ROWS['Random Forest']['delta_bacc_nb_ci95_high'])*100:.2f}], t = {float(STATS_ROWS['Random Forest']['nb_t_stat_bacc']):.2f}, p = {float(STATS_ROWS['Random Forest']['nb_p_val_bacc']):.4f}; "
        f"RBF-SVM Δ = +11.16% [{float(STATS_ROWS['RBF-SVM']['delta_bacc_nb_ci95_low'])*100:.2f}, {float(STATS_ROWS['RBF-SVM']['delta_bacc_nb_ci95_high'])*100:.2f}], t = {float(STATS_ROWS['RBF-SVM']['nb_t_stat_bacc']):.2f}, p = {float(STATS_ROWS['RBF-SVM']['nb_p_val_bacc']):.4f}; "
        f"MLP Δ = +9.99% [{float(STATS_ROWS['MLP']['delta_bacc_nb_ci95_low'])*100:.2f}, {float(STATS_ROWS['MLP']['delta_bacc_nb_ci95_high'])*100:.2f}], t = {float(STATS_ROWS['MLP']['nb_t_stat_bacc']):.2f}, p = {float(STATS_ROWS['MLP']['nb_p_val_bacc']):.4f}"
    )
    new_53 = old_53.replace(
        "paired Wilcoxon signed-rank p ≤ 1.19e-07; paired t-test p ≤ 4.74×10⁻⁷ across all models",
        nb_clause,
    )
    assert new_53 != old_53
    p_53.text = new_53
    log_change("Section 5.3 (P079)", old_53, p_53.text, "repo/stats_table.csv (delta_bacc_mean, delta_bacc_nb_ci95_low/high, nb_t_stat_bacc, nb_p_val_bacc)")

    # Table 3 caption & Table 3 rebuild (adding subject-level bootstrap 95% CIs from ABLATION.md & NB CIs/p)
    p_t3_cap = find_para("Table 3.")
    old_t3_cap = p_t3_cap.text
    p_t3_cap.text = ""
    r_t3l = p_t3_cap.add_run("Table 3.")
    r_t3l.bold = True
    p_t3l_body = (
        " Comparison of leaky segment-wise (L0) and leakage-free subject-wise (L2) performance across 25 cross-validation "
        "folds (5 repeats × 5 folds, N = 58 subjects, 3,448 epochs). L2 rows include pooled OOF point estimates and "
        "stratified subject-level bootstrap 95% CIs (2,000 resamples); Δ BAcc reports L0 − L2 with Nadeau–Bengio "
        "corrected 95% CIs and p-values (df = 24)."
    )
    p_t3_cap.add_run(p_t3l_body)
    log_change("Table 3 caption", old_t3_cap, p_t3_cap.text, "repo/stats_table.csv & repo/ABLATION.md (Original_L2)")

    t3 = doc.tables[2]
    old_t3_dump = [[c.text.strip() for c in r.cells] for r in t3.rows]
    # Rebuild t3 rows cleanly in place
    t3_headers = ["Model", "Split", "Bal. Acc. (%)\n[Subj Boot 95% CI]", "AUROC\n[Subj Boot 95% CI]", "Sens.", "Spec.", "Brier", "Δ BAcc\n[NB 95% CI, p]"]
    model_map_t3 = [
        ("Logistic Reg.", "Logistic Regression"),
        ("Random Forest", "Random Forest"),
        ("RBF-SVM", "RBF-SVM"),
        ("MLP", "MLP"),
    ]
    import pandas as pd
    df_rpf = pd.read_csv(REPO_DIR / "results_per_fold.csv")
    t3_new_rows = []
    for short_m, full_m in model_map_t3:
        d0 = df_rpf[(df_rpf["model"] == full_m) & (df_rpf["split"] == "L0")]
        d2 = df_rpf[(df_rpf["model"] == full_m) & (df_rpf["split"] == "L2")]
        ab_o = orig_ab[full_m]
        st_r = STATS_ROWS[full_m]
        t3_new_rows.append([
            short_m,
            "L0",
            f"{d0['bal_acc'].mean()*100:.2f} ± {d0['bal_acc'].std(ddof=1)*100:.2f}",
            f"{d0['auroc'].mean():.3f}",
            f"{d0['sensitivity'].mean()*100:.1f}",
            f"{d0['specificity'].mean()*100:.1f}",
            f"{d0['brier'].mean():.3f}",
            "—",
        ])
        t3_new_rows.append([
            short_m,
            "L2",
            f"{d2['bal_acc'].mean()*100:.2f} ± {d2['bal_acc'].std(ddof=1)*100:.2f}\n(OOF {ab_o['bacc_oof_ci']})",
            f"{d2['auroc'].mean():.3f}\n(OOF {ab_o['auroc_oof_ci']})",
            f"{d2['sensitivity'].mean()*100:.1f}",
            f"{d2['specificity'].mean()*100:.1f}",
            f"{d2['brier'].mean():.3f}",
            f"+{float(st_r['delta_bacc_mean'])*100:.2f}%\n[{float(st_r['delta_bacc_nb_ci95_low'])*100:.2f}, {float(st_r['delta_bacc_nb_ci95_high'])*100:.2f}]\n(p={float(st_r['nb_p_val_bacc']):.4f})",
        ])

    style_springer_table(
        t3,
        col_widths_dxa=[940, 540, 1410, 1140, 510, 510, 520, 1319],  # sum = 6889
        headers=t3_headers,
        rows=t3_new_rows,
        font_pt=7.5,
        group_bottom_rows={1, 3, 5},
        left_cols=(0,),
    )
    log_change("Table 3", str(old_t3_dump), str(t3_new_rows), "repo/results_per_fold.csv, repo/ABLATION.md (Original_L2), repo/stats_table.csv")

    # Replace Fig. 2 image with fig_a_paired_slope_l0_l2.png + caption from SUMMARY.md
    p_fig2_cap = find_para("Fig. 2.")
    idx_f2c = [i for i, p in enumerate(doc.paragraphs) if p._p is p_fig2_cap._p][0]
    p_fig2_img = doc.paragraphs[idx_f2c - 1]
    assert p_fig2_img.style.name == "image"
    p_fig2_img.text = ""
    p_fig2_img.paragraph_format.keep_with_next = True
    p_fig2_img.add_run().add_picture(str(REPO_DIR / "figures" / "fig_a_paired_slope_l0_l2.png"), width=Cm(11.8))

    old_f2c = p_fig2_cap.text
    p_fig2_cap.text = ""
    r_f2l = p_fig2_cap.add_run("Fig. 2.")
    r_f2l.bold = True
    p_fig2_cap.add_run(
        " Evaluating across unseen participants (L2) instead of pooled epochs (L0) drops balanced accuracy by "
        "9.5–11.2 percentage points and exposes wide subject-to-subject variance across all four classifiers "
        "(N = 58 subjects; 25 matched splits; Nadeau–Bengio p = 0.0040–0.0183)."
    )
    log_change("Fig. 2 image & caption", old_f2c, p_fig2_cap.text, "repo/figures/fig_a_paired_slope_l0_l2.png; repo/SUMMARY.md; repo/stats_table.csv")

    # Add [AUTHORS TO WRITE] note after Fig. 2 caption (for Item 2 CI width & Item 10 LR/RF matching MLP)
    p_54_head = find_para("Biomarker Stability and Sanity Checks")
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Note that the subject-level bootstrap 95% CIs (width ~11–13 pp) are substantially wider than fold-to-fold SDs suggest because N = 58 subjects, and comment briefly on why Logistic Regression (84.97%) and Random Forest (87.18%) perform within ~3 pp of MLP (87.98%) under L2.]",
        "End of Section 5.3 (after Fig. 2 caption)",
        insert_before_para=p_54_head,
        style="Normal",
    )
    log_change("Section 5.3 (note after Fig. 2)", "(none)", PLACEHOLDERS[-1]["text"], "Item 2 (CI width on N=58) & Item 10 (LR/RF vs MLP)")

    # =========================================================================
    # ITEM 3 & ITEM 4: Section 5.4, Table 4, Fig. 3 (and Fig. 4)
    # =========================================================================
    p_54_1 = find_para("We next applied the Section 4.3")
    old_54_1 = p_54_1.text
    p_54_1.text = (
        "We next applied the Section 4.3 biomarker-stability protocol across the 25 subject-wise (L2) folds to all four "
        "classifiers (Logistic Regression, Random Forest, RBF-SVM, and MLP), computing held-out permutation importance "
        "(5 repeats) on every test fold (300 pairwise fold comparisons). As summarised in Table 4 and Fig. 3, under the "
        "100-permutation subject-level null (run on Repeat 1, 5-fold L2; p = 0.0099 is the minimum possible p-value with "
        "100 permutations), all four models collapsed to chance: Logistic Regression "
        f"{perm5a['Logistic Regression']['mean']*100:.2f} ± {perm5a['Logistic Regression']['sd']*100:.2f}%, "
        f"Random Forest {perm5a['Random Forest']['mean']*100:.2f} ± {perm5a['Random Forest']['sd']*100:.2f}%, "
        f"RBF-SVM {perm5a['RBF-SVM']['mean']*100:.2f} ± {perm5a['RBF-SVM']['sd']*100:.2f}%, and "
        f"MLP {perm5a['MLP']['mean']*100:.2f} ± {perm5a['MLP']['sd']*100:.2f}% (all p = 0.0099)."
    )
    log_change("Section 5.4 (first paragraph)", old_54_1, p_54_1.text, "repo/sanity_checks.json (task_5a_perm_null, task_5c_stability_all_models)")

    p_54_2 = find_para("However, fold-to-fold attribution consistency")
    old_54_2 = p_54_2.text
    s5c = SANITY["task_5c_stability_all_models"]
    p_54_2.text = (
        "However, fold-to-fold attribution consistency across unseen subjects was modest across all four models (Table 4, "
        "Fig. 3): pairwise Top-10 Jaccard overlap was "
        f"{s5c['Logistic Regression']['real_top10_jaccard']['mean']:.3f} ± {s5c['Logistic Regression']['real_top10_jaccard']['sd']:.3f} "
        f"(95% CI [{s5c['Logistic Regression']['real_top10_jaccard']['ci95_low']:.3f}, {s5c['Logistic Regression']['real_top10_jaccard']['ci95_high']:.3f}]) for Logistic Regression, "
        f"{s5c['Random Forest']['real_top10_jaccard']['mean']:.3f} ± {s5c['Random Forest']['real_top10_jaccard']['sd']:.3f} "
        f"([{s5c['Random Forest']['real_top10_jaccard']['ci95_low']:.3f}, {s5c['Random Forest']['real_top10_jaccard']['ci95_high']:.3f}]) for Random Forest, "
        f"{s5c['RBF-SVM']['real_top10_jaccard']['mean']:.3f} ± {s5c['RBF-SVM']['real_top10_jaccard']['sd']:.3f} "
        f"([{s5c['RBF-SVM']['real_top10_jaccard']['ci95_low']:.3f}, {s5c['RBF-SVM']['real_top10_jaccard']['ci95_high']:.3f}]) for RBF-SVM, and "
        f"{s5c['MLP']['real_top10_jaccard']['mean']:.3f} ± {s5c['MLP']['real_top10_jaccard']['sd']:.3f} "
        f"([{s5c['MLP']['real_top10_jaccard']['ci95_low']:.3f}, {s5c['MLP']['real_top10_jaccard']['ci95_high']:.3f}]) for MLP, "
        "exceeding the label-permuted baselines (0.083–0.107) while remaining well below universal fold consensus. "
        "Full-vector Spearman ρ showed the same pattern (0.161–0.281 real vs. 0.074–0.134 permuted). "
        "Across models, fronto-temporal slow-wave (F7 Delta, T6 Delta), posterior/central Alpha (Cz Alpha, O2 Alpha, T6 Alpha), "
        "and parieto-occipital Gamma (O1 Gamma, Pz Gamma) features recurred most frequently (Fig. 4), with no single feature exceeding 80% Top-10 consensus."
    )
    log_change("Section 5.4 (second paragraph)", old_54_2, p_54_2.text, "repo/sanity_checks.json (task_5c_stability_all_models)")

    # Table 4 caption & Table 4 rebuild (ALL FOUR models)
    p_t4_cap = find_para("Table 4.")
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Discuss what low fold-level Top-10 Jaccard (~0.17 for MLP; 0.16–0.21 across models) implies for single SHAP, LIME, or Grad-CAM attribution maps—single-split or single-seed saliency maps are fragile and unstable across cohorts/folds, so individual topographic maps must not be presented as reliable biomarkers.]",
        "Section 5.4 (after second paragraph, before Table 4)",
        insert_before_para=p_t4_cap,
        style="Normal",
    )
    log_change("Section 5.4 (SHAP/Grad-CAM implication placeholder)", "(none)", PLACEHOLDERS[-1]["text"], "Item 4 (rev2: Jaccard ~0.17 implication for single saliency maps)")
    old_t4_cap = p_t4_cap.text
    p_t4_cap.text = ""
    r_t4l = p_t4_cap.add_run("Table 4.")
    r_t4l.bold = True
    p_t4_cap.add_run(
        " Biomarker-stability metrics across 25 L2 folds (300 pairwise comparisons) using held-out permutation importance "
        "(5 repeats) for all four classifiers, with label-permuted baselines, 95% CIs, and 100-permutation subject-level "
        "L2 nulls (Repeat 1, 5-fold L2; p = 0.0099 is the minimum possible with 100 permutations)."
    )
    log_change("Table 4 caption", old_t4_cap, p_t4_cap.text, "repo/sanity_checks.json")

    t4 = doc.tables[3]
    old_t4_dump = [[c.text.strip() for c in r.cells] for r in t4.rows]
    # Add 5th column to existing 4-col Table 4
    t4.add_column(Cm(2.2))
    t4_headers = ["Metric / Check", "Logistic Reg.", "Random Forest", "RBF-SVM", "MLP"]
    m_order = ["Logistic Regression", "Random Forest", "RBF-SVM", "MLP"]

    def fmt_ci(d):
        return f"{d['mean']:.3f} ± {d['sd']:.3f}\n[{d['ci95_low']:.3f}, {d['ci95_high']:.3f}]"

    def top3_str(m):
        top3 = s5c[m]["feature_frequencies"][:3]
        return ", ".join(f"{x['feature'].replace('_', ' ')} ({x['selection_pct']:.0f}%)" for x in top3)

    t4_new_rows = [
        ["Real Top-10 Jaccard\n(mean ± SD [95% CI])"] + [fmt_ci(s5c[m]["real_top10_jaccard"]) for m in m_order],
        ["Permuted Top-10 Jaccard\n(mean ± SD [95% CI])"] + [fmt_ci(s5c[m]["perm_top10_jaccard"]) for m in m_order],
        ["Real Spearman ρ\n(mean ± SD [95% CI])"] + [fmt_ci(s5c[m]["real_spearman_rho"]) for m in m_order],
        ["Permuted Spearman ρ\n(mean ± SD [95% CI])"] + [fmt_ci(s5c[m]["perm_spearman_rho"]) for m in m_order],
        ["100-Perm L2 Null BAcc (%)\n(Rep. 1, p=0.0099)"] + [f"{perm5a[m]['mean']*100:.2f} ± {perm5a[m]['sd']*100:.2f}" for m in m_order],
        ["Top-3 Selected Features\n(% of 25 folds)"] + [top3_str(m) for m in m_order],
    ]
    # Remove extra row (Table 4 previously had 8 rows = header + 7; now header + 6)
    while len(t4.rows) > 1 + len(t4_new_rows):
        tr = t4.rows[-1]._tr
        tr.getparent().remove(tr)

    style_springer_table(
        t4,
        col_widths_dxa=[1689, 1300, 1300, 1300, 1300],  # sum = 6889
        headers=t4_headers,
        rows=t4_new_rows,
        font_pt=7.5,
        left_cols=(0,),
    )
    log_change("Table 4", str(old_t4_dump), str(t4_new_rows), "repo/sanity_checks.json (task_5a_perm_null, task_5c_stability_all_models)")

    # Replace Fig. 3 image with fig_b_stability_all_models.png + caption from SUMMARY.md
    p_fig3_cap = find_para("Fig. 3.")
    idx_f3c = [i for i, p in enumerate(doc.paragraphs) if p._p is p_fig3_cap._p][0]
    p_fig3_img = doc.paragraphs[idx_f3c - 1]
    assert p_fig3_img.style.name == "image"
    p_fig3_img.text = ""
    p_fig3_img.paragraph_format.keep_with_next = True
    p_fig3_img.add_run().add_picture(str(REPO_DIR / "figures" / "fig_b_stability_all_models.png"), width=Cm(11.8))

    old_f3c = p_fig3_cap.text
    p_fig3_cap.text = ""
    r_f3l = p_fig3_cap.add_run("Fig. 3.")
    r_f3l.bold = True
    p_fig3_cap.add_run(
        " Across all four classifiers under subject-wise L2 validation, held-out permutation feature rankings beat "
        "label-permuted baselines yet remain modestly consistent across folds (Top-10 Jaccard 0.16–0.21; Spearman ρ 0.16–0.28)."
    )
    log_change("Fig. 3 image & caption", old_f3c, p_fig3_cap.text, "repo/figures/fig_b_stability_all_models.png; repo/SUMMARY.md")

    # Add Fig. 4 (fig_c_feature_selection_frequency.png) right before Section 5.5
    p_takeaways_head = find_para("Key Empirical Takeaways")
    p_fig4_img = p_takeaways_head.insert_paragraph_before("", style="image")
    p_fig4_img.paragraph_format.keep_with_next = True
    p_fig4_img.add_run().add_picture(str(REPO_DIR / "figures" / "fig_c_feature_selection_frequency.png"), width=Cm(11.6))
    add_caption(
        p_takeaways_head,
        "figurecaption",
        "Fig. 4.",
        "Fronto-temporal slow-wave and posterior/prefrontal alpha-gamma features recur most often across folds, though "
        "no single EEG feature exceeds 80% Top-10 consensus in any classifier.",
    )
    log_change("Fig. 4 image & caption (added in Section 5.4)", "(none)", "Fig. 4 + fig_c_feature_selection_frequency.png", "repo/figures/fig_c_feature_selection_frequency.png; repo/SUMMARY.md")

    # =========================================================================
    # ITEM 5: New subsection "Recording-quality confound and ablations" (before Key Empirical Takeaways)
    # =========================================================================
    p_takeaways_head.insert_paragraph_before("Recording-quality confound and ablations", style="heading2")
    gt = SANITY["task_5b_confound_group_tests"]
    cm = SANITY["task_5b_confound_models"]

    p_takeaways_head.insert_paragraph_before(
        "To assess whether recording-protocol or signal-quality differences co-vary with diagnosis, we compared recording "
        "duration (duration_s), rejected epoch count (n_rejected_epochs), and clean epoch count (n_clean_epochs) between "
        "MDD (N = 30) and HC (N = 28) subjects (Table 5a), and evaluated a metadata-only L2 baseline using solely these three "
        "variables (Table 5b). We then ran four deterministic L2 ablations over the same saved subject-wise L2 splits in the "
        "code repository (Table 6): (1) removing all 19 Gamma (30–45 Hz) and 3 FAA features (76 features); (2) appending the 3 "
        "metadata variables to the 98 EEG features (101 features); (3) residualising the 98 EEG features on the 3 metadata variables "
        "via ordinary least squares fitted strictly on training subjects inside each fold; and (4) evaluating a "
        "metadata-matched subset.",
        style="p1a",
    )

    # Table 5a: Confound tests (duration_s, n_rejected_epochs, n_clean_epochs)
    add_caption(
        p_takeaways_head,
        "tablecaption",
        "Table 5a.",
        "Recording-quality metadata comparisons between MDD (N = 30) and HC (N = 28) cohorts.",
    )
    t5a_headers = ["Variable", "MDD (N=30) Mean ± SD", "HC (N=28) Mean ± SD", "Welch p", "MW-U p"]
    t5a_rows = [
        [
            "duration_s (s)",
            f"{gt['duration_s']['mdd_mean']:.2f} ± {gt['duration_s']['mdd_sd']:.2f}",
            f"{gt['duration_s']['hc_mean']:.2f} ± {gt['duration_s']['hc_sd']:.2f}",
            f"{gt['duration_s']['welch_p']:.4f}",
            f"{gt['duration_s']['mannwhitney_p']:.4f}",
        ],
        [
            "n_rejected_epochs",
            f"{gt['n_rejected_epochs']['mdd_mean']:.2f} ± {gt['n_rejected_epochs']['mdd_sd']:.2f}",
            f"{gt['n_rejected_epochs']['hc_mean']:.2f} ± {gt['n_rejected_epochs']['hc_sd']:.2f}",
            f"{gt['n_rejected_epochs']['welch_p']:.4f}",
            f"{gt['n_rejected_epochs']['mannwhitney_p']:.4f}",
        ],
        [
            "n_clean_epochs",
            f"{gt['n_clean_epochs']['mdd_mean']:.2f} ± {gt['n_clean_epochs']['mdd_sd']:.2f}",
            f"{gt['n_clean_epochs']['hc_mean']:.2f} ± {gt['n_clean_epochs']['hc_sd']:.2f}",
            f"{gt['n_clean_epochs']['welch_p']:.4f}",
            f"{gt['n_clean_epochs']['mannwhitney_p']:.4f}",
        ],
    ]
    t5a = doc.add_table(rows=1 + len(t5a_rows), cols=len(t5a_headers))
    style_springer_table(
        t5a,
        col_widths_dxa=[1800, 1745, 1744, 800, 800],  # sum = 6889
        headers=t5a_headers,
        rows=t5a_rows,
        font_pt=8.0,
        left_cols=(0,),
    )
    p_takeaways_head._p.addprevious(t5a._tbl)

    # Table 5b: Metadata-only L2 baseline
    add_caption(
        p_takeaways_head,
        "tablecaption",
        "Table 5b.",
        "Subject-wise L2 baseline classification using solely recording-quality metadata (duration_s, n_rejected_epochs, n_clean_epochs).",
    )
    t5b_headers = ["Model", "L2 BAcc Mean ± SD (%)", "L2 AUROC Mean ± SD"]
    t5b_rows = [
        [
            "Logistic Reg.",
            f"{cm['Logistic Regression']['balanced_accuracy']['mean']*100:.2f} ± {cm['Logistic Regression']['balanced_accuracy']['sd']*100:.2f}%",
            f"{cm['Logistic Regression']['auroc']['mean']:.3f} ± {cm['Logistic Regression']['auroc']['sd']:.3f}",
        ],
        [
            "Random Forest",
            f"{cm['Random Forest']['balanced_accuracy']['mean']*100:.2f} ± {cm['Random Forest']['balanced_accuracy']['sd']*100:.2f}%",
            f"{cm['Random Forest']['auroc']['mean']:.3f} ± {cm['Random Forest']['auroc']['sd']:.3f}",
        ],
        [
            "RBF-SVM",
            f"{cm['RBF-SVM']['balanced_accuracy']['mean']*100:.2f} ± {cm['RBF-SVM']['balanced_accuracy']['sd']*100:.2f}%",
            f"{cm['RBF-SVM']['auroc']['mean']:.3f} ± {cm['RBF-SVM']['auroc']['sd']:.3f}",
        ],
        [
            "MLP",
            f"{cm['MLP']['balanced_accuracy']['mean']*100:.2f} ± {cm['MLP']['balanced_accuracy']['sd']*100:.2f}%",
            f"{cm['MLP']['auroc']['mean']:.3f} ± {cm['MLP']['auroc']['sd']:.3f}",
        ],
    ]
    t5b = doc.add_table(rows=1 + len(t5b_rows), cols=len(t5b_headers))
    style_springer_table(
        t5b,
        col_widths_dxa=[2289, 2300, 2300],  # sum = 6889
        headers=t5b_headers,
        rows=t5b_rows,
        font_pt=8.0,
        left_cols=(0,),
    )
    p_takeaways_head._p.addprevious(t5b._tbl)

    # Table 6: One ablation table from the code repository
    add_caption(
        p_takeaways_head,
        "tablecaption",
        "Table 6.",
        "L2 ablation results across all four classifiers (5 repeats × 5 folds; subject-level bootstrap 95% CIs from 2,000 "
        "resamples), from the code repository.",
    )
    t6_headers = ["Condition", "Model", "BAcc Fold Mean ± SD (%)", "L2 BAcc OOF [Boot 95% CI]", "AUROC Fold Mean ± SD", "L2 AUROC OOF [Boot 95% CI]"]
    short_cond = {
        "Original L2 (98 EEG features, N=58: 30 MDD / 28 HC)": "Original (98, N=58)",
        "1. No Gamma & No FAA (76 EEG features, N=58)": "No-Gamma/No-FAA (76)",
        "2. EEG + 3 Metadata Features (101 features, N=58)": "+Metadata (101)",
        "3. EEG Residualised on Metadata (train-only OLS, 98 features, N=58)": "Residualised (98)",
        "4. Metadata-Matched Subset (N=51: 27 MDD / 24 HC, 3,060 epochs)": "Matched (N=51: 27/24)",
    }
    t6_rows = [
        [
            short_cond.get(r["condition"], r["condition"]),
            r["model"].replace("Logistic Regression", "Logistic Reg."),
            r["bacc_fold"],
            r["bacc_oof_ci"],
            r["auroc_fold"],
            r["auroc_oof_ci"],
        ]
        for r in ab_rows
    ]
    t6 = doc.add_table(rows=1 + len(t6_rows), cols=len(t6_headers))
    style_springer_table(
        t6,
        col_widths_dxa=[1320, 860, 1080, 1349, 1020, 1260],  # sum = 6889
        headers=t6_headers,
        rows=t6_rows,
        font_pt=7.2,
        group_bottom_rows={3, 7, 11, 15},
        left_cols=(0, 1),
    )
    p_takeaways_head._p.addprevious(t6._tbl)

    # Items 5(d) and 5(e) factual statements + [AUTHORS TO WRITE] interpretation placeholder
    p_takeaways_head.insert_paragraph_before(
        "Matching rule and residual imbalance (Ablation 4): keeping subjects in the intersecting MDD/HC range "
        "(292.0 ≤ duration_s ≤ 303.0 and 60 ≤ n_clean_epochs ≤ 75) retains N = 51 subjects (27 MDD, 24 HC; 3,060 epochs), "
        "within which Mann–Whitney U tests still show residual imbalance for duration_s (Welch p = 0.1474, MW-U p = 0.0161), "
        "n_rejected_epochs (Welch p = 0.0577, MW-U p = 0.0278), and n_clean_epochs (Welch p = 0.0369, MW-U p = 0.0146).",
        style="p1a",
    )
    p_takeaways_head.insert_paragraph_before(
        "Within-class check (24 Spearman tests): for the original L2 models, none of the 24 within-class Spearman correlations between "
        "each subject's mean out-of-fold predicted probability and metadata reached significance within MDD (N = 30) or HC "
        "(N = 28; |ρ| ≤ 0.262, smallest p = 0.178), whereas under train-only OLS residualisation RBF-SVM within MDD "
        "correlated with n_clean_epochs (ρ = +0.393, smallest p = 0.032; all other 23 tests p ≥ 0.065).",
        style="Normal",
    )
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Interpret the confound and ablation results, covering: (1) Gamma (30–45 Hz) may carry myogenic/EMG signal so top Gamma features are not called biomarkers; (2) residualisation (76.41–79.81% BAcc) is a conservative lower bound; (3) the matched subset (N = 51, 83.16–85.73% BAcc) is post-hoc and retains residual imbalance; (4) the within-class check has ~30 subjects per group (low statistical power) and does not prove the models ignore recording quality; (5) report the full ablation range (~76–88% BAcc), not only the headline 85–88%.]",
        "Section 5.5 (Recording-quality confound and ablations interpretation)",
        insert_before_para=p_takeaways_head,
        style="Normal",
    )
    log_change(
        "New Section 5.5 (Recording-quality confound and ablations)",
        "(none)",
        "Added Tables 5a & 5b (confound tests + metadata-only baseline), Table 6 (ablations 1–4 from the code repository), matching rule & residual p-values, within-class Spearman summary, and [AUTHORS TO WRITE] placeholder",
        "repo/sanity_checks.json & repo/ABLATION.md",
    )

    # =========================================================================
    # ITEM 10 & rev2 Item 4: Section 6 shorten placeholder, Section 7 limitations & scope, Ethics/Data/Code
    # =========================================================================
    p_sec7 = find_para("Discussion and Limitations")
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Shorten Section 6 (Multimodal and Transdiagnostic Settings) by ~30–40% for camera-ready page budget while preserving citations [16] and [26].]",
        "End of Section 6 (before Section 7)",
        insert_before_para=p_sec7,
        style="Normal",
    )
    log_change("Section 6", "(existing text preserved)", PLACEHOLDERS[-1]["text"], "Item 10 (shorten Section 6 placeholder)")

    p_eth = find_para("Ethics statement.")
    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: Expand Section 7 Limitations to explicitly cover N = 58 small sample size, single recording site, external L3 validation as future work, and fairness/demographic-subgroup reporting gaps in the Mumtaz cohort.]",
        "Section 7 Limitations (before Ethics statement)",
        insert_before_para=p_eth,
        style="Normal",
    )
    log_change("Section 7 Limitations", "(existing text preserved)", PLACEHOLDERS[-1]["text"], "Item 10 (expanded limitations placeholder)")

    add_highlighted_placeholder(
        None,
        "[AUTHORS TO WRITE: In Section 7, explicitly bound the empirical scope (one resting-state eyes-closed MDD dataset and handcrafted spectral/asymmetry features only—no end-to-end deep networks, task EEG, or clinical-severity endpoints tested) and revisit all five Introduction contributions to state which were empirically demonstrated at L2 vs. conceptual/future work.]",
        "Section 7 Empirical scope & five-contributions revisit (before Ethics statement)",
        insert_before_para=p_eth,
        style="Normal",
    )
    log_change("Section 7 Empirical scope & contributions", "(existing text preserved)", PLACEHOLDERS[-1]["text"], "Item 4 (rev2: empirical scope & 5-contributions revisit placeholder)")

    # ITEM 7: Ethics, data & code availability statement
    old_eth = p_eth.text
    p_eth.text = ""
    r_eb = p_eth.add_run("Ethics, data and code availability statement.")
    r_eb.bold = True
    p_eth.add_run(
        " This study combines a methodological review with a secondary empirical analysis of a publicly available "
        "de-identified dataset on Figshare (article 4244171) [27]; the Figshare API lists no explicit license; raw data "
        "are not redistributed. Six of the 64 listed Eyes-Closed EDF files (H S12, H S18, MDD S4, MDD S8, MDD S12, and "
        "MDD S16) return HTTP 404 from Figshare storage and were excluded, leaving 58 verified subjects. No new human "
        "participants were recruited and no new data were collected. Analysis code, fold indices, and logs are available at "
        "[PLACEHOLDER GITHUB URL / ZENODO DOI]."
    )
    log_change("Ethics/data/code statement (P098)", old_eth, p_eth.text, "Item 7; repo/README.md; repo/logs/download_log.json")

    doc.save(str(TARGET_DOCX))
    print(f"Saved updated camera-ready docx -> {TARGET_DOCX}")

    # Write CHANGELOG.md
    cl_lines = [
        "# Camera-Ready Edit Changelog (`CHANGELOG.md`)",
        "",
        "| # | Location | OLD Text (truncated if long) | NEW Text (truncated if long) | Source File & Field |",
        "| :---: | :--- | :--- | :--- | :--- |",
    ]
    for idx, ch in enumerate(CHANGELOG, start=1):
        old_s = ch["old"].replace("\n", " ").replace("|", "/")
        new_s = ch["new"].replace("\n", " ").replace("|", "/")
        if len(old_s) > 160:
            old_s = old_s[:157] + "..."
        if len(new_s) > 160:
            new_s = new_s[:157] + "..."
        cl_lines.append(f"| {idx} | {ch['location']} | {old_s} | {new_s} | {ch['source']} |")

    cl_lines.extend(["", "## Yellow-Highlighted `[AUTHORS TO WRITE]` Placeholders", ""])
    for idx, ph in enumerate(PLACEHOLDERS, start=1):
        cl_lines.append(f"{idx}. **{ph['location']}:** `{ph['text']}`")

    (ROOT / "CHANGELOG.md").write_text("\n".join(cl_lines) + "\n", encoding="utf-8")

    # Write RESPONSE_TO_REVIEWERS.md
    rtr_lines = [
        "# Response to Reviewers (`RESPONSE_TO_REVIEWERS.md`)",
        "",
        "| Reviewer / Camera-Ready Item | Status | Where Addressed in `Gaonkar_BeyondPatientVsControl_AIMH_Final.docx` |",
        "| :--- | :---: | :--- |",
        "| Replace naive Wilcoxon / paired t-tests with Nadeau–Bengio CIs and p-values; remove Hedges g_z | Done | Abstract, Sec 5.3, Table 3 & caption, Fig. 2 caption |",
        "| Add subject-level bootstrap 95% CIs for L2 BAcc & AUROC (all 4 models) + CI-width note | Done + AUTHORS TO WRITE | Table 3 (`L2` rows); `[AUTHORS TO WRITE]` note after Fig. 2 |",
        "| Replace single-perm 42.8% null with 100-permutation subject-level null + Repeat-1 / p=0.0099 note | Done | Abstract, Sec 5.4, Table 4 & caption |",
        "| Report biomarker stability for all 4 models with permuted baselines and 95% CIs | Done | Sec 5.4, Table 4, Fig. 3, Fig. 4 |",
        "| Split recording-quality confound analysis & metadata baseline into Table 5a and Table 5b; keep Table 6 ablations & update cross-refs | Done + AUTHORS TO WRITE | Sec 5.5 (`Tables 5a and 5b`, `Table 6`); `[AUTHORS TO WRITE]` interpretation placeholder |",
        "| Add verified scaling, filtering, rejection, and deterministic 60-epoch cap statement | Done | Sec 5.2 (reproducibility audit statement referencing the code repository) |",
        "| Remove internal file names (`AUDIT.md`, `ABLATION.md`, `Original_L2`, `fold_indices.json`) from paper text | Done | Sec 5.2 & Sec 5.5 (`the code repository`, `the original L2 models`, `saved subject-wise L2 splits`) |",
        "| Update Ethics/data statement (no explicit Figshare API license, 6 HTTP 404 files, raw data not redistributed, code URL placeholder) | Done | Ethics, data and code availability statement (end of Sec 7) |",
        f"| Update Abstract numbers, stay < 2,000 chars, add confound clause + validation level (L2) + concision placeholder | Done + AUTHORS TO WRITE | Abstract (`{len(new_abs_no_label):,}` chars without / `{len(new_abs_full):,}` chars with `Abstract. `; `[AUTHORS TO WRITE]` placeholder at end) |",
        "| Review/refine keywords for camera-ready indexing | AUTHORS TO WRITE | Placeholder appended to Keywords (`P005`) |",
        "| Qualify the `[3–5]` high-accuracy claim in Introduction (split unit / evaluation level) | AUTHORS TO WRITE | Placeholder appended to `[3–5]` sentence in Introduction (`P007`) |",
        "| Add citation supporting lack of routine clinical translation in Introduction | AUTHORS TO WRITE | Placeholder inserted after `routine care.` in Introduction (`P008`) |",
        "| Replace Fig. 2 & Fig. 3 with paired slope & 4-model stability figures (+ feature frequency Fig. 4) with takeaway captions | Done | Sec 5.3 (Fig. 2), Sec 5.4 (Figs. 3 & 4) |",
        "| Explain how leakage-inflated models can amplify demographic bias in Sec 3.7 | AUTHORS TO WRITE | Placeholder appended to Section 3.7 (`Fairness, privacy and ethics`) |",
        "| Failure-mode summary at end of Sec 3 | AUTHORS TO WRITE | Placeholder inserted at end of Sec 3 (before Sec 4 heading) |",
        "| Move Section 4 linking transition placeholder from Introduction contributions list to start of Section 4 | Done + AUTHORS TO WRITE | Placeholder moved to start of Section 4 (between Sec 4 heading and Sec 4.1) |",
        "| Add 'Defensible claim' column to Table 1 | Structure Done + AUTHORS TO WRITE | 4th column added to Table 1 with `[AUTHORS TO WRITE]` placeholders for L0–L4 |",
        "| Add checklist items for statistical reporting, multiple sessions, confound-only baseline | Structure Done + AUTHORS TO WRITE | Rows 13–15 added to Table 2 with `[AUTHORS TO WRITE]` placeholders + Table 2 caption placeholder |",
        "| Clarify what 'passing' means in Sec 4.3 (pre-registered thresholds; label check necessary but not sufficient) | AUTHORS TO WRITE | Placeholder inserted at end of Sec 4.3 (before Sec 5 heading) |",
        "| Explain LR & RF nearly matching MLP under L2 | AUTHORS TO WRITE | Placeholder inserted after Fig. 2 in Sec 5.3 |",
        "| Discuss what Top-10 Jaccard ~0.17 implies for single SHAP / LIME / Grad-CAM maps in Sec 5.4 | AUTHORS TO WRITE | Placeholder inserted after Sec 5.4 text (before Table 4) |",
        "| Expand Limitations (N=58, single site, L3 future work, fairness/demographics) | AUTHORS TO WRITE | Placeholder inserted in Sec 7 Limitations (before Ethics statement) |",
        "| Bound empirical scope (one resting-state MDD dataset, spectral features only) & revisit all 5 Introduction contributions in Sec 7 | AUTHORS TO WRITE | Second placeholder inserted in Sec 7 Limitations (before Ethics statement) |",
        "| One-sentence takeaway captions | Done + AUTHORS TO WRITE | Applied to Figs. 2–4; placeholder added on Fig. 1 caption |",
        "| Consistent 'subject-wise' terminology | Done | Sec 3.3 (`participant-independent designs` -> `subject-wise designs`) & Sec 3.4 (`subject-grouped` -> `subject-wise`) |",
        "| Shorten Section 6 | AUTHORS TO WRITE | Placeholder inserted at end of Sec 6 (before Sec 7) |",
    ]
    (ROOT / "RESPONSE_TO_REVIEWERS.md").write_text("\n".join(rtr_lines) + "\n", encoding="utf-8")
    print(f"Wrote CHANGELOG.md ({len(CHANGELOG)} edits, {len(PLACEHOLDERS)} placeholders) and RESPONSE_TO_REVIEWERS.md")


if __name__ == "__main__":
    main()
