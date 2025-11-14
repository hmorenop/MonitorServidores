import streamlit as st
import pandas as pd
import numpy as np
import paramiko
from streamlit_autorefresh import st_autorefresh
from datetime import datetime
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import plotly.graph_objects as go
from html import escape

# --- Funciones de la Interfaz de Usuario ---
def create_gauge_chart(value, title):
    if pd.isna(value): value = 0
    color = "#5cb85c" # Verde (OK)
    if value > 80: color = "#d9534f" # Rojo (Crítico)
    elif value > 60: color = "#f0ad4e" # Naranja (Alerta)

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={'text': f"<b>{title}</b>", 'font': {'size': 18}},
        number={'suffix': "%", 'font': {'size': 24}},
        gauge={
            'axis': {'range': [None, 100], 'tickwidth': 1, 'tickcolor': "#A0A0A0"},
            'bar': {'color': color},
            'bgcolor': "rgba(0,0,0,0)",
            'borderwidth': 2,
            'bordercolor': "#444"
        }
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={'color': "white", 'family': "Arial"},
        height=200,
        margin=dict(l=20, r=20, t=40, b=20)
    )
    return fig

# --- Configuración de la Página ---
st.set_page_config(
    layout="wide",
    page_title="Dashboard de Servidores",
    page_icon="🖥️",
    initial_sidebar_state="collapsed" # Changed to collapsed
)

# --- Estado de la Sesión ---
if "autenticado" not in st.session_state:
    st.session_state.autenticado = False
if "resultados" not in st.session_state:
    st.session_state.resultados = pd.DataFrame()
if "last_update" not in st.session_state:
    st.session_state.last_update = None
if "selected_server" not in st.session_state:
    st.session_state.selected_server = None
if "theme" not in st.session_state:
    st.session_state.theme = "dark" # Default theme
if "monitoring_started" not in st.session_state:
    st.session_state.monitoring_started = False

# --- Estilos CSS Personalizados ---
def get_css(theme):
    if theme == "dark":
        return '''
            <style>
                /* Estilos Generales - Dark Theme */
                body, .main {
                    background-color: #0E1117 !important;
                    color: #FAFAFA !important;
                }
                /* Estilos de Métricas */
                [data-testid="stMetricValue"] {
                    font-size: 2.5rem;
                    color: #A0A0A0; /* Gris para visibilidad */
                }
                [data-testid="stMetricLabel"] {
                    color: #606060;
                }
                /* Estilos para Alertas en Métricas */
                [data-testid="stMetricDelta"] svg {
                    display: none; /* Ocultar flechas */
                }
                /* Texto preformateado para los procesos */
                pre {
                    color: #FAFAFA;
                    background-color: #2C3440;
                    padding: 1rem;
                    border-radius: 5px;
                    white-space: pre-wrap;
                }
                /* Botón de la barra lateral */
                .stButton>button {
                    width: 100%;
                }
                /* Estilo para los radio buttons de la lista de servidores */
                div[data-testid="stRadio"] label {
                    padding: 5px;
                    border-bottom: 1px solid #333;
                }
                div[data-testid="stRadio"] label:hover {
                    background-color: #1a1a2e;
                }
                div[data-testid="stRadio"] label:has(input:checked) {
                    background-color: #004080; /* Azul más oscuro para seleccionado */
                    border-left: 3px solid #4B8BFF;
                }
            </style>
        '''
    else: # Light Theme
        return '''
            <style>
                /* Estilos Generales - Light Theme */
                body, .main {
                    background-color: #FFFFFF !important;
                    color: #333333 !important;
                }
                /* Estilos de Métricas */
                [data-testid="stMetricValue"] {
                    font-size: 2.5rem;
                    color: #333333; /* Gris oscuro para visibilidad */
                }
                [data-testid="stMetricLabel"] {
                    color: #666666;
                }
                /* Estilos para Alertas en Métricas */
                [data-testid="stMetricDelta"] svg {
                    display: none; /* Ocultar flechas */
                }
                /* Texto preformateado para los procesos */
                pre {
                    color: #333333;
                    background-color: #F0F2F6;
                    padding: 1rem;
                    border-radius: 5px;
                    white-space: pre-wrap;
                }
                /* Botón de la barra lateral */
                .stButton>button {
                    width: 100%;
                }
                /* Estilo para los radio buttons de la lista de servidores */
                div[data-testid="stRadio"] label {
                    padding: 5px;
                    border-bottom: 1px solid #CCCCCC;
                }
                div[data-testid="stRadio"] label:hover {
                    background-color: #E0E0E0;
                }
                div[data-testid="stRadio"] label:has(input:checked) {
                    background-color: #ADD8E6; /* Azul claro para seleccionado */
                    border-left: 3px solid #1E90FF;
                }
            </style>
        '''

