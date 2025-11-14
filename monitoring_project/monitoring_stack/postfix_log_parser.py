import os
import re
import docker
from influxdb import InfluxDBClient

# Configuración de InfluxDB
INFLUXDB_HOST = os.getenv("INFLUXDB_HOST", "localhost")
INFLUXDB_PORT = int(os.getenv("INFLUXDB_PORT", "8086")) # Convertir a int
INFLUXDB_DB = os.getenv("INFLUXDB_DB", "postfix_metrics")
INFLUXDB_USER = os.getenv("INFLUXDB_USER", "monitor123")
INFLUXDB_PASSWORD = os.getenv("INFLUXDB_PASSWORD", "monitor123")
POSTFIX_CONTAINER_NAME = os.getenv("POSTFIX_CONTAINER_NAME", "postfix_test")

# Cliente de InfluxDB
client = InfluxDBClient(host=INFLUXDB_HOST, port=INFLUXDB_PORT, username=INFLUXDB_USER, password=INFLUXDB_PASSWORD, database=INFLUXDB_DB)

# Patrones Grok (adaptados a regex de Python)
# Captura de logs de Postfix con timestamp y hostname
LOG_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+\d{2}:\d{2})\s+"
    r"(?P<hostname>\S+)\s+"
    r"postfix/(?P<program>\w+)\[(?P<pid>\d+)\]:\s+"
    r"(?P<message>.*)$"
)

# Patrones específicos para el campo 'message'
MESSAGE_PATTERNS = [
    # Delivered mail
    re.compile(
        r"^(?P<queue_id>\w+):\s+to=<(?P<to_address>[^>]+)>," +
        r"\s+relay=(?P<relay>[^,]+),\s+" +
        r"delay=(?P<delay>\d+\.?\d*),\s+delays=(?P<delays>[^,]+),\s+dsn=(?P<dsn>[^,]+),\s+" +
        r"status=(?P<status>\w+)\s+\((?P<details>.*)\)$"
    ),
    # Sent mail (queued)
    re.compile(
        r"^(?P<queue_id>\w+):\s+from=<(?P<from_address>[^>]+)>," +
        r"\s+size=(?P<size>\d+),\s+" +
        r"nrcpt=(?P<nrcpt>\d+)\s+\(queue active\)$"
    ),
    # Received mail
    re.compile(
        r"^(?P<queue_id>\w+):\s+client=(?P<client>[^,]+),\s+sasl_method=(?P<sasl_method>[^,]+),\s+" +
        r"sasl_username=(?P<sasl_username>.*)$"
    ),
    # Bounce
    re.compile(
        r"^(?P<queue_id>\w+):\s+sender non-delivery notification:\s+(?P<bounce_id>\w+)$"
    ),
    # Reject
    re.compile(
        r"^(?P<queue_id>\w+):\s+reject:\s+(?P<reason>.*)$"
    ),
    # Connect/disconnect
    re.compile(
        r"^connect from\s+(?P<client_ip>\S+)$"
    ),
    re.compile(
        r"^disconnect from\s+(?P<client_ip>\S+)\s+.*$"
    ),
    # Pickup
    re.compile(
        r"^(?P<queue_id>\w+): uid=(?P<uid>\d+) from=<(?P<from_address>[^>]+)>$"
    ),
    # Cleanup
    re.compile(
        r"^(?P<queue_id>\w+): message-id=<(?P<message_id>[^>]+)>$"
    ),
    # Removed
    re.compile(
        r"^(?P<queue_id>\w+): removed$"
    ),
]

