import streamlit as st
import pandas as pd
import os
import re
import math
import requests
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import altair as alt
from openpyxl import load_workbook

st.set_page_config(page_title="NFL Quant Dashboard", layout="wide", page_icon="🏈")

# --------------------------------------------------------------------------
# PROPS.CASH THEME & HEAD-TO-HEAD CSS
# --------------------------------------------------------------------------
st.markdown("""
<style>
html, body, [class*="css"], .stApp {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif !important;
    background-color: #07090E !important;
    color: #F8FAFC !important;
}

/* STYLES THE GAMBLY EXPANDER TO LOOK SLEEK AND INTENTIONAL */
div[data-testid="stExpander"] {
    background-color: #0C111C !important;
    border: 1.5px solid #1E283D !important;
    border-radius: 14px !important;
    margin-bottom: 16px !important;
}
div[data-testid="stExpander"] summary,
div[data-testid="stExpander"] summary p {
    font-size: 1.05rem !important;
    font-weight: 800 !important;
    color: #FFFFFF !important;
    padding: 10px 16px !important;
}

/* RADIO LABELS & OPTIONS VISIBILITY ON DARK THEME */
div[data-testid="stRadio"] > label,
div[data-testid="stRadio"] > label p,
div[data-testid="stRadio"] label p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

/* MASTER EV TABS */
div[data-baseweb="tab-list"] {
    gap: 6px !important;
    background: transparent !important;
    border-bottom: 1.5px solid #1E283D !important;
    flex-wrap: wrap !important;
}
button[data-baseweb="tab"] {
    background-color: #151D2A !important;
    border: 1.5px solid #2B3A52 !important;
    border-radius: 10px 10px 0 0 !important;
    padding: 6px 14px !important;
    color: #94A3B8 !important;
    font-weight: 800 !important;
    font-size: 0.85rem !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    background-color: #381518 !important;
    border-color: #FF3B30 !important;
    color: #FF3B30 !important;
    box-shadow: 0 0 10px rgba(255, 59, 48, 0.35) !important;
}
div[data-baseweb="tab-highlight"],
div[data-baseweb="tab-border"] {
    background-color: transparent !important;
}

/* MASTER CARD CONTAINER */
div[data-testid="stVerticalBlockBorderWrapper"] > div {
    background-color: rgb(12, 17, 28) !important;
    border: 1.5px solid rgb(30, 40, 61) !important;
    border-radius: 16px !important;
    padding: 14px 18px !important;
    box-shadow: rgba(0, 0, 0, 0.4) 0px 6px 16px !important;
}

/* Crisp Headings */
h1, h2, h3, h4, h5, h6 {
    color: #F8FAFC !important;
    font-weight: 800 !important;
    letter-spacing: 0.3px !important;
}

/* Selectbox Styling */
div[data-baseweb="select"] > div {
    background-color: #121824 !important;
    border: 1.5px solid #23304A !important;
    color: #FFFFFF !important;
    border-radius: 10px !important;
}
div[data-baseweb="select"] * {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}
div[data-baseweb="popover"] {
    background-color: #121824 !important;
}

/* PRO BUTTONS: INACTIVE BUTTONS */
div[data-testid="stHorizontalBlock"] button[kind="secondary"] {
    background-color: #151D2A !important;
    border: 1.5px solid #2B3A52 !important;
    border-radius: 8px !important;
    padding: 4px 12px !important;
    color: #FFFFFF !important;
    font-weight: 800 !important;
    font-size: 0.82rem !important;
    white-space: nowrap !important;
    width: auto !important;
    margin-bottom: 4px !important;
}

/* PRO BUTTONS: ACTIVE SELECTED BUTTON LIGHTS UP RED */
div[data-testid="stHorizontalBlock"] button[kind="primary"] {
    background-color: #381518 !important;
    border: 2px solid #FF3B30 !important;
    border-radius: 8px !important;
    padding: 4px 12px !important;
    color: #FF3B30 !important;
    font-weight: 900 !important;
    font-size: 0.82rem !important;
    white-space: nowrap !important;
    width: auto !important;
    box-shadow: 0 0 10px rgba(255, 59, 48, 0.45) !important;
    margin-bottom: 4px !important;
}

/* Checkbox Styling inside Book Cards */
div[data-testid="stCheckbox"] {
    background: #111827 !important;
    border: 1.5px solid #243048 !important;
    border-top: none !important;
    border-bottom-left-radius: 12px !important;
    border-bottom-right-radius: 12px !important;
    padding: 8px 16px !important;
    margin-top: -8px !important;
    margin-bottom: 10px !important;
}
div[data-testid="stCheckbox"] label span:first-child {
    width: 18px !important;
    height: 18px !important;
    margin-right: 8px !important;
}
div[data-testid="stCheckbox"] label p {
    font-size: 0.88rem !important;
    font-weight: 800 !important;
    color: #00E676 !important;
}
</style>
""", unsafe_allow_html=True)

# Anchor for Back to Top
st.markdown("<div id='top_of_page'></div>", unsafe_allow_html=True)

DATA_FOLDER = "./data"
os.makedirs(DATA_FOLDER, exist_ok=True)

# --------------------------------------------------------------------------
# 1. SMART DATE-BASED FILE DETECTOR
# --------------------------------------------------------------------------
def parse_slate_date(filename):
    m = re.match(r"^(\d{1,2})-(\d{1,2})-(\d{2,4})\.xlsx$", filename)
    if m:
        month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        full_year = 2000 + year if year < 100 else year
        try:
            return datetime(full_year, month, day)
        except:
            return None
    return None

all_raw_files = [f for f in os.listdir(DATA_FOLDER) if f.endswith(".xlsx")]
dated_files = []

for f in all_raw_files:
    d = parse_slate_date(f)
    if d:
        dated_files.append({"filename": f, "date": d, "label": d.strftime("%-m/%-d")})

if not dated_files:
    st.info("👋 No dated spreadsheets (e.g. 11-9-26.xlsx) found in `./data`. Push a slate from Colab to begin!")
    st.stop()

dated_files.sort(key=lambda x: x["date"], reverse=True)
latest_file = dated_files[0]["filename"]

# --------------------------------------------------------------------------
# 2. VERIFIED NFL HEADSHOT DATABASE
# --------------------------------------------------------------------------
def clean_player_name(name):
    n = re.sub(r"\b(jr.?|sr.?|iii|ii|iv)\b", "", str(name), flags=re.IGNORECASE)
    return re.sub(r"[^\w\s]", "", n).lower().strip()

@st.cache_data(ttl=86400)
def load_verified_headshots():
    headshot_map = {}
    sources = [
        ("https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2026.csv", "full_name", "headshot_url"),
        ("https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2025.csv", "full_name", "headshot_url"),
        ("https://github.com/nflverse/nflverse-data/releases/download/players/players.csv", "display_name", "headshot"),
        ("https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2024.csv", "full_name", "headshot_url"),
        ("https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2023.csv", "full_name", "headshot_url")
    ]
    for url, name_col, hs_col in sources:
        try:
            df = pd.read_csv(url, usecols=[name_col, hs_col]).dropna()
            for _, row in df.iterrows():
                c_name = clean_player_name(row[name_col])
                if c_name and c_name not in headshot_map:
                    headshot_map[c_name] = str(row[hs_col])
        except Exception:
            pass
    try:
        r_slp = requests.get("https://api.sleeper.app/v1/players/nfl", timeout=8)
        if r_slp.status_code == 200:
            for v in r_slp.json().values():
                if isinstance(v, dict) and v.get("espn_id") and v.get("position") in ("QB", "RB", "WR", "TE", "FB"):
                    c_name = clean_player_name(v.get("full_name", ""))
                    if c_name and c_name not in headshot_map:
                        headshot_map[c_name] = f"https://a.espncdn.com/i/headshots/nfl/players/full/{v['espn_id']}.png"
    except Exception:
        pass
    return headshot_map

headshot_db = load_verified_headshots()

def get_headshot_url(player_name):
    c_name = clean_player_name(player_name)
    if c_name in headshot_db:
        return headshot_db[c_name]
    for db_name, url in headshot_db.items():
        if c_name in db_name or db_name in c_name:
            return url
    parts = c_name.split()
    if len(parts) >= 2:
        last = parts[-1]
        first_init = parts[0][0]
        for db_name, url in headshot_db.items():
            if db_name.endswith(last) and db_name.startswith(first_init):
                return url
    return "https://a.espncdn.com/combiner/i?img=/i/headshots/nfl/players/full/default.png&w=150&h=150"

def get_book_styled(book_name):
    b = str(book_name).strip()
    if "draftkings" in b.lower() or "dk" in b.lower():
        return '<span style="color:#00E676; font-weight:900; letter-spacing:0.3px;">🟢 DraftKings</span>'
    elif "fanduel" in b.lower() or "fd" in b.lower():
        return '<span style="color:#0091FF; font-weight:900; letter-spacing:0.3px;">🔵 FanDuel</span>'
    return f"<span style='font-weight:800; color:#FFFFFF;'>{b}</span>"

def format_percentage(val, is_ev=False):
    if pd.isna(val) or val == "-" or str(val).strip().lower() in ["nan", "none", "", "unposted"]:
        return "-"
    try:
        f_val = float(str(val).replace("%", "").strip())
        v = f_val if abs(f_val) <= 1.0 else f_val / 100.0
        return f"{v:+.1%}" if is_ev else f"{v:.1%}"
    except:
        return str(val)

def format_clean_decimal(val):
    if pd.isna(val) or val == "-" or str(val).strip().lower() in ["nan", "none", "", "unposted"]:
        return ""
    try:
        f_val = float(val)
        return f"{int(f_val)}" if f_val.is_integer() else f"{f_val:.1f}"
    except:
        return str(val)

def format_american_odds(val):
    if pd.isna(val) or val == "-" or str(val).strip().lower() in ["nan", "none", "", "unposted"]:
        return "-"
    try:
        clean_str = str(val).replace("+", "").strip()
        f_val = int(float(clean_str))
        return f"+{f_val}" if f_val > 0 else f"{f_val}"
    except:
        return str(val)

def get_best_line_badge_html(line_adv_note):
    if line_adv_note:
        return f'<span style="background-color:#FEF3C7; color:#92400E; padding:3px 8px; border-radius:8px; font-weight:800; font-size:11px; letter-spacing:0.3px; margin-left:6px;">{line_adv_note}</span>'
    return ""

def get_action_stoplight_style(action_str):
    a_up = str(action_str or "").upper()
    if "SKIP" in a_up:
        return "#FF3B3022", "#FF6B6B", "#FF3B30"
    elif "CAUTION" in a_up or "SMALL" in a_up or "FLYER" in a_up or "SOLID" in a_up:
        return "#F59E0B22", "#FBBF24", "#F59E0B"
    elif any(x in a_up for x in ["MAX", "STRONG", "ANCHOR", "BOOSTER"]):
        return "#00E67622", "#00E676", "#00E676"
    return "#1E293B", "#FFFFFF", "#334155"

