import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
import folium
from streamlit_folium import st_folium
from datetime import datetime
import base64
from PIL import Image
import io

# 1. CONFIGURACIÓN DE PÁGINA
st.set_page_config(page_title="Land Rover Global Atlas", page_icon="🚜", layout="wide")

# 2. CONEXIÓN A BASE DE DATOS (GOOGLE SHEETS)
conn = st.connection("gsheets", type=GSheetsConnection)

def load_data():
    # ttl=0 para que siempre refresque los datos al actualizar
    return conn.read(ttl=0)

def imagen_a_base64(uploaded_file):
    if uploaded_file is not None:
        img = Image.open(uploaded_file)
        img.thumbnail((400, 400)) # Tamaño optimizado para la base de datos
        buffered = io.BytesIO()
        img.save(buffered, format="JPEG")
        return base64.b64encode(buffered.getvalue()).decode()
    return ""

df_vehicles = load_data()

# 3. BARRA LATERAL: FILTROS
st.sidebar.header("🔍 Filtros del Atlas")
modelos_disponibles = ["Todos"]
if not df_vehicles.empty and 'model' in df_vehicles.columns:
    modelos_disponibles += sorted(df_vehicles["model"].unique().tolist())

filtro_modelo = st.sidebar.selectbox("Selecciona un Modelo", modelos_disponibles)

# 4. TABS PRINCIPALES
tab1, tab2, tab3 = st.tabs(["🌍 Mapa de Expediciones", "📝 Registrar mi Landy", "🔐 Panel de Gestión"])

# --- TAB 1: EL MAPA ---
with tab1:
    st.subheader("Explora la red mundial")
    
    # CORRECCIÓN DEFINITIVA: Mapa base estándar sin error de atribución
    m = folium.Map(location=[20, 0], zoom_start=2)
    
    if not df_vehicles.empty:
        # Filtrar solo aprobados y por modelo si aplica
        df_mostrar = df_vehicles[df_vehicles['status'] == 'Aprobado']
        if filtro_modelo != "Todos":
            df_mostrar = df_mostrar[df_mostrar['model'] == filtro_modelo]
        
        for _, v in df_mostrar.iterrows():
            # Crear contenido del Popup con imagen
            html_foto = f'<img src="data:image/jpeg;base64,{v["photo"]}" width="150px"><br>' if str(v["photo"]) != "nan" and v["photo"] else ""
            popup_content = f"""
                <div style='width: 160px; font-family: sans-serif;'>
                    {html_foto}
                    <b>Modelo:</b> {v['model']}<br>
                    <b>Dueño:</b> {v['owner']}<br>
                    <p style='font-size: 11px;'>{v['story']}</p>
                </div>
            """
            
            folium.Marker(
                location=[v['lat'], v['lon']],
                popup=folium.Popup(popup_content, max_width=200),
                icon=folium.Icon(color="green", icon="leaf")
            ).add_to(m)
    
    st_folium(m, width=1200, height=550)

# --- TAB 2: REGISTRO ---
with tab2:
    st.header("¡Sube tu Land Rover al Atlas!")
    with st.form("registro_form"):
        col1, col2 = st.columns(2)
        with col1:
            owner = st.text_input("Nombre o Apodo")
            model = st.selectbox("Modelo", ["Serie I", "Serie II", "Serie III", "Defender", "Santana", "Discovery", "Range Rover Classic"])
        with col2:
            lat = st.number_input("Latitud (Ej: 4.60)", format="%.6f")
            lon = st.number_input("Longitud (Ej: -74.08)", format="%.6f")
        
        story = st.text_area("Cuéntanos una breve historia")
        uploaded_photo = st.file_uploader("Foto de tu máquina", type=["jpg", "jpeg", "png"])
        
        if st.form_submit_button("Enviar para Revisión"):
            photo_b64 = imagen_a_base64(uploaded_photo)
            new_row = pd.DataFrame([{
                "id": len(df_vehicles),
                "owner": owner, "model": model, "year": 1970,
                "lat": lat, "lon": lon, "story": story,
                "status": "Pendiente", "date": datetime.now().strftime("%Y-%m-%d"),
                "photo": photo_b64
            }])
            updated_df = pd.concat([df_vehicles, new_row], ignore_index=True)
            conn.update(data=updated_df)
            st.success("¡Recibido! Tu Landy aparecerá en el mapa tras ser aprobado.")
            st.rerun()

# --- TAB 3: ADMIN ---
with tab3:
    st.header("Gestión de la Base de Datos")
    if not df_vehicles.empty:
        status_view = st.radio("Filtrar por:", ["Pendientes", "Aprobados"], horizontal=True)
        items = df_vehicles[df_vehicles['status'] == ("Pendiente" if status_view == "Pendientes" else "Aprobado")]
        
        if items.empty:
            st.info("No hay registros en esta sección.")
        
        for idx, p in items.iterrows():
            with st.expander(f"{p['model']} - {p['owner']}"):
                if str(p["photo"]) != "nan" and p["photo"]:
                    st.image(f"data:image/jpeg;base64,{p['photo']}", width=250)
                st.write(f"**Ubicación:** {p['lat']}, {p['lon']}")
                st.write(f"**Historia:** {p['story']}")
                
                c1, c2 = st.columns(2)
                if status_view == "Pendientes":
                    if c1.button(f"✅ Aprobar", key=f"app_{idx}"):
                        df_vehicles.at[idx, 'status'] = 'Aprobado'
                        conn.update(data=df_vehicles)
                        st.rerun()
                
                if c2.button(f"🗑️ Borrar", key=f"del_{idx}"):
                    df_vehicles = df_vehicles.drop(idx)
                    conn.update(data=df_vehicles)
                    st.warning("Registro eliminado.")
                    st.rerun()