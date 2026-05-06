# -*- coding: utf-8 -*-

import csv
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path


# =========================
# 路径初始化
# =========================
THIS_FILE = Path(__file__).resolve()
PROJECT_ROOT = THIS_FILE.parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app, db
from app.models.models import TeachingClass, Classroom, Schedule
from app.algorithm.hybrid_scheduler import HybridScheduler


# =========================
# 可调参数
# =========================

# fresh：重新阶段一，然后阶段二
# continue_latest：读取上一次阶段二结果，继续阶段二
# continue_file：读取指定阶段二种群文件，继续阶段二
RUN_MODE = "continue_latest"

SEED = 20260504
STAGE1_POPULATION_SIZE = 12
STAGE2_GENERATIONS = 10

# RUN_MODE = "continue_file" 时才需要填写
CONTINUE_POPULATION_PATH = r""

OUT_ROOT = PROJECT_ROOT / "tests" / "experiments" / "fresh_stage2_runs"
LATEST_POPULATION_PATH = OUT_ROOT / "_latest_stage2_population.json"
LATEST_INFO_PATH = OUT_ROOT / "_latest_run_info.json"
MASTER_METRICS_CSV = OUT_ROOT / "_runs_summary.csv"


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


def snapshot_schedules():
    return [
        {
            "id": s.id,
            "teaching_class_id": s.teaching_class_id,
            "classroom_id": s.classroom_id,
            "week_day": s.week_day,
            "start_period": s.start_period,
            "duration": s.duration,
            "weeks": s.weeks,
        }
        for s in Schedule.query.order_by(Schedule.id).all()
    ]


def restore_schedules(rows):
    Schedule.query.delete()
    db.session.flush()

    for row in rows:
        db.session.add(Schedule(**row))

    db.session.commit()


def validate_stage2_methods():
    required = [
        "stage2_evolve_population",
        "mutate_population",
        "select_mutation_sources",
        "mutate_individual_for_hard_conflict",
        "select_mutation_target_index",
        "find_best_hard_mutation_for_item",
    ]

    missing = [name for name in required if not hasattr(HybridScheduler, name)]
    if missing:
        raise RuntimeError(f"阶段二缺少方法：{missing}")


def write_single_metrics_csv(path, metrics):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(metrics.keys()))
        writer.writeheader()
        writer.writerow(metrics)


def append_master_metrics(metrics):
    MASTER_METRICS_CSV.parent.mkdir(parents=True, exist_ok=True)
    file_exists = MASTER_METRICS_CSV.exists()

    with MASTER_METRICS_CSV.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(metrics.keys()))
        if not file_exists:
            writer.writeheader()
        writer.writerow(metrics)


def find_latest_population_path():
    if LATEST_POPULATION_PATH.exists():
        return LATEST_POPULATION_PATH

    candidates = list(OUT_ROOT.glob("*/stage2_population_full.json"))
    if not candidates:
        return None

    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def load_input_population(scheduler):
    if RUN_MODE == "fresh":
        stage1_start = time.time()

        print("=" * 70)
        print("开始阶段一：生成初始种群")
        print(f"阶段一种群数：{STAGE1_POPULATION_SIZE}")

        population = scheduler.stage1_generate_population(
            population_size=STAGE1_POPULATION_SIZE
        )

        stage1_time = time.time() - stage1_start
        source = "fresh_stage1"
        source_path = ""

        return population, source, source_path, stage1_time

    if RUN_MODE == "continue_latest":
        latest_path = find_latest_population_path()
        if latest_path is None:
            raise RuntimeError("没有找到可续跑的阶段二种群，请先用 RUN_MODE='fresh' 跑一次。")

        print("=" * 70)
        print("读取上一轮阶段二种群继续运行")
        print(f"读取文件：{latest_path}")

        population = load_json(latest_path)
        return population, "continue_latest", str(latest_path), 0.0

    if RUN_MODE == "continue_file":
        if not CONTINUE_POPULATION_PATH:
            raise RuntimeError("RUN_MODE='continue_file' 时必须填写 CONTINUE_POPULATION_PATH。")

        path = Path(CONTINUE_POPULATION_PATH)
        if not path.exists():
            raise RuntimeError(f"指定的续跑文件不存在：{path}")

        print("=" * 70)
        print("读取指定阶段二种群继续运行")
        print(f"读取文件：{path}")

        population = load_json(path)
        return population, "continue_file", str(path), 0.0

    raise RuntimeError(f"未知 RUN_MODE：{RUN_MODE}")


