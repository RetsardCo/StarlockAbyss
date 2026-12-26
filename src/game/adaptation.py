"""THE ARCHIVIST — Persistent Machine-Learning Adaptive Enemy AI."""
from __future__ import annotations

MUTATION_INFO: dict[str, dict] = {
    "chaff":  {"code": "CHAFF",  "name": "CHAFF PODS",    "counter": "missile",       "short": "Deflects Missiles"},
    "shield": {"code": "WARD",   "name": "KINETIC WARD",  "counter": "rapid_fire",    "short": "Front Bullet Guard"},
    "ground": {"code": "GROUND", "name": "GROUNDING FIN", "counter": "lightning_aoe", "short": "Resists Arc/AoE"},
    "blink":  {"code": "BLINK",  "name": "PHASE BLINK",   "counter": "pierce",        "short": "Blinks Rail Shots"},
    "snare":  {"code": "SNARE",  "name": "GRAV SNARE",    "counter": "kiting",        "short": "Intercepts Kiting"},
}

TRACK_TO_MUT = {
    "missile": "chaff",
    "rapid_fire": "shield",
    "pierce": "blink",
    "lightning_aoe": "ground",
    "kiting": "snare",
    "dash_spam": "snare",
}


class ArchivistAI:
    """Tracks player combat telemetry across runs and evolves enemy counters via EMA."""

    def __init__(self, save_data: dict) -> None:
        self.save_data = save_data
        self.run_stats = {
            "missile": 0.0,
            "rapid_fire": 0.0,
            "pierce": 0.0,
            "lightning_aoe": 0.0,
            "kiting": 0.0,
            "dash_spam": 0.0,
        }
        self.active_mutations: list[str] = []
        self.compute_active_mutations()

    def reset_run_telemetry(self) -> None:
        for k in self.run_stats:
            self.run_stats[k] = 0.0

    def record(self, category: str, amount: float) -> None:
        if category in self.run_stats:
            self.run_stats[category] += amount

    def get_weights(self) -> dict[str, float]:
        return self.save_data.setdefault("archivist_ai", {}).setdefault(
            "weights",
            {"missile": 0.16, "rapid_fire": 0.22, "pierce": 0.14, "lightning_aoe": 0.14, "kiting": 0.17, "dash_spam": 0.17},
        )

    def compute_active_mutations(self) -> list[str]:
        weights = self.get_weights()
        ranked = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
        muts: list[str] = []
        for cat, val in ranked:
            if val >= 0.21:
                m = TRACK_TO_MUT.get(cat)
                if m and m not in muts:
                    muts.append(m)
            if len(muts) >= 2:
                break
        if not muts and self.save_data.get("archivist_ai", {}).get("history_runs", 0) > 0:
            top_cat = ranked[0][0]
            muts.append(TRACK_TO_MUT.get(top_cat, "shield"))
        self.active_mutations = muts
        return muts

    def commit_run(self) -> str:
        """Update persistent EMA weights from this run's telemetry and return brief report."""
        total = sum(self.run_stats.values())
        if total < 25.0:
            return "LOW DATA"
        ai_block = self.save_data.setdefault("archivist_ai", {})
        weights = self.get_weights()
        alpha = 0.35
        for k in weights:
            obs = self.run_stats.get(k, 0.0) / total
            weights[k] = round((1.0 - alpha) * weights[k] + alpha * obs, 4)

        # Normalize
        s = sum(weights.values()) or 1.0
        for k in weights:
            weights[k] = round(weights[k] / s, 4)

        ai_block["history_runs"] = ai_block.get("history_runs", 0) + 1
        muts = self.compute_active_mutations()
        if muts:
            codes = " + ".join(MUTATION_INFO[m]["name"] for m in muts)
            report = f"COUNTER: {codes}"
        else:
            report = "BALANCED PLAY"
        ai_block["last_report"] = report
        return report
