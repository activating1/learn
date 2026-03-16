import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from pypdf import PdfReader, PdfWriter

BLANK_FORM = "/Users/nikhilgupta/Library/Application Support/Cursor/User/workspaceStorage/f549fdbbb1195de18bc7b2aed5d285ae/pdfs/4d064126-a3c4-4fbc-b5f6-165429cea978/Claim form Mediassist.pdf"
OUTPUT_PATH = "/Users/nikhilgupta/learn/filled_claim_form.pdf"

WIDTH, HEIGHT = A4  # 595.276 x 841.89

packet = io.BytesIO()
c = canvas.Canvas(packet, pagesize=A4)

FONT = "Helvetica"
BOX_SIZE = 8
TEXT_SIZE = 7
SPACING = 12.2


def draw_chars(text, start_x, y, spacing=SPACING, size=BOX_SIZE):
    c.setFont(FONT, size)
    for i, ch in enumerate(text):
        if ch != " ":
            c.drawString(start_x + i * spacing, y, ch)


def draw_text(text, x, y, size=TEXT_SIZE):
    c.setFont(FONT, size)
    c.drawString(x, y, text)


def draw_tick(x, y):
    c.setFont("ZapfDingbats", 8)
    c.drawString(x, y, "4")
    c.setFont(FONT, BOX_SIZE)


# All y-positions calibrated from the blank Mediassist form using coordinate grid overlay.
# Positions measured in reportlab coords (origin = bottom-left).

# =====================================================
# SECTION A - DETAILS OF PRIMARY INSURED
# =====================================================

# Policy No: boxes start at x≈65
draw_chars("100200090767/00/00", 64.9, 762)

# TPA ID: boxes start at x≈103
draw_chars("4078420296", 102.5, 750)

# Name: boxes start at x≈65
draw_chars("Nikhil Gupta", 64.9, 732)

# Address (free text)
draw_text("C-1006, Metro Life Maxima", 66.0, 720)

# City
draw_text("Pune", 79.1, 695)

# State
draw_text("Maharashtra", 325.6, 695)

# Pin Code
draw_text("411033", 90.6, 683)

# Phone (boxed)
draw_chars("9165286496", 208.9, 683, 12.1)

# Email (tighter spacing)
draw_chars("nikhil.gupta@clazar.io", 377.6, 683, 5.0, 6)

# =====================================================
# SECTION C - INSURED PERSON HOSPITALIZED
# =====================================================

# Patient Name
draw_chars("Nikhil Gupta", 64.9, 591)

# Gender: Male tick (checkbox is ~10pts before label)
draw_tick(80, 580)

# Age: 27 years
draw_chars("27", 210.4, 580, 12.1)
# Age: 03 months
draw_chars("03", 257.9, 580, 12.2)

# DOB: 21-11-1998
draw_chars("21", 329.6, 580, 12.2)
draw_chars("11", 364.5, 580, 12.2)
draw_chars("1998", 402.1, 580, 12.1)

# Relationship: Self tick
draw_tick(128, 570)

# Occupation: Service tick
draw_tick(78, 560)

# Patient Phone
draw_chars("9165286496", 208.9, 507, 12.1)

# Patient Email
draw_chars("nikhil.gupta@clazar.io", 377.6, 507, 5.0, 6)

# =====================================================
# SECTION D - DETAILS OF HOSPITALIZATION
# =====================================================

# Hospital Name: boxes start at x≈126 (one row below header)
draw_chars("ORTHOS ORTHOPAEDIC & SPINE CENTRE", 126.0, 476, 12.0)

# Room Category: Day care tick
draw_tick(145, 470)

# Hospitalization due to: Illness tick
draw_tick(145, 458)

# Date of disease first detected: 23-02-2026 (boxes at far right)
draw_chars("23", 475, 458, 13)
draw_chars("02", 510, 458, 13)
draw_chars("26", 540, 458, 13)

# Admission Date: DD-MM-YY
draw_chars("23", 90.4, 445, 12.2)
draw_chars("02", 126.0, 445, 12.2)
draw_chars("26", 163.5, 445, 12.2)

# Discharge Date: DD-MM-YY (same day visit)
draw_chars("23", 355.4, 445, 12.2)
draw_chars("02", 390.0, 445, 12.2)
draw_chars("26", 425.6, 445, 12.2)

# =====================================================
# SECTION E - DETAILS OF CLAIM
# =====================================================

# ii. Hospitalization expenses: Rs. 2600
# (Consultation ₹800 + X-ray ₹1200 + Physiotherapy ₹600)
draw_text("2600", 398, 388, 7)

# vi. Others (pharmacy/medicines): Rs. 1917
draw_text("1917", 398, 367, 7)

# Total treatment expenses: Rs. 4517
draw_text("4517", 398, 355, 8)

# =====================================================
# SECTION F - BILLS ENCLOSED
# =====================================================

# Row 1 - Hospital main Bill (y≈240)
# Date: DD MM YY format in date column boxes (x≈130)
draw_chars("23", 130, 240, 12)
draw_chars("02", 158, 240, 12)
draw_chars("26", 186, 240, 12)
# Amount
draw_text("2600", 505, 240)

# Row 4 - Pharmacy Bills (y≈205)
draw_chars("23", 130, 205, 12)
draw_chars("02", 158, 205, 12)
draw_chars("26", 186, 205, 12)
# Amount
draw_text("1917", 505, 205)

# =====================================================
# SECTION G - BANK ACCOUNT DETAILS
# =====================================================

# PAN: boxes start at x≈58
draw_chars("CLGPG8272H", 58, 112)

# Account Number: boxes start at x≈260
draw_chars("50100431474648", 260, 112)

# Bank Name: boxes start at x≈115
draw_chars("HDFC Bank", 115, 100)

# IFSC Code: boxes start at x≈345
draw_chars("HDFC0006991", 345, 90)

# =====================================================
# SECTION H - DECLARATION
# =====================================================

# Date: DD MM YYYY
draw_chars("25", 60, 38, 12)
draw_chars("02", 95, 38, 12)
draw_chars("2026", 130, 38, 12)

# Place
draw_text("Pune", 275, 38)

# =====================================================
# DONE - save overlay
# =====================================================
c.save()

# Merge overlay with blank form
packet.seek(0)
overlay_reader = PdfReader(packet)
form_reader = PdfReader(BLANK_FORM)
writer = PdfWriter()

# Page 1: merge with overlay
page1 = form_reader.pages[0]
page1.merge_page(overlay_reader.pages[0])
writer.add_page(page1)

# Pages 2-4: keep untouched
for i in range(1, len(form_reader.pages)):
    writer.add_page(form_reader.pages[i])

with open(OUTPUT_PATH, "wb") as f:
    writer.write(f)

print(f"Filled claim form saved to: {OUTPUT_PATH}")
