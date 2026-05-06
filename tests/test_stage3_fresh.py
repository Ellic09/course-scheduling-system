# -*- coding: utf-8 -*-

import csv
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path


THIS_FILE = Path(__file__).resolve()
PROJECT_ROOT = THIS_FILE.parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from app.models.models import TeachingClass, Classroom
from app.algorithm.hybrid_scheduler import HybridScheduler


# =========================
# 可调参数
# =========================
SEED = 20260504
STAGE3_ITERATIONS = 50

STAGE2_POPULATION_PATH = (
    PROJECT_ROOT
    / "tests"
    / "experiments"
    / "fresh_stage2_runs"
    / "_latest_stage2_population.json"
)

OUT_ROOT = PROJECT_ROOT / "tests" / "experiments" / "fresh_stage3_runs"


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_json(path):
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def day_load(schedules):
    loads = {str(day): 0 for day in range(1, 6)}
    for item in schedules:
        loads[str(item["week_day"])] += item["duration"]
    return loads


def population_summary(population):
    return [
        {
            "id": ind.get("id"),
            "parent_id": ind.get("parent_id"),
            "mutation_from": ind.get("mutation_from"),
            "alpha": ind.get("alpha"),
            "hard_conflicts": ind["hard_conflicts"],
            "soft_score": ind["soft_score"],
            "schedule_count": ind["schedule_count"],
            "day_load": day_load(ind["schedules"]),
            "soft_weights": ind.get("soft_weights"),
            "protected_count": len(ind.get("protected_teaching_class_ids", [])),
            "repaired_count": len(ind.get("repaired_indices", [])),
        }
        for ind in population
    ]


def write_metrics_csv(path, metrics):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(metrics.keys()))
        writer.writeheader()
        writer.writerow(metrics)


def append_master_metrics(path, metrics):
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()

    with path.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(metrics.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow(metrics)


def main():
    random.seed(SEED)

    if not STAGE2_POPULATION_PATH.exists():
        raise RuntimeError(f"找不到阶段二种群文件：{STAGE2_POPULATION_PATH}")

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = OUT_ROOT / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    population = load_json(STAGE2_POPULATION_PATH)

    app = create_app()

    with app.app_context():
        scheduler = HybridScheduler(
            TeachingClass.query.all(),
            Classroom.query.all()
        )

        stage2_best = scheduler.select_best_individual(population)
        stage3_seed = scheduler.select_stage3_balanced_seed(
            population=population,
            hard_best_individual=stage2_best
        )

        print("=" * 70)
        print("阶段三测试开始")
        print(f"读取阶段二种群：{STAGE2_POPULATION_PATH}")
        print(f"阶段二种群数量：{len(population)}")
        print(
            f"阶段二硬最优：id={stage2_best.get('id')} "
            f"hard={stage2_best['hard_conflicts']} "
            f"soft={stage2_best['soft_score']:.2f} "
            f"day_load={day_load(stage2_best['schedules'])}"
        )
        print(
            f"阶段三平衡种子：id={stage3_seed.get('id')} "
            f"hard={stage3_seed['hard_conflicts']} "
            f"soft={stage3_seed['soft_score']:.2f} "
            f"day_load={day_load(stage3_seed['schedules'])}"
        )
        print(f"阶段三迭代轮数：{STAGE3_ITERATIONS}")

        start = time.time()

        stage3_best = scheduler.stage3_dynamic_optimize(
            seed_individual=stage3_seed,
            iterations=STAGE3_ITERATIONS,
            fallback_individual=stage2_best
        )

        elapsed = time.time() - start

        stage2_load = day_load(stage2_best["schedules"])
        seed_load = day_load(stage3_seed["schedules"])
        stage3_load = day_load(stage3_best["schedules"])

        metrics = {
            "run_id": run_id,
            "seed": SEED,
            "stage3_iterations": STAGE3_ITERATIONS,
            "stage2_population_path": str(STAGE2_POPULATION_PATH),
            "stage2_population_size": len(population),
            "stage3_time_seconds": round(elapsed, 3),

            "stage2_best_id": stage2_best.get("id"),
            "stage2_best_hard": stage2_best["hard_conflicts"],
            "stage2_best_soft": round(stage2_best["soft_score"], 3),

            "stage3_seed_id": stage3_seed.get("id"),
            "stage3_seed_hard": stage3_seed["hard_conflicts"],
            "stage3_seed_soft": round(stage3_seed["soft_score"], 3),

            "stage3_best_id": stage3_best.get("id"),
            "stage3_best_hard": stage3_best["hard_conflicts"],
            "stage3_best_soft": round(stage3_best["soft_score"], 3),

            "delta_vs_stage2_hard": stage3_best["hard_conflicts"] - stage2_best["hard_conflicts"],
            "delta_vs_stage2_soft": round(stage3_best["soft_score"] - stage2_best["soft_score"], 3),

            "delta_vs_seed_hard": stage3_best["hard_conflicts"] - stage3_seed["hard_conflicts"],
            "delta_vs_seed_soft": round(stage3_best["soft_score"] - stage3_seed["soft_score"], 3),

            "stage2_day1_load": stage2_load["1"],
            "stage2_day2_load": stage2_load["2"],
            "stage2_day3_load": stage2_load["3"],
            "stage2_day4_load": stage2_load["4"],
            "stage2_day5_load": stage2_load["5"],

            "seed_day1_load": seed_load["1"],
            "seed_day2_load": seed_load["2"],
            "seed_day3_load": seed_load["3"],
            "seed_day4_load": seed_load["4"],
            "seed_day5_load": seed_load["5"],

            "stage3_day1_load": stage3_load["1"],
            "stage3_day2_load": stage3_load["2"],
            "stage3_day3_load": stage3_load["3"],
            "stage3_day4_load": stage3_load["4"],
            "stage3_day5_load": stage3_load["5"],
        }

        save_json(out_dir / "stage2_population_summary.json", population_summary(population))
        save_json(out_dir / "stage2_best_schedules.json", stage2_best["schedules"])
        save_json(out_dir / "stage3_seed_schedules.json", stage3_seed["schedules"])
        save_json(out_dir / "stage3_best_schedules.json", stage3_best["schedules"])
        save_json(out_dir / "metrics.json", metrics)
        write_metrics_csv(out_dir / "metrics.csv", metrics)
        append_master_metrics(OUT_ROOT / "_stage3_runs_summary.csv", metrics)

        print("=" * 70)
        print("阶段三测试完成")
        print(
            f"阶段三结果：id={stage3_best.get('id')} "
            f"hard={stage3_best['hard_conflicts']} "
            f"soft={stage3_best['soft_score']:.2f} "
            f"day_load={stage3_load}"
        )
        print(
            f"相对阶段二硬最优："
            f"hard_delta={metrics['delta_vs_stage2_hard']} "
            f"soft_delta={metrics['delta_vs_stage2_soft']}"
        )
        print(
            f"相对阶段三种子："
            f"hard_delta={metrics['delta_vs_seed_hard']} "
            f"soft_delta={metrics['delta_vs_seed_soft']}"
        )
        print(f"运行耗时：{elapsed:.2f} 秒")
        print(f"保存目录：{out_dir}")
        print(f"汇总表：{OUT_ROOT / '_stage3_runs_summary.csv'}")


if __name__ == "__main__":
    main()
