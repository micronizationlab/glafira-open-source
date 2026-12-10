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
