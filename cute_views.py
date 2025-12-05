# monitoring/cpu_exporter.py
from prometheus_client import start_http_server, Gauge
import psutil
import time
import argparse

CPU_GAUGE = Gauge('host_cpu_percent', 'Host CPU percent (0-100)')

def run(port=8001, interval=5):
    start_http_server(port)
    while True:
        cpu = psutil.cpu_percent(interval=None)
        CPU_GAUGE.set(cpu)
        time.sleep(interval)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8001)
    parser.add_argument('--interval', type=int, default=5)
    args = parser.parse_args()
    run(port=args.port, interval=args.interval)
