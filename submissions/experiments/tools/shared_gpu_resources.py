"""Pure admission/yield policy for explicitly authorized low-load GPU sharing.

No commands, sleeps, process signals, locks, CPU allocation, or global device
settings occur here. A resource-controller wrapper must retain those controls.
Snapshots use the existing runner's devices/pids dictionaries, adding GPU
``memory_total_mib``. Per-process samples are keyed by GPU UUID then PID and
contain numeric ``sm_percent``, ``memory_percent`` and integer ``memory_mib``.
Unsupported, absent or '-' foreign-process telemetry never means zero usage.
"""
import math
from types import MappingProxyType


DEFAULT_CONFIG = {
    "schema": "shared-low-load-gpu-policy-v1",
    "stable_samples": 7,
    "shared_util_max_percent": 30,
    "admission_free_min_mib": 6144,
    "active_free_min_mib": 4096,
    "foreign_memory_growth_max_mib": 1024,
    "foreign_busy_threshold_percent": 50,
    "foreign_busy_samples": 3,
}


def validate_config(config):
    """Reject missing/unknown options and settings looser than authorization."""
    if not isinstance(config, dict) or set(config) != set(DEFAULT_CONFIG):
        raise ValueError("sharing_policy_fields_mismatch")
    if config["schema"] != DEFAULT_CONFIG["schema"]:
        raise ValueError("sharing_policy_schema_mismatch")
    bounds = {"stable_samples": (7, 60), "shared_util_max_percent": (0, 30),
              "admission_free_min_mib": (6144, 1048576),
              "active_free_min_mib": (4096, config["admission_free_min_mib"]),
              "foreign_memory_growth_max_mib": (0, 1024),
              "foreign_busy_threshold_percent": (1, 50), "foreign_busy_samples": (1, 3)}
    for key, (low, high) in bounds.items():
        if type(config[key]) is not int or not low <= config[key] <= high:
            raise ValueError("sharing_policy_unsafe_value:" + key)
    return dict(config)


