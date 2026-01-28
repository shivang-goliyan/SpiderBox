from __future__ import annotations

from typing import Any


def patch_navigator(profile: dict[str, Any]) -> str:
    plugins_js = ", ".join(
        f'{{"name": "{p}", "filename": "internal-pdf-viewer", '
        f'"description": "Portable Document Format"}}'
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


def patch_canvas() -> str:
    return """
(() => {
    const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
    const origToBlob = HTMLCanvasElement.prototype.toBlob;

    function addNoise(canvas) {
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const data = imageData.data;
        for (let i = 0; i < data.length; i += 4) {
            // gaussian-ish noise via Box-Muller, clamped small
            const u1 = Math.random();
            const u2 = Math.random();
            const noise = Math.sqrt(-2 * Math.log(u1 || 0.001)) * Math.cos(2 * Math.PI * u2);
            data[i] = Math.max(0, Math.min(255, data[i] + Math.round(noise * 0.5)));
        }
        ctx.putImageData(imageData, 0, 0);
    }

    HTMLCanvasElement.prototype.toDataURL = function(...args) {
        addNoise(this);
        return origToDataURL.apply(this, args);
    };

    HTMLCanvasElement.prototype.toBlob = function(callback, ...args) {
        addNoise(this);
        return origToBlob.call(this, callback, ...args);
    };
})();
"""


def patch_webgl(profile: dict[str, Any]) -> str:
    vendor = profile.get("webgl_vendor", "Google Inc. (NVIDIA)")
    renderer = profile.get(
        "webgl_renderer",
        "ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)",
    )

    return f"""
(() => {{
    const getParameterOrig = WebGLRenderingContext.prototype.getParameter;
    WebGLRenderingContext.prototype.getParameter = function(param) {{
        const ext = this.getExtension('WEBGL_debug_renderer_info');
        if (ext) {{
            if (param === ext.UNMASKED_VENDOR_WEBGL) return '{vendor}';
            if (param === ext.UNMASKED_RENDERER_WEBGL) return '{renderer}';
        }}
        return getParameterOrig.call(this, param);
    }};

    if (typeof WebGL2RenderingContext !== 'undefined') {{
        const getParameter2Orig = WebGL2RenderingContext.prototype.getParameter;
        WebGL2RenderingContext.prototype.getParameter = function(param) {{
            const ext = this.getExtension('WEBGL_debug_renderer_info');
            if (ext) {{
                if (param === ext.UNMASKED_VENDOR_WEBGL) return '{vendor}';
                if (param === ext.UNMASKED_RENDERER_WEBGL) return '{renderer}';
            }}
            return getParameter2Orig.call(this, param);
        }};
    }}
}})();
"""


# TODO: revisit chrome.runtime stubs — some sites check deeper properties
def patch_chrome_object() -> str:
    return """
(() => {
    if (!window.chrome) {
        window.chrome = {};
    }
    if (!window.chrome.runtime) {
        window.chrome.runtime = {
            connect: function() {
                return {
                    onMessage: { addListener: function() {} },
                    postMessage: function() {},
                    onDisconnect: { addListener: function() {} }
                };
            },
            sendMessage: function(msg, cb) { if (cb) cb(); },
            onMessage: { addListener: function() {}, removeListener: function() {} },
            getManifest: function() { return {}; },
            id: undefined,
        };
    }
    if (!window.chrome.loadTimes) {
        window.chrome.loadTimes = function() {
            return {
                commitLoadTime: Date.now() / 1000,
                connectionInfo: "h2",
                finishDocumentLoadTime: Date.now() / 1000 + 0.1,
                finishLoadTime: Date.now() / 1000 + 0.2,
                firstPaintAfterLoadTime: 0,
                firstPaintTime: Date.now() / 1000 + 0.05,
                navigationType: "Other",
                npnNegotiatedProtocol: "h2",
                requestTime: Date.now() / 1000 - 0.3,
                startLoadTime: Date.now() / 1000 - 0.2,
                wasAlternateProtocolAvailable: false,
                wasFetchedViaSpdy: true,
                wasNpnNegotiated: true,
            };
        };
    }
    if (!window.chrome.csi) {
        window.chrome.csi = function() {
            return {
                onloadT: Date.now(),
                pageT: Math.random() * 500 + 100,
                startE: Date.now() - Math.floor(Math.random() * 1000),
                tran: 15,
            };
        };
    }
})();
"""
