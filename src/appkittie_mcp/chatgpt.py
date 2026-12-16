"""ChatGPT-specific tool annotations for the plugin endpoint."""

from .oauth import OAUTH_SCOPE, PUBLIC_TOOLS


def tool_definitions(tools):
    # Copy descriptors so metadata for existing MCP clients stays independent.
    result = []
    for tool in tools:
        scheme = (
            {"type": "noauth"} if tool["name"] in PUBLIC_TOOLS else
            {"type": "oauth2", "scopes": [OAUTH_SCOPE]}
        )
        result.append({
            **tool,
            "annotations": {**tool.get("annotations", {}), "destructiveHint": False},
            "securitySchemes": [scheme],
            "_meta": {**tool.get("_meta", {}), "securitySchemes": [scheme]},
        })
    return result
