# predictor/predict_signal.py
"""
Query Prometheus, compute EWMA slope for latency and CPU, emit scale signal.
Outputs JSON to stdout or POST to webhook.
"""
import requests, time, math, os, statistics, json
from datetime import datetime, timedelta

PROM_URL = os.getenv('PROM_URL', 'http://localhost:9090')
PROM_QUERY_RANGE = os.getenv('PROM_RANGE', '5m')  # lookback window
PREDICT_HORIZON = int(os.getenv('HORIZON_SECONDS', '60'))
WEBHOOK = os.getenv('WEBHOOK_URL')  # optional

def prom_query_range(metric, duration='5m', step='15s'):
    url = f"{PROM_URL}/api/v1/query_range"
    params = {'query': metric, 'start': str(int((time.time() - 300))), 'end': str(int(time.time())), 'step': step}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()

def extract_values(result_json):
    # returns list of floats
    try:
        values = result_json['data']['result'][0]['values']
        return [float(v[1]) for v in values]
    except (IndexError, KeyError):
        return []

def ewma(data, alpha=0.3):
    if not data:
        return None
    s = data[0]
    for x in data[1:]:
        s = alpha * x + (1 - alpha) * s
    return s

def slope(xs):
    # compute simple slope (linear regression) of xs against time indices
    if len(xs) < 2:
        return 0.0
    n = len(xs)
    x = list(range(n))
    mean_x = sum(x)/n
    mean_y = sum(xs)/n
    num = sum((xi-mean_x)*(yi-mean_y) for xi, yi in zip(x, xs))
    den = sum((xi-mean_x)**2 for xi in x)
    return num/den if den != 0 else 0.0

def decide_action(cpu_vals, latency_vals):
    # thresholds — tune for your app
    cpu_current = cpu_vals[-1] if cpu_vals else 0.0
    lat_current = latency_vals[-1] if latency_vals else 0.0
    cpu_slope = slope(cpu_vals)
    lat_slope = slope(latency_vals)

    # heuristic:
    # scale up if cpu > 70% or latency rising quickly
    # scale down if cpu < 30% and latency stable
    if cpu_current > 70 or lat_current > 1.0 or cpu_slope > 0.5 or lat_slope > 0.02:
        return 'scale_up'
    if cpu_current < 30 and lat_current < 0.5 and cpu_slope < -0.2 and lat_slope < -0.01:
        return 'scale_down'
    return 'no_action'

def emit_signal(signal, meta):
    payload = {
        'signal': signal,
        'meta': meta,
        'ts': datetime.utcnow().isoformat()+'Z'
    }
    print(json.dumps(payload))
    if WEBHOOK:
        try:
            requests.post(WEBHOOK, json=payload, timeout=5)
        except Exception as e:
            print("Webhook failed:", e)

def main():
    # query CPU metric
    cpu_q = 'avg_over_time(host_cpu_percent[5m])'  # metric exported by cpu_exporter
    cpu_data = extract_values(prom_query_range(cpu_q))
    # query p95 latency (example Prometheus histogram summary conversion depends on your metrics)
    # If you exposed histogram buckets, you'd query histogram_quantile(0.95, sum(rate(http_request_latency_seconds_bucket[5m])) by (le))
    # For simplicity assume you have a metric http_request_latency_seconds_sum and count to compute average:
    lat_q = 'histogram_quantile(0.95, sum(rate(http_request_latency_seconds_bucket[5m])) by (le))'
    latency_data = extract_values(prom_query_range(lat_q))

    # fallback: if histogram query returned nothing, try average
    if not latency_data:
        avg_q = 'rate(http_request_latency_seconds_sum[5m]) / rate(http_request_latency_seconds_count[5m])'
        latency_data = extract_values(prom_query_range(avg_q))

    action = decide_action(cpu_data, latency_data)

    meta = {
        'cpu_current': cpu_data[-1] if cpu_data else None,
        'latency_current': latency_data[-1] if latency_data else None,
        'cpu_points': cpu_data[-5:],
        'latency_points': latency_data[-5:],
    }
    emit_signal(action, meta)

if __name__ == '__main__':
    main()