def _percent(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100


def _device(device):
    if not isinstance(device, dict) or not isinstance(device.get("uuid"), str) or not device["uuid"]:
        return None
    used, total = device.get("memory_mib"), device.get("memory_total_mib")
    if (type(used) is not int or type(total) is not int or not 0 <= used <= total or total <= 0
            or not _percent(device.get("utilization_percent"))):
        return None
    return device["uuid"], total - used


def _pid_set(values):
    if not isinstance(values, (set, frozenset, list, tuple)) or any(type(pid) is not int or pid <= 0 for pid in values):
        return None
    if len(values) != len(set(values)):
        return None
    return set(values)


def _sample(samples, pid):
    if not isinstance(samples, dict) or not isinstance(samples.get(pid), dict):
        return None
    sample = samples[pid]
    if (not _percent(sample.get("sm_percent")) or not _percent(sample.get("memory_percent"))
            or type(sample.get("memory_mib")) is not int or sample["memory_mib"] < 0):
        return None
    return sample


class SharingPolicy:
    """Maintain seven-snapshot admission and per-foreign-PID active hysteresis.

    ``choose(devices, pids, process_samples, own_pids=())`` returns an eligible
    GPU index or None; repeatedly call it once per independently collected poll.
    Empty ready cards rank before shared ready cards. ``admit`` rechecks the
    chosen snapshot and freezes its foreign PID/memory baselines. Then call
    ``check_active(device, foreign_pids, samples_for_that_gpu)``: None means
    continue; a reason string means yield our own work via the existing wrapper.

    Total device utilization is used only for admission. It cannot attribute
    our own busy GPU to someone else after launch. Calling reset is appropriate
    only after the wrapper has confirmed its previous processes have exited.
    Sampling cadence, telemetry collection and process ownership are the caller's
    responsibility; this policy does not infer elapsed time from sample count.
    """
    def __init__(self, config=None):
        self._config = MappingProxyType(validate_config(dict(DEFAULT_CONFIG) if config is None else config))
        self.reset()

    @property
    def config(self):
        return dict(self._config)

    def reset(self):
        self._history = {}
        self._chosen = None
        self._admission = None
        self._allowed = set()
        self._busy = {}

    def _candidate(self, index, device, pids, samples, own):
        description = _device(device)
        if description is None or description[1] < self._config["admission_free_min_mib"]:
            return None
        uuid, free = description
        all_pids = _pid_set(pids.get(uuid, set()))
        if all_pids is None:
            return None
        foreign = all_pids - own
        if not foreign:
            if device["memory_mib"] >= 200 or device["utilization_percent"] > 3:
                return None
            return {"index": index, "uuid": uuid, "mode": "empty", "foreign": foreign, "free": free}
        if device["utilization_percent"] > self._config["shared_util_max_percent"]:
            return None
        gpu_samples = samples.get(uuid, {})
        for pid in foreign:
            sample = _sample(gpu_samples, pid)
            # Independently busy memory users or asynchronously inconsistent SM
            # samples are not treated as low-load merely because GPU util is low.
            if (sample is None or sample["sm_percent"] > self._config["shared_util_max_percent"]
                    or sample["memory_percent"] > self._config["shared_util_max_percent"]):
                return None
        return {"index": index, "uuid": uuid, "mode": "shared", "foreign": foreign, "free": free}

    def choose(self, devices, pids, process_samples, own_pids=()):
        if self._admission is not None:
            raise ValueError("sharing_selection_requires_reset_after_owned_process_exit")
        own = _pid_set(own_pids)
        if (not isinstance(devices, dict) or not isinstance(pids, dict) or not isinstance(process_samples, dict)
                or own is None or any(type(i) is not int or i < 0 for i in devices)):
            self._history, self._chosen = {}, None
            return None
        uuids = [d.get("uuid") for d in devices.values() if isinstance(d, dict) and isinstance(d.get("uuid"), str)]
        if len(uuids) != len(set(uuids)):
            self._history, self._chosen = {}, None
            return None
        current, ready = {}, []
        for index, device in sorted(devices.items()):
            candidate = self._candidate(index, device, pids, process_samples, own)
            if candidate is None:
                continue
            key = (index, candidate["uuid"], candidate["mode"], frozenset(candidate["foreign"]))
            count = min(self._history.get(key, 0) + 1, self._config["stable_samples"])
            current[key] = count
            if count >= self._config["stable_samples"]:
                ready.append(candidate)
        self._history = current
        ready.sort(key=lambda c: (c["mode"] != "empty", -c["free"], devices[c["index"]]["utilization_percent"], c["index"]))
        self._chosen = ready[0] if ready else None
        return self._chosen["index"] if self._chosen is not None else None

    def admit(self, index, devices, pids, process_samples, own_pids=()):
        if self._admission is not None:
            raise ValueError("gpu_already_admitted")
        own = _pid_set(own_pids)
        if (self._chosen is None or self._chosen["index"] != index or own is None
                or not isinstance(devices, dict) or not isinstance(pids, dict) or not isinstance(process_samples, dict)):
            raise ValueError("gpu_admission_not_stable")
        candidate = self._candidate(index, devices.get(index), pids, process_samples, own)
        if (candidate is None or any(candidate[k] != self._chosen[k] for k in ("index", "uuid", "mode", "foreign"))):
            raise ValueError("gpu_admission_snapshot_changed")
        key = (index, candidate["uuid"], candidate["mode"], frozenset(candidate["foreign"]))
        if self._history.get(key, 0) < self._config["stable_samples"]:
            raise ValueError("gpu_admission_not_stable")
        memory = {pid: _sample(process_samples[candidate["uuid"]], pid)["memory_mib"] for pid in candidate["foreign"]}
        self._admission = {"uuid": candidate["uuid"], "mode": candidate["mode"], "memory": memory}
        self._allowed = set(candidate["foreign"])
        self._busy = {pid: {"sm_percent": 0, "memory_percent": 0} for pid in self._allowed}
        return {"index": index, "uuid": candidate["uuid"], "mode": candidate["mode"],
                "admitted_foreign_pids": sorted(self._allowed),
                "foreign_memory_mib": {str(pid): value for pid, value in memory.items()},
                "stable_samples": self._history[key]}

    def check_active(self, device, foreign_pids, process_samples):
        if self._admission is None:
            return "gpu_not_admitted"
        description, foreign = _device(device), _pid_set(foreign_pids)
        if description is None or description[0] != self._admission["uuid"]:
            return "selected_gpu_missing_or_invalid_snapshot"
        if foreign is None:
            return "foreign_process_inventory_invalid"
        if foreign - self._allowed:
            return "new_foreign_process_on_selected_gpu"
        if description[1] < self._config["active_free_min_mib"]:
            return "selected_gpu_free_memory_below_reserve"
        # A PID observed exiting loses admission; a later PID-number reuse must
        # be treated as a new process rather than silently inheriting permission.
        self._allowed.intersection_update(foreign)
        for pid in foreign:
            sample = _sample(process_samples, pid)
            if sample is None:
                return "admitted_foreign_process_telemetry_missing"
            if sample["memory_mib"] - self._admission["memory"][pid] > self._config["foreign_memory_growth_max_mib"]:
                return "admitted_foreign_process_memory_growth"
            for metric in ("sm_percent", "memory_percent"):
                self._busy[pid][metric] = self._busy[pid][metric] + 1 if sample[metric] >= self._config["foreign_busy_threshold_percent"] else 0
                if self._busy[pid][metric] >= self._config["foreign_busy_samples"]:
                    return "admitted_foreign_process_" + metric + "_sustained_busy"
        return None