st.markdown(get_css(st.session_state.theme), unsafe_allow_html=True)

# --- Autenticación ---
PASSWORD = os.environ.get("MONITOR_PASSWORD", "monitor123")

def autenticar():
    if not st.session_state.autenticado:
        st.image("https://www.muycomputer.com/wp-content/uploads/2017/09/servidores-e1505832393939.jpg")
        pwd = st.text_input("🔒 Ingresa la contraseña para continuar:", type="password")
        if pwd:
            if pwd == PASSWORD:
                st.session_state.autenticado = True
                st.rerun()
            else:
                st.error("❌ Contraseña incorrecta")
        return False
    return True

if not autenticar():
    st.stop()

# --- Lógica Principal ---
REFRESH_INTERVAL = 600000  # 10 minutos
st_autorefresh(interval=REFRESH_INTERVAL, limit=None, key="refresh")

LOG_FOLDER = "logs"
os.makedirs(LOG_FOLDER, exist_ok=True)
DEFAULT_CSV_PATH = "servidoresCSV.csv"
EXAMPLE_CSV_PATH = "servidores_ejemplo.csv"

# --- Funciones de Conexión y Monitoreo ---
def ssh_connect(ip, puerto, usuario, clave, bastion_client=None):
    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        sock = None
        if bastion_client:
            transport = bastion_client.get_transport()
            if not transport.is_active():
                raise paramiko.SSHException("La conexión del bastión no está activa.")
            dest_addr = (ip, int(puerto))
            local_addr = ('127.0.0.1', 0)
            sock = transport.open_channel("direct-tcpip", dest_addr, local_addr)
        client.connect(ip, port=int(puerto), username=usuario, password=clave, sock=sock, timeout=15)
        return client, None
    except Exception as e:
        return None, str(e)

def obtener_datos_servidor(ssh_client):
    data = {
        "% Uso CPU": np.nan, "% Uso Memoria RAM": np.nan, "% Uso Disco": np.nan,
        "RAM Total": 0, "RAM Usada": 0, "Disco Total": 0, "Disco Usado": 0,
        "Procesos": "", "Observaciones": "Error de conexión"
    }
    try:
        # CPU
        stdin, stdout, stderr = ssh_client.exec_command("mpstat 1 1 | awk 'NR==4{print 100-$NF}'")
        cpu_output = stdout.read().decode().strip()
        try: data["% Uso CPU"] = round(float(cpu_output), 1)
        except (ValueError, TypeError):
            stdin, stdout, stderr = ssh_client.exec_command("top -bn1 | grep '%Cpu' | awk '{print 100-$8}'")
            try: data["% Uso CPU"] = round(float(stdout.read().decode().strip()), 1)
            except (ValueError, TypeError): pass

        # RAM (en bytes)
        stdin, stdout, stderr = ssh_client.exec_command("free -b | awk '/^Mem:/{print $2,$3}'")
        ram_output = stdout.read().decode().strip().split()
        if len(ram_output) == 2:
            total_ram, used_ram = int(ram_output[0]), int(ram_output[1])
            data["RAM Total"], data["RAM Usada"] = total_ram, used_ram
            if total_ram > 0:
                data["% Uso Memoria RAM"] = round((used_ram / total_ram) * 100, 1)

        # Disco (en bytes)
        stdin, stdout, stderr = ssh_client.exec_command("df -k / | awk 'NR==2{print $2*1024, $3*1024}'")
        disk_output = stdout.read().decode().strip().split()
        if len(disk_output) == 2:
            total_disk, used_disk = int(disk_output[0]), int(disk_output[1])
            data["Disco Total"], data["Disco Usado"] = total_disk, used_disk
            if total_disk > 0:
                data["% Uso Disco"] = round((used_disk / total_disk) * 100, 1)

        # Procesos
        stdin, stdout, stderr = ssh_client.exec_command("ps -eo pid,ppid,%cpu,%mem,cmd --sort=-%cpu | head -n 15")
        data["Procesos"] = stdout.read().decode().strip()

        obs = []
        if pd.notna(data["% Uso Disco"]) and data["% Uso Disco"] > 80: obs.append("Disco >80%")
        if pd.notna(data["% Uso Memoria RAM"]) and data["% Uso Memoria RAM"] > 80: obs.append("RAM >80%")
        if pd.notna(data["% Uso CPU"]) and data["% Uso CPU"] > 80: obs.append("CPU >80%")
        data["Observaciones"] = " | ".join(obs) if obs else "Recursos OK"

    except Exception as e:
        data["Observaciones"] = f"Error en comando: {str(e)}"
    return data

