"""
Shared module for LifeMate architecture.
Cung cấp các tiện ích cấu hình đường dẫn và Tool Gateway Contract.
"""

from shared.env_config import PROJECT_ROOT, DATA_DIR, setup_zaic_sdk
from shared.tool_gateway import ToolGatewayProtocol

__all__ = ["PROJECT_ROOT", "DATA_DIR", "setup_zaic_sdk", "ToolGatewayProtocol"]

