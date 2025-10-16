# plot_from_cli.py
import sys
import json
import io
import numpy as np
import hashlib

# Ensure UTF-8 output for Electron/Flask bridges
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# ---------------------------
# Helpers (aligned with your Streamlit code)
# ---------------------------
def get_plot_color(colors, idx):
    color_rgb = np.array(colors[idx % len(colors)])
    # Accept either 0..1 or 0..255
    if np.max(color_rgb) <= 1.0:
        color_rgb = (color_rgb * 255).astype(int)
    return f"rgb({int(color_rgb[0])},{int(color_rgb[1])},{int(color_rgb[2])})"

def convert_dash_style(matplotlib_dash):
    mapping = {"-": "solid", "--": "dash", "-.": "dashdot", ":": "dot"}
    return mapping.get(matplotlib_dash, "solid")

def generate_interid_labels(datadict, interid_keys, styleinfo, label_prefix_list=None):
    """
    Build labels like: [290001] RORU-A1 'ROWU572a'
    - If style sets Vulkameter_label_style == 'NG_Rezept', it chooses Rezept key per OS/MS/US.
    """
    if label_prefix_list is None:
        label_prefix_list = ["" for _ in interid_keys]

    interids_positions = {}
    for ik, interid_key in enumerate(interid_keys):
        if interid_key not in datadict:
            continue
        for ir, interid_str in enumerate(datadict[interid_key]):
            interid = int(interid_str)
            interids_positions.setdefault(interid, []).append((ik, ir))

    labels = {}
    for interid, positions in interids_positions.items():
        rezept_set = set()
        reihen_set = set()
        for (ik, ir) in positions:
            if styleinfo.get("Vulkameter_label_style", "") == "NG_Rezept":
                # Choose Rezept key by OS/MS/US
                prefix = label_prefix_list[ik]
                rezept_key = styleinfo.get("key_Rezept" + ("_" + prefix if prefix else ""), "")
            else:
                rezept_key = styleinfo.get("key_Rezept", "")
            if rezept_key and rezept_key in datadict and ir < len(datadict[rezept_key]):
                rezept_set.add(str(datadict[rezept_key][ir]))

            rl_key = styleinfo.get("key_Reihenlogik", "")
            if rl_key and rl_key in datadict and ir < len(datadict[rl_key]):
                reihen_set.add(str(datadict[rl_key][ir]))

        rezept = sorted(rezept_set)[0] if len(rezept_set) == 1 else str(sorted(rezept_set))
        reihe = sorted(reihen_set)[0] if len(reihen_set) == 1 else str(sorted(reihen_set))
        labels[interid] = f"[{interid}] {rezept} '{reihe}'"
    return labels