def procesar_servidor(servidor_info, bastion_client):
    ip = servidor_info.get('IP') or servidor_info.get('IP v2') or servidor_info.get('IP v3')
    nombre = servidor_info.get('Nombre', 'N/A')
    conexion_method = servidor_info.get('Conexion', 'D').upper()

    if not ip:
        datos = {"Observaciones": "IP no definida"}
    else:
        use_bastion = bastion_client if conexion_method == 'B' else None
        ssh_client, error_msg = ssh_connect(ip, servidor_info['Puerto'], servidor_info['Usuario'], servidor_info['Pass'], use_bastion)
        if ssh_client:
            datos = obtener_datos_servidor(ssh_client)
            ssh_client.close()
        else:
            datos = {"Observaciones": f"Fallo de conexión: {str(error_msg)}"}

    datos["Servidor"] = nombre
    datos["IP"] = ip
    datos["Fecha"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return datos

def cargar_servidores(source):
    try:
        df = pd.read_csv(source)
        df.fillna('', inplace=True)
        return df
    except Exception as e:
        st.error(f"Error al leer el archivo CSV: {e}")
        return pd.DataFrame()

# --- Interfaz Principal ---
st.header("🖥️ Dashboard de Monitoreo de Servidores") # Changed from st.title to st.header
last_update_str = st.session_state.last_update.strftime("%Y-%m-%d %H:%M:%S") if st.session_state.last_update else "Nunca"
st.caption(f"Última actualización: {last_update_str} (Refresco automático cada 10 min)")

# --- Barra Lateral de Configuración ---
st.sidebar.title("Configuración")

# Theme Toggle Button
if st.sidebar.button(f"Cambiar a Tema {'Claro' if st.session_state.theme == 'dark' else 'Oscuro'}"):
    st.session_state.theme = "light" if st.session_state.theme == "dark" else "dark"
    # Set Streamlit's internal theme option
    st._config.set_option("theme.base", "dark" if st.session_state.theme == "dark" else "light")
    st.rerun()

source_option = st.sidebar.radio(
    "Selecciona el origen de los servidores:",
    ("Usar archivo local (servidoresCSV.csv)", "Subir un nuevo archivo CSV", "Descargar archivo de ejemplo")
)

df_servidores = None
if source_option.startswith("Usar archivo local"):
    if os.path.exists(DEFAULT_CSV_PATH): df_servidores = cargar_servidores(DEFAULT_CSV_PATH)
    else: st.warning(f"No se encontró `{DEFAULT_CSV_PATH}`. Sube uno o descarga el de ejemplo.")
elif source_option.startswith("Subir"):
    uploaded_file = st.sidebar.file_uploader("📥 Sube tu archivo CSV", type="csv")
    if uploaded_file: df_servidores = cargar_servidores(uploaded_file)
elif source_option.startswith("Descargar"):
    st.sidebar.markdown("---")
    if os.path.exists(EXAMPLE_CSV_PATH):
        with open(EXAMPLE_CSV_PATH, "rb") as file:
            st.sidebar.download_button(
                label="⬇️ Descargar servidores_ejemplo.csv",
                data=file,
                file_name="servidores_ejemplo.csv",
                mime="text/csv",
            )
    else:
        st.sidebar.warning(f"No se encontró el archivo de ejemplo `{EXAMPLE_CSV_PATH}` para descargar.")
    st.stop() # Stop execution if only downloading example

if df_servidores is None or df_servidores.empty:
    st.info("Selecciona una fuente de datos en la barra lateral para comenzar.")
    st.stop()

# --- Bastion Host Configuration (if needed) ---
bastion_client = None
# Check if any server requires a bastion connection
if 'Conexion' in df_servidores.columns and (df_servidores['Conexion'] == 'B').any():
    BASTION_IP = os.environ.get("BASTION_IP")
    BASTION_PORT = int(os.environ.get("BASTION_PORT", 22)) if os.environ.get("BASTION_PORT") else 22
    BASTION_USER = os.environ.get("BASTION_USER")
    BASTION_PASS = os.environ.get("BASTION_PASS")

    if BASTION_IP and BASTION_USER and BASTION_PASS:
        st.sidebar.info("Intentando conectar al Bastion Host...")
        bastion_ssh_client, bastion_error = ssh_connect(BASTION_IP, BASTION_PORT, BASTION_USER, BASTION_PASS)
        if bastion_ssh_client:
            bastion_client = bastion_ssh_client
            st.sidebar.success("Conexión al Bastion Host establecida.")
        else:
            st.sidebar.error(f"Fallo al conectar al Bastion Host: {bastion_error}. Asegúrate de que las credenciales y la IP son correctas.")
    else:
        st.sidebar.warning("Configuración del Bastion Host incompleta. Asegúrate de definir BASTION_IP, BASTION_PORT, BASTION_USER, BASTION_PASS en las variables de entorno si usas conexión tipo 'B'.")

# --- Auto-start / Manual Monitoring Logic ---
if not st.session_state.monitoring_started:
    # Auto-start monitoring on initial load
    st.session_state.monitoring_started = True
    trigger_monitoring = True
else:
    # Button for manual refresh after initial load
    trigger_monitoring = st.sidebar.button("🚀 Actualizar Monitoreo")

if trigger_monitoring:
    nuevos_resultados = []
    status_placeholder = st.empty()
    progress_bar = st.progress(0)
    start_time = time.time()

    try:
        with ThreadPoolExecutor(max_workers=20) as executor:
            future_to_row = {executor.submit(procesar_servidor, row.to_dict(), bastion_client): row for _, row in df_servidores.iterrows()}
            total_servidores = len(future_to_row)
            for i, future in enumerate(as_completed(future_to_row)):
                try:
                    datos = future.result()
                    nuevos_resultados.append(datos)
                    progreso = (i + 1) / total_servidores
                    status_placeholder.info(f"🛰️ Procesando: {datos.get('Servidor', 'N/A')} ({i+1}/{total_servidores})")
                    progress_bar.progress(progreso)
                except Exception as e:
                    row = future_to_row[future]
                    st.warning(f"Error procesando {row.get('Nombre', 'N/A')}: {e}")
    finally:
        if bastion_client:
            bastion_client.close()
            st.sidebar.info("Conexión al Bastion Host cerrada.")

    status_placeholder.success(f"✅ Monitoreo completado en {time.time() - start_time:.2f} segundos.")
    time.sleep(2)
    status_placeholder.empty()
    progress_bar.empty()

    if nuevos_resultados:
        st.session_state.resultados = pd.DataFrame(nuevos_resultados)
        st.session_state.last_update = datetime.now()
        st.rerun()

# --- Visualización de Resultados ---
if not st.session_state.resultados.empty:
    df_display = st.session_state.resultados.copy()

    # --- Acordeón: Métricas de Resumen ---
    with st.expander("Métricas de Resumen"):
        total_servidores = len(df_display)
        servidores_ok = len(df_display[df_display["Observaciones"] == "Recursos OK"])
        servidores_alerta = len(df_display[df_display["Observaciones"].str.contains('>')])
        servidores_fallo = total_servidores - servidores_ok - servidores_alerta

        st.markdown("---")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(label="Total Servidores", value=total_servidores)
        m2.metric(label="✅ Servidores OK", value=servidores_ok)
        m3.metric(label="⚠️ Servidores en Alerta", value=servidores_alerta, delta=f"{servidores_alerta} con alertas", delta_color="inverse")
        m4.metric(label="❌ Fallos de Conexión", value=servidores_fallo, delta=f"{servidores_fallo} sin conexión", delta_color="inverse")
        st.markdown("---")

    # --- Acordeón: Servidores Monitoreados y Detalles ---
    with st.expander("Servidores Monitoreados y Detalles"):
        col_list, col_detail = st.columns([1, 3])

        with col_list:
            st.markdown("### Servidores Monitoreados")
            
            server_names = df_display["Servidor"].tolist()
            if server_names:
                if st.session_state.selected_server not in server_names:
                    st.session_state.selected_server = server_names[0]

                selected_server_name = st.radio(
                    "",
                    server_names,
                    index=server_names.index(st.session_state.selected_server),
                    key="server_selection_radio"
                )
                st.session_state.selected_server = selected_server_name
            else:
                st.info("No hay servidores para mostrar.")

        with col_detail:
            st.markdown("### Detalles del Servidor")
            if st.session_state.selected_server:
                selected_server_row = df_display[df_display["Servidor"] == st.session_state.selected_server].iloc[0]
                
                st.subheader(f"{selected_server_row.get('Servidor', 'N/A')} ({selected_server_row.get('IP', 'N/A')})")
                st.write(f"**Estado:** {selected_server_row.get('Observaciones', 'Desconocido')}")
                
                g1, g2, g3 = st.columns(3)
                with g1:
                    cpu_value = selected_server_row.get("% Uso CPU")
                    if pd.isna(cpu_value): cpu_value = 0
                    st.plotly_chart(create_gauge_chart(cpu_value, "Uso de CPU"), use_container_width=True, key=f"{selected_server_row.get('Servidor')}_cpu_chart")
                with g2:
                    ram_value = selected_server_row.get("% Uso Memoria RAM")
                    if pd.isna(ram_value): ram_value = 0
                    st.plotly_chart(create_gauge_chart(ram_value, "Uso de RAM"), use_container_width=True, key=f"{selected_server_row.get('Servidor')}_ram_chart")
                with g3:
                    disk_value = selected_server_row.get("% Uso Disco")
                    if pd.isna(disk_value): disk_value = 0
                    st.plotly_chart(create_gauge_chart(disk_value, "Uso de Disco"), use_container_width=True, key=f"{selected_server_row.get('Servidor')}_disk_chart")

                st.markdown("##### Procesos con Mayor Consumo")
                procesos = selected_server_row.get("Procesos", "No se pudieron obtener los datos de procesos.")
                st.code(procesos, language=None)
            else:
                st.info("Selecciona un servidor de la lista para ver sus detalles.")
        st.markdown("---") # Separator after details

    # --- Acordeón: Resumen de Estado de Servidores ---
    with st.expander("Resumen de Estado de Servidores", expanded=True):
        # Preparar datos para la tabla de resumen
        summary_data = []
        for _, row in df_display.iterrows():
            ram_total_gb = row['RAM Total'] / (1024**3)
            ram_usada_gb = row['RAM Usada'] / (1024**3)
            
            summary_data.append({
                "Nombre": row["Servidor"],
                "IP": row["IP"],
                "CPU": row["% Uso CPU"],
                "RAM_Uso": row["% Uso Memoria RAM"],
                "Disco": row["% Uso Disco"],
                "RAM": f"{ram_usada_gb:.1f} GB / {ram_total_gb:.1f} GB" if ram_total_gb > 0 else "N/A"
            })
        
        df_summary = pd.DataFrame(summary_data)

        st.dataframe(
            df_summary,
            column_config={
                "Nombre": st.column_config.TextColumn("Servidor", width="small"), # Made smaller
                "IP": st.column_config.TextColumn("Dirección IP", width="small"), # Made smaller
                "CPU": st.column_config.ProgressColumn(
                    "Uso de CPU",
                    format="%d%%",
                    min_value=0,
                    max_value=100,
                    width="small" # Made smaller
                ),
                "RAM_Uso": st.column_config.ProgressColumn(
                    "Uso de RAM",
                    format="%d%%",
                    min_value=0,
                    max_value=100,
                    width="small" # Made smaller
                ),
                "Disco": st.column_config.ProgressColumn(
                    "Uso de Disco",
                    format="%d%%",
                    min_value=0,
                    max_value=100,
                    width="small" # Made smaller
                ),
                "RAM": st.column_config.TextColumn("Memoria RAM", help="Memoria usada / Memoria total", width="small"), # Made smaller
            },
            hide_index=True,
            use_container_width=True,
            height=None # Added to remove internal scrollbar
        )
        st.markdown("---")


else:
    st.info("Haz clic en **'Iniciar / Actualizar Monitoreo'** en la barra lateral para comenzar.")

# --- Exportación a CSV ---
if not st.session_state.resultados.empty:
    st.sidebar.markdown("---")
    csv_reporte = st.session_state.resultados.to_csv(index=False).encode('utf-8')
    st.sidebar.download_button(
        "📤 Descargar Reporte CSV",
        csv_reporte,
        "reporte_servidores.csv",
        "text/csv",
        key='download-csv'
    )