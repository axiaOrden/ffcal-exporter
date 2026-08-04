from flask import request
from flask import jsonify

from .service import process_alert


def register_routes(app):

    @app.post("/webhook/tradingview")
    def tradingview():

        result = process_alert(
            request.get_json(force=True)
        )

        return jsonify(result)
       
    # def tradingview():

    #     print(request.data)
    #     print(request.get_data(as_text=True))

    #     return {"ok": True}