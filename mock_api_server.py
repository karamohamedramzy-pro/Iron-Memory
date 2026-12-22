"""
خادم API تجريبي اختياري لاختبار ربط تطبيق (الذاكرة الحديدية) مع قاعدة بيانات خارجية عبر HTTP REST API.
التشغيل: python3 mock_api_server.py
الرابط: http://127.0.0.1:5001
"""
from flask import Flask, jsonify, request

api = Flask(__name__)

STORE: dict[str, list[dict]] = {
    "notes": [],
    "transactions": [],
    "events": [],
}
COUNTERS: dict[str, int] = {"notes": 1, "transactions": 1, "events": 1}


@api.route("/health", methods=["GET"])
def health():
    return jsonify(
        {
            "status": "ok",
            "service": "Iron Memory Mock External API",
            "counts": {k: len(v) for k, v in STORE.items()},
        }
    )


def _register_crud(collection: str) -> None:
    @api.route(f"/{collection}", methods=["GET"], endpoint=f"list_{collection}")
    def list_items():
        return jsonify({"data": STORE[collection]})

    @api.route(f"/{collection}", methods=["POST"], endpoint=f"create_{collection}")
    def create_item():
        payload = request.get_json(silent=True) or {}
        item_id = COUNTERS[collection]
        COUNTERS[collection] += 1
        record = {**payload, "id": item_id}
        STORE[collection].append(record)
        return jsonify({"data": record}), 201

    @api.route(f"/{collection}/<int:item_id>", methods=["PUT", "PATCH"], endpoint=f"update_{collection}")
    def update_item(item_id: int):
        payload = request.get_json(silent=True) or {}
        for idx, item in enumerate(STORE[collection]):
            if int(item.get("id", -1)) == item_id:
                STORE[collection][idx] = {**item, **payload, "id": item_id}
                return jsonify({"data": STORE[collection][idx]})
        return jsonify({"error": "Not found"}), 404

    @api.route(f"/{collection}/<int:item_id>", methods=["DELETE"], endpoint=f"delete_{collection}")
    def delete_item(item_id: int):
        before = len(STORE[collection])
        STORE[collection] = [x for x in STORE[collection] if int(x.get("id", -1)) != item_id]
        if len(STORE[collection]) == before:
            return jsonify({"error": "Not found"}), 404
        return jsonify({"deleted": True})


for _col in ("notes", "transactions", "events"):
    _register_crud(_col)


if __name__ == "__main__":
    api.run(host="127.0.0.1", port=5001, debug=False)
