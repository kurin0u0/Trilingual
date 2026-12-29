"""Configure offline speech dependencies before the native runtime is imported."""

import os


def disable_telemetry():
    # ONNX Runtime 1.32.0 can initialize its event sender at import time.
    # Disabling telemetry via the session API after import is too late.
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
