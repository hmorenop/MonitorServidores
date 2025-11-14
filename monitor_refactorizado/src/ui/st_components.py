import streamlit as st
import pandas as pd
from typing import Optional, List
from src.models.server import ServerMetrics
from src.ui.st_styles import style_metric_dataframe
from html import escape

def setup_page_config():
    """
    Configura la página de Streamlit.
    """
    st.set_page_config(
        layout="wide",
        page_title="Monitor de Servidores",
        page_icon="🖥️",
        initial_sidebar_state="collapsed"
    )

def display_authentication_form(password: str) -> bool:
    """
    Muestra el formulario de autenticación y maneja la lógica de autenticación.

    Args:
        password (str): La contraseña correcta para la autenticación.

    Returns:
        bool: True si el usuario está autenticado, False en caso contrario.
    """
    if "autenticado" not in st.session_state:
        st.session_state.autenticado = False

    if not st.session_state.autenticado:
        st.image("https://www.muycomputer.com/wp-content/uploads/2017/09/servidores-e1505832393939.jpg")
        pwd = st.text_input("🔒 Ingresa la contraseña para continuar:", type="password")
        if pwd:
            if pwd == password:
                st.session_state.autenticado = True
                st.rerun()
            else:
                st.error("❌ Contraseña incorrecta")
        return False
    return True

def display_server_data_source_selector(default_csv_path: str) -> Optional[pd.DataFrame]:
    """
    Permite al usuario seleccionar la fuente de datos de los servidores (local o subir).

    Args:
        default_csv_path (str): La ruta al archivo CSV por defecto.

    Returns:
        Optional[pd.DataFrame]: Un DataFrame con los datos de los servidores o None si no se ha cargado nada.
    """
    source_option = st.radio(
        "Selecciona el origen de los datos:",
        ("Usar archivo local (servidoresCSV.csv)", "Subir un nuevo archivo CSV"),
        horizontal=True
    )

    df_servidores = None
    if source_option.startswith("Usar"):
        if os.path.exists(default_csv_path):
            with open(default_csv_path, "r") as f:
                df_servidores = f # Return the file-like object
        else:
            st.warning(f"No se encontró `{default_csv_path}`. Por favor, sube uno.")
    else:
        uploaded_file = st.file_uploader("📥 Sube tu CSV", type="csv")
        if uploaded_file:
            df_servidores = uploaded_file # Return the file-like object
    return df_servidores

def display_monitoring_results(results: List[ServerMetrics]):
    """
    Muestra los resultados del monitoreo en un DataFrame estilizado y los procesos por servidor.

    Args:
        results (List[ServerMetrics]): Lista de objetos ServerMetrics con los resultados.
    """
    if not results:
        st.info("No hay resultados de monitoreo para mostrar.")
        return

    df_resultados = pd.DataFrame([r.__dict__ for r in results])
    
    # Renombrar columnas para la visualización
    df_resultados.rename(columns={
        "uso_cpu": "% Uso CPU", 
        "cpu_idle": "CPU_Idle (%)",
        "uso_ram": "% Uso Memoria RAM", 
        "ram_total_mb": "RAM_Total (MB)", 
        "ram_usada_mb": "RAM_Usada (MB)",
        "uso_disco": "% Uso Disco", 
        "disco_total_gb": "Disco_Total (GB)", 
        "disco_usado_gb": "Disco_Usado (GB)",
        "tasks": "Tasks",
        "observaciones": "Observaciones",
        "procesos": "Procesos",
        "servidor": "Servidor",
        "ip": "IP",
        "fecha": "Fecha"
    }, inplace=True)

    # Columnas calculadas para visualización
    df_resultados['RAM (Usado/Total)'] = df_resultados.apply(
        lambda row: f"{row['RAM_Usada (MB)']:.1f} / {row['RAM_Total (MB)']:.1f} MB" if pd.notna(row['RAM_Usada (MB)']) else "-", axis=1
    )
    df_resultados['Disco (Usado/Total)'] = df_resultados.apply(
        lambda row: f"{row['Disco_Usado (GB)']:.1f} / {row['Disco_Total (GB)']:.1f} GB" if pd.notna(row['Disco_Usado (GB)']) else "-", axis=1
    )

    cols_a_mostrar = ["Servidor", "IP", "% Uso CPU", "% Uso Memoria RAM", "RAM (Usado/Total)", "% Uso Disco", "Disco (Usado/Total)", "Tasks", "Observaciones"]
    
    styled_df = style_metric_dataframe(df_resultados[cols_a_mostrar])
    height = (len(df_resultados) + 1) * 35
    st.dataframe(styled_df, use_container_width=True, height=height)

    st.write("### Procesos por Servidor")
    if 'Procesos' in df_resultados.columns:
        for _, row in df_resultados.iterrows():
            server_name = escape(row["Servidor"])
            procesos = row["Procesos"] if pd.notna(row["Procesos"]) else "No se pudieron obtener los datos de procesos."
            
            with st.expander(f"### {server_name}", expanded=False):
                st.text(procesos)
                if pd.notna(row["Observaciones"]) and row["Observaciones"]:
                    st.markdown(f"**Observaciones:** {escape(row['Observaciones'])}")
    else:
        st.info("No hay datos de procesos para mostrar.")

def display_download_button(df_results: pd.DataFrame):
    """
    Muestra un botón para descargar los resultados del monitoreo como un archivo CSV.

    Args:
        df_results (pd.DataFrame): DataFrame con los resultados completos para exportar.
    """
    st.write("---")
    cols_a_exportar = [
        "Servidor", "IP", "Fecha", "% Uso CPU", "CPU_Idle (%)",
        "% Uso Memoria RAM", "RAM_Total (MB)", "RAM_Usada (MB)",
        "% Uso Disco", "Disco_Total (GB)", "Disco_Usado (GB)",
        "Hilos", "Observaciones", "Procesos"
    ]
    exportable_cols = [col for col in cols_a_exportar if col in df_results.columns]
    csv_reporte = df_results[exportable_cols].to_csv(index=False).encode('utf-8')

    st.download_button(
        "📤 Descargar reporte completo CSV",
        csv_reporte,
        "reporte_servidores.csv",
        "text/csv",
        key='download-csv'
    )