def get_spread_stoplight_color(team_spread, prop_name, pick_side):
    if team_spread is None or abs(team_spread) < 3.0:
        return "#FFFFFF"
    p_low = str(prop_name or "").lower()
    under = is_under_side(pick_side)
    if "rush" in p_low and "rush+rec" not in p_low:
        if team_spread <= -3.0:
            return "#FF3B30" if under else "#00E676"
        if team_spread >= 3.0:
            return "#00E676" if under else "#FF3B30"
    else:
        if team_spread >= 3.0:
            return "#FF3B30" if under else "#00E676"
        if team_spread <= -7.0:
            return "#00E676" if under else "#FF3B30"
    return "#FFFFFF"

def render_role_alert_badges_html(role_alert_str, pick_side="Over", team_abbr=""):
    s = str(role_alert_str or "").strip()
    if not s or s.lower() in ["nan", "none", "", "null"]:
        return '<div style="min-height:28px; margin-bottom:4px;"></div>'
    parts = [p.strip() for p in s.split("|") if p.strip()]
    under = is_under_side(pick_side)
    pills = []
    for p in parts:
        p_disp = re.sub(r"\bPass-Heavy Dog\b", "Pass-Heavy Underdog", p, flags=re.IGNORECASE)
        if team_abbr and not re.search(rf"\b{re.escape(team_abbr)}\s*:", p_disp):
            p_disp = f"{team_abbr}: {p_disp}"
        p_low = p_disp.lower()
        is_vol_boost = any(k in p_low for k in [
            "chasing points", "pass-heavy", "short-pass favorite", "high-completion favorite",
            "clock killer", "lead back", "lead workhorse", "vacated", "extra vol", "starter promotion"
        ])
        is_vol_risk = any(k in p_low for k in ["stacked box", "trailing script risk", "out:"])
        if is_vol_boost:
            if under:
                bg, fg, brd = "#FF3B3022", "#FF6B6B", "#FF3B30"
            else:
                bg, fg, brd = "#00E67620", "#00E676", "#00E676"
        elif is_vol_risk:
            if under:
                bg, fg, brd = "#00E67620", "#00E676", "#00E676"
            elif "trailing script risk" in p_low:
                bg, fg, brd = "#F59E0B22", "#FBBF24", "#F59E0B"
            else:
                bg, fg, brd = "#FF3B3022", "#FF6B6B", "#FF3B30"
        else:
            bg, fg, brd = "#F59E0B22", "#FBBF24", "#F59E0B"
        pills.append(
            f'<span style="display:inline-block; background:{bg}; color:{fg}; border:1px solid {brd}; '
            f'padding:2px 8px; border-radius:6px; font-size:0.74rem; font-weight:800; letter-spacing:0.2px; '
            f'margin:2px 4px 3px 0;">{p_disp}</span>'
        )
    return f'<div style="display:flex; flex-wrap:wrap; min-height:28px; margin-bottom:4px;">{"".join(pills)}</div>'

def format_short_gametime(raw_time_str):
    if not raw_time_str or pd.isna(raw_time_str) or str(raw_time_str).strip() in ["-", "nan", ""]:
        return ""
    try:
        s = str(raw_time_str).strip()
        dt = pd.to_datetime(s)
        has_full_date = bool(re.search(r"\d{4}|\b(mon|tue|wed|thu|fri|sat|sun)\b", s, re.I))
        if has_full_date:
            day_str = dt.strftime("%a %-m-%-d")
            hour_str = dt.strftime("%-I:%M%p").replace(":00", "").replace("AM", "am").replace("PM", "pm")
            return f"{day_str} @ {hour_str}"
        return s.replace(" EST", "")
    except:
        return str(raw_time_str).replace(" EST", "")

def extract_sanitized_prop_and_line(r):
    p_val = r.get("Prop")
    is_alt = False
    if pd.isna(p_val) or str(p_val).strip().lower() in ["nan", "none", "", "unposted"]:
        p_val = r.get("Milestone (Alt Line)")
        is_alt = True

    if pd.isna(p_val) or str(p_val).strip().lower() in ["nan", "none", "", "unposted"]:
        return None, None, None

    raw_str = str(p_val).strip()
    line_val = r.get("Line")

    if is_alt:
        m_over = re.search(r"Over\s*(\d+(\.\d+)?)", raw_str, re.IGNORECASE)
        m_plus = re.search(r"(\d+(\.\d+)?)\+", raw_str)

        if pd.notna(line_val) and str(line_val).strip().lower() not in ["nan", "none", "", "unposted"]:
            try: line_f = float(line_val)
            except: line_f = None
        elif m_over:
            line_f = float(m_over.group(1))
        elif m_plus:
            line_f = float(m_plus.group(1))
        else:
            return None, None, None

        pure_prop = re.sub(r"^(?:Over\s*)?\d+(?:\.\d+)?\+?\s*", "", raw_str, flags=re.IGNORECASE)
        pure_prop = re.sub(r"\(.*?\)", "", pure_prop).strip()
        display_label = f"{int(line_f) if line_f.is_integer() else line_f}+ {pure_prop}"
        return pure_prop, line_f, display_label
    else:
        if pd.isna(line_val) or str(line_val).strip().lower() in ["nan", "none", "", "unposted"]:
            return None, None, None
        try:
            line_f = float(line_val)
        except:
            return None, None, None

        clean_p = re.sub(r"\(.*?\)", "", raw_str).strip()
        return clean_p, line_f, clean_p

def format_gambly_bet_string(player, side, line, prop_name):
    p = str(player).strip()
    prop = str(prop_name).strip()
    side = str(side).strip() if str(side).strip() else "Over"
    line = str(line).strip()

    m = re.search(r"(\d+(?:\.\d+)?)\+\s*([A-Za-z\s\+]+)", prop)
    if m:
        milestone_num = m.group(1)
        stat_type = re.sub(r"\(.*?\)", "", m.group(2)).strip()
        return f"{p} {milestone_num}+ {stat_type}"

    clean_prop = re.sub(r"\(.*?\)", "", prop).strip()
    return f"{p} {side} {line} {clean_prop}"

def get_or_calculate_book_prob(book_prob_raw, odds_raw):
    if pd.notna(book_prob_raw) and str(book_prob_raw).strip().lower() not in ["-", "nan", "none", "", "unposted"]:
        try:
            v = float(str(book_prob_raw).replace("%", "").strip())
            return v if abs(v) <= 1.0 else v / 100.0
        except:
            pass

    if pd.notna(odds_raw) and str(odds_raw).strip().lower() not in ["-", "nan", "none", "", "unposted"]:
        try:
            o_clean = str(odds_raw).replace("+", "").strip()
            o_num = float(o_clean)
            if o_num >= 100: return 100.0 / (o_num + 100.0)
            elif o_num <= -100: return abs(o_num) / (abs(o_num) + 100.0)
            elif 1.01 <= o_num < 50.0: return 1.0 / o_num
        except:
            pass
    return None

def is_under_side(side):
    return str(side).strip().lower() == "under"

def game_is_hit(value, line, side):
    return (value < line) if is_under_side(side) else (value >= line)

def parse_last_5(last_5_raw):
    if last_5_raw is None:
        return []
    s = str(last_5_raw).strip()
    if not s or s in ["-", "nan", "None"]:
        return []
    try:
        return [float(x.strip()) for x in s.split(",") if x.strip()]
    except:
        return []

# --------------------------------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------------------------------
st.sidebar.title("🏈 NFL Quant Engine")
file_names = [x["filename"] for x in dated_files]
selected_file = st.sidebar.selectbox("📅 Select Slate:", file_names, index=0)
file_path = os.path.join(DATA_FOLDER, selected_file)

@st.cache_data(ttl=60)
def get_file_imported_time(f_path):
    if not os.path.exists(f_path):
        return "Recently"
    try:
        wb_meta = load_workbook(f_path, read_only=True)
        created_dt = wb_meta.properties.created or wb_meta.properties.modified
        if created_dt:
            if created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=timezone.utc)
            est_dt = created_dt.astimezone(ZoneInfo("America/New_York"))
            return est_dt.strftime("%b %-d, %-I:%M %p ET")
    except:
        pass
    mtime = os.path.getmtime(f_path)
    return datetime.fromtimestamp(mtime).strftime("%b %-d, %-I:%M %p")

file_imported_str = get_file_imported_time(file_path)

def render_screen_header(title_text):
    h_col1, h_col2 = st.columns([3, 1])
    with h_col1:
        st.markdown(f"<h1 style='color:#FFFFFF; font-weight:900; margin-bottom:12px;'>{title_text}</h1>", unsafe_allow_html=True)
    with h_col2:
        st.markdown(
            f"<div style='text-align:right; margin-top:8px;'>"
            f"<div style='background:#121824; border:1px solid #23304A; border-radius:10px; padding:6px 12px; display:inline-block; text-align:right;'>"
            f"<div style='color:#94A3B8; font-size:10.5px; font-weight:800; letter-spacing:0.5px; text-transform:uppercase;'>Last Updated</div>"
            f"<div style='color:#FFFFFF; font-size:12.5px; font-weight:800; margin-top:1px;'>{file_imported_str}</div>"
            f"</div>"
            f"</div>",
            unsafe_allow_html=True
        )

app_mode = st.sidebar.radio(
    "📱 Screen:", 
    [
        "📊 Pro Visualizer: Over / Under",
        "⚡ Pro Visualizer: Alt Lines",
        "💎 Best of the Best (Top Edges)",
        "🎯 Sunday Round Robin (Receptions)",
        "📋 Master EV Tables"
    ]
)

excel_data = pd.ExcelFile(file_path)

def build_team_spread_lookup(x_file):
    lookup = {}
    if "Game Spreads & Totals" not in x_file.sheet_names:
        return lookup
    try:
        s_df = pd.read_excel(x_file, sheet_name="Game Spreads & Totals")
        for _, row in s_df.iterrows():
            matchup = str(row.get("Matchup", "")).strip()
            spread_raw = str(row.get("Spread", "")).strip()
            if "@" not in matchup or not spread_raw or spread_raw in ["-", "nan", "None"]:
                continue
            parts = [p.strip() for p in matchup.split("@")]
            if len(parts) != 2:
                continue
            away_t, home_t = parts[0], parts[1]
            if spread_raw.upper() == "PK":
                lookup[(matchup, away_t)] = ("PK", 0.0)
                lookup[(matchup, home_t)] = ("PK", 0.0)
                continue
            m = re.match(r"^([A-Z]+)\s*([+-]?\d+(?:\.\d+)?)$", spread_raw.upper())
            if m:
                fav_t = m.group(1)
                abs_sp = abs(float(m.group(2)))
                sp_num_str = f"{int(abs_sp)}" if abs_sp.is_integer() else f"{abs_sp:.1f}"
                if fav_t == away_t:
                    lookup[(matchup, away_t)] = (f"{away_t} -{sp_num_str}", -abs_sp)
                    lookup[(matchup, home_t)] = (f"{home_t} +{sp_num_str}", abs_sp)
                elif fav_t == home_t:
                    lookup[(matchup, home_t)] = (f"{home_t} -{sp_num_str}", -abs_sp)
                    lookup[(matchup, away_t)] = (f"{away_t} +{sp_num_str}", abs_sp)
    except Exception:
        pass
    return lookup

