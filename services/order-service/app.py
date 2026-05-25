from flask import Flask, jsonify, request
from prometheus_client import Counter, Histogram, generate_latest
import requests, random, time, logging

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"order-service","message":"%(message)s"}'
)
logger = logging.getLogger(__name__)

REQUEST_COUNT = Counter(
    'http_requests_total', 'Total requests',
    ['method', 'endpoint', 'status_code', 'service']
)
REQUEST_LATENCY = Histogram(
    'http_request_duration_seconds', 'Latency',
    ['endpoint', 'service'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5]
)
ORDERS_PROCESSED = Counter(
    'orders_processed_total', 'Total orders processed',
    ['status']
)

NOTIFICATION_URL = 'http://notification-service:5002'

@app.route('/metrics')
def metrics():
    return generate_latest(), 200, {'Content-Type': 'text/plain'}

@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'service': 'order-service'})

@app.route('/process', methods=['POST'])
def process_order():
    start = time.time()
    data = request.get_json()
    
    # Simulate variable processing time
    time.sleep(random.uniform(0.05, 0.3))
    
    # Simulate 5% failure rate
    if random.random() < 0.05:
        logger.error(f"Order processing failed for: {data}")
        ORDERS_PROCESSED.labels(status='failed').inc()
        REQUEST_COUNT.labels(
            method='POST', endpoint='/process',
            status_code='500', service='order-service'
        ).inc()
        return jsonify({'error': 'processing failed'}), 500
    
    order_id = f"ORD-{random.randint(10000,99999)}"
    logger.info(f"Order {order_id} processed successfully")
    ORDERS_PROCESSED.labels(status='success').inc()
    
    # Notify asynchronously
    try:
        requests.post(
            f'{NOTIFICATION_URL}/notify',
            json={'order_id': order_id, 'item': data.get('item')},
            timeout=2
        )
    except Exception as e:
        logger.warning(f"Notification failed (non-critical): {e}")
    
    duration = time.time() - start
    REQUEST_LATENCY.labels(
        endpoint='/process', service='order-service'
    ).observe(duration)
    REQUEST_COUNT.labels(
        method='POST', endpoint='/process',
        status_code='200', service='order-service'
    ).inc()
    
    return jsonify({'order_id': order_id, 'status': 'confirmed'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001)