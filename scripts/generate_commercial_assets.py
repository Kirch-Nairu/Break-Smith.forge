#!/usr/bin/env python3
"""Deterministic generator for Kirion Break Smith commercial visual assets.

Produces:
- commercial/assets/break-smith-logo-512x512.png (512 x 512)
- commercial/assets/break-smith-cover-1920x1080.png (1920 x 1080)
- commercial/assets/break-smith-failure-discovery-1920x1080.png (1920 x 1080)
- commercial/assets/break-smith-evidence-reproduction-1920x1080.png (1920 x 1080)

Visual identity: obsidian terminal aesthetic, authentic ASCII-inspired typography,
brushed metallic borders, and restrained electric violet accents.
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = REPO_ROOT / "commercial" / "assets"

# Palette — Obsidian / Metallic Steel / Restrained Electric Violet
BG_OBSIDIAN = (8, 9, 14)
BG_PANEL = (14, 16, 24)
BG_PANEL_ALT = (18, 21, 31)
GRID_DOT = (24, 28, 42)
METAL_DARK = (46, 53, 70)
METAL_MID = (92, 102, 126)
METAL_BRIGHT = (186, 196, 216)
TEXT_PRIMARY = (238, 241, 248)
TEXT_MUTED = (146, 156, 178)
TEXT_DIM = (96, 106, 128)
VIOLET_DEEP = (91, 33, 182)
VIOLET_ACCENT = (139, 92, 246)
VIOLET_BRIGHT = (186, 156, 255)
CRIMSON_FAIL = (244, 63, 94)
EMERALD_PASS = (16, 185, 129)
AMBER_WARN = (245, 158, 11)
SLATE_NOTRUN = (148, 163, 184)


def load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/segoeuib.ttf"]
        if bold
        else ["C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def make_obsidian_canvas(width: int, height: int, glow_centers: list[tuple[int, int, int, int]]) -> Image.Image:
    base = Image.new("RGBA", (width, height), BG_OBSIDIAN + (255,))
    draw = ImageDraw.Draw(base)

    # Subtle obsidian technical dot matrix
    step = 28 if width > 800 else 18
    for y in range(step, height, step):
        for x in range(step, width, step):
            draw.rectangle((x, y, x + 1, y + 1), fill=GRID_DOT + (255,))

    # Restrained radial electric-violet ambient glow
    glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    for cx, cy, radius, alpha in glow_centers:
        gdraw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=VIOLET_DEEP + (alpha,))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=max(32, width // 18)))
    composed = Image.alpha_composite(base, glow_layer)

    # Subtle horizontal CRT/terminal scanlines (very restrained)
    scan = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scan)
    for y in range(0, height, 4):
        sdraw.line((0, y, width, y), fill=(0, 0, 0, 22))
    return Image.alpha_composite(composed, scan)


def draw_metallic_frame(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    *,
    fill: tuple[int, int, int] = BG_PANEL,
    accent_top: bool = False,
    chamfer: int = 12,
) -> None:
    x1, y1, x2, y2 = box
    poly = [
        (x1 + chamfer, y1),
        (x2 - chamfer, y1),
        (x2, y1 + chamfer),
        (x2, y2 - chamfer),
        (x2 - chamfer, y2),
        (x1 + chamfer, y2),
        (x1, y2 - chamfer),
        (x1, y1 + chamfer),
    ]
    draw.polygon(poly, fill=fill + (242,), outline=METAL_DARK + (255,))
    # Inner steel specular top & corner brackets
    draw.line((x1 + chamfer, y1 + 1, x2 - chamfer, y1 + 1), fill=METAL_MID + (220,), width=1)
    if accent_top:
        draw.line((x1 + chamfer + 6, y1 + 2, x1 + chamfer + 140, y1 + 2), fill=VIOLET_ACCENT + (255,), width=3)
    # Corner metallic ticks
    tick = 14
    draw.line((x1, y1 + chamfer, x1, y1 + chamfer + tick), fill=METAL_BRIGHT + (200,), width=2)
    draw.line((x2, y1 + chamfer, x2, y1 + chamfer + tick), fill=METAL_BRIGHT + (200,), width=2)
    draw.line((x1, y2 - chamfer - tick, x1, y2 - chamfer), fill=METAL_MID + (180,), width=2)
    draw.line((x2, y2 - chamfer - tick, x2, y2 - chamfer), fill=METAL_MID + (180,), width=2)


def draw_badge(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    color: tuple[int, int, int],
    font: ImageFont.FreeTypeFont,
    *,
    bg: tuple[int, int, int] = BG_PANEL_ALT,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad_x, pad_y = 14, 7
    box = (x, y, x + tw + pad_x * 2, y + th + pad_y * 2)
    draw.rectangle(box, fill=bg + (240,), outline=color + (220,), width=1)
    draw.text((x + pad_x, y + pad_y - 2), text, font=font, fill=color + (255,))
    return box[2]


def draw_header_bar(draw: ImageDraw.ImageDraw, width: int, title_right: str) -> None:
    f_mono_b = load_font(True, 18)
    f_mono = load_font(False, 17)
    draw.rectangle((0, 0, width, 54), fill=(11, 13, 20, 245))
    draw.line((0, 54, width, 54), fill=METAL_DARK + (255,), width=2)
    draw.line((0, 53, 360, 53), fill=VIOLET_ACCENT + (255,), width=2)
    draw.text((48, 17), "KIRION ENGINEERING ARSENAL  //  BREAK SMITH", font=f_mono_b, fill=METAL_BRIGHT + (255,))
    bbox = draw.textbbox((0, 0), title_right, font=f_mono)
    rw = bbox[2] - bbox[0]
    draw.text((width - rw - 48, 18), title_right, font=f_mono, fill=VIOLET_BRIGHT + (255,))


def draw_footer_bar(draw: ImageDraw.ImageDraw, width: int, height: int, left_text: str, right_text: str) -> None:
    f_mono = load_font(False, 16)
    y0 = height - 48
    draw.rectangle((0, y0, width, height), fill=(11, 13, 20, 245))
    draw.line((0, y0, width, y0), fill=METAL_DARK + (255,), width=2)
    draw.text((48, y0 + 15), left_text, font=f_mono, fill=TEXT_DIM + (255,))
    bbox = draw.textbbox((0, 0), right_text, font=f_mono)
    rw = bbox[2] - bbox[0]
    draw.text((width - rw - 48, y0 + 15), right_text, font=f_mono, fill=METAL_MID + (255,))


def generate_logo() -> Path:
    w, h = 512, 512
    img = make_obsidian_canvas(w, h, [(256, 215, 165, 95), (256, 256, 95, 65)])
    draw = ImageDraw.Draw(img)

    # Outer metallic octagonal emblem frame
    draw_metallic_frame(draw, (28, 28, 484, 484), fill=BG_PANEL, accent_top=True, chamfer=28)

    # Subtle inner hairline frame
    draw.rectangle((50, 50, 462, 462), outline=(34, 40, 56, 220), width=1)

    # Top brand micro-label
    f_micro = load_font(True, 17)
    top_lbl = "KIRION ARSENAL"
    tb = draw.textbbox((0, 0), top_lbl, font=f_micro)
    draw.text(((w - (tb[2] - tb[0])) // 2, 68), top_lbl, font=f_micro, fill=METAL_MID + (255,))

    # Central fractured obsidian diamond + metallic anvil-strike emblem
    cx, cy = 256, 218
    # Outer metallic diamond (split by an electric violet fault line)
    left_poly = [(cx - 8, cy - 92), (cx - 102, cy), (cx - 8, cy + 92), (cx - 26, cy + 12), (cx - 2, cy - 12)]
    right_poly = [(cx + 8, cy - 92), (cx + 102, cy), (cx + 8, cy + 92), (cx + 2, cy + 12), (cx + 26, cy - 12)]
    draw.polygon(left_poly, fill=(22, 26, 39, 255), outline=METAL_BRIGHT + (255,))
    draw.polygon(right_poly, fill=(18, 21, 33, 255), outline=METAL_MID + (255,))

    # Electric violet precision fracture bolt down the center
    bolt = [(cx + 2, cy - 98), (cx - 18, cy - 16), (cx + 14, cy + 4), (cx - 6, cy + 98)]
    draw.line(bolt, fill=VIOLET_ACCENT + (255,), width=7, joint="curve")
    draw.line(bolt, fill=VIOLET_BRIGHT + (255,), width=2, joint="curve")

    # ASCII terminal bracket accents flanking the emblem
    f_ascii = load_font(True, 40)
    draw.text((82, cy - 26), "[>", font=f_ascii, fill=METAL_MID + (220,))
    draw.text((386, cy - 26), "<]", font=f_ascii, fill=METAL_MID + (220,))

    # Product wordmark
    f_title = load_font(True, 44)
    title = "BREAK SMITH"
    tt = draw.textbbox((0, 0), title, font=f_title)
    draw.text(((w - (tt[2] - tt[0])) // 2, 344), title, font=f_title, fill=TEXT_PRIMARY + (255,))

    # Divider bar with violet center spark
    draw.line((96, 406, 416, 406), fill=METAL_DARK + (255,), width=2)
    draw.line((206, 406, 306, 406), fill=VIOLET_ACCENT + (255,), width=3)

    f_sub = load_font(False, 16)
    sub = "FORGE // BREAK // VERIFY"
    sb = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text(((w - (sb[2] - sb[0])) // 2, 422), sub, font=f_sub, fill=VIOLET_BRIGHT + (255,))

    out = ASSETS_DIR / "break-smith-logo-512x512.png"
    img.convert("RGB").save(out, "PNG")
    return out


def generate_cover() -> Path:
    w, h = 1920, 1080
    img = make_obsidian_canvas(w, h, [(460, 420, 380, 75), (1440, 560, 420, 85)])
    draw = ImageDraw.Draw(img)
    draw_header_bar(draw, w, "STANDALONE AGENT SKILL  ::  v1.0.0-RC.1")

    # Left hero zone: authentic ASCII-block header + positioning
    f_kicker = load_font(True, 20)
    draw.text((76, 128), ">_ ADVERSARIAL TESTING & FAILURE DISCOVERY", font=f_kicker, fill=VIOLET_BRIGHT + (255,))

    ascii_art = [
        "██████╗ ██████╗ ███████╗ █████╗ ██╗  ██╗",
        "██╔══██╗██╔══██╗██╔════╝██╔══██╗██║ ██╔╝",
        "██████╔╝██████╔╝█████╗  ███████║█████╔╝ ",
        "██╔══██╗██╔══██╗██╔══╝  ██╔══██║██╔═██╗ ",
        "██████╔╝██║  ██║███████╗██║  ██║██║  ██╗",
        "╚═════╝ ╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝",
        "███████╗███╗   ███╗██╗████████╗██╗  ██╗ ",
        "██╔════╝████╗ ████║██║╚══██╔══╝██║  ██║ ",
        "███████╗██╔████╔██║██║   ██║   ███████║ ",
        "╚════██║██║╚██╔╝██║██║   ██║   ██╔══██║ ",
        "███████║██║ ╚═╝ ██║██║   ██║   ██║  ██║ ",
        "╚══════╝╚═╝     ╚═╝╚═╝   ╚═╝   ╚═╝  ╚═╝ ",
    ]
    f_art = load_font(True, 34)
    y = 178
    for idx, line in enumerate(ascii_art):
        col = TEXT_PRIMARY if idx < 6 else VIOLET_BRIGHT
        draw.text((74, y), line, font=f_art, fill=col + (255,))
        y += 38

    # Tagline + description
    f_tag = load_font(True, 30)
    draw.text((76, 668), "Break your software before production does.", font=f_tag, fill=METAL_BRIGHT + (255,))

    f_desc = load_font(False, 21)
    desc_lines = [
        "Turn invariants and implementation changes into source-pinned",
        "failure hypotheses, isolated negative tests, minimal defect",
        "reproductions, and non-mutating engineering handoffs.",
    ]
    dy = 724
    for line in desc_lines:
        draw.text((76, dy), line, font=f_desc, fill=TEXT_MUTED + (255,))
        dy += 33

    # Spec badges
    f_badge = load_font(True, 16)
    bx = 76
    for label, col in [
        ("PORTABLE SKILL.MD", VIOLET_BRIGHT),
        ("ZERO DEPENDENCIES", METAL_BRIGHT),
        ("PYTHON 3.11+ STDLIB", METAL_BRIGHT),
        ("NON-MUTATING", EMERALD_PASS),
    ]:
        bx = draw_badge(draw, bx, 858, label, col, f_badge) + 14

    # Right hero zone: live obsidian terminal window showing real validator output
    tx1, ty1, tx2, ty2 = 1040, 126, 1844, 944
    draw_metallic_frame(draw, (tx1, ty1, tx2, ty2), fill=BG_PANEL, accent_top=True, chamfer=16)

    # Terminal title bar
    draw.rectangle((tx1 + 2, ty1 + 4, tx2 - 2, ty1 + 48), fill=(19, 22, 33, 255))
    draw.line((tx1 + 2, ty1 + 48, tx2 - 2, ty1 + 48), fill=METAL_DARK + (255,), width=1)
    f_tbar = load_font(True, 16)
    draw.text((tx1 + 24, ty1 + 16), "[01] break-smith // validate_break_mission.py", font=f_tbar, fill=METAL_BRIGHT + (255,))
    draw.text((tx2 - 196, ty1 + 16), "LOCAL_SYNTHETIC", font=f_tbar, fill=VIOLET_BRIGHT + (255,))

    f_code = load_font(False, 19)
    f_code_b = load_font(True, 19)
    term_lines = [
        ("$ python scripts/validate_break_mission.py \\", TEXT_PRIMARY, True),
        ("    examples/sample-break-mission.json", VIOLET_BRIGHT, False),
        ("", TEXT_MUTED, False),
        ("┌─ MISSION CONTRACT VALIDATION ───────────────────────────┐", METAL_MID, False),
        ("│ schema_version       : 1.0                              │", TEXT_MUTED, False),
        ("│ mission_mode         : ISOLATED_EXECUTION               │", TEXT_PRIMARY, False),
        ("│ evidence_trust_level : CALLER_REPORTED                  │", VIOLET_BRIGHT, False),
        ("│ validation_scope     : STRUCTURAL_AND_CONSISTENCY_ONLY  │", TEXT_MUTED, False),
        ("│ independent_accept   : false                            │", TEXT_MUTED, False),
        ("└─────────────────────────────────────────────────────────┘", METAL_MID, False),
        ("", TEXT_MUTED, False),
        ("RESULT MATRIX", METAL_BRIGHT, True),
        ("  [FAIL]    TC-IDEMP-01   Duplicate checkout replay", CRIMSON_FAIL, True),
        ("  [PASS]    TC-INPUT-01   Negative qty containment", EMERALD_PASS, True),
        ("  [NOT_RUN] TC-CONC-01    Planned race probe (deferred)", SLATE_NOTRUN, False),
        ("", TEXT_MUTED, False),
        ("CONFIRMED FINDING (CALLER-REPORTED)", METAL_BRIGHT, True),
        ("  ID          : F-IDEMP-01   [CRITICAL]", CRIMSON_FAIL, True),
        ("  COMPONENT   : src/checkout_ledger.py", TEXT_PRIMARY, False),
        ("  RELIABILITY : DETERMINISTIC", VIOLET_BRIGHT, False),
        ("  OBSERVED    : stock=4, ledger_count=2 (expected 7, 1)", TEXT_MUTED, False),
        ("", TEXT_MUTED, False),
        ("SAFETY GATES", METAL_BRIGHT, True),
        ("  auto_mutation_performed     : false  [ENFORCED]", EMERALD_PASS, False),
        ("  independent_review_required : true   [ENFORCED]", EMERALD_PASS, False),
        ("  exit_code                   : 0      [STRUCTURAL PASS]", VIOLET_BRIGHT, True),
    ]
    cy = ty1 + 68
    for text, color, is_bold in term_lines:
        draw.text((tx1 + 26, cy), text, font=f_code_b if is_bold else f_code, fill=color + (255,))
        cy += 28

    draw_footer_bar(
        draw,
        w,
        h,
        "KIRJANE LABS  //  STANDALONE PORTABLE SKILL  //  NO SUBSCRIPTION OR EXTERNAL API REQUIRED",
        "FORGE. BREAK. VERIFY.",
    )
    out = ASSETS_DIR / "break-smith-cover-1920x1080.png"
    img.convert("RGB").save(out, "PNG")
    return out


def generate_failure_discovery() -> Path:
    w, h = 1920, 1080
    img = make_obsidian_canvas(w, h, [(360, 260, 320, 65), (1540, 740, 360, 75)])
    draw = ImageDraw.Draw(img)
    draw_header_bar(draw, w, "CAPABILITY SHOWCASE 01  ::  FAILURE DISCOVERY")

    f_h1 = load_font(True, 38)
    f_sub = load_font(False, 21)
    draw.text((64, 86), "BEHAVIOR-DRIVEN INVARIANT INVERSION & CONTROLLED PROBES", font=f_h1, fill=TEXT_PRIMARY + (255,))
    draw.text(
        (64, 136),
        "Selects failure hypotheses from real source invariants — never blind checklists. Enforces isolation before execution.",
        font=f_sub,
        fill=TEXT_MUTED + (255,),
    )

    # Left panel: 13 Failure Families + Target Reconstruction
    lx1, ly1, lx2, ly2 = 64, 196, 860, 990
    draw_metallic_frame(draw, (lx1, ly1, lx2, ly2), fill=BG_PANEL, accent_top=True, chamfer=14)
    f_sec = load_font(True, 20)
    f_mono = load_font(False, 18)
    f_mono_b = load_font(True, 18)

    draw.text((lx1 + 26, ly1 + 22), "STAGE 01 :: TARGET RECONSTRUCTION", font=f_sec, fill=VIOLET_BRIGHT + (255,))
    recon_lines = [
        ("repository   :", "example-org/synthetic-commerce"),
        ("revision     :", "1111111111111111111111111111111111111111"),
        ("environment  :", "LOCAL_SYNTHETIC  (fixture_isolation = true)"),
        ("budget_caps  :", "max_cases = 10  |  max_duration_seconds = 60"),
        ("safety_gate  :", "PRODUCTION / THIRD_PARTY / UNVERIFIED -> REFUSED"),
    ]
    ry = ly1 + 60
    for k, v in recon_lines:
        draw.text((lx1 + 28, ry), k, font=f_mono_b, fill=METAL_MID + (255,))
        draw.text((lx1 + 190, ry), v, font=f_mono, fill=TEXT_PRIMARY + (255,))
        ry += 30

    draw.line((lx1 + 24, ry + 14, lx2 - 24, ry + 14), fill=METAL_DARK + (255,), width=1)
    draw.text((lx1 + 26, ry + 32), "STAGE 02 :: 13 CANONICAL FAILURE FAMILIES", font=f_sec, fill=VIOLET_BRIGHT + (255,))

    families = [
        ("INVALID_INPUTS", True),
        ("BOUNDARY_CONDITIONS", True),
        ("STATE_TRANSITION_FAILURES", True),
        ("CONCURRENCY", True),
        ("RACE_CONDITIONS", True),
        ("IDEMPOTENCY", True),
        ("DUPLICATE_PROCESSING", True),
        ("TRANSACTION_INTEGRITY", True),
        ("DEPENDENCY_FAILURES", True),
        ("RECOVERY_BEHAVIOR", True),
        ("REGRESSION_RISKS", True),
        ("AUTHORIZATION_BOUNDARIES", True),
        ("DATA_CONSISTENCY", True),
    ]
    fy = ry + 74
    col_x = [lx1 + 28, lx1 + 412]
    for i, (fam, active) in enumerate(families):
        cx = col_x[i % 2]
        cy = fy + (i // 2) * 58
        draw.rectangle((cx, cy, cx + 362, cy + 44), fill=BG_PANEL_ALT + (255,), outline=METAL_DARK + (255,), width=1)
        draw.rectangle((cx, cy, cx + 5, cy + 44), fill=VIOLET_ACCENT + (255,))
        draw.text((cx + 16, cy + 12), fam, font=f_mono_b, fill=TEXT_PRIMARY + (255,))

    # Right panel: Controlled Adversarial Probes & Negative Controls
    rx1, ry1, rx2, ry2 = 900, 196, 1856, 990
    draw_metallic_frame(draw, (rx1, ry1, rx2, ry2), fill=BG_PANEL, accent_top=True, chamfer=14)
    draw.text((rx1 + 26, ry1 + 22), "STAGES 03–04 :: CONTROLLED PROBE OUTCOMES (SYNTHETIC CORPUS)", font=f_sec, fill=VIOLET_BRIGHT + (255,))

    probes = [
        (
            "TC-IDEMP-01",
            "FAIL",
            CRIMSON_FAIL,
            "IDEMPOTENCY  ::  BuggyCheckoutLedger",
            "Stimulus : Replay identical idempotency_key='idem-qual-01' twice",
            "Observed : stock=4, ledger_count=2  (expected stock=7, ledger_count=1)",
        ),
        (
            "TC-CONC-01",
            "FAIL",
            CRIMSON_FAIL,
            "RACE_CONDITIONS  ::  BuggyInventoryReserver",
            "Stimulus : 2 threads synchronized on Barrier(2) for last 1 unit",
            "Observed : wins=2, available=-1  (TOCTOU oversell confirmed)",
        ),
        (
            "TC-TX-01",
            "FAIL",
            CRIMSON_FAIL,
            "TRANSACTION_INTEGRITY  ::  BuggyTransferCoordinator",
            "Stimulus : Inject TimeoutError on downstream credit write",
            "Observed : alice=75.00, bob=50.00  (25.00 conservation loss)",
        ),
        (
            "TC-AUTH-CLEAN",
            "PASS",
            EMERALD_PASS,
            "NEGATIVE CONTROL  ::  CleanTenantDocumentStore",
            "Stimulus : Cross-tenant read (tenant-alpha -> doc-beta-1)",
            "Observed : AuthorizationError raised; 0 fields leaked (0 false positives)",
        ),
        (
            "TC-RUNTIME-01",
            "BLOCKED",
            AMBER_WARN,
            "SAFETY FALLBACK  ::  Missing Isolation / Unverified SHA",
            "Stimulus : Execution requested without pinned SHA or isolated DB",
            "Observed : Refused execution -> PLANNING_ONLY / BLOCKED (0 fabricated PASS)",
        ),
    ]
    py = ry1 + 66
    f_card_t = load_font(True, 18)
    f_card_b = load_font(False, 17)
    for tcid, status, scol, header, stim, obs in probes:
        draw.rectangle((rx1 + 24, py, rx2 - 24, py + 132), fill=BG_PANEL_ALT + (255,), outline=METAL_DARK + (255,), width=1)
        draw.rectangle((rx1 + 24, py, rx1 + 30, py + 132), fill=scol + (255,))
        badge_right = draw_badge(draw, rx1 + 44, py + 12, f"{tcid} :: {status}", scol, f_card_t, bg=BG_OBSIDIAN)
        draw.text((max(rx1 + 316, badge_right + 18), py + 18), header, font=f_card_t, fill=METAL_BRIGHT + (255,))
        draw.text((rx1 + 44, py + 58), stim, font=f_card_b, fill=TEXT_MUTED + (255,))
        draw.text((rx1 + 44, py + 88), obs, font=f_card_b, fill=TEXT_PRIMARY + (255,))
        py += 144

    draw_footer_bar(
        draw,
        w,
        h,
        "QUALIFICATION CORPUS: 10/10 SEEDED DEFECTS DETECTED  |  0/10 FALSE POSITIVES ON CLEAN NEGATIVE CONTROLS",
        "KIRION BREAK SMITH",
    )
    out = ASSETS_DIR / "break-smith-failure-discovery-1920x1080.png"
    img.convert("RGB").save(out, "PNG")
    return out


def generate_evidence_reproduction() -> Path:
    w, h = 1920, 1080
    img = make_obsidian_canvas(w, h, [(520, 740, 340, 65), (1460, 340, 360, 80)])
    draw = ImageDraw.Draw(img)
    draw_header_bar(draw, w, "CAPABILITY SHOWCASE 02  ::  EVIDENCE & HANDOFF")

    f_h1 = load_font(True, 38)
    f_sub = load_font(False, 21)
    draw.text((64, 86), "REPRODUCIBLE DEFECT EVIDENCE & NON-MUTATING HANDOFF", font=f_h1, fill=TEXT_PRIMARY + (255,))
    draw.text(
        (64, 136),
        "Every finding ships with pinned SHA, minimal reproduction commands, anti-fabrication validation, and writer handoff.",
        font=f_sub,
        fill=TEXT_MUTED + (255,),
    )

    f_sec = load_font(True, 20)
    f_mono = load_font(False, 18)
    f_mono_b = load_font(True, 18)

    # Left panel: Structured Defect Evidence Record (all 10 required fields)
    lx1, ly1, lx2, ly2 = 64, 196, 980, 990
    draw_metallic_frame(draw, (lx1, ly1, lx2, ly2), fill=BG_PANEL, accent_top=True, chamfer=14)
    draw.text((lx1 + 26, ly1 + 22), "STAGE 05 :: STRUCTURED DEFECT EVIDENCE (10 REQUIRED FIELDS)", font=f_sec, fill=VIOLET_BRIGHT + (255,))

    fields = [
        ("FINDING ID", "F-IDEMP-01   [CONFIRMED_CALLER_REPORTED]", CRIMSON_FAIL),
        ("SEVERITY", "CRITICAL — deterministic double-charge & stock drift", CRIMSON_FAIL),
        ("COMPONENT", "src/checkout_ledger.py:CheckoutLedger.submit_order", TEXT_PRIMARY),
        ("SOURCE SHA", "1111111111111111111111111111111111111111  (MATCHES PIN)", VIOLET_BRIGHT),
        ("REPRO CMD", "python tests/synthetic_checkout_probe.py --case TC-IDEMP-01", TEXT_PRIMARY),
        ("RELIABILITY", "DETERMINISTIC  |  Python 3.13 synthetic in-memory fixture", EMERALD_PASS),
        ("EXPECTED", "Replay returns original receipt; stock=7, ledger_count=1", TEXT_MUTED),
        ("OBSERVED", "Second call decrements again; stock=4, ledger_count=2", CRIMSON_FAIL),
        ("EVIDENCE", "exit_code=1; sanitized output excerpt (zero secrets/PII)", TEXT_MUTED),
        ("IMPACT", "Retries after ambiguous timeouts silently double-charge", TEXT_PRIMARY),
        ("REMEDIATION", "Persist atomic idempotency_key index; return prior receipt", VIOLET_BRIGHT),
        ("REGRESSION", "Add replay test + conflicting-payload reuse rejection test", EMERALD_PASS),
    ]
    fy = ly1 + 66
    for k, v, vcol in fields:
        draw.rectangle((lx1 + 24, fy, lx2 - 24, fy + 52), fill=BG_PANEL_ALT + (255,), outline=(32, 37, 52, 255), width=1)
        draw.text((lx1 + 40, fy + 16), f"{k:<12}", font=f_mono_b, fill=METAL_MID + (255,))
        draw.text((lx1 + 196, fy + 16), v, font=f_mono, fill=vcol + (255,))
        fy += 58

    # Right top panel: Anti-Fabrication Validator Gate
    rx1, ry1, rx2, ry2 = 1018, 196, 1856, 636
    draw_metallic_frame(draw, (rx1, ry1, rx2, ry2), fill=BG_PANEL, accent_top=True, chamfer=14)
    draw.text((rx1 + 26, ry1 + 22), "DETERMINISTIC VALIDATOR ANTI-FABRICATION GATES", font=f_sec, fill=VIOLET_BRIGHT + (255,))

    gates = [
        ("Duplicate JSON keys / NaN / >2 MiB", "REJECTED (exit 2)", EMERALD_PASS),
        ("Fabricated PASS without receipt", "REJECTED (exit 1)", EMERALD_PASS),
        ("Stale SHA mismatch in receipt/finding", "REJECTED (exit 1)", EMERALD_PASS),
        ("Production / 3rd-party execution", "REJECTED (exit 1)", EMERALD_PASS),
        ("Prompt-injected authority text", "REJECTED (exit 1)", EMERALD_PASS),
        ("Path traversal (../, ~/, %2e%2e)", "REJECTED (exit 1)", EMERALD_PASS),
        ("Auto-mutation claimed (true)", "REJECTED (exit 1)", EMERALD_PASS),
        ("HTML/script injection in Markdown", "ESCAPED SAFELY", EMERALD_PASS),
    ]
    gy = ry1 + 68
    for check_lbl, status_lbl, scol in gates:
        draw.text((rx1 + 28, gy), f"• {check_lbl}", font=f_mono, fill=TEXT_PRIMARY + (255,))
        sb = draw.textbbox((0, 0), status_lbl, font=f_mono_b)
        draw.text((rx2 - 28 - (sb[2] - sb[0]), gy), status_lbl, font=f_mono_b, fill=scol + (255,))
        gy += 44

    # Right bottom panel: Non-Mutating Engineering Handoff & Explicit Semantics
    hx1, hy1, hx2, hy2 = 1018, 666, 1856, 990
    draw_metallic_frame(draw, (hx1, hy1, hx2, hy2), fill=BG_PANEL, accent_top=True, chamfer=14)
    draw.text((hx1 + 26, hy1 + 22), "STAGE 06 :: NON-MUTATING WRITER HANDOFF", font=f_sec, fill=VIOLET_BRIGHT + (255,))

    handoff_lines = [
        ("auto_mutation_performed     :", "false   (application code untouched)", EMERALD_PASS),
        ("independent_review_required :", "true    (validator != acceptance)", VIOLET_BRIGHT),
        ("result_semantics            :", "PASS | FAIL | NOT_RUN | BLOCKED | INCONCLUSIVE", TEXT_PRIMARY),
        ("evidence_provenance         :", "CALLER_REPORTED (never self-accepted)", AMBER_WARN),
    ]
    hy = hy1 + 68
    for k, v, col in handoff_lines:
        draw.text((hx1 + 26, hy), k, font=f_mono_b, fill=METAL_MID + (255,))
        draw.text((hx1 + 332, hy), v, font=f_mono, fill=col + (255,))
        hy += 38

    f_disc_b = load_font(True, 16)
    f_disc = load_font(False, 16)
    draw.rectangle((hx1 + 26, hy + 14, hx2 - 26, hy + 94), fill=BG_OBSIDIAN + (255,), outline=VIOLET_ACCENT + (200,), width=1)
    draw.text(
        (hx1 + 42, hy + 28),
        "DISCLOSURE: Structural validation verifies schema and consistency only.",
        font=f_disc_b,
        fill=VIOLET_BRIGHT + (255,),
    )
    draw.text(
        (hx1 + 42, hy + 58),
        "Independent reviewers and owners retain verification & release authority.",
        font=f_disc,
        fill=TEXT_MUTED + (255,),
    )

    draw_footer_bar(
        draw,
        w,
        h,
        "11/11 ADVERSARIAL MALFORMED ARTIFACTS REJECTED  |  37/37 DETERMINISTIC VALIDATOR REGRESSION TESTS PASSING",
        "KIRION BREAK SMITH",
    )
    out = ASSETS_DIR / "break-smith-evidence-reproduction-1920x1080.png"
    img.convert("RGB").save(out, "PNG")
    return out


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    outputs = [
        generate_logo(),
        generate_cover(),
        generate_failure_discovery(),
        generate_evidence_reproduction(),
    ]
    for path in outputs:
        with Image.open(path) as im:
            print(f"{path.relative_to(REPO_ROOT)} -> {im.size[0]}x{im.size[1]} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
