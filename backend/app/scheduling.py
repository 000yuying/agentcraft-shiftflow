"""單日不重複、可用班別與每人班數上限的獨立排班流程。"""
from datetime import date
from ortools.sat.python import cp_model


def _identifier(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 80


def solve_schedule(payload):
    """輸入合成排班需求；不讀寫 HTTP、資料庫或其他產品資料。"""
    if not isinstance(payload, dict):
        raise ValueError("排班輸入必須為物件")
    workers, shifts = payload.get("workers"), payload.get("shifts")
    if not isinstance(workers, list) or not 1 <= len(workers) <= 100:
        raise ValueError("人員數必須為 1～100")
    if not isinstance(shifts, list) or not 1 <= len(shifts) <= 100:
        raise ValueError("班別數必須為 1～100")
    shift_ids, dates = set(), {}
    for shift in shifts:
        if not isinstance(shift, dict) or not _identifier(shift.get("id")) or shift["id"] in shift_ids:
            raise ValueError("班別識別須唯一且非空白")
        if type(shift.get("demand")) is not int or not 0 <= shift["demand"] <= 100:
            raise ValueError("需求人數須為 0～100 的整數")
        try:
            day = date.fromisoformat(shift["date"])
            if day.isoformat() != shift["date"]:
                raise ValueError()
        except (KeyError, TypeError, ValueError):
            raise ValueError("班別日期須為有效 YYYY-MM-DD") from None
        shift_ids.add(shift["id"])
        dates.setdefault(day, []).append(shift["id"])
    worker_ids = set()
    for worker in workers:
        if not isinstance(worker, dict) or not _identifier(worker.get("id")) or worker["id"] in worker_ids:
            raise ValueError("人員識別須唯一且非空白")
        worker_ids.add(worker["id"])
        available = worker.get("available")
        if (not isinstance(available, list) or not all(_identifier(item) for item in available)
                or len(set(available)) != len(available) or not set(available) <= shift_ids):
            raise ValueError("可用班別須唯一且對應已登記班別")
        if type(worker.get("max_shifts")) is not int or not 0 <= worker["max_shifts"] <= len(shifts):
            raise ValueError("每人班數上限不正確")

    model = cp_model.CpModel()
    choices = {(worker["id"], shift["id"]): model.new_bool_var(f"w{wi}_s{si}")
               for wi, worker in enumerate(workers) for si, shift in enumerate(shifts)}
    for shift in shifts:
        model.add(sum(choices[worker["id"], shift["id"]] for worker in workers) == shift["demand"])
    for worker in workers:
        model.add(sum(choices[worker["id"], shift["id"]] for shift in shifts) <= worker["max_shifts"])
        for shift in shifts:
            if shift["id"] not in worker["available"]:
                model.add(choices[worker["id"], shift["id"]] == 0)
        for daily_shifts in dates.values():
            model.add(sum(choices[worker["id"], sid] for sid in daily_shifts) <= 1)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status == cp_model.INFEASIBLE:
        return {"status": "infeasible", "assignments": [], "message": "目前可用人員、單日一班與班數上限無法同時滿足需求；請調整後再求解。"}
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"status": "unknown", "assignments": [], "message": "時間內未取得可行班表；不能視為已證明無解。"}
    return {"status": "feasible", "assignments": [
        {"shift_id": shift["id"], "date": shift["date"], "worker_ids": [
            worker["id"] for worker in workers if solver.value(choices[worker["id"], shift["id"]])
        ]} for shift in shifts], "message": "可行班表，請人工檢查；尚未涵蓋工時、休息及勞動法規。"}
