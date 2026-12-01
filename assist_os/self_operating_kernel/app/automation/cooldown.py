import time

class CooldownLimiter:
    def __init__(self) -> None:
        self._last_fire: dict[str, float] = {}
        self._hourly_fires: dict[str, list[float]] = {}

    def check_and_record(
        self,
        rule_name: str,
        cooldown_s: int,
        max_fires_per_hour: int = 3,
        now: float | None = None,
    ) -> tuple[bool, str]:
        ts = now if now is not None else time.time()
        last = self._last_fire.get(rule_name)
        if last is not None and (ts - last) < cooldown_s:
            remaining = int(cooldown_s - (ts - last))
            return False, f"cooldown_active ({remaining}s remaining)"

        history = [t for t in self._hourly_fires.get(rule_name, []) if (ts - t) < 3600]
        if len(history) >= max_fires_per_hour:
            self._hourly_fires[rule_name] = history
            return False, f"max_fires_per_hour_exceeded ({max_fires_per_hour}/hr)"

        self._last_fire[rule_name] = ts
        history.append(ts)
        self._hourly_fires[rule_name] = history
        return True, "allowed"

    def reset(self) -> None:
        self._last_fire.clear()
        self._hourly_fires.clear()

default_cooldown = CooldownLimiter()
