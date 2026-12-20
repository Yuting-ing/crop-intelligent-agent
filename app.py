"""Local Flask entry point for the M4 web MVP."""

import os
from typing import Dict, Optional, Tuple

from src.services.api import create_app


def runtime_settings(env: Optional[Dict[str, str]] = None) -> Tuple[str, int]:
    source = os.environ if env is None else env
    host = str(source.get("CROP_AGENT_HOST", "127.0.0.1") or "127.0.0.1").strip() or "127.0.0.1"
    raw_port = str(source.get("CROP_AGENT_PORT", "8000")).strip()
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("CROP_AGENT_PORT 必须是整数: %s" % raw_port) from exc
    if not 1 <= port <= 65535:
        raise ValueError("CROP_AGENT_PORT 必须在 1-65535 之间: %s" % port)
    return host, port


def main() -> None:
    try:
        host, port = runtime_settings()
    except ValueError as exc:
        raise SystemExit("启动参数错误: %s" % exc)
    app = create_app()
    print("农作物智能体本地演示：http://%s:%s/" % (host, port), flush=True)
    print("提示：未配置 LLM_API_KEY 时，可选择 mock 报告模式进行离线演示。", flush=True)
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()