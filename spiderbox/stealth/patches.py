from __future__ import annotations

from typing import Any


def patch_navigator(profile: dict[str, Any]) -> str:
    plugins_js = ", ".join(
        f'{{"name": "{p}", "filename": "internal-pdf-viewer", "description": "Portable Document Format"}}'
        for p in profile.get("plugins", [])
    )

    languages_js = ", ".join(f'"{lang}"' for lang in profile.get("languages", ["en-US"]))

    return f"""
(() => {{
    Object.defineProperty(navigator, 'webdriver', {{
        get: () => undefined,
    }});

    Object.defineProperty(navigator, 'platform', {{
        get: () => '{profile.get("platform", "Win32")}',
    }});

    Object.defineProperty(navigator, 'vendor', {{
        get: () => '{profile.get("vendor", "Google Inc.")}',
    }});

    Object.defineProperty(navigator, 'languages', {{
        get: () => [{languages_js}],
    }});

    if ({profile.get("plugins_count", 0)} > 0) {{
        const pluginData = [{plugins_js}];
        const pluginArray = pluginData.map(p => {{
            const plugin = Object.create(Plugin.prototype);
            Object.defineProperties(plugin, {{
                name: {{ get: () => p.name }},
                filename: {{ get: () => p.filename }},
                description: {{ get: () => p.description }},
                length: {{ get: () => 1 }},
            }});
            return plugin;
        }});
        Object.defineProperty(navigator, 'plugins', {{
            get: () => {{
                const list = Object.create(PluginArray.prototype);
                pluginArray.forEach((p, i) => {{ list[i] = p; }});
                Object.defineProperty(list, 'length', {{ get: () => pluginArray.length }});
                return list;
            }},
        }});
    }}
}})();
"""