# ---------------------------
# Public API (same signature)
# ---------------------------
def generate_plotly_vulkameter_plot(test_keys, dbi, cache, config, index, styleinfo, figurekey):
    """
    Build a Plotly figure SPEC (dict with 'data' and 'layout') for the requested figure.

    Args (signature matches your Streamlit function):
        test_keys (list[int])
        dbi (dict)         : per-interid time series (time, S_elastic, S_viscous, pressure)
        cache (dict)       : metadata per test key, including interid lists & styles
        config (dict)      : unused here, kept for signature parity
        index (dict)       : unused here, kept for signature parity
        styleinfo (dict)   : style & label keys (SP vs NG)
        figurekey (str)    : one of SP_Vulkameter_EP / SP_Vulkameter_EV / NG_* ...

    Returns:
        dict: {"data": [...], "layout": {...}} suitable for Plotly.newPlot(...)
    """
    # Figure configuration (SP vs NG)
    figure_config = {
        "SP_Vulkameter_EV": ("per_SP_Block", ["ESP_Vulkameter_interid"], "EV", styleinfo),
        "SP_Vulkameter_EP": ("per_SP_Block", ["ESP_Vulkameter_interid"], "EP", styleinfo),
        "NG_Vulkameter_EV_OS": ("per_SNG", ["ENG_Vulkameter_interid_OS"], "EV", styleinfo),
        "NG_Vulkameter_EV_MS": ("per_SNG", ["ENG_Vulkameter_interid_MS"], "EV", styleinfo),
        "NG_Vulkameter_EV_US": ("per_SNG", ["ENG_Vulkameter_interid_US"], "EV", styleinfo),
        "NG_Vulkameter_EV_all": ("per_SNG", [
            "ENG_Vulkameter_interid_OS",
            "ENG_Vulkameter_interid_MS",
            "ENG_Vulkameter_interid_US"
        ], "EV", styleinfo),
    }
    if figurekey not in figure_config:
        return {"error": f"Unknown figure key {figurekey}"}

    source_key, interid_keys, display, styleinfo = figure_config[figurekey]

    # Colors & dash styles (NG uses three-layer dashes)
    colors = [
        [0.1, 0.2, 0.5],
        [0.2, 0.6, 0.2],
        [0.7, 0.3, 0.2],
        [0.4, 0.4, 0.7],
        [0.7, 0.5, 0.2],
    ]
    dashes = styleinfo.get("threelayerdashes", [])
    label_prefix_map = {
        "ENG_Vulkameter_interid_OS": "OS",
        "ENG_Vulkameter_interid_MS": "MS",
        "ENG_Vulkameter_interid_US": "US",
    }
    label_prefix_list = [label_prefix_map.get(k, "") for k in interid_keys]

    plot_data = []
    plotted_interids = set()

    for k in test_keys:
        if k not in cache:
            continue
        fusion = cache[k]
        if source_key not in fusion:
            continue

        datadict = fusion[source_key]
        label_map = generate_interid_labels(datadict, interid_keys, styleinfo, label_prefix_list)

        for key_idx, interid_key in enumerate(interid_keys):
            if interid_key not in datadict:
                continue

            for idx, interid_str in enumerate(datadict[interid_key]):
                interid = int(interid_str)
                if interid in plotted_interids or interid not in dbi:
                    continue

                curve = dbi[interid]
                x = curve["time"]
                y_elastic = curve["S_elastic"]
                if display == "EV":
                    y_second = curve["S_viscous"]
                    second_label = " (viscous)"
                else:
                    y_second = curve.get("pressure", [None] * len(x))
                    second_label = " (pressure)"

                color_str = get_plot_color(colors, idx)
                dash = "solid"
                if dashes:
                    dash = convert_dash_style(dashes[key_idx % len(dashes)])
                label = label_map.get(interid, f"ID {interid}")

                # Elastic (left axis)
                plot_data.append({
                    "type": "scatter",
                    "mode": "lines",
                    "name": label,
                    "x": x.tolist(),
                    "y": y_elastic.tolist(),
                    "line": {"color": color_str, "width": 2, "dash": dash},
                    "yaxis": "y",
                    "legendgroup": label,
                    "showlegend": True
                })

                # Viscous or Pressure (right axis)
                plot_data.append({
                    "type": "scatter",
                    "mode": "lines",
                    "name": label + second_label,
                    "x": x.tolist(),
                    "y": y_second.tolist() if hasattr(y_second, "tolist") else y_second,
                    "line": {"color": color_str, "width": 1, "dash": "dot"},
                    "yaxis": "y2",
                    "legendgroup": label,
                    "showlegend": False
                })

                plotted_interids.add(interid)

    layout = {
        "title": f"Plotly Vulkameterkurven: {figurekey}",
        "xaxis": {"title": "Time [s]"},
        "yaxis": {"title": "Elastic / dNm"},
        "yaxis2": {
            "title": "Viscous / dNm" if display == "EV" else "Pressure / bar",
            "overlaying": "y",
            "side": "right",
        },
        "legend": {"title": "Curves"},
        "height": 600,
        "margin": {"l": 40, "r": 40, "t": 60, "b": 60},
    }
    return {"data": plot_data, "layout": layout}

