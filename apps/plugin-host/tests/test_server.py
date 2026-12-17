from glafira_plugin_host.server import validate_arguments


def test_tool_arguments_are_strict_and_typed():
    schema = {
        "properties": {
            "name": {"type": "string"},
            "count": {"type": "integer"},
            "enabled": {"type": "boolean"},
        }
    }
    validate_arguments(schema, {"name": "x", "count": 1, "enabled": True})


def test_tool_arguments_reject_extra_or_wrong_types():
    schema = {"properties": {"count": {"type": "integer"}}}
    try:
        validate_arguments(schema, {"count": True})
    except ValueError:
        pass
    else:
        raise AssertionError("bool must not pass as integer")
    try:
        validate_arguments(schema, {"count": 1, "extra": "x"})
    except ValueError:
        pass
    else:
        raise AssertionError("unknown argument must be rejected")


def test_build_server_registers_only_granted_tools_and_redacts_audit(monkeypatch, tmp_path):
    import inspect
    from types import SimpleNamespace

    import glafira_plugin_host.server as server_module
    from glafira_plugin_host.audit import AuditSink

    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
        "additionalProperties": False,
    }
    tool = SimpleNamespace(
        name="read_status",
        description="Read a sample status",
        capability="sample.read",
        input_schema=schema,
    )
    plugin = SimpleNamespace(
        manifest=SimpleNamespace(
            plugin_id="sample-reader",
            version="1.0.0",
            tools=(tool,),
        ),
        granted_capabilities=frozenset({"sample.read"}),
        directory=tmp_path,
        entrypoint=tmp_path / "worker.py",
    )

    class FakeRegistry:
        def plugins(self):
            return (plugin,)

        def get_tool(self, plugin_id, tool_name):
            assert plugin_id == "sample-reader"
            assert tool_name == "read_status"
            return plugin, tool

    class FakeMCPServer:
        def __init__(self, name, instructions=None):
            self.name = name
            self.instructions = instructions
            self.registered = []

        def tool(self, *, name, description):
            def decorate(handler):
                self.registered.append((name, description, handler))
                return handler
            return decorate

    monkeypatch.setattr(server_module, "MCPServer", FakeMCPServer)
    monkeypatch.setattr(server_module, "invoke_worker", lambda *args: {"status": "ok"})
    events = []
    server = server_module.build_server(FakeRegistry(), AuditSink(events.append))

    assert server.name == "GLAFIRA Isolated Plugin Host"
    assert [item[0] for item in server.registered] == ["sample-reader.read_status"]
    handler = server.registered[0][2]
    assert list(inspect.signature(handler).parameters) == ["name"]
    result = handler(name="private-argument")
    assert result["ok"] is True
    assert events[0]["outcome"] == "success"
    assert "private-argument" not in repr(events)
