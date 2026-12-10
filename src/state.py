import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_STATE: Dict[str, Any] = {
    "next_niche_index": 0,
    "next_format": "both",
    "total_published": 0,
    "history": [],
}


def load_state(state_path: Path) -> Dict[str, Any]:
    if not state_path.exists():
        return json.loads(json.dumps(DEFAULT_STATE))
    with state_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    for k, v in DEFAULT_STATE.items():
        data.setdefault(k, v)
    return data


def save_state(state_path: Path, state: Dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with state_path.open("w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def pick_next_job(
    niches: List[Dict[str, Any]],
    state: Dict[str, Any],
    default_format: str = "both",
    forced_niche_id: Optional[str] = None,
    forced_format: Optional[str] = None,
) -> Tuple[Dict[str, Any], int, str]:
    if forced_niche_id:
        for idx, item in enumerate(niches):
            if item["id"] == forced_niche_id:
                niche = item
                niche_idx = idx
                break
        else:
            available = ", ".join(n["id"] for n in niches)
            raise ValueError(f"Unknown niche id '{forced_niche_id}'. Available: {available}")
    else:
        niche_idx = int(state.get("next_niche_index", 0)) % len(niches)
        niche = niches[niche_idx]

    if forced_format in ("post", "reel", "both"):
        fmt = forced_format
    elif default_format == "both":
        fmt = "both"
    else:
        fmt = state.get("next_format", "post")
        if fmt not in ("post", "reel", "both"):
            fmt = "both"

    return niche, niche_idx, fmt


def record_publish(
    state: Dict[str, Any],
    niche: Dict[str, Any],
    niche_idx: int,
    total_niches: int,
    fmt: str,
    publish_result: Dict[str, Any],
) -> Dict[str, Any]:
    state["next_niche_index"] = (niche_idx + 1) % total_niches
    state["next_format"] = "both" if fmt == "both" else ("reel" if fmt == "post" else "post")
    state["total_published"] = int(state.get("total_published", 0)) + 1

    entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "niche_id": niche["id"],
        "niche_ar": niche["name_ar"],
        "format": fmt,
        "result": publish_result,
    }
    history = state.get("history", [])
    history.append(entry)
    state["history"] = history[-120:]
    return state