team_spread_lookup = build_team_spread_lookup(excel_data)

def load_visualizer_data(target_sheets):
    all_rows = []
    for sheet in target_sheets:
        if sheet not in excel_data.sheet_names: continue
        sub_df = pd.read_excel(excel_data, sheet_name=sheet)
        p_col = next((c for c in sub_df.columns if c.strip().lower() == "player"), None)
        if p_col and not sub_df.empty:
            sub_df["Player"] = sub_df[p_col]
            if "DK" in sheet: sub_df["Book"] = "DraftKings"
            elif "FD" in sheet: sub_df["Book"] = "FanDuel"
            else:
                b_val = str(sub_df.get("Book", pd.Series(["DraftKings"])).iloc[0])
                sub_df["Book"] = "FanDuel" if "fanduel" in b_val.lower() else "DraftKings"
            all_rows.append(sub_df)

    if not all_rows: return pd.DataFrame()
    return pd.concat(all_rows, ignore_index=True)

def tag_best_line_advantages(df):
    if df.empty: return df
    df["Is_Best_Line"] = False
    df["Line_Adv_Note"] = ""

    def parse_ev_float(v):
        try: return float(str(v).replace("%", "").strip())
        except: return -1.0
    
    df["_ev_num"] = df["EV"].apply(parse_ev_float)

    for (p_name, prop_n), grp in df.groupby(["Player", "Prop Name"]):
        if len(grp) > 1:
            side = grp["Pick"].iloc[0]
            if side == "Over":
                min_line = grp["Vegas Line"].min()
                candidates = grp[grp["Vegas Line"] == min_line]
                best_idx = candidates["_ev_num"].idxmax()
                diff = grp["Vegas Line"].max() - min_line
                df.loc[best_idx, "Is_Best_Line"] = True
                df.loc[best_idx, "Line_Adv_Note"] = f"⭐ BEST LINE (+{diff:.1f} adv)" if diff > 0 else "⭐ BEST ODDS"
            else:
                max_line = grp["Vegas Line"].max()
                candidates = grp[grp["Vegas Line"] == max_line]
                best_idx = candidates["_ev_num"].idxmax()
                diff = max_line - grp["Vegas Line"].min()
                df.loc[best_idx, "Is_Best_Line"] = True
                df.loc[best_idx, "Line_Adv_Note"] = f"⭐ BEST LINE (+{diff:.1f} adv)" if diff > 0 else "⭐ BEST ODDS"
        elif len(grp) == 1:
            idx = grp.index[0]
            if grp.loc[idx, "_ev_num"] >= 0.05:
                df.loc[idx, "Is_Best_Line"] = True
                df.loc[idx, "Line_Adv_Note"] = "⭐ TOP VALUE"

    return df

# PROPS.CASH ADAPTIVE CHART (LABELED L1 to L5 CHRONOLOGICALLY)
def render_props_cash_chart(row, last_5_raw):
    primary_line = float(row["Vegas Line"])
    side = str(row.get("Pick", "Over")).strip()
    under_bet = is_under_side(side)

    stats_list = parse_last_5(last_5_raw)
    if not stats_list:
        return None

    total_g = len(stats_list)
    # L1 = oldest of last 5, L5 = most recent game
    date_labels = [f"L{i+1}" for i in range(total_g)]

    trend_points = []
    for idx, val in enumerate(stats_list):
        d_str = date_labels[idx]
        trend_points.append({"Date": d_str, "Value": val})

    t_df = pd.DataFrame(trend_points)
    hit_label = "Under Hit" if under_bet else "Over Hit"
    miss_label = "Over Miss" if under_bet else "Under Miss"
    t_df["Result"] = t_df["Value"].apply(lambda v: hit_label if game_is_hit(v, primary_line, side) else miss_label)

    max_val = max(t_df["Value"]) if not t_df.empty else 5.0
    y_max = max(max_val * 1.45, primary_line * 1.55, 3.5)

    hit_bars = alt.Chart(t_df).mark_bar(size=20, cornerRadius=3, strokeWidth=0).encode(
        x=alt.X("Date:N", title=None, sort=date_labels, axis=alt.Axis(labelAngle=0, labelFontWeight="bold", labelColor="#94A3B8", labelFontSize=10)),
        y=alt.Y("Value:Q", title=None, scale=alt.Scale(domain=[0, y_max]), axis=alt.Axis(labels=False, ticks=False, grid=False)),
        color=alt.Color("Result:N", scale=alt.Scale(domain=[hit_label, miss_label], range=["#00E676", "#FF3B30"]), legend=None)
    )

    text_bg = alt.Chart(t_df).mark_text(
        dy=-10, fontSize=11, fontWeight="bold", color="#0C111C", stroke="#0C111C", strokeWidth=5, strokeJoin="round"
    ).encode(x=alt.X("Date:N", sort=date_labels), y=alt.Y("Value:Q"), text=alt.Text("Value:Q", format=".1f"))

    text_fg = alt.Chart(t_df).mark_text(dy=-10, fontSize=11, fontWeight="bold", color="#FFFFFF").encode(
        x=alt.X("Date:N", sort=date_labels), y=alt.Y("Value:Q"), text=alt.Text("Value:Q", format=".1f")
    )

    ref_line = alt.Chart(pd.DataFrame({"y": [primary_line]})).mark_rule(
        color="#FFFFFF", strokeWidth=1.8, strokeDash=[4, 4]
    ).encode(y="y:Q")

    base_axis = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#FFFFFF", strokeWidth=2.5).encode(y="y:Q")

    return (base_axis + hit_bars + ref_line + text_bg + text_fg).properties(
        height=140, width=320
    ).configure(background="transparent").configure_view(strokeWidth=0)

