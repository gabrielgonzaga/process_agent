# Architecture Problems & Solutions

## Pydantic V2 Compatibility Issues (Feb 2026)

### Problem Description
The project encountered a critical `PydanticSchemaGenerationError` during the OpenAPI schema generation phase of the ADK (Agent Development Kit) backend startup. This error manifested as a 500 Internal Server Error when accessing `/openapi.json` and prevented the Agent Playground and other tools from introspecting the API.

**Specific Error:**
`pydantic.errors.PydanticSchemaGenerationError: Unable to generate pydantic-core schema for <class 'typing.Dict[str, fastapi.openapi.models.Encoding]'>`

**Root Cause:**
1.  **FastAPI / Pydantic V2 Incompatibility**: The installed version of FastAPI uses `typing.Dict` with `GenericAlias` in its internal models (specifically `Encoding`). Pydantic V2's schema generator struggles with certain `GenericAlias` types when doing introspection, leading to a recursion or lookup failure.
2.  **ADK & HTTP Clients**: The ADK and its dependencies (like `mcp`) use `httpx.Client`, `httpx.AsyncClient`, and `aiohttp.ClientSession`. Pydantic V2 attempts to generate schemas for these complex objects when they are part of the agent's state or dependencies, which fails because they are not Pydantic models.

### Solution: Runtime Monkeypatching (`run_local.py`)

To resolve this without waiting for upstream library fixes, we implemented a robust monkeypatching strategy in `run_local.py`.

#### 1. Patching `GenericAlias` Schema Generation
We intercept `pydantic._internal._generate_schema.GenerateSchema._generate_schema_inner`. If schema generation starts for a `GenericAlias` (like `dict[str, Encoding]`), we intercept the exception and return a safe fallback schema:
- For `Dict` types: Returns `core_schema.dict_schema()`
- For `List` types: Returns `core_schema.list_schema()`
- For others: Returns `core_schema.any_schema()`

#### 2. Patching Invalid Type Handling
We patch `pydantic.json_schema.GenerateJsonSchema.handle_invalid_for_json_schema` to return a default JSON schema object (`{ "type": "object", "description": "Auto-fixed invalid type..." }`) instead of raising an error. This ensures that even if a specific field fails, the rest of the API remains documented and usable.

#### 3. Patching HTTP Clients
We explictly add a `__get_pydantic_core_schema__` class method to `mcp.client.session.ClientSession`, `httpx.Client`, and `httpx.AsyncClient`. This tells Pydantic to treat these objects as "Any" (`core_schema.any_schema()`) during validation/serialization, bypassing the deep introspection that causes crashes.

### Usage
Always use `run_local.py` to start the backend. It applies these patches *before* importing the ADK or FastAPI apps.

```bash
USE_LOCAL_DB=true uv run python run_local.py
```