# ---------------------------
# When called as a CLI (Electron/Flask)
# ---------------------------
if __name__ == "__main__":
    # Expect JSON on stdin: {"testKeys": [...], "figureKey": "..."}
    params = json.loads(sys.stdin.read() or "{}")
    test_keys = [int(k) for k in params.get("testKeys", [])]
    figure_key = params.get("figureKey", "")

    # --- Simulated DB like before (kept for CLI compatibility) ---
    time_array = np.linspace(0, 100, 200)
    def gen_signal(f, shift=0): return f(time_array / 10 + shift)

    dbi = {}
    for key in [290001, 290002, 290003, 290004, 290005, 290006]:
        shift = int(hashlib.sha256(f"{key}-base".encode()).hexdigest(), 16) % 5
        dbi[key] = {
            "time": time_array,
            "S_elastic": gen_signal(np.sin, shift),
            "S_viscous": gen_signal(np.cos, shift),
            "pressure": np.random.uniform(5 + shift, 15 - shift, 200),
        }

    cache = {
        290001: {
            "per_SP_Block": {
                "ESP_Vulkameter_interid": ["290001"],
                "SSP_Diagramm_Stil": [[1.0, 0.0, 0.0]],
                "SSP_Spezifikationsnummer": ["RO"],
                "SSP_Rezept": ["RORU-A1"],
                "SSP_Reihenlogik_SP": ["RL1"],
            },
            "per_SNG": {
                "ENG_Vulkameter_interid_OS": ["290001"],
                "ENG_Vulkameter_interid_MS": ["290001"],
                "ENG_Vulkameter_interid_US": ["290001"],
                "SNG_Diagramm_Stil": [[0.0, 1.0, 0.0]],
                "SNG_Spezifikationsnummer": ["RO"],
                "SNG_Rezept_OS": ["RORU-A1"],
                "SNG_Rezept_MS": ["RORU-G7"],
                "SNG_Rezept_US": ["RORU-H1"],
                "SNG_Reihenlogik_NG": ["ROWU572a"],
            },
        },
        290002: {
            "per_SP_Block": {
                "ESP_Vulkameter_interid": ["290002"],
                "SSP_Diagramm_Stil": [[0.0, 0.0, 1.0]],
                "SSP_Spezifikationsnummer": ["RO"],
                "SSP_Rezept": ["RORU-A1"],
                "SSP_Reihenlogik_SP": ["RL2"],
            },
            "per_SNG": {
                "ENG_Vulkameter_interid_OS": ["290002"],
                "ENG_Vulkameter_interid_MS": ["290002"],
                "ENG_Vulkameter_interid_US": ["290002"],
                "SNG_Diagramm_Stil": [[1.0, 1.0, 0.0]],
                "SNG_Spezifikationsnummer": ["RO"],
                "SNG_Rezept_OS": ["RORU-A1"],
                "SNG_Rezept_MS": ["RORU-G7"],
                "SNG_Rezept_US": ["RORU-H1"],
                "SNG_Reihenlogik_NG": ["ROWU572a"],
            },
        },
        290003: {
            "per_SP_Block": {
                "ESP_Vulkameter_interid": ["290003"],
                "SSP_Diagramm_Stil": [[0.5, 0.2, 0.1]],
                "SSP_Spezifikationsnummer": ["RO"],
                "SSP_Rezept": ["RORU-X1"],
                "SSP_Reihenlogik_SP": ["RL3"],
            },
            "per_SNG": {
                "ENG_Vulkameter_interid_OS": ["290003"],
                "ENG_Vulkameter_interid_MS": ["290003"],
                "ENG_Vulkameter_interid_US": ["290003"],
                "SNG_Diagramm_Stil": [[0.1, 0.5, 0.2]],
                "SNG_Spezifikationsnummer": ["RO"],
                "SNG_Rezept_OS": ["RORU-Z1"],
                "SNG_Rezept_MS": ["RORU-Z2"],
                "SNG_Rezept_US": ["RORU-Z3"],
                "SNG_Reihenlogik_NG": ["ROWU572b"],
            },
        },
        290004: {
            "per_SP_Block": {
                "ESP_Vulkameter_interid": ["290004"],
                "SSP_Diagramm_Stil": [[0.3, 0.4, 0.9]],
                "SSP_Spezifikationsnummer": ["RO"],
                "SSP_Rezept": ["RORU-X2"],
                "SSP_Reihenlogik_SP": ["RL4"],
            },
            "per_SNG": {
                "ENG_Vulkameter_interid_OS": ["290004"],
                "ENG_Vulkameter_interid_MS": ["290004"],
                "ENG_Vulkameter_interid_US": ["290004"],
                "SNG_Diagramm_Stil": [[0.9, 0.3, 0.4]],
                "SNG_Spezifikationsnummer": ["RO"],
                "SNG_Rezept_OS": ["RORU-Y1"],
                "SNG_Rezept_MS": ["RORU-Y2"],
                "SNG_Rezept_US": ["RORU-Y3"],
                "SNG_Reihenlogik_NG": ["ROWU572c"],
            },
        },
        290005: {
            "per_SP_Block": {
                "ESP_Vulkameter_interid": ["290005"],
                "SSP_Diagramm_Stil": [[0.6, 0.6, 0.2]],
                "SSP_Spezifikationsnummer": ["RO"],
                "SSP_Rezept": ["RORU-X3"],
                "SSP_Reihenlogik_SP": ["RL5"],
            },
            "per_SNG": {
                "ENG_Vulkameter_interid_OS": ["290005"],
                "ENG_Vulkameter_interid_MS": ["290005"],
                "ENG_Vulkameter_interid_US": ["290005"],
                "SNG_Diagramm_Stil": [[0.2, 0.6, 0.6]],
                "SNG_Spezifikationsnummer": ["RO"],
                "SNG_Rezept_OS": ["RORU-W1"],
                "SNG_Rezept_MS": ["RORU-W2"],
                "SNG_Rezept_US": ["RORU-W3"],
                "SNG_Reihenlogik_NG": ["ROWU572d"],
            },
        },
        290006: {
            "per_SP_Block": {
                "ESP_Vulkameter_interid": ["290006"],
                "SSP_Diagramm_Stil": [[0.7, 0.1, 0.3]],
                "SSP_Spezifikationsnummer": ["RO"],
                "SSP_Rezept": ["RORU-X4"],
                "SSP_Reihenlogik_SP": ["RL6"],
            },
            "per_SNG": {
                "ENG_Vulkameter_interid_OS": ["290006"],
                "ENG_Vulkameter_interid_MS": ["290006"],
                "ENG_Vulkameter_interid_US": ["290006"],
                "SNG_Diagramm_Stil": [[0.3, 0.7, 0.1]],
                "SNG_Spezifikationsnummer": ["RO"],
                "SNG_Rezept_OS": ["RORU-V1"],
                "SNG_Rezept_MS": ["RORU-V2"],
                "SNG_Rezept_US": ["RORU-V3"],
                "SNG_Reihenlogik_NG": ["ROWU572e"],
            },
        },
    }

    # Style blocks (match your function’s expectations)
    styleinfo_SP = {
        "domain": "SSP",
        "stylekey": "SSP_Diagramm_Stil",
        "Vulkameter_label_style": "SP_Block",
        "key_Spezifikationsnummer": "SSP_Spezifikationsnummer",
        "key_Rezept": "SSP_Rezept",
        "key_Reihenlogik": "SSP_Reihenlogik_SP",
    }
    styleinfo_NG = {
        "domain": "SNG",
        "stylekey": "SNG_Diagramm_Stil",
        "threelayerdashes": ["--", "-.", "-"],  # matplotlib-style; converted later
        "Vulkameter_label_style": "NG_Rezept",
        "key_Spezifikationsnummer": "SNG_Spezifikationsnummer",
        "key_Rezept_OS": "SNG_Rezept_OS",
        "key_Rezept_MS": "SNG_Rezept_MS",
        "key_Rezept_US": "SNG_Rezept_US",
        "key_Reihenlogik": "SNG_Reihenlogik_NG",
    }

    # Unused but kept for signature parity
    config = {}
    index = {}

    styleinfo = styleinfo_SP if figure_key.startswith("SP_") else styleinfo_NG
    spec = generate_plotly_vulkameter_plot(
        test_keys=test_keys,
        dbi=dbi,
        cache=cache | {"SQS_DB": {"data": dbi}},  # preserve original 'SQS_DB' access pattern
        config=config,
        index=index,
        styleinfo=styleinfo,
        figurekey=figure_key,
    )
    print(json.dumps(spec))