# SINGLE PROPS.CASH BOOK CARD
def render_props_cash_book_card(r, player, player_depth_label, headshot_url, chk_key, is_alt_mode=False):
    book_html = get_book_styled(r["Book"])
    star_badge = get_best_line_badge_html(r.get("Line_Adv_Note", ""))
    grade_char = r.get("Grade", "A")
    grade_color = "#00E676" if grade_char in ['A', 'B'] else ("#F59E0B" if grade_char == 'C' else "#FF3B30")

    game_str = str(r.get("Matchup", r.get("Game", ""))).strip()
    short_time = format_short_gametime(r.get("Game Time", r.get("GameTime", "")))
    time_and_matchup = f"{short_time} • {game_str}" if (short_time and game_str) else (game_str or short_time)
    raw_script = str(r.get("Game Script", "Standard")).strip() or "Standard"
    game_script = raw_script if raw_script.lower().endswith("game") else f"{raw_script} Game"

    pick_side = str(r.get("Pick", "Over")).strip()
    under_bet = is_under_side(pick_side)
    line_num_str = format_clean_decimal(r["Vegas Line"])

    role_badge = render_role_alert_badges_html(r.get("Role Alert", ""), pick_side=pick_side, team_abbr=str(r.get("Team", "")).strip())
    game_badge = f'<div style="font-size:0.82rem; color:#FFFFFF; font-weight:700; margin-bottom:2px;">{time_and_matchup} • {game_script}</div>' if time_and_matchup else ""

    last_5_raw = str(r.get("Last 5", "")).strip()
    hit_rate_display = "-"
    hit_rate_color = "#94A3B8"
    hit_rate_sub = ""
    
    s_list = parse_last_5(last_5_raw)
    if s_list:
        hits = sum(game_is_hit(x, float(r["Vegas Line"]), pick_side) for x in s_list)
        pct = round((hits / len(s_list)) * 100)
        
        if pct > 50:
            hit_rate_color = "#00E676"
            arrow = "▲"
        elif pct == 50:
            hit_rate_color = "#F59E0B"
            arrow = "▶"
        else:
            hit_rate_color = "#FF3B30"
            arrow = "▼"
            
        hit_rate_display = f"{arrow} {pct}%"
        hit_rate_sub = f'<span style="font-size:10px; font-weight:700; color:#FFFFFF;"> ({hits}/{len(s_list)})</span>'

    margin_val = r["Margin"]
    is_pos = margin_val >= 0
    margin_arrow = "▲" if is_pos else "▼"
    margin_color = "#00E676" if is_pos else "#FF3B30"

    raw_bp = r.get("_raw_book_prob")
    try:
        val_clean = float(str(raw_bp).replace("%", "").strip())
        norm_bp = val_clean if val_clean <= 1.0 else val_clean / 100.0
    except:
        norm_bp = 0.50

    b_prob_color = "#00E676" if norm_bp >= 0.50 else "#FF3B30"

    raw_mp = r.get("Win Prob")
    try:
        val_clean_m = float(str(raw_mp).replace("%", "").strip())
        norm_mp = val_clean_m if val_clean_m <= 1.0 else val_clean_m / 100.0
    except:
        norm_mp = 0.50
    m_prob_color = "#00E676" if norm_mp >= 0.50 else "#FF3B30"

    hist_sig = str(r.get("History Signal", "-")).strip()
    hist_badge = ""
    if "IMPROVED" in hist_sig:
        hist_badge = '<span style="background:#00E67620; color:#00E676; border:1px solid #00E676; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:800; margin-left:6px;">📈 PRICE IMPROVED</span>'
    elif "WORSENED" in hist_sig:
        hist_badge = '<span style="background:#F59E0B20; color:#F59E0B; border:1px solid #F59E0B; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:800; margin-left:6px;">📉 PRICE WORSENED</span>'

    live_sig = str(r.get("Live Signal", "-")).strip()
    live_badge = ""
    if "DUAL CONFIRMED" in live_sig:
        live_badge = '<span style="background:#8B5CF620; color:#A78BFA; border:1px solid #8B5CF6; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:800; margin-left:6px;">⚡ DUAL CONFIRMED</span>'

    odds_raw_val = r.get("Odds", "-")
    if odds_raw_val in ["-", "", "nan", "None"]:
        odds_str = "<span style='font-size:0.85rem; color:#94A3B8; font-weight:600;'>(Unposted Line)</span>"
    else:
        odds_str = f"<span style='font-size:0.92rem; font-weight:600; color:#94A3B8;'>({odds_raw_val})</span>"

    line_display_clean = r.get("Clean_Display_Line", "")
    if "+" in line_display_clean:
        full_pick_string = line_display_clean
    else:
        full_pick_string = f"{r['Pick']} {line_num_str} {line_display_clean}"

    if "+" in line_display_clean:
        line_box_main = f"{line_num_str}+"
    else:
        line_box_main = f"{pick_side} {line_num_str}"
    line_box_sub = re.sub(r"^\d+(\.\d+)?\+\s*", "", str(line_display_clean))
    side_badge_color = "#FF9F0A" if under_bet else "#00E676"

    dvp_raw = r.get("Def vs Pos")
    if pd.notna(dvp_raw) and str(dvp_raw).strip() not in ["-", "nan", "None", ""]:
        dvp_val = str(dvp_raw)
    elif game_str:
        dvp_val = game_str
    else:
        dvp_val = str(r.get("Team", "NFL"))

    team_key = str(r.get("Team", "")).strip()
    sp_lbl, sp_val = team_spread_lookup.get((game_str, team_key), ("", None))
    sp_col = get_spread_stoplight_color(sp_val, r.get("Prop Name", ""), pick_side)
    spread_sub_html = f'<div style="font-size:11px; font-weight:800; color:{sp_col}; margin-top:1px;">{sp_lbl}</div>' if sp_lbl else ""

    act_bg, act_fg, act_brd = get_action_stoplight_style(r["Action"])
    prop_header = str(line_box_sub).upper()[:12] if line_box_sub else "LINE"

    card_top_html = (
        f'<div style="background:#0C111C; border:1.5px solid #1E283D; border-top-left-radius:14px; border-top-right-radius:14px; padding:16px 18px; border-bottom:none;">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">'
        f'<div style="display:flex; align-items:center;">{book_html} {star_badge} {hist_badge} {live_badge}</div>'
        f'<span style="font-size:11px; font-weight:800; color:{act_fg}; background:{act_bg}; border:1px solid {act_brd}; padding:3px 9px; border-radius:4px; letter-spacing:0.3px;">{r["Action"]}</span>'
        f'</div>'
        
        f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;">'
        f'<div>'
        f'{game_badge}'
        f'{role_badge}'
        f'<div style="font-size:1.35rem; font-weight:900; color:#FFFFFF; letter-spacing:0.3px;">{player}</div>'
        f'<div style="font-size:0.92rem; color:#00E676; font-weight:800; letter-spacing:0.3px; margin-top:2px;">{player_depth_label}</div>'
        f'</div>'
        f'<div style="position:relative;">'
        f'<img src="{headshot_url}" style="width:68px; height:68px; border-radius:50%; object-fit:cover; border:2.5px solid #00E676; background:#1C2436; box-shadow:0 0 10px rgba(0,230,118,0.25);">'
        f'<div style="position:absolute; bottom:-4px; right:-4px; width:25px; height:25px; border-radius:50%; background:#161E2E; border:2px solid {grade_color}; display:flex; align-items:center; justify-content:center; font-size:11.5px; font-weight:900; color:{grade_color}; box-shadow:0 0 6px rgba(0,0,0,0.6);">{grade_char}</div>'
        f'</div>'
        f'</div>'

        f'<div style="background:#111827; border:1px solid #1E283D; border-radius:10px; padding:10px 14px; margin-bottom:14px;">'
        f'<div style="display:grid; grid-template-columns: 1fr 1fr 1fr 1fr; gap:8px; margin-bottom:8px; border-bottom:1px solid #1E283D; padding-bottom:8px;">'
        f'<div><div style="font-size:9.5px; color:#FFFFFF; font-weight:800; letter-spacing:0.4px;">{prop_header}</div><div style="font-size:15px; font-weight:900; color:{side_badge_color};">{line_box_main}</div></div>'
        f'<div style="text-align:center;"><div style="font-size:9.5px; color:#FFFFFF; font-weight:800; letter-spacing:0.4px;">PROJ</div><div style="font-size:15px; font-weight:900; color:#00E676;">{format_clean_decimal(r["Model Projection"])}</div></div>'
        f'<div><div style="font-size:9.5px; color:#FFFFFF; font-weight:800; letter-spacing:0.4px;">MARGIN</div><div style="font-size:15px; font-weight:900; color:{margin_color};">{margin_arrow} {margin_val:+0.1f}</div></div>'
        f'<div><div style="font-size:9.5px; color:#FFFFFF; font-weight:800; letter-spacing:0.4px;">MATCHUP</div><div style="font-size:14px; font-weight:900; color:#FFFFFF;">{dvp_val}</div>{spread_sub_html}</div>'
        f'</div>'
        f'<div style="display:grid; grid-template-columns: 1fr 1fr 1fr; gap:8px;">'
        f'<div><div style="font-size:9.5px; color:#FFFFFF; font-weight:800; letter-spacing:0.4px;">HIT RATE</div><div style="font-size:14px; font-weight:900; color:{hit_rate_color}; white-space:nowrap;">{hit_rate_display}{hit_rate_sub}</div></div>'
        f'<div><div style="font-size:9.5px; color:#FFFFFF; font-weight:800; letter-spacing:0.4px;">MODEL WIN</div><div style="font-size:14px; font-weight:900; color:{m_prob_color};">{r["Win Prob"]}</div></div>'
        f'<div><div style="font-size:9.5px; color:#FFFFFF; font-weight:800; letter-spacing:0.4px;">BOOK WIN</div><div style="font-size:14px; font-weight:900; color:{b_prob_color};">{r["Book Win Prob"]}</div></div>'
        f'</div>'
        f'</div>'
        f'</div>'
    )
    st.markdown(card_top_html, unsafe_allow_html=True)

    chart_obj = render_props_cash_chart(r, last_5_raw)
    if chart_obj:
        st.altair_chart(chart_obj, use_container_width=True)

    card_bot_html = (
        f'<div style="background:#0C111C; border:1.5px solid #1E283D; border-top:none; padding:10px 18px 14px 18px; border-bottom-left-radius:14px; border-bottom-right-radius:14px;">'
        f'<div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom:4px;">'
        f'<span style="font-size:1.15rem; font-weight:900; color:#FFFFFF; letter-spacing:0.3px;">{full_pick_string} <span style="font-size:0.92rem; font-weight:600; color:#94A3B8;">{odds_str}</span></span>'
        f'<span style="font-size:1.20rem; font-weight:900; color:#00E676; letter-spacing:0.3px;">{r["EV"]} EV</span>'
        f'</div>'
        f'</div>'
    )
    st.markdown(card_bot_html, unsafe_allow_html=True)
    st.checkbox(f"➕ Add to {r['Book']} Slip", key=chk_key)