def main():
    random.seed(SEED)
    validate_stage2_methods()

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = OUT_ROOT / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    app = create_app()

    with app.app_context():
        scheduler = HybridScheduler(
            TeachingClass.query.all(),
            Classroom.query.all()
        )

        original_schedules = snapshot_schedules()

        try:
            input_population, input_source, input_path, stage1_time = load_input_population(scheduler)
            input_best = scheduler.select_best_individual(input_population)

            save_json(out_dir / "input_population_full.json", input_population)
            save_json(out_dir / "input_population_summary.json", population_summary(input_population))

            if RUN_MODE == "fresh":
                save_json(out_dir / "stage1_population_full.json", input_population)
                save_json(out_dir / "stage1_population_summary.json", population_summary(input_population))
                save_json(out_dir / "stage1_best_schedules.json", input_best["schedules"])

            print("输入种群准备完成")
            print(
                f"输入最佳：id={input_best.get('id')} "
                f"hard={input_best['hard_conflicts']} "
                f"soft={input_best['soft_score']:.2f} "
                f"day_load={day_load(input_best['schedules'])}"
            )

            stage2_start = time.time()

            print("=" * 70)
            print("开始阶段二进化")
            print(f"本次阶段二推进轮数：{STAGE2_GENERATIONS}")

            stage2_population = scheduler.stage2_evolve_population(
                input_population,
                generations=STAGE2_GENERATIONS
            )

            stage2_time = time.time() - stage2_start
            stage2_best = scheduler.select_best_individual(stage2_population)
            stage2_soft_best = max(stage2_population, key=lambda x: x["soft_score"])

            save_json(out_dir / "stage2_population_full.json", stage2_population)
            save_json(out_dir / "stage2_population_summary.json", population_summary(stage2_population))
            save_json(out_dir / "stage2_best_schedules.json", stage2_best["schedules"])

            save_json(LATEST_POPULATION_PATH, stage2_population)

            input_load = day_load(input_best["schedules"])
            output_load = day_load(stage2_best["schedules"])

            metrics = {
                "run_id": run_id,
                "run_mode": RUN_MODE,
                "input_source": input_source,
                "input_path": input_path,
                "seed": SEED,
                "stage1_population_size": STAGE1_POPULATION_SIZE,
                "stage2_generations": STAGE2_GENERATIONS,
                "stage1_time_seconds": round(stage1_time, 3),
                "stage2_time_seconds": round(stage2_time, 3),

                "input_best_id": input_best.get("id"),
                "input_best_hard": input_best["hard_conflicts"],
                "input_best_soft": round(input_best["soft_score"], 3),

                "stage2_best_id": stage2_best.get("id"),
                "stage2_best_hard": stage2_best["hard_conflicts"],
                "stage2_best_soft": round(stage2_best["soft_score"], 3),

                "hard_delta": stage2_best["hard_conflicts"] - input_best["hard_conflicts"],
                "soft_delta": round(stage2_best["soft_score"] - input_best["soft_score"], 3),

                "stage2_soft_best_id": stage2_soft_best.get("id"),
                "stage2_soft_best_hard": stage2_soft_best["hard_conflicts"],
                "stage2_soft_best_soft": round(stage2_soft_best["soft_score"], 3),

                "schedule_count": stage2_best["schedule_count"],

                "input_day1_load": input_load["1"],
                "input_day2_load": input_load["2"],
                "input_day3_load": input_load["3"],
                "input_day4_load": input_load["4"],
                "input_day5_load": input_load["5"],

                "output_day1_load": output_load["1"],
                "output_day2_load": output_load["2"],
                "output_day3_load": output_load["3"],
                "output_day4_load": output_load["4"],
                "output_day5_load": output_load["5"],

                "mutant_count": sum(
                    1 for ind in stage2_population
                    if str(ind.get("id", "")).startswith("mut_")
                ),
            }

            save_json(out_dir / "metrics.json", metrics)
            write_single_metrics_csv(out_dir / "metrics.csv", metrics)
            append_master_metrics(metrics)

            latest_info = {
                "latest_run_id": run_id,
                "latest_output_dir": str(out_dir),
                "latest_population_path": str(LATEST_POPULATION_PATH),
                "run_mode": RUN_MODE,
                "stage2_generations": STAGE2_GENERATIONS,
                "stage2_best_id": stage2_best.get("id"),
                "stage2_best_hard": stage2_best["hard_conflicts"],
                "stage2_best_soft": round(stage2_best["soft_score"], 3),
            }
            save_json(LATEST_INFO_PATH, latest_info)

            print("=" * 70)
            print("阶段二完成")
            print(
                f"阶段二最佳：id={stage2_best.get('id')} "
                f"hard={stage2_best['hard_conflicts']} "
                f"soft={stage2_best['soft_score']:.2f} "
                f"day_load={output_load}"
            )
            print(
                f"相比输入最佳：hard_delta={metrics['hard_delta']} "
                f"soft_delta={metrics['soft_delta']}"
            )
            print(
                f"阶段二软分最高：id={stage2_soft_best.get('id')} "
                f"hard={stage2_soft_best['hard_conflicts']} "
                f"soft={stage2_soft_best['soft_score']:.2f}"
            )
            print(f"本次保存目录：{out_dir}")
            print(f"续跑种群文件：{LATEST_POPULATION_PATH}")
            print(f"总汇总表：{MASTER_METRICS_CSV}")

        finally:
            db.session.rollback()
            restore_schedules(original_schedules)
            print("=" * 70)
            print("已恢复测试前数据库 schedules 状态")


if __name__ == "__main__":
    main()
