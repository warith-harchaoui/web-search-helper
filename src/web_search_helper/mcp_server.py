"""MCP server (optional ``[mcp]`` extra): the API's routes as agent tools.

``fastmcp`` is mounted at ``/mcp`` on a copy of :mod:`web_search_helper.api`'s
app; the tools are exactly the routes listed below, by their ``operation_id``,
so the MCP door can never drift from the REST one.

Run it with::

    pip install 'web-search-helper[mcp,embed]'
    WSH_DATA_DIR=site/search-data uvicorn web_search_helper.mcp_server:app --port 8041

MCP endpoint: ``http://127.0.0.1:8041/mcp`` (Streamable HTTP).

Author: Warith Harchaoui <warithmetics@deraison.ai>
"""

from __future__ import annotations

import os
import sys

from contextlib import asynccontextmanager

try:
    from fastmcp import FastMCP
    from fastmcp.server.providers.openapi import MCPType
except ImportError as exc:  # pragma: no cover - exercised only without the extra
    _msg = "the MCP server needs the [mcp] extra. Run: pip install 'web-search-helper[mcp]'"
    # Run as the console script, a traceback would bury this one useful line;
    # a library import keeps the ImportError its callers catch.
    if os.path.basename(sys.argv[0]).startswith("web-search-helper-mcp"):
        raise SystemExit(_msg) from None
    raise ImportError(_msg) from exc

from .api import create_app

#: An explicit allowlist: a route added to the API becomes a tool only by a
#: deliberate edit here. ``query`` is left out on purpose: it expects a
#: 384-number vector, which no agent should be asked to produce.
EXPOSED = ["indexes", "search", "calibrate", "check_online"]


def build_server(app):
    """Mount the MCP server (allowlisted operations) onto ``app``."""
    allowed = set(EXPOSED)
    mcp = FastMCP.from_fastapi(
        app=app,
        name=app.title,
        route_map_fn=lambda route, _t: MCPType.TOOL if route.operation_id in allowed else MCPType.EXCLUDE,
    )
    mcp_app = mcp.http_app(path="/mcp", json_response=True)
    orig_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def _combined_lifespan(target_app):
        async with orig_lifespan(target_app):
            async with mcp_app.lifespan(target_app):
                yield

    app.router.lifespan_context = _combined_lifespan
    for route in mcp_app.routes:
        app.router.routes.append(route)
    return mcp


app = create_app()
build_server(app)


def main(argv: list[str] | None = None) -> None:
    """Console entry point (``web-search-helper-mcp``): the API with MCP at ``/mcp``.

    A click command, so ``--help`` answers instead of starting the server.
    The port also reads ``PORT``, as it did before the options existed.
    """
    import click

    @click.command(context_settings={"help_option_names": ["-h", "--help"]})
    @click.option("--host", envvar="WSH_HOST", default="127.0.0.1", show_default=True)
    @click.option("--port", envvar=["WSH_PORT", "PORT"], default=8041, type=int, show_default=True)
    def serve(host: str, port: int) -> None:
        """Serve the web-search-helper API with its MCP endpoint at /mcp."""
        import uvicorn

        click.echo(f"web-search-helper MCP -> http://{host}:{port}/mcp")
        uvicorn.run(app, host=host, port=port)

    serve.main(args=argv, prog_name="web-search-helper-mcp")


if __name__ == "__main__":  # pragma: no cover
    main()