# MASTER VISUALIZER WITH RESILIENT MATCHUP & CATEGORY FILTERS
def render_prop_visualizer(combined_df, is_alt_mode=False):
    team_col = next((c for c in ["Team", "team"] if c in combined_df.columns), None)
    pos_col = next((c for c in ["Pos", "Position"] if c in combined_df.columns), None)
    game_col = next((c for c in ["Matchup", "matchup", "Game", "game"] if c in combined_df.columns), None)
    action_col = "Action" if "Action" in combined_df.columns else None

    f_col1, f_col2, f_col3, f_col4, f_col5, f_col6 = st.columns([1.2, 1, 1, 1, 1.2, 1.3])
    with f_col1:
        matchup_list = sorted(combined_df[game_col].dropna().astype(str).unique().tolist()) if game_col else []
        selected_matchups = st.multiselect("⚔️ Matchup:", matchup_list, default=[], key=f"m_{is_alt_mode}", placeholder="All Matchups")
    with f_col2:
        team_list = sorted(combined_df[team_col].dropna().astype(str).unique().tolist()) if team_col else []
        selected_teams = st.multiselect("🏈 Team:", team_list, default=[], key=f"t_{is_alt_mode}", placeholder="All Teams")
    with f_col3:
        pos_options = ["QB", "RB", "WR", "TE"]
        selected_positions = st.multiselect("🎯 Position:", pos_options, default=[], key=f"p_{is_alt_mode}", placeholder="All Positions")
    with f_col4:
        book_options = ["DraftKings", "FanDuel"]
        selected_books = st.multiselect("🎰 Sportsbook:", book_options, default=[], key=f"b_{is_alt_mode}", placeholder="All Sportsbooks")
    with f_col5:
        prop_categories = [
            "Passing Yards",
            "Pass Attempts",
            "Pass Completions",
            "Rushing Yards",
            "Rush Attempts",
            "Receiving Yards",
            "Receptions"
        ]
        selected_prop_filters = st.multiselect("📊 Prop Category:", prop_categories, default=[], key=f"cat_{is_alt_mode}", placeholder="All Props")
    with f_col6:
        action_categories = (
            ["SGP ANCHOR", "SGP BOOSTER", "LADDER FLYER", "Solid Leg"]
            if is_alt_mode
            else ["MAX BET", "STRONG BET", "SMALL BET", "SKIP"]
        )
        selected_actions = st.multiselect("⚡ Action:", action_categories, default=[], key=f"act_{is_alt_mode}", placeholder="All Actions")

    filtered_df = combined_df.copy()
    if game_col and selected_matchups:
        filtered_df = filtered_df[filtered_df[game_col].astype(str).isin(selected_matchups)]
    if team_col and selected_teams:
        filtered_df = filtered_df[filtered_df[team_col].astype(str).isin(selected_teams)]
    if pos_col and selected_positions:
        pos_pattern = "|".join([re.escape(p) for p in selected_positions])
        filtered_df = filtered_df[filtered_df[pos_col].astype(str).str.contains(pos_pattern, case=False, na=False)]
    if selected_books:
        filtered_df = filtered_df[filtered_df["Book"].astype(str).isin(selected_books)]
    if action_col and selected_actions:
        action_pattern = "|".join([re.escape(a) for a in selected_actions])
        filtered_df = filtered_df[filtered_df[action_col].astype(str).str.contains(action_pattern, case=False, na=False)]

    prop_rows = []
    for _, r in filtered_df.iterrows():
        if is_alt_mode:
            odds_check = str(r.get("Odds", "-")).strip()
            if odds_check in ["-", "", "nan", "None"]:
                continue
            try:
                odds_num_chk = float(odds_check.replace("+", "").strip())
                if odds_num_chk > 180:
                    continue
            except:
                continue
            try:
                mp_chk_raw = r.get("Model Win Prob")
                mp_chk_f = float(str(mp_chk_raw).replace("%", "").strip())
                mp_chk_norm = mp_chk_f if abs(mp_chk_f) <= 1.0 else mp_chk_f / 100.0
                if mp_chk_norm < 0.45:
                    continue
            except:
                pass

        p_name, line_f, clean_display_line = extract_sanitized_prop_and_line(r)
        if not p_name or line_f is None: continue

        proj = r.get("Calibrated Proj")
        if pd.isna(proj) or str(proj).strip().lower() in ["nan", "none", "", "unposted"]:
            proj = r.get("Projection")
        if pd.isna(proj) or str(proj).strip().lower() in ["nan", "none", "", "unposted"]: continue

        try:
            proj_f = float(proj)
            player_name = str(r["Player"]).strip()
            team_name = str(r.get(team_col, "")).strip()
            pos_val = str(r.get(pos_col, "")).strip()
            book = str(r.get("Book", "DraftKings")).strip()
            grade_val = str(r.get("Grade", "A")).strip()
            
            game_str = str(r.get("Matchup", r.get("Game", ""))).strip()
            game_time_str = str(r.get("Game Time", r.get("GameTime", r.get("Kickoff", "")))).strip()
            
            raw_role = str(r.get("Role Alert", "")).strip()
            role_alert = "" if raw_role.lower() in ["nan", "none", "", "null"] else raw_role
            
            side = str(r.get("Side", "Over")).strip()
            if not side or side.lower() in ["nan", "none"]: side = "Over"
            
            odds_val = r.get("Odds", "-")
            book_prob_raw = r.get("Book Win Prob", "-")
            model_prob = r.get("Model Win Prob", "-")
            ev = r.get("EV", "-")
            act = str(r.get("Action", "-"))
            last_5 = str(r.get("Last 5", "-"))
            dvp_val = str(r.get("Def vs Pos", "-"))
            script_env = str(r.get("Game Script", "Standard"))
            hist_sig = str(r.get("History Signal", "-"))
            live_sig = str(r.get("Live Signal", "-"))

            calc_bp = get_or_calculate_book_prob(book_prob_raw, odds_val)
            book_prob_str = format_percentage(calc_bp) if calc_bp is not None else ("Unposted" if odds_val in ["-", "nan", "None", ""] else "-")

            prob_delta_str = None
            if calc_bp is not None and str(model_prob).strip() not in ["-", "nan", ""]:
                try:
                    mp_f = float(str(model_prob).replace("%","").strip())
                    mp_norm = mp_f if abs(mp_f) <= 1.0 else mp_f / 100.0
                    prob_delta_str = f"{(mp_norm - calc_bp):+.1%}"
                except:
                    pass

            margin_calc = round(proj_f - line_f, 1) if side == "Over" else round(line_f - proj_f, 1)

            prop_rows.append({
                "Player": player_name,
                "Team": team_name,
                "Position": pos_val,
                "Book": book,
                "Prop Label": f"{p_name} [{book}]",
                "Prop Name": str(p_name),
                "Clean_Display_Line": clean_display_line,
                "Vegas Line": line_f,
                "Odds": format_american_odds(odds_val),
                "Book Win Prob": book_prob_str,
                "_raw_book_prob": calc_bp if calc_bp is not None else 0.5,
                "Model Projection": proj_f,
                "Grade": grade_val,
                "Game": game_str,
                "Matchup": game_str,
                "Game Time": game_time_str,
                "Role Alert": role_alert,
                "Last 5": last_5,
                "Def vs Pos": dvp_val,
                "Pick": side,
                "Margin": margin_calc,
                "EV": format_percentage(ev, is_ev=True),
                "Win Prob": format_percentage(model_prob),
                "Prob Delta": prob_delta_str,
                "Action": act,
                "Game Script": script_env,
                "History Signal": hist_sig,
                "Live Signal": live_sig
            })
        except:
            pass

    if not prop_rows:
        st.info("No props matching these filter criteria.")
        return

    raw_props_df = pd.DataFrame(prop_rows).drop_duplicates(subset=["Player", "Prop Label", "Vegas Line"])
    props_df = tag_best_line_advantages(raw_props_df)

    if selected_prop_filters:
        cat_masks = []
        for prop_cat in selected_prop_filters:
            if prop_cat == "Passing Yards":
                cat_masks.append(props_df["Prop Name"].str.contains("Pass Yds|Passing Yards", case=False, na=False))
            elif prop_cat == "Pass Attempts":
                cat_masks.append(props_df["Prop Name"].str.contains("Pass Att|Passing Attempts", case=False, na=False))
            elif prop_cat == "Pass Completions":
                cat_masks.append(props_df["Prop Name"].str.contains("Pass Comp|Completions", case=False, na=False))
            elif prop_cat == "Rushing Yards":
                cat_masks.append(props_df["Prop Name"].str.contains("Rush Yds|Rushing Yards", case=False, na=False) & ~props_df["Prop Name"].str.contains(r"Rush\+Rec", case=False, na=False))
            elif prop_cat == "Rush Attempts":
                cat_masks.append(props_df["Prop Name"].str.contains("Rush Att|Carries|Rushing Attempts", case=False, na=False))
            elif prop_cat == "Receiving Yards":
                cat_masks.append(props_df["Prop Name"].str.contains("Rec Yds|Receiving Yards", case=False, na=False) & ~props_df["Prop Name"].str.contains(r"Rush\+Rec", case=False, na=False))
            elif prop_cat == "Receptions":
                cat_masks.append(props_df["Prop Name"].str.contains("Recs|Receptions", case=False, na=False))
        if cat_masks:
            combined_cat_mask = cat_masks[0]
            for m in cat_masks[1:]:
                combined_cat_mask = combined_cat_mask | m
            props_df = props_df[combined_cat_mask]

    if props_df.empty:
        st.info("No props available under this filter.")
        return

    selected_dk_bets = []
    selected_fd_bets = []

    for _, r_check in props_df.iterrows():
        chk_id = f"chk_{r_check['Player']}_{r_check['Book']}_{r_check['Prop Name']}_{format_clean_decimal(r_check['Vegas Line'])}_{is_alt_mode}"
        if st.session_state.get(chk_id, False):
            line_display_clean = r_check.get("Clean_Display_Line", "")
            if "+" in line_display_clean:
                bet_line = f"{r_check['Player']} {line_display_clean}"
            else:
                bet_line = format_gambly_bet_string(r_check['Player'], r_check['Pick'], r_check['Vegas Line'], r_check['Clean_Display_Line'])
            
            if r_check['Book'] == 'DraftKings': selected_dk_bets.append(bet_line)
            elif r_check['Book'] == 'FanDuel': selected_fd_bets.append(bet_line)

    selected_dk_bets = list(dict.fromkeys(selected_dk_bets))
    selected_fd_bets = list(dict.fromkeys(selected_fd_bets))

    with st.expander("📋 Interactive Gambly Slips (Tap '➕ Add to Slip' Below)", expanded=(len(selected_dk_bets) > 0 or len(selected_fd_bets) > 0)):
        col_clear, _ = st.columns([1, 4])
        with col_clear:
            if st.button("🗑️ Clear Selected Slips", key=f"clr_slips_{is_alt_mode}"):
                for k in list(st.session_state.keys()):
                    if k.startswith("chk_"): st.session_state[k] = False
                st.rerun()

        col_dk_slip, col_fd_slip = st.columns(2)
        with col_dk_slip:
            st.markdown("<span style='color:#00E676; font-weight:800;'>🟢 DraftKings Slip</span>", unsafe_allow_html=True)
            if selected_dk_bets:
                st.code("\n".join(selected_dk_bets), language="text")
            else:
                st.caption("No DraftKings bets selected yet.")

        with col_fd_slip:
            st.markdown("<span style='color:#0091FF; font-weight:800;'>🔵 FanDuel Slip</span>", unsafe_allow_html=True)
            if selected_fd_bets:
                st.code("\n".join(selected_fd_bets), language="text")
            else:
                st.caption("No FanDuel bets selected yet.")

    unique_players = sorted(props_df["Player"].unique())

    for player in unique_players:
        p_props = props_df[props_df["Player"] == player]
        team_tag = p_props["Team"].iloc[0] if not p_props.empty else ""
        depth_tag = p_props["Position"].iloc[0] if not p_props.empty and p_props["Position"].iloc[0] else ""
        player_depth_label = f"{depth_tag} • {team_tag}" if depth_tag else f"{team_tag}"
        headshot_url = get_headshot_url(player)

        grouped_props = p_props.groupby("Prop Name")
        prop_names_list = list(grouped_props.groups.keys())

        for prop_name in prop_names_list:
            p_group = grouped_props.get_group(prop_name)
            dk_row = p_group[p_group["Book"] == "DraftKings"]
            fd_row = p_group[p_group["Book"] == "FanDuel"]

            col_dk, col_fd = st.columns(2)
            with col_dk:
                if not dk_row.empty:
                    r_dk = dk_row.iloc[0]
                    chk_key_dk = f"chk_{r_dk['Player']}_{r_dk['Book']}_{r_dk['Prop Name']}_{format_clean_decimal(r_dk['Vegas Line'])}_{is_alt_mode}"
                    render_props_cash_book_card(r_dk, player, player_depth_label, headshot_url, chk_key_dk, is_alt_mode=is_alt_mode)
                else:
                    st.markdown(f'<div style="background:#0C111C; border:1.5px dashed #1E283D; border-radius:14px; padding:32px; text-align:center; color:#94A3B8; margin-bottom:16px;"><span style="color:#00E676; font-weight:800;">🟢 DraftKings</span>: No line posted for {prop_name} ({player})</div>', unsafe_allow_html=True)
            with col_fd:
                if not fd_row.empty:
                    r_fd = fd_row.iloc[0]
                    chk_key_fd = f"chk_{r_fd['Player']}_{r_fd['Book']}_{r_fd['Prop Name']}_{format_clean_decimal(r_fd['Vegas Line'])}_{is_alt_mode}"
                    render_props_cash_book_card(r_fd, player, player_depth_label, headshot_url, chk_key_fd, is_alt_mode=is_alt_mode)
                else:
                    st.markdown(f'<div style="background:#0C111C; border:1.5px dashed #1E283D; border-radius:14px; padding:32px; text-align:center; color:#94A3B8; margin-bottom:16px;"><span style="color:#0091FF; font-weight:800;">🔵 FanDuel</span>: No line posted for {prop_name} ({player})</div>', unsafe_allow_html=True)

    st.markdown("""
        <div style="text-align:center; margin: 36px 0 20px 0;">
            <a href="#top_of_page" style="background:#151D2A; border:1.5px solid #2B3A52; color:#FFFFFF; padding:10px 24px; border-radius:24px; text-decoration:none; font-weight:800; font-size:0.9rem; box-shadow:0 4px 12px rgba(0,0,0,0.4);">
                ⬆️ Back to Top
            </a>
        </div>
    """, unsafe_allow_html=True)

# ==============================================================================
# SCREEN 1: PRO VISUALIZER (OVER / UNDER)
# ==============================================================================
if app_mode == "📊 Pro Visualizer: Over / Under":
    render_screen_header("📊 Pro Visualizer: Over / Under")
    ou_df = load_visualizer_data(["Top DK OU", "Top FD OU"])
    if ou_df.empty:
        st.warning("No Over/Under props found in this workbook.")
    else:
        render_prop_visualizer(ou_df, is_alt_mode=False)

# ==============================================================================
# SCREEN 2: PRO VISUALIZER (ALT LINES)
# ==============================================================================
elif app_mode == "⚡ Pro Visualizer: Alt Lines":
    render_screen_header("⚡ Pro Visualizer: Alt Lines")
    alt_df = load_visualizer_data(["Top DK Alt Lines", "Top FD Alt Lines"])
    if alt_df.empty:
        st.warning("No Alt Line props found in this workbook.")
    else:
        render_prop_visualizer(alt_df, is_alt_mode=True)

