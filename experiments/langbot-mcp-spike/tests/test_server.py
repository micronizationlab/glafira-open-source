from glafira_langbot_spike.server import demo_catalog, demo_get_item, demo_status


def test_status_is_explicitly_demo_only() -> None:
    status = demo_status()
    assert status["mode"] == "demo-only"
    assert status["production_connected"] == "false"


def test_catalog_is_fixed_and_deterministic() -> None:
    first = demo_catalog()
    second = demo_catalog()
    assert first == second
    assert [item["id"] for item in first] == ["demo-001", "demo-002"]


def test_item_lookup_returns_only_known_fixture() -> None:
    assert demo_get_item("demo-001")["name"] == "Offline sample record"
    assert demo_get_item("unknown") == {"error": "not_found"}


def test_item_lookup_rejects_malformed_identifiers() -> None:
    assert demo_get_item("../secrets") == {"error": "invalid_item_id"}
    assert demo_get_item("x" * 33) == {"error": "invalid_item_id"}


def test_transport_options_use_pinned_sdk_constructor(monkeypatch) -> None:
    from glafira_langbot_spike import server as spike_server

    captured = {"registered": []}

    class FakeFastMCP:
        def __init__(self, **kwargs):
            captured["constructor"] = kwargs

        def tool(self):
            return lambda function: captured["registered"].append(function.__name__) or function

        def run(self, **kwargs):
            captured["run"] = kwargs

    monkeypatch.setattr(spike_server, "FastMCP", FakeFastMCP)

    spike_server.main()

    assert captured["constructor"]["host"] == "127.0.0.1"
    assert captured["constructor"]["port"] == 8765
    assert captured["constructor"]["stateless_http"] is True
    assert captured["constructor"]["json_response"] is True
    assert captured["run"] == {"transport": "streamable-http"}
    assert captured["registered"] == ["demo_status", "demo_catalog", "demo_get_item"]
