from flask import Flask, jsonify, request
from prometheus_client import Counter, Histogram, Gauge, generate_latest
import requests, random, time, logging, json

app = Flask(__name__)

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"api-gateway","message":"%(message)s"}'
)
logger = logging.getLogger(__name__)

# ── Prometheus metrics ─────────────────────────────────────
REQUEST_COUNT = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code', 'service']
)
REQUEST_LATENCY = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency',
    ['endpoint', 'service'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)
ACTIVE_REQUESTS = Gauge(
    'active_requests',
    'Currently active requests',
    ['service']
)

ORDER_SERVICE_URL = 'http://order-service:5001'

@app.route('/metrics')
def metrics():
    return generate_latest(), 200, {'Content-Type': 'text/plain'}

@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'service': 'api-gateway'})

@app.route('/order', methods=['POST'])
def create_order():
    start = time.time()
    ACTIVE_REQUESTS.labels(service='api-gateway').inc()
    
    try:
        data = request.get_json() or {'item': 'default', 'qty': 1}
        logger.info(f"Received order request: {data}")
        
        # Simulate occasional errors (10% error rate)
        if random.random() < 0.10:
            logger.error("Simulated upstream failure")
            REQUEST_COUNT.labels(
                method='POST', endpoint='/order',
                status_code='500', service='api-gateway'
            ).inc()
            return jsonify({'error': 'upstream failure'}), 500
        
        # Forward to order-service
        response = requests.post(
            f'{ORDER_SERVICE_URL}/process',
            json=data, timeout=5
        )
        
        duration = time.time() - start
        REQUEST_LATENCY.labels(
            endpoint='/order', service='api-gateway'
        ).observe(duration)
        REQUEST_COUNT.labels(
            method='POST', endpoint='/order',
            status_code=str(response.status_code),
            service='api-gateway'
        ).inc()
        
        logger.info(f"Order processed in {duration:.3f}s status={response.status_code}")
        return response.json(), response.status_code
        
    except Exception as e:
        logger.error(f"Order failed: {str(e)}")
        REQUEST_COUNT.labels(
            method='POST', endpoint='/order',
            status_code='500', service='api-gateway'
        ).inc()
        return jsonify({'error': str(e)}), 500
    finally:
        ACTIVE_REQUESTS.labels(service='api-gateway').dec()

@app.route('/load-test')
def load_test():
    """Endpoint to simulate traffic — call this to generate metrics"""
    results = []
    for _ in range(10):
        try:
            r = requests.post(
                f'http://localhost:5000/order',
                json={'item': f'item-{random.randint(1,100)}', 'qty': random.randint(1,5)},
                timeout=2
            )
            results.append(r.status_code)
        except:
            results.append(500)
    return jsonify({'results': results})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)