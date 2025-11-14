import pandas as pd

# Contiene el CSS para la aplicación, incluyendo Bootstrap y estilos personalizados.
BOOTSTRAP_CSS = '''
    <!-- Bootstrap CSS -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">

    <style>
        body {
            background-color: #0E1117;
            color: #FAFAFA;
        }
        .main {
            background-color: #0E1117;
            color: #FAFAFA;
        }
        .stDataFrame {
            color: #FAFAFA;
        }
        .stDataFrame tr:nth-child(even) {
            background-color: #2C3440;
        }
        .stDataFrame tr:nth-child(odd) {
            background-color: #0E1117;
        }
        .stButton>button {
            border-radius: 5px;
        }
        .stProgress > div > div > div > div {
            background-color: #4B8BFF;
        }
        /* Estilos para las pestañas de Bootstrap */
        .nav-tabs .nav-link {
            color: #FAFAFA;
            background-color: #2C3440;
            border-color: #444;
        }
        .nav-tabs .nav-link.active {
            color: #FAFAFA;
            background-color: #0E1117;
            border-color: #444;
            border-bottom-color: #0E1117;
        }
        .tab-content {
            background-color: #0E1117;
            padding: 1rem;
            border: 1px solid #444;
            border-top: none;
        }
        pre {
            color: #FAFAFA;
            background-color: #2C3440;
            padding: 1rem;
            border-radius: 5px;
            white-space: pre-wrap; /* Para que el texto se ajuste */
        }
    </style>
'''

def style_metric_dataframe(df: pd.DataFrame) -> pd.io.formats.style.Styler:
    """
    Aplica estilos de color a las celdas del DataFrame de resultados basado en umbrales.

    Args:
        df (pd.DataFrame): El DataFrame para estilizar.

    Returns:
        pd.io.formats.style.Styler: Un objeto Styler con los estilos aplicados.
    """
    def style_metrics(v):
        if pd.isna(v): return None
        if v > 80: return 'background-color: #8B0000; color: white;'
        elif v > 60: return 'background-color: #FF8C00; color: white;'
        return None

    metric_cols = [col for col in ["% Uso CPU", "% Uso Memoria RAM", "% Uso Disco", "Tasks"] if col in df.columns]
    
    return df.style.applymap(
        style_metrics, 
        subset=metric_cols
    ).format(
        {col: "{:.1f}" for col in metric_cols}, 
        na_rep="-"
    )
