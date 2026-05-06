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
STAGE4_ITERATIONS = 150

# 留空：自动读取最新一次第三阶段结果
# 如果要指定某一次第三阶段结果，就填具体目录
STAGE3_RUN_DIR = r""

STAGE3_ROOT = PROJECT_ROOT / "tests" / "experiments" / "fresh_stage3_runs"
STAGE2_LATEST_POPULATION_PATH = (
    PROJECT_ROOT
    / "tests"
    / "experiments"
    / "fresh_stage2_runs"
    / "_latest_stage2_population.json"
)

OUT_ROOT = PROJECT_ROOT / "tests" / "experiments" / "fresh_stage4_runs"


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_json(path):
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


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


def day_load(schedules):
    loads = {str(day): 0 for day in range(1, 6)}
    for item in schedules:
        loads[str(item["week_day"])] += item["duration"]
    return loads


def find_latest_stage3_dir():
    if STAGE3_RUN_DIR:
        path = Path(STAGE3_RUN_DIR)
        if not path.exists():
            raise RuntimeError(f"指定的第三阶段目录不存在：{path}")
        return path

    candidates = [
        path for path in STAGE3_ROOT.iterdir()
        if path.is_dir() and (path / "stage3_best_schedules.json").exists()
    ]

    if not candidates:
        raise RuntimeError(f"没有找到第三阶段结果目录：{STAGE3_ROOT}")

    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def build_stage4_seed(stage3_dir, scheduler):
    schedules_path = stage3_dir / "stage3_best_schedules.json"
    metrics_path = stage3_dir / "metrics.json"

    if not schedules_path.exists():
        raise RuntimeError(f"找不到第三阶段课表文件：{schedules_path}")

    if not metrics_path.exists():
        raise RuntimeError(f"找不到第三阶段指标文件：{metrics_path}")

    if not STAGE2_LATEST_POPULATION_PATH.exists():
        raise RuntimeError(f"找不到阶段二种群文件：{STAGE2_LATEST_POPULATION_PATH}")

    stage3_schedules = load_json(schedules_path)
    metrics = load_json(metrics_path)
    stage2_population = load_json(STAGE2_LATEST_POPULATION_PATH)

    seed_id = metrics.get("stage3_seed_id")

    source_individual = None
    for ind in stage2_population:
        if ind.get("id") == seed_id:
            source_individual = ind
            break

    if source_individual is None:
        source_individual = scheduler.select_best_individual(stage2_population)

    seed = {
        "id": metrics.get("stage3_best_id", "stage3_best_for_stage4"),
        "parent_id": seed_id,
        "schedules": stage3_schedules,
        "alpha": source_individual.get("alpha"),
        "soft_weights": source_individual["soft_weights"],
        "hard_conflicts": scheduler._count_conflicts_for_individual(stage3_schedules),
        "soft_score": scheduler.evaluate_soft_score_for_individual(
            stage3_schedules,
            source_individual["soft_weights"]
        ),
        "schedule_count": len(stage3_schedules),
    }

    return seed, metrics


def main():
    random.seed(SEED)

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = OUT_ROOT / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    stage3_dir = find_latest_stage3_dir()

    app = create_app()

    with app.app_context():
        scheduler = HybridScheduler(
            TeachingClass.query.all(),
            Classroom.query.all()
        )

        stage4_seed, stage3_metrics = build_stage4_seed(stage3_dir, scheduler)

        print("=" * 70)
        print("阶段四测试开始")
        print(f"读取第三阶段目录：{stage3_dir}")
        print(f"阶段四迭代轮数：{STAGE4_ITERATIONS}")
        print(
            f"阶段四输入：id={stage4_seed.get('id')} "
            f"hard={stage4_seed['hard_conflicts']} "
            f"soft={stage4_seed['soft_score']:.2f} "
            f"day_load={day_load(stage4_seed['schedules'])}"
        )

        start = time.time()

        stage4_best = scheduler.stage4_hard_finalize(
            seed_individual=stage4_seed,
            iterations=STAGE4_ITERATIONS
        )

        elapsed = time.time() - start

        input_load = day_load(stage4_seed["schedules"])
        output_load = day_load(stage4_best["schedules"])

        metrics = {
            "run_id": run_id,
            "seed": SEED,
            "stage3_dir": str(stage3_dir),
            "stage4_iterations": STAGE4_ITERATIONS,
            "stage4_time_seconds": round(elapsed, 3),

            "stage3_input_id": stage4_seed.get("id"),
            "stage3_input_hard": stage4_seed["hard_conflicts"],
            "stage3_input_soft": round(stage4_seed["soft_score"], 3),

            "stage4_best_id": stage4_best.get("id"),
            "stage4_best_hard": stage4_best["hard_conflicts"],
            "stage4_best_soft": round(stage4_best["soft_score"], 3),

            "hard_delta": stage4_best["hard_conflicts"] - stage4_seed["hard_conflicts"],
            "soft_delta": round(stage4_best["soft_score"] - stage4_seed["soft_score"], 3),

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
        }

        save_json(out_dir / "stage4_input_schedules.json", stage4_seed["schedules"])
        save_json(out_dir / "stage4_best_schedules.json", stage4_best["schedules"])
        save_json(out_dir / "stage3_metrics.json", stage3_metrics)
        save_json(out_dir / "metrics.json", metrics)
        write_metrics_csv(out_dir / "metrics.csv", metrics)
        append_master_metrics(OUT_ROOT / "_stage4_runs_summary.csv", metrics)

        print("=" * 70)
        print("阶段四测试完成")
        print(
            f"阶段四结果：hard={stage4_best['hard_conflicts']} "
            f"soft={stage4_best['soft_score']:.2f} "
            f"day_load={output_load}"
        )
        print(
            f"相对阶段三："
            f"hard_delta={metrics['hard_delta']} "
            f"soft_delta={metrics['soft_delta']}"
        )
        print(f"运行耗时：{elapsed:.2f} 秒")
        print(f"保存目录：{out_dir}")
        print(f"汇总表：{OUT_ROOT / '_stage4_runs_summary.csv'}")


if __name__ == "__main__":
    main()
