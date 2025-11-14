import docker
import time
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS
import os
import re

# --- Configuration ---
INFLUXDB_HOST = os.environ.get("INFLUXDB_HOST", "localhost")
INFLUXDB_PORT = int(os.environ.get("INFLUXDB_PORT", 8086))
INFLUXDB_USER = os.environ.get("INFLUXDB_USER", "monitor123")
INFLUXDB_PASSWORD = os.environ.get("INFLUXDB_PASSWORD", "monitor123")
INFLUXDB_DB = os.environ.get("INFLUXDB_DB", "postfix_metrics")
POSTFIX_CONTAINER_NAME = os.environ.get("POSTFIX_CONTAINER_NAME", "postfix_test")
CLIENT_ID = f"postfix-parser-{os.uname().nodename}"

# --- InfluxDB Connection ---
influx_url = f"http://{INFLUXDB_HOST}:{INFLUXDB_PORT}"
client = InfluxDBClient(url=influx_url, token=f"{INFLUXDB_USER}:{INFLUXDB_PASSWORD}", org="-")
write_api = client.write_api(write_options=SYNCHRONOUS)

# --- Docker Connection ---
docker_client = docker.from_env()

def parse_log_line(line):
    """Parses a Postfix log line to extract status and relay."""
    status_match = re.search(r'status=(\w+)', line)
    relay_match = re.search(r'relay=([^,]+)', line)
    
    status = status_match.group(1) if status_match else None
    relay = relay_match.group(1) if relay_match else "unknown"
    
    return status, relay

def main_loop():
    """Main loop to get logs and write to InfluxDB."""
    print("Log parser started. Waiting for container...")
    while True:
        try:
            container = docker_client.containers.get(POSTFIX_CONTAINER_NAME)
            print(f"Connected to container '{POSTFIX_CONTAINER_NAME}'. Streaming logs...")
            # Use 'since' to avoid reading old logs on restart
            logs = container.logs(stream=True, follow=True, tail=1, since=int(time.time()))
            
            for line in logs:
                try:
                    line = line.decode('utf-8').strip()
                    status, relay = parse_log_line(line)
                    
                    if status:
                        point = Point("postfix_status") \
                            .tag("status", status) \
                            .tag("relay", relay) \
                            .field("count", 1)
                        write_api.write(bucket=INFLUXDB_DB, record=point)
                        print(f"Logged status: {status}, relay: {relay}")

                except UnicodeDecodeError:
                    # Ignore lines that can't be decoded
                    continue
                    
        except docker.errors.NotFound:
            print(f"Container '{POSTFIX_CONTAINER_NAME}' not found. Retrying in 15 seconds.")
            time.sleep(15)
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            print("Retrying in 15 seconds.")
            time.sleep(15)
        
        # If the log stream breaks for any reason, wait before retrying
        print("Log stream ended. Reconnecting in 5 seconds...")
        time.sleep(5)

if __name__ == "__main__":
    main_loop()
