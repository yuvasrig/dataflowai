# ADR-005: Structured output plus JSON fallback

Agent calls prefer function/tool output and fall back once to parsed JSON. Local deterministic fallback keeps demo and test workflows runnable when no model key is configured.

