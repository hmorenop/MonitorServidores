import streamlit as st
from streamlit_autorefresh import st_autorefresh
import pandas as pd
from datetime import datetime
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from typing import Optional, List
import paramiko
from config import (
    PASSWORD, REFRESH_INTERVAL_MS, LOG_FOLDER, DEFAULT_CSV_PATH, MAX_WORKERS_THREADS
)
from src.ui.st_styles import BOOTSTRAP_CSS
from src.ui.st_components import (
    setup_page_config, display_authentication_form, 
    display_server_data_source_selector, display_monitoring_results, 
    display_download_button
)
from src.data.data_loader import cargar_servidores_desde_csv
from src.models.server import Server, ServerMetrics
from src.services.ssh_service import SSHService
from src.services.monitoring_service import MonitoringService
from src.services.logging_service import LoggingService

# --- Configuración Inicial ---
setup_page_config()
st.markdown(BOOTSTRAP_CSS, unsafe_allow_html=True)

# --- Estado de la Sesión ---
if "resultados" not in st.session_state:
    st.session_state.resultados = []
if "last_update" not in st.session_state:
    st.session_state.last_update = None

# --- Autenticación ---
if not display_authentication_form(PASSWORD):
    st.stop()

# --- Autorefresh ---
st_autorefresh(interval=REFRESH_INTERVAL_MS, limit=None, key="refresh")

# --- Servicios ---
logging_service = LoggingService(LOG_FOLDER)

# --- Lógica Principal ---

st.title("🖥️ Monitoreo de Servidores")
now = datetime.now()
last_update_str = st.session_state.last_update.strftime("%Y-%m-%d %H:%M:%S") if st.session_state.last_update else "Nunca"
st.caption(f"Última actualización: {last_update_str} (Refresca cada {REFRESH_INTERVAL_MS / 60000:.0f} minutos)")

# Selección de origen de datos
csv_source = display_server_data_source_selector(DEFAULT_CSV_PATH)

if csv_source is None:
    st.info("Esperando la lista de servidores para comenzar...")
    st.stop()

servidores_a_monitorear = cargar_servidores_desde_csv(csv_source)

if not servidores_a_monitorear:
    st.warning("No se encontraron servidores válidos en el archivo CSV.")
    st.stop()

# Separar bastiones de servidores normales
bastion_server: Optional[Server] = None
normal_servers: List[Server] = []

for s in servidores_a_monitorear:
    if s.es_bastion:
        bastion_server = s
    else:
        normal_servers.append(s)

bastion_ssh_client = None
if bastion_server:
    with st.spinner(f"Conectando al servidor bastión: {bastion_server.ip}:{bastion_server.puerto}..."):
        ssh_service = SSHService()
        bastion_ssh_client, error_msg = ssh_service.connect(
            bastion_server.ip, bastion_server.puerto, bastion_server.usuario, bastion_server.clave
        )
    if not bastion_ssh_client:
        st.error(f"No se pudo conectar al bastión: {str(error_msg)}")
        st.stop()

# --- Contenedores de la Interfaz ---
status_placeholder = st.empty()
progress_placeholder = st.empty()
results_placeholder = st.empty()

# --- Monitoreo Concurrente ---
total_servidores = len(normal_servers)
nuevos_resultados: List[ServerMetrics] = []
servidores_procesados = 0
start_time = time.time()

if normal_servers:
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_THREADS) as executor:
        futures = {}
        for server_info in normal_servers:
            # Determinar el cliente SSH a usar (bastión o directo)
            client_to_use = None
            if server_info.metodo_conexion == 'B' and bastion_ssh_client:
                client_to_use = bastion_ssh_client
            elif server_info.metodo_conexion == 'D':
                client_to_use = None # Se conectará directamente
            
            futures[executor.submit(
                _process_single_server,
                server_info, 
                client_to_use
            )] = server_info
        
        for future in as_completed(futures):
            servidores_procesados += 1
            server_info = futures[future]
            try:
                metrics = future.result()
                nuevos_resultados.append(metrics)
                logging_service.save_metrics(metrics)
                
                progreso = servidores_procesados / total_servidores
                status_placeholder.info(f"🛰️ Conectando a: {server_info.nombre} ({server_info.ip}) | {servidores_procesados}/{total_servidores} servidores procesados.")
                progress_placeholder.progress(progreso)
                
            except Exception as e:
                st.warning(f"Error procesando el servidor {server_info.nombre}: {str(e)}")
                # Registrar un ServerMetrics con el error
                error_metrics = ServerMetrics(
                    servidor=server_info.nombre,
                    ip=server_info.ip,
                    fecha=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    observaciones=f"Fallo de conexión/monitoreo: {str(e)}"
                )
                nuevos_resultados.append(error_metrics)
                logging_service.save_metrics(error_metrics)

    status_placeholder.success(f"✅ Monitoreo completado en {time.time() - start_time:.2f} segundos.")
    progress_placeholder.empty()

    if bastion_ssh_client:
        bastion_ssh_client.close()

    st.session_state.resultados = nuevos_resultados
    st.session_state.last_update = datetime.now()

# --- Función auxiliar para procesar un solo servidor ---
def _process_single_server(server_info: Server, bastion_ssh_client: Optional[paramiko.SSHClient]) -> ServerMetrics:
    ssh_service = SSHService()
    ssh_client, error_msg = ssh_service.connect(
        server_info.ip, server_info.puerto, server_info.usuario, server_info.clave, bastion_ssh_client
    )
    
    if ssh_client:
        monitoring_service = MonitoringService(ssh_client)
        raw_metrics = monitoring_service.get_all_metrics()
        ssh_service.close()
        
        return ServerMetrics(
            servidor=server_info.nombre,
            ip=server_info.ip,
            fecha=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            observaciones=raw_metrics.get("Observaciones", ""),
            uso_cpu=raw_metrics.get("% Uso CPU"),
            cpu_idle=raw_metrics.get("CPU_Idle (%)"),
            uso_ram=raw_metrics.get("% Uso Memoria RAM"),
            ram_total_mb=raw_metrics.get("RAM_Total (MB)"),
            ram_usada_mb=raw_metrics.get("RAM_Usada (MB)"),
            uso_disco=raw_metrics.get("% Uso Disco"),
            disco_total_gb=raw_metrics.get("Disco_Total (GB)"),
            disco_usado_gb=raw_metrics.get("Disco_Usado (GB)"),
            tasks=raw_metrics.get("Hilos"),
            procesos=raw_metrics.get("Procesos", "")
        )
    else:
        raise Exception(f"Fallo de conexión: {error_msg}")

# --- Visualización de Resultados ---
if st.session_state.resultados:
    display_monitoring_results(st.session_state.resultados)
    # Convertir la lista de ServerMetrics a DataFrame para el botón de descarga
    df_for_download = pd.DataFrame([r.__dict__ for r in st.session_state.resultados])
    display_download_button(df_for_download)
else:
    st.info("No hay resultados de monitoreo para mostrar. Esperando la primera ejecución...")
