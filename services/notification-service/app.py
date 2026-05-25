from flask import Flask, jsonify, request
from prometheus_client import Counter, Histogram, generate_latest
import random, time, logging

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"notification-service","message":"%(message)s"}'
)
logger = logging.getLogger(__name__)

NOTIFICATIONS_SENT = Counter(
    'notifications_sent_total', 'Notifications sent',
    ['channel', 'status']
)
REQUEST_LATENCY = Histogram(
    'http_request_duration_seconds', 'Latency',
    ['endpoint', 'service']
)

@app.route('/metrics')
def metrics():
    return generate_latest(), 200, {'Content-Type': 'text/plain'}

@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'service': 'notification-service'})

@app.route('/notify', methods=['POST'])
def notify():
    start = time.time()
    data = request.get_json()
    
    # Simulate sending email + SMS
    for channel in ['email', 'sms']:
        time.sleep(random.uniform(0.01, 0.05))
        if random.random() < 0.03:  # 3% failure per channel
            logger.error(f"Failed to send {channel} for order {data.get('order_id')}")
            NOTIFICATIONS_SENT.labels(channel=channel, status='failed').inc()
        else:
            logger.info(f"Sent {channel} notification for order {data.get('order_id')}")
            NOTIFICATIONS_SENT.labels(channel=channel, status='sent').inc()
    
    REQUEST_LATENCY.labels(
        endpoint='/notify', service='notification-service'
    ).observe(time.time() - start)
    
    return jsonify({'status': 'notifications queued'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002)