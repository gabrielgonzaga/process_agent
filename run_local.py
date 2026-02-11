
import sys
import os
import uvicorn
import logging
from typing import Any

# 1. Monkeypatch Pydantic Internals to FIX the IsInstanceSchema error (catch-all)
try:
    from pydantic.json_schema import GenerateJsonSchema
    
    original_handle_invalid = GenerateJsonSchema.handle_invalid_for_json_schema
    
    def patched_handle_invalid(self, schema, error_info):
        # Return a default schema instead of raising error
        # This handles httpx.Client, httpx.AsyncClient, aiohttp.ClientSession, etc.
        return {"type": "object", "description": f"Auto-fixed invalid type: {error_info}"}

    GenerateJsonSchema.handle_invalid_for_json_schema = patched_handle_invalid
except ImportError:
    pass

# 2. Monkeypatch Pydantic Internals to FIX GenericAlias error (for core_schema)
try:
    from pydantic._internal import _generate_schema
    from pydantic_core import core_schema
    import types
    
    original_generate_schema_inner = _generate_schema.GenerateSchema._generate_schema_inner
    
    def fixed_generate_schema_inner(self, obj):
        try:
            return original_generate_schema_inner(self, obj)
        except Exception as e:
            # Check if this is the GenericAlias error
            if isinstance(obj, types.GenericAlias) or "GenericAlias" in str(type(obj)):
                # If it's a Dict or List, return minimal schema
                # We can try to guess from str(obj) like 'typing.Dict[str, ...]'
                obj_str = str(obj)
                if "Dict" in obj_str or "dict" in obj_str:
                    return core_schema.dict_schema()
                if "List" in obj_str or "list" in obj_str:
                    return core_schema.list_schema()
                
                # Fallback to any
                return core_schema.any_schema()
            raise e

    _generate_schema.GenerateSchema._generate_schema_inner = fixed_generate_schema_inner

except ImportError:
    pass


# 3. Patch ClientSession and httpx (redundant but safe extra layer)
try:
    import mcp.client.session
    import httpx
    from pydantic import GetCoreSchemaHandler
    from pydantic_core import core_schema
    
    def any_schema(cls, source_type: type[Any], handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
        return core_schema.any_schema()

    mcp.client.session.ClientSession.__get_pydantic_core_schema__ = classmethod(any_schema)
    httpx.Client.__get_pydantic_core_schema__ = classmethod(any_schema)
    httpx.AsyncClient.__get_pydantic_core_schema__ = classmethod(any_schema)
except ImportError:
    pass

# 4. Run ADK CLI
try:
    from google.adk.cli import main
    entry_point = main
except ImportError:
    try:
        from google.adk.cli import run_cli
        entry_point = run_cli
    except ImportError:
        print("Could not find ADK CLI main or run_cli")
        sys.exit(1)

if __name__ == "__main__":
    # Fake argv to simulate "adk api_server app --port 8000"
    sys.argv = ["adk", "api_server", "app", "--port", "8000"]
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    logger.info(f"Invoking ADK CLI with args: {sys.argv}")
    sys.exit(entry_point())
