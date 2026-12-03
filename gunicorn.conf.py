"""Gunicorn configuration for the TradingView webhook server.

Start it with:

    gunicorn -c gunicorn.conf.py tradingview.server.app:app

Values here are tuned for this architecture, where accepted webhooks
return immediately and the real work runs in per-process background
executors that share one Chromium profile through an flock.
"""

# Nginx terminates TLS on the same VPS and proxies to this address.
bind = "127.0.0.1:8080"

# One worker process.
#
# Every worker process creates its own screenshot/news/analytics
# executors and its own Chromium session. Extra processes do not add
# screenshot throughput, because the shared profile lock serializes
# browser work anyway; they only add idle Chromium/ThreadPool memory
# and make it ambiguous which process owns a queued alert.
workers = 1

# Threads let several webhook requests be accepted while one request
# is blocked in a slow Discord POST. The screenshot and news queues
# stay single-threaded, so the browser profile is still serialized.
worker_class = "gthread"
threads = 4

# Request timeout, not a batch timeout.
#
# Gunicorn measures this against the worker's request loop, so a long
# background screenshot batch does not trip it. It does bound a hung
# request: process_alert() forwards the alert to Discord synchronously
# with requests' 60s connect and 60s read timeouts, so anything below
# ~120s could abort a worker in the middle of forwarding an alert.
timeout = 180

# Time the master waits after SIGTERM before SIGKILLing a worker.
# Must be longer than SHUTDOWN_GRACE_SECONDS (default 60), because the
# worker spends that window draining queued work. Keep systemd's
# TimeoutStopSec longer than this value as well.
graceful_timeout = 90

keepalive = 5

# Executors are created at import time and threads do not survive a
# fork, so the app must be imported inside each worker.
preload_app = False

accesslog = "-"
errorlog = "-"
loglevel = "info"

# worker_exit is not used: in current Gunicorn releases that hook runs
# in the master process, after the worker is already gone, so it
# cannot drain the worker's in-memory queues.


def post_worker_init(worker):
    """Install the queue-drain signal handlers inside the worker.

    Gunicorn resets and installs its own signal handlers around app
    import; the order differs between releases. Re-installing here,
    after the worker is fully initialised, guarantees the drain runs
    on SIGTERM/SIGINT no matter which handler Gunicorn left behind.
    """

    from tradingview.server.service import install_shutdown_hooks

    install_shutdown_hooks()
