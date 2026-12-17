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