def parse_log_line(line):
    print(f"DEBUG: Intentando parsear línea: {line}", flush=True) # DEBUG
    match = LOG_PATTERN.match(line)
    if not match:
        print("DEBUG: No coincide con LOG_PATTERN", flush=True) # DEBUG
        return None

    data = match.groupdict()
    print(f"DEBUG: Coincide con LOG_PATTERN: {data}", flush=True) # DEBUG
    
    # Intentar parsear el campo 'message' con patrones específicos
    message_parsed = False # DEBUG
    for i, pattern in enumerate(MESSAGE_PATTERNS): # DEBUG: Added enumerate
        print(f"DEBUG: Probando MESSAGE_PATTERN {i}: {pattern.pattern}", flush=True) # DEBUG
        msg_match = pattern.match(data['message'])
        if msg_match:
            data.update(msg_match.groupdict())
            message_parsed = True # DEBUG
            print(f"DEBUG: Coincide con MESSAGE_PATTERN {i}: {data}", flush=True) # DEBUG
            break
    
    if not message_parsed: # DEBUG
        print("DEBUG: No coincide con NINGÚN MESSAGE_PATTERN", flush=True) # DEBUG

    return data

def write_to_influxdb(parsed_data):
    if not parsed_data:
        print("DEBUG: No hay datos parseados para escribir.", flush=True) # DEBUG
        return

    print(f"DEBUG: Preparando para escribir a InfluxDB: {parsed_data}", flush=True) # DEBUG

    json_body = [
        {
            "measurement": "postfix_metrics",
            "tags": {
                "hostname": parsed_data.get("hostname", "unknown")
            },
            "fields": {}
        }
    ]

    # Add tags
    for tag_key in ["program", "status", "client_ip", "queue_id"]:
        if parsed_data.get(tag_key):
            json_body[0]["tags"][tag_key] = parsed_data[tag_key]

    # Add fields
    fields_added = False
    for field_key, field_type in {
        "pid": int, "size": int, "nrcpt": int, "delay": float, "uid": int,
        "to_address": str, "from_address": str, "relay": str, "dsn": str,
        "details": str, "bounce_id": str, "reason": str, "client": str,
        "sasl_method": str, "sasl_username": str, "message_id": str,
        "message": str # Captura el mensaje original si no hay un parseo más específico
    }.items():
        value = parsed_data.get(field_key)
        if value is not None:
            try:
                if field_type == int:
                    json_body[0]["fields"][field_key] = int(value)
                elif field_type == float:
                    json_body[0]["fields"][field_key] = float(value)
                else:
                    json_body[0]["fields"][field_key] = str(value)
                fields_added = True
            except ValueError:
                print(f"DEBUG: Error de conversión de tipo para {field_key}: {value}", flush=True) # DEBUG
                pass
    
    if not fields_added:
        json_body[0]["fields"]["raw_message"] = parsed_data.get('message', '')

    print(f"DEBUG: JSON a enviar a InfluxDB: {json_body}", flush=True) # DEBUG

    try:
        client.write_points(json_body)
        print(f"Escrito a InfluxDB: {json_body}", flush=True) # DEBUG
    except Exception as e:
        print(f"ERROR: Falló la escritura a InfluxDB: {e}", flush=True) # DEBUG


def main():
    print(f"Iniciando el parser de logs de Postfix para el contenedor: {POSTFIX_CONTAINER_NAME}", flush=True)
    client_docker = docker.from_env()
    try:
        container = client_docker.containers.get(POSTFIX_CONTAINER_NAME)
        print(f"DEBUG: Contenedor '{POSTFIX_CONTAINER_NAME}' obtenido exitosamente.", flush=True) # DEBUG
    except docker.errors.NotFound:
        print(f"Error: Contenedor '{POSTFIX_CONTAINER_NAME}' no encontrado.", flush=True) # DEBUG
        return
    except Exception as e:
        print(f"ERROR: Falló al obtener el contenedor: {e}", flush=True) # DEBUG
        return

    try:
        for line in container.logs(stream=True, follow=True, tail='all', since=None):
            decoded_line = line.decode('utf-8').strip()
            if decoded_line:
                parsed_data = parse_log_line(decoded_line)
                if parsed_data:
                    write_to_influxdb(parsed_data)
                else:
                    print(f"No se pudo parsear la línea: {decoded_line}", flush=True) # DEBUG
            else:
                print("DEBUG: Línea vacía recibida.", flush=True) # DEBUG
    except Exception as e:
        print(f"ERROR: Falló el streaming de logs: {e}", flush=True) # DEBUG


if __name__ == "__main__":
    main()