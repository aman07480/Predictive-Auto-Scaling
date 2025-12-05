# monitoring/middleware.py
import time
from prometheus_client import Counter, Histogram

REQUEST_LATENCY = Histogram(
    'http_request_latency_seconds',
    'HTTP request latency in seconds',
    ['method','path','status']
)
REQUEST_COUNT = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method','path','status']
)

class MetricsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.time()
        response = self.get_response(request)
        latency = time.time() - start
        method = request.method
        path = request.path
        status = str(response.status_code)
        REQUEST_LATENCY.labels(method=method, path=path, status=status).observe(latency)
        REQUEST_COUNT.labels(method=method, path=path, status=status).inc()
        return response
