# GLAFIRA OSS research portfolio

`catalog.json` is a broad research inventory of 111 candidate upstream repositories. It is **not** an acquisition list and does not authorize downloads, runtime dependencies or integration.

The legacy `oss-source-portfolio` workflow and its direct-network/full-archive uploader have been retired. Do not run or recreate a bulk downloader over this catalogue.

The active source acquisition is restricted to `experiments/portfolio-source-catalog/acquisition-selection.json`, which pins four exact source revisions corresponding to current runtime dependencies. The existing Tauri plugin workspace cache, Windows API references and AndroidX source JARs are handled by their separate bounded acquisitions.

All remaining candidates require a concrete GLAFIRA function gap, an exact version/commit, license/NOTICE and transitive-dependency review, platform compatibility and explicit integration rationale before they can be added to the selected manifest.
