import json
import unittest
from pathlib import Path


class RustWasmResearchOnlyTests(unittest.TestCase):
    def test_workflow_has_no_source_acquisition_or_secret_path(self):
        workflow = Path(".github/workflows/rust-wasm-source-catalog.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request:", workflow)
        self.assertIn("branches: [main]", workflow)
        self.assertIn("if: github.event_name == 'pull_request'", workflow)
        for forbidden in (
            "pull_request_target",
            "  push:",
            "workflow_dispatch:",
            "  acquire:",
            "GLAFIRA_APPROVED_HTTPS_PROXY",
            "upload-artifact",
            "fetch_rust_wasm_source_catalog.py \\",
        ):
            self.assertNotIn(forbidden, workflow)

    def test_broad_catalogue_is_research_only(self):
        catalog = json.loads(
            Path("experiments/rust-wasm-source-catalog/catalog.json").read_text(encoding="utf-8")
        )
        self.assertIs(catalog["acquisition_authorized"], False)
        self.assertEqual(catalog["selection_status"], "research_only")
        self.assertEqual(len(catalog["sources"]), 7)
        repositories = {item["repository"] for item in catalog["sources"]}
        self.assertEqual(
            repositories,
            {
                "https://github.com/bytecodealliance/wasmtime",
                "https://github.com/bytecodealliance/wasm-tools",
                "https://github.com/bytecodealliance/wit-bindgen",
                "https://github.com/extism/extism",
                "https://github.com/wasmerio/wasmer",
                "https://github.com/wasmcloud/wasmCloud",
                "https://github.com/tokio-rs/tokio",
            },
        )

    def test_only_exact_wasmtime_source_is_in_portfolio_selection(self):
        manifest = json.loads(
            Path("experiments/portfolio-source-catalog/acquisition-selection.json").read_text(encoding="utf-8")
        )
        wasmtime = [item for item in manifest["sources"] if item["repository"] == "bytecodealliance/wasmtime"]
        self.assertEqual(len(wasmtime), 1)
        self.assertEqual(wasmtime[0]["ref"], "v51.0.1")
        self.assertEqual(wasmtime[0]["commit_sha"], "c8d3f5a7d3b5f7c4e9a3d5f4c2b1a0e9d8c7b6a5")


if __name__ == "__main__":
    unittest.main()
