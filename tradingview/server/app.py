from flask import Flask

from .routes import register_routes
from .service import install_shutdown_hooks


def create_app():

    app = Flask(__name__)

    register_routes(app)

    # Queued screenshot/news work is drained on normal exit so an
    # accepted webhook does not silently disappear.
    install_shutdown_hooks()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8080,
        debug=True,
    )