# ==============================================================================
# SCREEN 3: BEST OF THE BEST (WITH MATCHUP DISPLAY INCLUDED)
# ==============================================================================
elif app_mode == "💎 Best of the Best (Top Edges)":
    render_screen_header("💎 Best of the Best (Top Conviction Plays)")
    all_curated = load_visualizer_data(["Top DK OU", "Top FD OU", "Top DK Alt Lines", "Top FD Alt Lines"])
    
    if all_curated.empty:
        st.warning("No plays available.")
    else:
        sanitized_plays = []
        for _, r_cand in all_curated.iterrows():
            odds_str_check = str(r_cand.get("Odds", "-")).strip()
            if odds_str_check in ["-", "", "nan", "None"]:
                continue

            act_up = str(r_cand.get("Action", "")).upper()
            if "SKIP" in act_up or "CAUTION" in act_up:
                continue

            is_alt_row = pd.notna(r_cand.get("Milestone (Alt Line)")) and pd.isna(r_cand.get("Prop"))
            p_n, line_f, clean_display_line = extract_sanitized_prop_and_line(r_cand)
            if not p_n or line_f is None: continue
            
            proj = r_cand.get("Calibrated Proj")
            if pd.isna(proj) or str(proj).strip().lower() in ["nan", "none", "", "unposted"]:
                proj = r_cand.get("Projection")
            if pd.isna(proj) or str(proj).strip().lower() in ["nan", "none", "", "unposted"]: continue
                
            try:
                ev_str = str(r_cand.get("EV", "-")).replace("%", "").strip()
                ev_f = float(ev_str)
                if ev_f > 1.0:
                    ev_f = ev_f / 100.0
                
                m_prob_raw = r_cand.get("Model Win Prob")
                m_prob_f = float(str(m_prob_raw).replace("%", "").strip()) if pd.notna(m_prob_raw) else 0.50
                m_prob_norm = m_prob_f if abs(m_prob_f) <= 1.0 else m_prob_f / 100.0

                b_prob_calc = get_or_calculate_book_prob(r_cand.get("Book Win Prob"), r_cand.get("Odds"))

                raw_pos = r_cand.get("Pos")
                if pd.isna(raw_pos) or str(raw_pos).strip().lower() in ["", "nan", "none"]:
                    raw_pos = r_cand.get("Position")
                pos_clean = "" if (pd.isna(raw_pos) or str(raw_pos).strip().lower() in ["", "nan", "none"]) else str(raw_pos).strip()

                r_cand_copy = r_cand.copy()
                r_cand_copy["Clean_Prop"] = p_n
                r_cand_copy["Clean_Display_Line"] = clean_display_line
                r_cand_copy["Clean_Line"] = line_f
                r_cand_copy["_ev_val"] = ev_f
                r_cand_copy["_model_prob"] = m_prob_norm
                r_cand_copy["_book_prob"] = b_prob_calc if b_prob_calc is not None else 0.50
                r_cand_copy["_is_alt"] = is_alt_row
                r_cand_copy["_is_dual"] = "DUAL CONFIRMED" in str(r_cand.get("Live Signal", "")).upper()
                r_cand_copy["_grade"] = str(r_cand.get("Grade", "B")).strip().upper()
                r_cand_copy["Position"] = pos_clean
                sanitized_plays.append(r_cand_copy)
            except:
                pass

        if not sanitized_plays:
            st.warning("No valid plays found.")
            st.stop()

        clean_curated_df = pd.DataFrame(sanitized_plays)

        c_mode = st.radio(
            "Filter Conviction Style:",
            [
                "🛡️ High Probability Value (Standard O/U • Win Prob ≥ 52% • Grade A/B) — Best for Straight Bets",
                "🚀 Plus-Money Ceiling Flyers (Includes Alt Lines • Win Prob ≥ 45%)"
            ],
            index=0
        )

        if "High Probability" in c_mode:
            best_plays = clean_curated_df[
                (~clean_curated_df["_is_alt"]) &
                (~clean_curated_df["Action"].astype(str).str.contains("SMALL", case=False, na=False)) &
                (clean_curated_df["_model_prob"] >= 0.52) & 
                (clean_curated_df["_book_prob"] >= 0.45) &
                (clean_curated_df["_ev_val"] >= 0.03) &
                (clean_curated_df["_grade"].isin(["A", "B"]))
            ].sort_values(by=["_is_dual", "_ev_val"], ascending=[False, False]).drop_duplicates(subset=["Player", "Clean_Prop", "Clean_Line", "Book"]).head(15)
        else:
            best_plays = clean_curated_df[
                (clean_curated_df["_model_prob"] >= 0.45) &
                (clean_curated_df["_book_prob"] >= 0.35) &
                (
                    clean_curated_df["Action"].astype(str).str.contains("MAX|DUAL|ANCHOR|STRONG|BOOSTER", case=False, na=False) |
                    (clean_curated_df["_ev_val"] >= 0.06)
                )
            ].sort_values(by=["_is_dual", "_ev_val"], ascending=[False, False]).drop_duplicates(subset=["Player", "Clean_Prop", "Clean_Line", "Book"]).head(15)

        if best_plays.empty:
            st.info("No plays currently clearing the selected conviction threshold.")
        else:
            with st.expander("📋 Gambly Copy Slip (Clean Format by Sportsbook)", expanded=True):
                best_c_book = st.selectbox(
                    "Select Sportsbook for Copy Slip:",
                    ["DraftKings", "FanDuel", "All Books (Combined)"],
                    key="best_copy_book_select"
                )
                
                b_slip_df = best_plays.copy()
                if best_c_book != "All Books (Combined)":
                    b_slip_df = b_slip_df[b_slip_df["Book"] == best_c_book]
                    
                b_slip_lines = []
                for _, r_best in b_slip_df.iterrows():
                    p = str(r_best["Player"]).strip()
                    side = "Over" if pd.isna(r_best.get("Side")) or str(r_best.get("Side")).strip().lower() in ["nan", "none", ""] else str(r_best.get("Side")).strip()
                    line = format_clean_decimal(r_best["Clean_Line"])
                    prop = str(r_best["Clean_Prop"]).strip()
                    
                    bet_str = format_gambly_bet_string(p, side, line, prop)
                    if bet_str and "nan" not in bet_str.lower():
                        b_slip_lines.append(bet_str)
                        
                b_slip_lines = list(dict.fromkeys(b_slip_lines))
                
                if b_slip_lines:
                    st.caption(f"Showing **{len(b_slip_lines)}** {best_c_book} bets (Click icon in top-right to copy):")
                    st.code("\n".join(b_slip_lines), language="text")
                else:
                    st.info(f"No bets found for {best_c_book}.")

            for rank, (_, row) in enumerate(best_plays.iterrows(), 1):
                p_name = row["Player"]
                prop_n = row["Clean_Prop"]
                line_display = format_clean_decimal(row["Clean_Line"])
                display_label = row.get("Clean_Display_Line", f"{line_display} {prop_n}")
                book_s = get_book_styled(row["Book"])
                headshot_url = get_headshot_url(p_name)
                pos_str = str(row.get("Position", "")).strip()
                pos_badge = f" <span style='font-size:0.85rem; color:#00E676;'>({pos_str})</span>" if (pos_str and pos_str.lower() != "none") else ""

                side_raw = str(row.get("Side", "")).strip()
                side_clean = "Over" if not side_raw or side_raw.lower() in ["nan", "none"] else side_raw

                odds_clean = format_american_odds(row.get("Odds", "-"))
                odds_str = f" ({odds_clean})" if odds_clean != "-" else ""

                calc_bp_best = get_or_calculate_book_prob(row.get("Book Win Prob"), row.get("Odds"))
                book_prob = format_percentage(calc_bp_best) if calc_bp_best is not None else "-"
                
                b_color = "#00E676" if (calc_bp_best is not None and calc_bp_best >= 0.50) else "#FF3B30"
                m_color_prob = "#00E676" if row.get("_model_prob", 0.5) >= 0.50 else "#FF3B30"

                model_prob = format_percentage(row.get("_model_prob"))
                ev_clean = format_percentage(row.get("EV"), is_ev=True)

                proj_val = float(row.get('Calibrated Proj', row.get('Projection', 0)))
                line_f_val = float(row.get('Clean_Line', 0))
                margin_val = round(proj_val - line_f_val, 1) if side_clean == "Over" else round(line_f_val - proj_val, 1)
                is_pos = margin_val >= 0
                m_color = "#00E676" if is_pos else "#FF3B30"
                m_bg = "#00E67610" if is_pos else "#FF3B3010"
                m_border = "#00E67680" if is_pos else "#FF3B3080"

                if "+" in display_label:
                    full_pick_string = display_label
                else:
                    full_pick_string = f"{side_clean} {line_display} {display_label}"

                game_str = str(row.get("Matchup", row.get("Game", ""))).strip()
                game_time_str = format_short_gametime(row.get("Game Time", row.get("GameTime", "")))
                time_matchup_line = f"{game_time_str} • {game_str}" if (game_time_str and game_str) else (game_str or game_time_str)
                best_role_badges = render_role_alert_badges_html(row.get("Role Alert", ""), pick_side=side_clean, team_abbr=str(row.get("Team", "")).strip())
                act_txt = row.get("Action", "STRONG BET")
                act_bg, act_fg, act_brd = get_action_stoplight_style(act_txt)

                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([1, 4, 3, 3])
                    with c1:
                        if headshot_url: st.image(headshot_url, width=65)
                        else: st.markdown("### 🏈")
                    with c2:
                        st.markdown(f"<div style='font-size:1.15rem; font-weight:800; color:#FFFFFF;'>#{rank} {p_name}{pos_badge}</div>", unsafe_allow_html=True)
                        if time_matchup_line:
                            st.markdown(f"<div style='font-size:0.82rem; font-weight:700; color:#FFFFFF; margin-bottom:3px;'>⚔️ {time_matchup_line}</div>", unsafe_allow_html=True)
                        if best_role_badges:
                            st.markdown(best_role_badges, unsafe_allow_html=True)
                        st.markdown(f"📌 {prop_n} [{book_s}]", unsafe_allow_html=True)
                        st.markdown(f"<span style='display:inline-block; margin-top:4px; font-size:11px; font-weight:800; color:{act_fg}; background:{act_bg}; border:1px solid {act_brd}; padding:2px 8px; border-radius:4px;'>{act_txt}</span>", unsafe_allow_html=True)
                    with c3:
                        st.markdown(f"<div style='font-size:1.10rem; font-weight:800; color:#FFFFFF;'>{full_pick_string} <span style='color:#94A3B8; font-weight:600;'>{odds_str}</span></div>", unsafe_allow_html=True)
                        st.markdown(f"<span style='font-size:12.5px; font-weight:800; color:{m_color}; background:{m_bg}; padding:3px 8px; border-radius:5px; border:1px solid {m_border};'>Margin: {margin_val:+0.1f}</span>", unsafe_allow_html=True)
                    with c4:
                        st.markdown(f"<div style='font-size:1.25rem; font-weight:800; color:#00E676;'>{ev_clean} EV</div>", unsafe_allow_html=True)
                        st.markdown(f"<div style='font-size:0.85rem; color:#94A3B8;'>Win Prob: <b style='color:{m_color_prob};'>{model_prob}</b> (Book: <b style='color:{b_color};'>{book_prob}</b>)</div>", unsafe_allow_html=True)

