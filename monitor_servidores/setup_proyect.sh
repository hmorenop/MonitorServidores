#!/bin/bash

# Crear estructura de directorios
mkdir -p monitor_servidores/src/{models,services,utils,ui}
mkdir -p monitor_servidores/logs

# Crear archivos principales
touch monitor_servidores/src/__init__.py
touch monitor_servidores/src/config.py
touch monitor_servidores/src/models/__init__.py
touch monitor_servidores/src/models/servidor.py
touch monitor_servidores/src/services/__init__.py
touch monitor_servidores/src/services/{ssh_service.py,monitor_service.py,data_service.py}
touch monitor_servidores/src/utils/__init__.py
touch monitor_servidores/src/utils/formatters.py
touch monitor_servidores/src/ui/__init__.py
touch monitor_servidores/src/ui/{components.py,styles.py}
touch monitor_servidores/main.py

# Crear archivo de requisitos
cat > monitor_servidores/requirements.txt << EOL
streamlit
pandas
numpy
paramiko
streamlit-autorefresh
python-dotenv
EOL

# Dar permisos de ejecución
chmod +x setup_project.sh

echo "Estructura de proyecto creada exitosamente"
echo "Para instalar las dependencias, ejecuta:"
echo "cd monitor_servidores && python -m pip install -r requirements.txt"
