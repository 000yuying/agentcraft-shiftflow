import copy
import json
from pathlib import Path
import subprocess
import sys
import pytest
from app.scheduling import solve_schedule


def example():
    return json.loads(Path("examples/schedule.json").read_text())


def test_real_solver_respects_availability_daily_limit_and_capacity():
    payload = example()
    snapshot = copy.deepcopy(payload)
    result = solve_schedule(payload)
    assert result["status"] == "feasible"
    workers = {w["id"]: w for w in payload["workers"]}
    counts, dates = {}, set()
    for assignment, shift in zip(result["assignments"], payload["shifts"]):
        assert len(assignment["worker_ids"]) == shift["demand"]
        for wid in assignment["worker_ids"]:
            assert shift["id"] in workers[wid]["available"]
            assert (wid, shift["date"]) not in dates
            dates.add((wid, shift["date"]))
            counts[wid] = counts.get(wid, 0) + 1
    assert all(count <= workers[wid]["max_shifts"] for wid, count in counts.items())
    assert payload == snapshot


def test_insufficient_staff_has_no_partial_schedule():
    payload = example()
    payload["shifts"][0]["demand"] = 3
    assert solve_schedule(payload)["status"] == "infeasible"
    assert solve_schedule(payload)["assignments"] == []


def test_daily_conflict_and_capacity_fail_without_fake_assignments():
    payload = example()
    payload["workers"] = [payload["workers"][0]]
    assert solve_schedule(payload)["status"] == "infeasible"
    payload = example()
    payload["workers"][0]["max_shifts"] = 0
    assert solve_schedule(payload)["status"] == "infeasible"


@pytest.mark.parametrize("mutation", [
    lambda p: p["workers"].append(p["workers"][0]),
    lambda p: p["shifts"][0].update(date="2026-02-30"),
    lambda p: p["shifts"][0].update(demand=True),
    lambda p: p["workers"][0].update(available=["unknown"]),
    lambda p: p["workers"][0].update(max_shifts=-1),
    lambda p: p.update(workers=[]),
])
def test_invalid_input(mutation):
    payload = example()
    mutation(payload)
    with pytest.raises(ValueError):
        solve_schedule(payload)


def test_cli_outputs_real_schedule_and_does_not_change_source():
    source = Path("examples/schedule.json")
    before = source.read_bytes()
    result = subprocess.run([sys.executable, "-m", "app.schedule_cli", str(source)], capture_output=True, text=True, timeout=10)
    assert result.returncode == 0
    assert json.loads(result.stdout)["status"] == "feasible"
    assert source.read_bytes() == before


def test_cli_invalid_json_does_not_echo_private_path(tmp_path):
    source = tmp_path / "private-input.json"
    source.write_text("not json")
    result = subprocess.run([sys.executable, "-m", "app.schedule_cli", str(source)], capture_output=True, text=True, timeout=10)
    assert result.returncode == 2
    assert str(tmp_path) not in result.stderr
    assert not result.stdout
