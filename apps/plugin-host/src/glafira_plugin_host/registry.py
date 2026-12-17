"""Filesystem plugin discovery, publisher trust and explicit capability grants."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .manifest import ManifestError, PluginManifest, parse_and_verify_manifest


class RegistryError(RuntimeError):
    """A plugin is unavailable or fails a registry policy check."""


@dataclass(frozen=True, slots=True)
class RegisteredPlugin:
    manifest: PluginManifest
    directory: Path
    entrypoint: Path
    granted_capabilities: frozenset[str]


class PluginRegistry:
    def __init__(
        self,
        plugin_root: Path,
        *,
        trusted_publishers: dict[str, bytes],
        capability_grants: dict[str, set[str]],
        disabled_plugins: set[str] | None = None,
    ) -> None:
        candidate_root = Path(plugin_root).absolute()
        if candidate_root.is_symlink():
            raise RegistryError("plugin root must not be a symlink")
        self.root = candidate_root.resolve(strict=True)
        if not self.root.is_dir():
            raise RegistryError("plugin root must be a real directory")
        self.trusted_publishers = dict(trusted_publishers)
        self.capability_grants = {key: frozenset(value) for key, value in capability_grants.items()}
        self.disabled_plugins = frozenset(disabled_plugins or ())
        self._plugins: dict[str, RegisteredPlugin] = {}
        self._load()

    def _load(self) -> None:
        for directory in sorted(self.root.iterdir()):
            if directory.is_symlink() or not directory.is_dir():
                continue
            manifest_path = directory / "manifest.json"
            if manifest_path.is_symlink() or not manifest_path.is_file():
                continue
            try:
                raw = manifest_path.read_bytes()
                manifest = parse_and_verify_manifest(raw, self.trusted_publishers)
            except (OSError, ManifestError) as error:
                raise RegistryError("plugin manifest rejected") from error
            if manifest.plugin_id != directory.name or manifest.plugin_id in self._plugins:
                raise RegistryError("plugin directory identity mismatch")
            if manifest.plugin_id in self.disabled_plugins:
                continue
            granted = self.capability_grants.get(manifest.plugin_id, frozenset())
            if not manifest.requested_capabilities.issubset(granted):
                # Default-deny: one ungranted capability disables the whole plugin.
                continue
            candidate = directory / manifest.entrypoint
            cursor = directory
            for part in Path(manifest.entrypoint).parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    raise RegistryError("plugin entrypoint must not traverse symlinks")
            entrypoint = candidate.resolve(strict=True)
            if not entrypoint.is_file() or not entrypoint.is_relative_to(directory.resolve()):
                raise RegistryError("plugin entrypoint escapes its installation directory")
            if entrypoint.stat().st_size > 256 * 1024:
                raise RegistryError("plugin entrypoint exceeds the size limit")
            digest = hashlib.sha256(entrypoint.read_bytes()).hexdigest()
            if digest != manifest.entrypoint_sha256:
                raise RegistryError("plugin entrypoint digest does not match its signed manifest")
            self._plugins[manifest.plugin_id] = RegisteredPlugin(manifest, directory, entrypoint, frozenset(granted))

    def plugins(self) -> tuple[RegisteredPlugin, ...]:
        return tuple(self._plugins[key] for key in sorted(self._plugins))

    def get_tool(self, plugin_id: str, tool_name: str) -> tuple[RegisteredPlugin, Any]:
        plugin = self._plugins.get(plugin_id)
        if plugin is None:
            raise RegistryError("plugin is not enabled")
        for tool in plugin.manifest.tools:
            if tool.name == tool_name and tool.capability in plugin.granted_capabilities:
                return plugin, tool
        raise RegistryError("tool is not granted")
