import json, os, random
from datetime import datetime
from app import create_app
from app.models.models import TeachingClass, Classroom
from app.algorithm.hybrid_scheduler import HybridScheduler

def day_load(schedules):
    loads = {str(day): 0 for day in range(1, 6)}
    for item in schedules:
        loads[str(item['week_day'])] += item['duration']
    return loads

app = create_app()

with app.app_context():
    random.seed(20260503)
    scheduler = HybridScheduler(TeachingClass.query.all(), Classroom.query.all())
    population = scheduler.stage1_generate_population(population_size=12)
    best = scheduler.select_best_individual(population)

    out_dir = os.path.join("experiments", "stage1_runs", datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out_dir, exist_ok=True)

    summary = [{
        "id": ind["id"],
        "parent_id": ind.get("parent_id"),
        "alpha": ind["alpha"],
        "hard_conflicts": ind["hard_conflicts"],
        "soft_score": ind["soft_score"],
        "schedule_count": ind["schedule_count"],
        "day_load": day_load(ind["schedules"]),
        "soft_weights": ind["soft_weights"]
    } for ind in population]

    with open(os.path.join(out_dir, "population_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    with open(os.path.join(out_dir, "best_stage1_schedules.json"), "w", encoding="utf-8") as f:
        json.dump(best["schedules"], f, ensure_ascii=False, indent=2)

    print("已保存：", out_dir)
    print("最佳个体：", best["id"], "alpha=", best["alpha"], "hard=", best["hard_conflicts"], "soft=", best["soft_score"])
    print("日负载：", day_load(best["schedules"]))