# ==============================================================================
# SCREEN 4: SUNDAY ROUND ROBIN (1 BEST RECEPTION PER GAME)
# ==============================================================================
elif app_mode == "🎯 Sunday Round Robin (Receptions)":
    render_screen_header("🎯 Sunday Round Robin (Best Receptions)")

    slate_dt = parse_slate_date(selected_file)
    if slate_dt:
        if slate_dt.weekday() == 6:
            st.success(f"📅 Sunday Slate Active: **{slate_dt.strftime('%A, %b %-d, %Y')}** (`{selected_file}`) — Selecting the #1 highest-conviction Reception leg from each game.")
        else:
            st.warning(f"ℹ️ Note: `{selected_file}` is a **{slate_dt.strftime('%A')}** slate (not Sunday). Select a Sunday `.xlsx` file in the sidebar for the full Sunday slate — still showing 1 best Reception leg per game here.")

    rr_c1, rr_c2, rr_c3 = st.columns([1, 1.2, 1.2])
    with rr_c1:
        rr_book = st.selectbox("🎰 Sportsbook:", ["DraftKings", "FanDuel", "Best Line (DK or FD)"], index=0, key="rr_book_sel")
    with rr_c2:
        rr_mode = st.selectbox("📊 Prop Pool:", ["OU + Alt Lines (Recommended)", "Over / Under Only", "Alt Lines Only"], index=0, key="rr_mode_sel")
    with rr_c3:
        rr_prob_choice = st.selectbox("🎯 Min Win Prob:", ["60%+ (Round Robin Sweet Spot)", "65%+ (Ultra-Safe Anchors)", "50%+ (Include All +EV)"], index=0, key="rr_prob_sel")

    min_prob_thresh = 0.65 if "65%" in rr_prob_choice else (0.50 if "50%" in rr_prob_choice else 0.60)

    target_sheets = []
    if rr_mode != "Alt Lines Only":
        target_sheets.extend(["Top DK OU", "Top FD OU"])
    if rr_mode != "Over / Under Only":
        target_sheets.extend(["Top DK Alt Lines", "Top FD Alt Lines"])

    rr_raw = load_visualizer_data(target_sheets)
    if rr_raw.empty:
        st.warning("No Reception props found in this slate.")
    else:
        rr_candidates = []
        all_games_seen = set()

        for _, r_cand in rr_raw.iterrows():
            game_str = str(r_cand.get("Matchup", r_cand.get("Game", ""))).strip()
            if game_str and game_str.lower() not in ["nan", "none", ""]:
                all_games_seen.add(game_str)

            if rr_book != "Best Line (DK or FD)" and str(r_cand.get("Book", "")).strip() != rr_book:
                continue

            odds_str_check = str(r_cand.get("Odds", "-")).strip()
            if odds_str_check in ["-", "", "nan", "None"]:
                continue

            p_n, line_f, clean_display_line = extract_sanitized_prop_and_line(r_cand)
            if not p_n or line_f is None:
                continue
            if not re.search(r"(recs|receptions)", str(p_n), re.IGNORECASE) or re.search(r"rush\+rec", str(p_n), re.IGNORECASE):
                continue

            action_str = str(r_cand.get("Action", ""))
            if "SKIP" in action_str.upper():
                continue

            proj = r_cand.get("Calibrated Proj")
            if pd.isna(proj) or str(proj).strip().lower() in ["nan", "none", "", "unposted"]:
                proj = r_cand.get("Projection")
            if pd.isna(proj) or str(proj).strip().lower() in ["nan", "none", "", "unposted"]:
                continue

            try:
                ev_f = float(str(r_cand.get("EV", "-")).replace("%", "").strip())
                if ev_f > 1.0:
                    ev_f = ev_f / 100.0
                if ev_f <= 0.0:
                    continue

                m_prob_raw = r_cand.get("Model Win Prob")
                m_prob_f = float(str(m_prob_raw).replace("%", "").strip()) if pd.notna(m_prob_raw) else 0.50
                m_prob_norm = m_prob_f if abs(m_prob_f) <= 1.0 else m_prob_f / 100.0
                if m_prob_norm < min_prob_thresh:
                    continue

                b_prob_calc = get_or_calculate_book_prob(r_cand.get("Book Win Prob"), r_cand.get("Odds"))

                side_raw = str(r_cand.get("Side", "")).strip()
                side_clean = "Over" if not side_raw or side_raw.lower() in ["nan", "none"] else side_raw
                sfs_val = int(float(r_cand.get("SFS", 1))) if pd.notna(r_cand.get("SFS")) else 1
                if side_clean == "Over" and sfs_val >= 3:
                    continue

                grade_val = str(r_cand.get("Grade", "B")).strip()
                pos_val = str(r_cand.get("Pos", r_cand.get("Position", ""))).strip()
                role_alert = str(r_cand.get("Role Alert", "")).strip()
                if role_alert.lower() in ["nan", "none", "", "null"]:
                    role_alert = ""
                live_sig = str(r_cand.get("Live Signal", "-")).strip()
                hist_sig = str(r_cand.get("History Signal", "-")).strip()
                synergy_sig = str(r_cand.get("Script Synergy", "Standard")).strip()
                last_5_raw = str(r_cand.get("Last 5", "")).strip()

                s_list = parse_last_5(last_5_raw)
                l5_rate = (sum(game_is_hit(x, float(line_f), side_clean) for x in s_list) / len(s_list)) if s_list else 0.50

                reasons = []
                score = (m_prob_norm * 100.0) + (min(ev_f, 0.30) * 80.0)
                if grade_val == "A":
                    score += 10.0
                    reasons.append("Grade A")
                elif grade_val == "B":
                    score += 5.0
                    reasons.append("Grade B")
                elif grade_val in ("C", "D"):
                    score -= 15.0

                if s_list:
                    score += l5_rate * 12.0
                    hits_cnt = sum(game_is_hit(x, float(line_f), side_clean) for x in s_list)
                    if l5_rate >= 0.75:
                        reasons.append(f"{hits_cnt}/{len(s_list)} L5")

                if any(pos_val.startswith(p_st) for p_st in ["WR1", "WR2", "TE1", "RB1"]):
                    score += 4.0
                elif any(x in pos_val for x in ["WR4", "WR5", "TE3", "RB3"]):
                    score -= 8.0

                ra_low = role_alert.lower()
                if side_clean == "Over" and ("chasing points" in ra_low or "pass-heavy" in ra_low):
                    score += 8.0
                    reasons.append("Pass-Heavy Underdog")
                if side_clean == "Over" and "short-pass favorite" in ra_low:
                    score += 8.0
                    reasons.append("Short-Pass Favorite")
                if side_clean == "Over" and "vacated" in ra_low:
                    score += 8.0
                    reasons.append("Vacated Vol")
                if "trailing script risk" in ra_low or "caution" in action_str.lower():
                    score -= 6.0

                if "DUAL CONFIRMED" in live_sig:
                    score += 6.0
                    reasons.append("Dual Confirmed")
                elif "MARKET LAG" in live_sig:
                    score += 5.0
                    reasons.append("Market Lag")
                if "SHARP ALIGN" in synergy_sig:
                    score += 4.0
                    reasons.append("Sharp $ Align")
                if "IMPROVED" in hist_sig:
                    score += 4.0
                    reasons.append("Price Improved")

                r_cand_copy = r_cand.copy()
                r_cand_copy["Game"] = game_str
                r_cand_copy["Clean_Prop"] = p_n
                r_cand_copy["Clean_Display_Line"] = clean_display_line
                r_cand_copy["Clean_Line"] = line_f
                r_cand_copy["_ev_val"] = ev_f
                r_cand_copy["_model_prob"] = m_prob_norm
                r_cand_copy["_book_prob"] = b_prob_calc if b_prob_calc is not None else 0.5
                r_cand_copy["_rr_score"] = round(score, 1)
                r_cand_copy["_rr_reasons"] = " • ".join(reasons) if reasons else "Model + EV Leader"
                r_cand_copy["_side_clean"] = side_clean
                r_cand_copy["Role Alert"] = role_alert
                rr_candidates.append(r_cand_copy)
            except:
                pass

        if not rr_candidates:
            st.info(f"No Reception props cleared {int(min_prob_thresh*100)}% Win Prob & +EV for `{rr_book}`. Try lowering Min Win Prob or switching Sportsbook.")
        else:
            rr_df = pd.DataFrame(rr_candidates)
            rr_df.sort_values(by=["_rr_score", "_model_prob", "_ev_val"], ascending=[False, False, False], inplace=True)
            best_per_game = rr_df.drop_duplicates(subset=["Game"], keep="first").copy()

            if "GameSortKey" in best_per_game.columns:
                best_per_game.sort_values(by=["GameSortKey", "Game"], ascending=[True, True], inplace=True)
            else:
                best_per_game.sort_values(by=["Game Time", "Game"], ascending=[True, True], inplace=True)

            rr_slip_lines = []
            checked_probs = []
            for _, r_rr in best_per_game.iterrows():
                rr_chk_key = f"rr_{selected_file}_{rr_book}_{rr_mode}_{rr_prob_choice}_{r_rr['Game']}_{r_rr['Player']}_{r_rr['Clean_Line']}"
                if st.session_state.get(rr_chk_key, True):
                    p_str = str(r_rr["Player"]).strip()
                    s_str = str(r_rr["_side_clean"]).strip()
                    l_str = format_clean_decimal(r_rr["Clean_Line"])
                    pr_str = str(r_rr["Clean_Prop"]).strip()
                    disp_lbl = str(r_rr.get("Clean_Display_Line", ""))
                    if "+" in disp_lbl:
                        bet_str = f"{p_str} {disp_lbl}"
                    else:
                        bet_str = format_gambly_bet_string(p_str, s_str, l_str, pr_str)
                    if bet_str and "nan" not in bet_str.lower():
                        rr_slip_lines.append(bet_str)
                        checked_probs.append(float(r_rr["_model_prob"]))

            rr_slip_lines = list(dict.fromkeys(rr_slip_lines))
            n_legs = len(rr_slip_lines)
            combo_2 = math.comb(n_legs, 2) if n_legs >= 2 else 0
            combo_3 = math.comb(n_legs, 3) if n_legs >= 3 else 0
            combo_4 = math.comb(n_legs, 4) if n_legs >= 4 else 0
            avg_leg_p = (sum(checked_probs) / n_legs) if n_legs > 0 else 0.0

            with st.expander(f"📋 Gambly Round Robin Copy Slip ({n_legs} Games Selected)", expanded=True):
                rr_btn_col, rr_stat_col = st.columns([1, 4])
                with rr_btn_col:
                    if st.button("🔄 Reset All Games", key="rr_reset_btn"):
                        prefix = f"rr_{selected_file}_"
                        for k in list(st.session_state.keys()):
                            if k.startswith(prefix):
                                st.session_state[k] = True
                        st.rerun()
                with rr_stat_col:
                    if n_legs >= 2:
                        st.markdown(
                            f"<div style='padding-top:6px; font-size:0.92rem; font-weight:700; color:#94A3B8;'>"
                            f"Book: <b style='color:#FFFFFF;'>{rr_book}</b> &nbsp;|&nbsp; "
                            f"Avg Leg Win Prob: <b style='color:#00E676;'>{avg_leg_p:.1%}</b> &nbsp;|&nbsp; "
                            f"Combos — By 2s: <b style='color:#FFFFFF;'>{combo_2}</b> • By 3s: <b style='color:#FFFFFF;'>{combo_3}</b>"
                            f"{f' • By 4s: <b style=\"color:#FFFFFF;\">{combo_4}</b>' if combo_4 > 0 else ''}"
                            f"</div>",
                            unsafe_allow_html=True
                        )

                if rr_slip_lines:
                    st.code("\n".join(rr_slip_lines), language="text")
                else:
                    st.info("No games currently checked. Check at least 2 games below to build your Round Robin.")

            for rank, (_, row) in enumerate(best_per_game.iterrows(), 1):
                p_name = row["Player"]
                prop_n = row["Clean_Prop"]
                line_display = format_clean_decimal(row["Clean_Line"])
                display_label = row.get("Clean_Display_Line", f"{line_display} {prop_n}")
                book_s = get_book_styled(row["Book"])
                headshot_url = get_headshot_url(p_name)
                pos_tag = str(row.get("Pos", row.get("Position", ""))).strip()
                team_tag = str(row.get("Team", "")).strip()
                depth_lbl = f"{pos_tag} • {team_tag}" if pos_tag else team_tag

                side_clean = row["_side_clean"]
                odds_clean = format_american_odds(row.get("Odds", "-"))
                odds_str = f" ({odds_clean})" if odds_clean != "-" else ""

                calc_bp = row["_book_prob"]
                book_prob = format_percentage(calc_bp)
                b_color = "#00E676" if calc_bp >= 0.50 else "#FF3B30"
                m_color_prob = "#00E676" if row["_model_prob"] >= 0.50 else "#FF3B30"
                model_prob = format_percentage(row["_model_prob"])
                ev_clean = format_percentage(row["_ev_val"], is_ev=True)

                proj_val = float(row.get('Calibrated Proj', row.get('Projection', 0)))
                line_f_val = float(row['Clean_Line'])
                margin_val = round(proj_val - line_f_val, 1) if side_clean == "Over" else round(line_f_val - proj_val, 1)
                is_pos = margin_val >= 0
                m_color = "#00E676" if is_pos else "#FF3B30"
                m_bg = "#00E67610" if is_pos else "#FF3B3010"
                m_border = "#00E67680" if is_pos else "#FF3B3080"

                full_pick_string = display_label if "+" in str(display_label) else f"{side_clean} {line_display} {display_label}"

                last_5_raw = str(row.get("Last 5", "")).strip()
                s_list = parse_last_5(last_5_raw)
                l5_badge = ""
                if s_list:
                    hits_c = sum(game_is_hit(x, line_f_val, side_clean) for x in s_list)
                    pct_l5 = round((hits_c / len(s_list)) * 100)
                    l5_col = "#00E676" if pct_l5 > 50 else ("#F59E0B" if pct_l5 == 50 else "#FF3B30")
                    l5_badge = f"<span style='color:{l5_col}; font-weight:800;'>Hit Rate: {pct_l5}% <span style='color:#FFFFFF;'>({hits_c}/{len(s_list)})</span></span> &nbsp;•&nbsp; L5: <span style='color:#CBD5E1;'>{last_5_raw}</span>"

                game_str = str(row.get("Game", "")).strip()
                game_time_str = format_short_gametime(row.get("Game Time", row.get("GameTime", "")))
                raw_gs_rr = str(row.get("Game Script", "Standard")).strip() or "Standard"
                game_script = raw_gs_rr if raw_gs_rr.lower().endswith("game") else f"{raw_gs_rr} Game"
                time_matchup_line = f"{game_time_str} • {game_str} • {game_script}" if game_time_str else f"{game_str} • {game_script}"
                rr_role_badges = render_role_alert_badges_html(row.get("Role Alert", ""), pick_side=side_clean, team_abbr=team_tag)
                grade_char = str(row.get("Grade", "A")).strip()
                grade_col = "#00E676" if grade_char in ['A', 'B'] else ("#F59E0B" if grade_char == 'C' else "#FF3B30")

                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([1, 4, 3, 3])
                    with c1:
                        if headshot_url: st.image(headshot_url, width=65)
                        else: st.markdown("### 🏈")
                    with c2:
                        st.markdown(f"<div style='font-size:1.15rem; font-weight:800; color:#FFFFFF;'>Game #{rank} • {p_name} <span style='font-size:0.85rem; color:#00E676;'>({depth_lbl})</span></div>", unsafe_allow_html=True)
                        st.markdown(f"<div style='font-size:0.82rem; font-weight:700; color:#FFFFFF; margin-bottom:4px;'>⚔️ {time_matchup_line}</div>", unsafe_allow_html=True)
                        if rr_role_badges:
                            st.markdown(rr_role_badges, unsafe_allow_html=True)
                        st.markdown(f"📌 {prop_n} [{book_s}] &nbsp;|&nbsp; Grade: <b style='color:{grade_col};'>{grade_char}</b> &nbsp;|&nbsp; <span style='color:#38BDF8; font-weight:700;'>Score: {row['_rr_score']}</span>", unsafe_allow_html=True)
                        st.caption(f"Why Picked: {row['_rr_reasons']} • Action: `{row.get('Action', 'STRONG BET')}`")
                    with c3:
                        st.markdown(f"<div style='font-size:1.15rem; font-weight:900; color:#FFFFFF;'>{full_pick_string} <span style='color:#94A3B8; font-weight:600;'>{odds_str}</span></div>", unsafe_allow_html=True)
                        st.markdown(f"<span style='font-size:12.5px; font-weight:800; color:{m_color}; background:{m_bg}; padding:3px 8px; border-radius:5px; border:1px solid {m_border};'>Proj: {format_clean_decimal(proj_val)} (Margin: {margin_val:+0.1f})</span>", unsafe_allow_html=True)
                        if l5_badge:
                            st.markdown(f"<div style='font-size:0.80rem; margin-top:6px;'>{l5_badge}</div>", unsafe_allow_html=True)
                    with c4:
                        st.markdown(f"<div style='font-size:1.25rem; font-weight:900; color:#00E676;'>{ev_clean} EV</div>", unsafe_allow_html=True)
                        st.markdown(f"<div style='font-size:0.88rem;'>Model Win: <b style='color:{m_color_prob};'>{model_prob}</b> (Book: <b style='color:{b_color};'>{book_prob}</b>)</div>", unsafe_allow_html=True)

                rr_chk_key = f"rr_{selected_file}_{rr_book}_{rr_mode}_{rr_prob_choice}_{row['Game']}_{row['Player']}_{row['Clean_Line']}"
                st.checkbox(f"✅ Include {p_name} ({game_str}) in Round Robin Slip", value=True, key=rr_chk_key)

            omitted_games = sorted(list(all_games_seen - set(best_per_game["Game"].unique())))
            if omitted_games:
                st.caption(f"ℹ️ {len(omitted_games)} game(s) omitted because no Reception prop on `{rr_book}` cleared {int(min_prob_thresh*100)}% Win Prob & +EV: {', '.join(omitted_games)}")

