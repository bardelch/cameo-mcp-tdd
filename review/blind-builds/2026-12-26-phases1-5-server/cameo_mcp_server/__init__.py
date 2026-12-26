"""MCP server for the Cameo MCP Bridge (contract v0.5, api_version 5).

Start it with ``python3 -S -m cameo_mcp_server`` (Windows: ``py -S -m cameo_mcp_server``), with the folder that holds
this package as the working directory or on PYTHONPATH. Configuration is by environment variables only:
CAMEO_BRIDGE_PORT, CAMEO_BRIDGE_READ_TIMEOUT_S and CAMEO_BRIDGE_WRITE_TIMEOUT_S.
"""
__version__ = "5.0.0"
