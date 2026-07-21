import pandas as pd
import streamlit as st
import h3
import plotly.express as px

st.set_page_config(
    page_title="Uber NYC — Hot Zones",
    page_icon="🗽",
    layout="wide",
)

DATA_PATH = "datasets/uber-dataset-in-nyc-4w.csv"
H3_RESOLUTION = 9
NYC_CENTER = {"lat": 40.7128, "lon": -74.0060}
DAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


@st.cache_data
def load_data():
    df = pd.read_csv(DATA_PATH)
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


def compute_h3_zones(df, weekday: int, hour: int, min_count: int) -> pd.DataFrame:
    df_wh = df[(df["weekday"] == weekday) & (df["hour"] == hour)].copy()
    df_wh["h3_cell"] = [
        h3.latlng_to_cell(lat, lon, H3_RESOLUTION)
        for lat, lon in zip(df_wh["Lat"], df_wh["Lon"])
    ]
    hex_counts = df_wh.groupby("h3_cell").size().reset_index(name="n_pickups")
    hex_counts = hex_counts[hex_counts["n_pickups"] >= min_count]
    return hex_counts


df = load_data()

# --- Session state ---
if "applied_weekday" not in st.session_state:
    st.session_state.applied_weekday = 0
if "applied_hour" not in st.session_state:
    st.session_state.applied_hour = 8
if "applied_min_count" not in st.session_state:
    st.session_state.applied_min_count = 5

# --- Header ---
st.title("🗽 Uber NYC — Hot Zones de pickup")
st.caption("Données : Septembre 2014 · 4 semaines complètes · Résolution H3 = 9")

# --- Filtres ---
with st.container(border=True):
    col_day, col_hour, col_min, col_btn = st.columns([4, 2, 1, 1], vertical_alignment="bottom")

    with col_day:
        selected_day = st.pills(
            "Jour de la semaine",
            options=DAYS,
            default=DAYS[st.session_state.applied_weekday],
            selection_mode="single",
        )

    with col_hour:
        selected_hour = st.slider(
            "Heure",
            min_value=0,
            max_value=23,
            value=st.session_state.applied_hour,
            format="%dh",
        )

    with col_min:
        selected_min_count = st.number_input(
            "Pickups min.",
            min_value=1,
            max_value=500,
            value=st.session_state.applied_min_count,
            step=1,
        )

    with col_btn:
        if st.button("Afficher", type="primary", use_container_width=True):
            st.session_state.applied_weekday = DAYS.index(selected_day) if selected_day else st.session_state.applied_weekday
            st.session_state.applied_hour = selected_hour
            st.session_state.applied_min_count = int(selected_min_count)

# --- Calcul H3 ---
hex_counts = compute_h3_zones(
    df,
    st.session_state.applied_weekday,
    st.session_state.applied_hour,
    st.session_state.applied_min_count,
)

# --- Sous-titre dynamique ---
day_label = DAYS[st.session_state.applied_weekday]
st.subheader(f"{day_label} — {st.session_state.applied_hour:02d}h · seuil ≥ {st.session_state.applied_min_count} pickups")

# --- Métriques ---
df_slot = df[
    (df["weekday"] == st.session_state.applied_weekday)
    & (df["hour"] == st.session_state.applied_hour)
]
n_total_slot = len(df_slot)
n_pickups_displayed = int(hex_counts["n_pickups"].sum())
coverage = (n_pickups_displayed / n_total_slot * 100) if n_total_slot > 0 else 0

col_m1, col_m2, col_m3 = st.columns(3)
with col_m1:
    st.metric("Zones détectées", f"{len(hex_counts)}")
with col_m2:
    st.metric("Pickups représentés", f"{n_pickups_displayed:,}")
with col_m3:
    st.metric("Couverture du créneau", f"{coverage:.1f} %")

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
        zoom=10,
        center=NYC_CENTER,
        opacity=0.75,
        labels={"n_pickups": "Pickups"},
        height=700,
        map_style="carto-darkmatter",
    )
    fig.update_layout(
        margin=dict(r=0, t=0, l=0, b=0),
        coloraxis_colorbar=dict(title="Pickups", thickness=15),
    )

    with st.container(border=True):
        st.plotly_chart(fig, use_container_width=True)