# ==============================================================================
# SCREEN 5: MASTER EV TABLES
# ==============================================================================
elif app_mode == "📋 Master EV Tables":
    render_screen_header("📋 Master EV Tables & Projections")

    tab_names = [s for s in excel_data.sheet_names if s != "How To Use"]
    if not tab_names:
        st.info("No sheets found in this workbook.")
        st.stop()
    tabs = st.tabs(tab_names)

    for i, sheet_name in enumerate(tab_names):
        with tabs[i]:
            df = pd.read_excel(excel_data, sheet_name=sheet_name)
            if df.empty:
                st.info("No data in this sheet.")
                continue

            tf1, tf2, tf3, tf4, tf5 = st.columns([1, 1, 1, 1, 2])
            with tf1:
                t_list = ["All Teams"] + sorted(df["Team"].dropna().astype(str).unique().tolist()) if "Team" in df.columns else ["All Teams"]
                f_team = st.selectbox(f"Team ({sheet_name}):", t_list, key=f"t_{sheet_name}")
            with tf2:
                pos_col = next((c for c in ["Pos", "Position"] if c in df.columns), None)
                p_list = ["All Positions", "QB", "RB", "WR", "TE"] if pos_col else ["All Positions"]
                f_pos = st.selectbox(f"Pos ({sheet_name}):", p_list, key=f"p_{sheet_name}")
            with tf3:
                side_list = ["All Sides", "Over", "Under"] if "Side" in df.columns else ["All Sides"]
                f_side = st.selectbox(f"Side ({sheet_name}):", side_list, key=f"s_{sheet_name}")
            with tf4:
                act_col = "Action" if "Action" in df.columns else None
                act_list = ["All Actions", "MAX BET", "ANCHOR", "STRONG BET"] if act_col else ["All Actions"]
                f_act = st.selectbox(f"Action ({sheet_name}):", act_list, key=f"a_{sheet_name}")
            with tf5:
                f_search = st.text_input(f"🔍 Search ({sheet_name}):", "", key=f"sr_{sheet_name}")

            if f_team != "All Teams" and "Team" in df.columns:
                df = df[df["Team"].astype(str) == f_team]
            if f_pos != "All Positions" and pos_col:
                df = df[df[pos_col].astype(str).str.contains(f_pos, case=False, na=False)]
            if f_side != "All Sides" and "Side" in df.columns:
                df = df[df["Side"].astype(str) == f_side]
            if f_act != "All Actions" and act_col:
                df = df[df["Action"].astype(str).str.contains(f_act, case=False, na=False)]
            if f_search:
                mask = df.astype(str).apply(lambda row: row.str.contains(f_search, case=False).any(), axis=1)
                df = df[mask]

            for col in df.columns:
                if "EV" in col or "Market EV" in col:
                    df[col] = df[col].apply(lambda x: format_percentage(x, is_ev=True))
                elif any(w in col for w in ["Prob", "Probability", "Win Prob"]):
                    df[col] = df[col].apply(lambda x: format_percentage(x, is_ev=False))
                elif any(w in col for w in ["Line", "Projection", "Calibrated Proj"]):
                    df[col] = df[col].apply(format_clean_decimal)
                elif col == "Odds":
                    df[col] = df[col].apply(format_american_odds)

            df = df.drop(columns=[c for c in ["GameSortKey", "SortScore", "CleanName", "_pk", "_ev_val"] if c in df.columns], errors='ignore')

            st.dataframe(df, use_container_width=True, height=380)
