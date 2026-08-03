from datetime import datetime

import pandas as pd
import streamlit as st
import h3
import plotly.express as px
import os


st.set_page_config(
    page_title="Uber NYC — Hot Zones",
    page_icon="🗽",
    layout="wide",
)

st.markdown(
    """
    <style>
    [data-testid="stMetricValue"] {
        text-align: center;
    }
    [data-testid="stMetricLabel"] {
        display: block;
        text-align: center; 
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DATA_PATH = os.environ.get("DATASET_PATH") or "../datasets/uber-dataset-in-nyc-4w.csv"
DATA_URL = "https://amzn-s3-nbillard-jedha.s3.amazonaws.com/certif_cdsd/B3_uber/uber-dataset-in-nyc-4w.csv"
H3_RESOLUTION_MIN = 6
H3_RESOLUTION_MAX = 11
H3_RESOLUTION_DEFAULT = 9
NYC_CENTER = {"lat": 40.7128, "lon": -74.0060}
DAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


@st.cache_data
def load_data():
    # En local le CSV est présent sur disque (généré par les notebooks).
    # Sur Streamlit Community Cloud le fichier n'est pas versionné (trop
    # volumineux pour le repo Git) : on le récupère depuis le bucket S3.
    source = DATA_PATH if os.path.exists(DATA_PATH) else DATA_URL
    df = pd.read_csv(source)
    df["Datetime"] = pd.to_datetime(df["Datetime"])
    return df


def h3_to_geojson(hex_ids):
    features = []
    for h in hex_ids:
        boundary = h3.cell_to_boundary(h)
        coords = [[lon, lat] for lat, lon in boundary]
        coords.append(coords[0])
        features.append({
            "type": "Feature",
            "id": h,
            "properties": {"h3_cell": h},
            "geometry": {"type": "Polygon", "coordinates": [coords]},
        })
    return {"type": "FeatureCollection", "features": features}


def compute_h3_zones(df, weekday: int, hour: int, min_count: int, resolution: int) -> pd.DataFrame:
    df_wh = df[(df["weekday"] == weekday) & (df["hour"] == hour)].copy()
    df_wh["h3_cell"] = [
        h3.latlng_to_cell(lat, lon, resolution)
        for lat, lon in zip(df_wh["Lat"], df_wh["Lon"])
    ]
    hex_counts = df_wh.groupby("h3_cell").size().reset_index(name="n_pickups")
    hex_counts = hex_counts[hex_counts["n_pickups"] >= min_count]
    return hex_counts


df = load_data()

# --- Session state (défauts = jour/heure actuels) ---
now = datetime.now()
if "day_filter" not in st.session_state:
    st.session_state.day_filter = DAYS[now.weekday()]
if "hour_filter" not in st.session_state:
    st.session_state.hour_filter = now.hour
if "min_count_filter" not in st.session_state:
    st.session_state.min_count_filter = 5
if "resolution_filter" not in st.session_state:
    st.session_state.resolution_filter = H3_RESOLUTION_DEFAULT

# --- Header ---
st.title("🗽 Uber NYC — Hot Zones de pickup")
st.caption("Données : Septembre 2014 · 4 semaines complètes")

# Les valeurs sélectionnées sont lues depuis session_state avant même que les
# widgets de filtre soient dessinés (plus bas, juste au-dessus de la carte) :
# Streamlit met à jour session_state dès l'interaction, donc l'ordre de
# lecture/écriture dans le script n'a pas d'importance.
selected_weekday = DAYS.index(st.session_state.day_filter) if st.session_state.day_filter else now.weekday()
selected_hour = st.session_state.hour_filter
selected_min_count = int(st.session_state.min_count_filter)
selected_resolution = int(st.session_state.resolution_filter)

# --- Calcul H3 ---
hex_counts = compute_h3_zones(df, selected_weekday, selected_hour, selected_min_count, selected_resolution)

# --- Sous-titre dynamique ---
day_label = DAYS[selected_weekday]
st.subheader(
    f"{day_label} — {selected_hour:02d}h · seuil ≥ {selected_min_count} pickups · résolution H3 = {selected_resolution}"
)

# --- Métriques ---
df_slot = df[(df["weekday"] == selected_weekday) & (df["hour"] == selected_hour)]
n_total_slot = len(df_slot)
n_pickups_displayed = int(hex_counts["n_pickups"].sum())
coverage = (n_pickups_displayed / n_total_slot * 100) if n_total_slot > 0 else 0


with st.container(border=True):
    col_m1, col_m2, col_m3 = st.columns(3)
    # center in column
    with col_m1:
        st.metric("Zones détectées", f"{len(hex_counts)}")
    with col_m2:
        st.metric("Pickups représentés", f"{n_pickups_displayed:,}")
    with col_m3:
        st.metric("Couverture du créneau", f"{coverage:.1f} %")

# --- Filtres ---
# Chaque changement de filtre déclenche directement un rerun Streamlit,
# donc pas besoin de bouton "Afficher" : la carte se recalcule à la volée.
with st.container(border=True):
    col_day, col_hour, col_min, col_res = st.columns([4, 2, 1, 2], vertical_alignment="bottom")

    with col_day:
        st.pills(
            "Jour de la semaine",
            options=DAYS,
            selection_mode="single",
            key="day_filter",
        )

    with col_hour:
        st.slider(
            "Heure",
            min_value=0,
            max_value=23,
            format="%dh",
            key="hour_filter",
        )

    with col_min:
        st.number_input(
            "Pickups min.",
            min_value=1,
            max_value=500,
            step=1,
            key="min_count_filter",
        )

    with col_res:
        st.slider(
            "Résolution H3",
            min_value=H3_RESOLUTION_MIN,
            max_value=H3_RESOLUTION_MAX,
            key="resolution_filter",
        )

# --- Carte ---
if len(hex_counts) == 0:
    st.warning("Aucune zone détectée pour ce créneau. Réduisez le seuil minimum.")
else:
    geojson = h3_to_geojson(hex_counts["h3_cell"])

    fig = px.choropleth_map(
        hex_counts,
        geojson=geojson,
        locations="h3_cell",
        color="n_pickups",
        color_continuous_scale="YlOrRd",
        zoom=10.5,
        center=NYC_CENTER,
        opacity=0.75,
        labels={"n_pickups": "Pickups"},
        height=700,
        map_style="carto-darkmatter",
    )
    fig.update_layout(
        margin=dict(r=0, t=0, l=0, b=0),
        coloraxis_colorbar=dict(title="Pickups", thickness=15),
        # uirevision fixe : conserve le zoom/centrage choisi par l'utilisateur
        # même quand les données de la carte changent suite à un filtre.
        uirevision="map",
    )

    with st.container(border=True):
        st.plotly_chart(fig, use_container_width=True, key="hotzones_map")
