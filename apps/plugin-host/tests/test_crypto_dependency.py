from importlib.metadata import version


def test_plugin_host_uses_approved_cryptography_release() -> None:
    assert version("cryptography") == "51.0.1"
