"""Render entry point that combines the demo API and the triage endpoint."""

import hmac
import logging
import os
import re
import sys
from pathlib import Path

from flask import jsonify, request

PROJECT_ROOT = Path(__file__).resolve().parent
SERVICE_DIR = PROJECT_ROOT / "buggy-service"
TRIAGE_AGENT_DIR = PROJECT_ROOT / "triage-agent"
for module_dir in (SERVICE_DIR, TRIAGE_AGENT_DIR):
    if str(module_dir) not in sys.path:
        sys.path.insert(0, str(module_dir))

from triage_agent import triage  # noqa: E402
from main import app  # noqa: E402

logger = logging.getLogger(__name__)


@app.route("/triage", methods=["POST"])
def triage_incident():
    """Run the existing agent against incidents collected by this demo app."""
    expected_token = os.environ.get("TRIAGE_API_TOKEN", "")
    if not expected_token:
        return jsonify({"error": "Triage endpoint is not configured."}), 503

    authorization = request.headers.get("Authorization", "")
    scheme, separator, supplied_token = authorization.partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not hmac.compare_digest(supplied_token, expected_token)
    ):
        return jsonify({"error": "Unauthorized."}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "A JSON request body is required."}), 400

    service_name = payload.get("service_name", "payment-api")
    if (
        not isinstance(service_name, str)
        or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", service_name)
    ):
        return jsonify({"error": "service_name has an invalid format."}), 400

    if not os.environ.get("DEEPSEEK_API_KEY"):
        return jsonify({"error": "Triage endpoint is not configured."}), 503

    try:
        report = triage(service_name)
    except Exception as exc:
        # Do not log exception text or request headers, which may contain secrets.
        logger.error("Triage request failed (exception type: %s)", type(exc).__name__)
        return jsonify({"error": "Triage failed. Check the service logs."}), 502

    return jsonify({"service_name": service_name, "report": report}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
