import copy
import random
import time
from collections import defaultdict

from app.algorithm.scheduler_base import BaseScheduler
from app.algorithm.greedy_scheduler import GreedyScheduler
from app.algorithm.optimizer.hard_conflict_optimizer import HardConflictOptimizer
from app.algorithm.optimizer.soft_constraint_optimizer import SoftConstraintOptimizer


class HybridScheduler(BaseScheduler):

    def __init__(self, teaching_classes, classrooms):
        super().__init__(teaching_classes, classrooms)

        self.stage_stats = {
            'stage1': {},
            'stage2': {},
            'stage3': {},
            'stage4': {},
        }

        self.teaching_class_map = {tc.id: tc for tc in teaching_classes}
        self.classroom_map = {c.id: c for c in classrooms}

        self._student_ids_cache = {}

    def schedule(self):
        start_time = time.time()

        print("多算法融合排课系统")
        print(f"教学班数: {len(self.teaching_classes)}, 教室数: {len(self.classrooms)}")

        self.clear_schedules()

        stage1_start = time.time()
        population = self.stage1_generate_population(population_size=12)
        stage1_best = self.select_best_individual(population)

        self.stage_stats['stage1'] = {
            'time': time.time() - stage1_start,
            'population_size': len(population),
            'best_hard_conflicts': stage1_best['hard_conflicts'],
            'best_soft_score': stage1_best['soft_score'],
            'best_alpha': stage1_best['alpha'],
            'best_soft_weights': stage1_best['soft_weights']
        }

        print(f"第一阶段完成，生成个体数: {len(population)}")
        print(f"第一阶段最佳硬冲突: {stage1_best['hard_conflicts']}")
        print(f"第一阶段最佳软约束得分: {stage1_best['soft_score']:.2f}")

        self.restore_best_individual(stage1_best)
        print(f"[中间保存] 第一阶段结果已写入数据库")

        stage2_start = time.time()
        evolved_population = self.stage2_evolve_population(
            population=population,
            generations=20
        )
        stage2_best = self.select_best_individual(evolved_population)
        stage3_seed = self.select_stage3_balanced_seed(
            population=evolved_population,
            hard_best_individual=stage2_best
        )

        self.stage_stats['stage2'] = {
            'time': time.time() - stage2_start,
            'population_size': len(evolved_population),
            'best_hard_conflicts': stage2_best['hard_conflicts'],
            'best_soft_score': stage2_best['soft_score']
        }

       
        print(f"第二阶段最佳硬冲突: {stage2_best['hard_conflicts']}")
        print(f"第二阶段最佳软约束得分: {stage2_best['soft_score']:.2f}")
        self.restore_best_individual(stage2_best)
        print(f"[中间保存] 第二阶段结果已写入数据库")

        stage3_start = time.time()
        stage3_best = self.stage3_dynamic_optimize(
            seed_individual=stage3_seed,
            iterations=50,
            fallback_individual=stage2_best
        )

        self.stage_stats['stage3'] = {
            'time': time.time() - stage3_start,
            'best_hard_conflicts': stage3_best['hard_conflicts'],
            'best_soft_score': stage3_best['soft_score']
        }

        
        print(f"第三阶段最佳硬冲突: {stage3_best['hard_conflicts']}")
        print(f"第三阶段最佳软约束得分: {stage3_best['soft_score']:.2f}")
        self.restore_best_individual(stage3_best)
        print(f"[中间保存] 第三阶段结果已写入数据库")

        stage4_start = time.time()
        final_best = self.stage4_hard_finalize(
            seed_individual=stage3_best,
            iterations=150
        )

        self.stage_stats['stage4'] = {
            'time': time.time() - stage4_start,
            'best_hard_conflicts': final_best['hard_conflicts'],
            'best_soft_score': final_best['soft_score']
        }

        print(f"第四阶段最佳硬冲突: {final_best['hard_conflicts']}")
        print(f"第四阶段最佳软约束得分: {final_best['soft_score']:.2f}")

        # 将最终最优结果写入 Schedule 表
        self.restore_best_individual(final_best)

        self.execution_time = time.time() - start_time
        self.conflicts = final_best['hard_conflicts']

        print(f"最终总耗时: {self.execution_time:.2f} 秒")
        print(f"最终最佳个体硬冲突: {final_best['hard_conflicts']}")
        print(f"最终最佳个体软约束得分: {final_best['soft_score']:.2f}")

        return len(self.schedules), self.conflicts, self.execution_time

    # =========================
    # 第一阶段
    # =========================

    def stage1_generate_population(self, population_size=12):
        base_count = min(8, population_size)
        refine_count = max(0, population_size - base_count)
        population = []

        for i in range(base_count):
            population.append(self._build_stage1_individual(
                individual_id=f"base_{i + 1}",
                alpha=self.random_alpha(),
                soft_weights=self.random_soft_weights(),
                label=f"基础个体 {i + 1}"
            ))

        elites = sorted(
            population,
            key=lambda x: (x['hard_conflicts'], -x['soft_score'], x['alpha'])
        )[:refine_count]

        for i, elite in enumerate(elites):
            population.append(self._build_stage1_individual(
                individual_id=f"refine_{i + 1}",
                alpha=self.random_low_alpha(elite['alpha']),
                soft_weights=copy.deepcopy(elite['soft_weights']),
                label=f"强化个体 {i + 1}",
                parent_id=elite['id']
            ))

        return sorted(
            population,
            key=lambda x: (x['hard_conflicts'], -x['soft_score'], x['alpha'])
        )[:population_size]

    def random_alpha(self):
        return round(random.uniform(0.10, 0.35), 2)

    def random_soft_weights(self):
        return {
            'time_quality': random.randint(8, 12),
            'friday_empty_pref': random.randint(4, 8),
            'wednesday_empty_pref': random.randint(6, 10),
            'day_structure': random.randint(5, 9),
            'halfday_distribution': random.randint(4, 8),
            'same_day_repeat': random.randint(5, 9),
            'student_day_load': random.randint(3, 7),
            'teacher_day_load': random.randint(3, 7),
            'room_ratio': random.randint(1, 4)
        }

    # =========================
    # 第二阶段：选择 / 交叉 / 修复
    # =========================

    def stage2_evolve_population(self, population, generations=20):
        current_population = copy.deepcopy(population)

        for gen in range(generations):
            print(f"第二阶段第 {gen + 1} 轮进化开始")

            hard_elites = self.select_hard_elites(current_population, top_n=2)
            soft_elites = self.select_soft_elites(current_population, top_n=2)

            next_population = []
            used_keys = set()

            # 保留硬精英
            for ind in hard_elites:
                key = self.get_individual_key(ind)
                if key not in used_keys:
                    next_population.append(copy.deepcopy(ind))
                    used_keys.add(key)

            # 保留软精英
            for ind in soft_elites:
                key = self.get_individual_key(ind)
                if key not in used_keys:
                    next_population.append(copy.deepcopy(ind))
                    used_keys.add(key)

            # 生成 3 个交叉子代
            hard_pool = self.select_hard_elites(current_population, top_n=4)
            soft_pool = self.select_soft_elites(current_population, top_n=4)

            child_index = 0
            while len(next_population) < 4 + len(hard_elites) + len(soft_elites):
                hard_parent = copy.deepcopy(random.choice(hard_pool))
                soft_parent = copy.deepcopy(random.choice(soft_pool))

                child, injected_tc_ids = self.crossover_hard_soft(
                    hard_parent=hard_parent,
                    soft_parent=soft_parent,
                    modules_to_inject=4,
                    hard_tolerance=3
                )

                child = self.repair_after_crossover(
                    child,
                    focus_teaching_class_ids=injected_tc_ids,
                    max_repairs=2
                )

                child['id'] = f"g{gen + 1}_child_{child_index}"
                child_index += 1

                key = self.get_individual_key(child)
                if key in used_keys:
                    continue

                next_population.append(copy.deepcopy(child))
                used_keys.add(key)

            # 变异：对部分个体执行随机扰动
            mutated = self.mutate_population(next_population, mutation_rate=1.0, max_mutants=2)
            for ind in mutated:
                key = self.get_individual_key(ind)
                if key not in used_keys and len(next_population) < 10:
                    next_population.append(ind)
                    used_keys.add(key)

            current_population = next_population

            round_best = self.select_best_individual(current_population)
            round_soft_best = max(current_population, key=lambda x: x['soft_score'])

            print(
                f"第 {gen + 1} 轮进化完成："
                f"综合最优个体(硬冲突={round_best['hard_conflicts']}, 软得分={round_best['soft_score']:.2f})，"
                f"软约束最高个体(硬冲突={round_soft_best['hard_conflicts']}, 软得分={round_soft_best['soft_score']:.2f})"
            )

        return current_population

    def mutate_population(self, population, mutation_rate=1.0, max_mutants=2):
        mutants = []
        sources = self.select_mutation_sources(population, max_sources=max_mutants * 3)

        for source in sources:
            if random.random() > mutation_rate:
                continue

            mutant = self.mutate_individual_for_hard_conflict(source)
            if mutant is None:
                continue

            mutants.append(mutant)
            if len(mutants) >= max_mutants:
                break

        return mutants

    def select_mutation_sources(self, population, max_sources=6):
        conflicted = [ind for ind in population if ind.get('hard_conflicts', 0) > 0]
        if not conflicted:
            return []

        sources = []
        hard_best = min(conflicted, key=lambda x: (x['hard_conflicts'], -x['soft_score']))
        sources.append(hard_best)

        for ind in sorted(conflicted, key=lambda x: (x['hard_conflicts'], -x['soft_score'])):
            if ind not in sources:
                sources.append(ind)
            if len(sources) >= max_sources:
                break

        return sources

    def mutate_individual_for_hard_conflict(self, individual):
        schedules_data = copy.deepcopy(individual['schedules'])
        old_hard = self._count_conflicts_for_individual(schedules_data)
        old_soft = self.evaluate_soft_score_for_individual(
            schedules_data,
            individual['soft_weights']
        )

        target_index = self.select_mutation_target_index(schedules_data, individual)
        if target_index is None:
            return None

        candidate_schedules = self.find_best_hard_mutation_for_item(
            schedules_data,
            target_index,
            individual['soft_weights']
        )
        if candidate_schedules is None:
            return None

        new_hard = self._count_conflicts_for_individual(candidate_schedules)
        new_soft = self.evaluate_soft_score_for_individual(
            candidate_schedules,
            individual['soft_weights']
        )

        soft_tolerance = max(100, int(abs(old_soft) * 0.005))
        soft_gain_threshold = max(100, int(abs(old_soft) * 0.001))

        hard_improved_with_soft_safe = (
                new_hard < old_hard
                and new_soft >= old_soft - soft_tolerance
        )

        soft_improved_without_hard_loss = (
                new_hard == old_hard
                and new_soft > old_soft + soft_gain_threshold
        )

        if not (hard_improved_with_soft_safe or soft_improved_without_hard_loss):
            return None

        mutant = copy.deepcopy(individual)
        mutant['id'] = f"mut_{individual.get('id', 'unknown')}"
        mutant['schedules'] = candidate_schedules
        mutant['hard_conflicts'] = new_hard
        mutant['soft_score'] = new_soft
        mutant['schedule_count'] = len(candidate_schedules)
        mutant['mutation_from'] = individual.get('id')
        mutant['mutation_old_hard'] = old_hard
        mutant['mutation_old_soft'] = old_soft

        return mutant

    def select_mutation_target_index(self, schedules_data, individual):
        conflict_indices = self.find_conflicting_schedule_indices(schedules_data)
        if not conflict_indices:
            return None

        protected_ids = set(individual.get('protected_teaching_class_ids', []))
        repaired_indices = set(individual.get('repaired_indices', []))

        scored = [
            (idx, self._count_conflicts_for_single_item(schedules_data, idx))
            for idx in conflict_indices
        ]

        preferred = [
            (idx, score)
            for idx, score in scored
            if schedules_data[idx]['teaching_class_id'] not in protected_ids
               and idx not in repaired_indices
        ]

        if not preferred:
            preferred = scored

        preferred.sort(key=lambda x: x[1], reverse=True)
        return preferred[0][0] if preferred and preferred[0][1] > 0 else None

    def find_best_hard_mutation_for_item(self, schedules_data, target_index, soft_weights, max_candidates=50):
        target_item = copy.deepcopy(schedules_data[target_index])
        tc = self.teaching_class_map.get(target_item['teaching_class_id'])
        if not tc:
            return None

        old_hard = self._count_conflicts_for_individual(schedules_data)
        old_soft = self.evaluate_soft_score_for_individual(schedules_data, soft_weights)
        old_item_conflicts = self._count_conflicts_for_single_item(schedules_data, target_index)

        remaining = [
            copy.deepcopy(item)
            for i, item in enumerate(schedules_data)
            if i != target_index
        ]

        candidate_classrooms = [
            c for c in self.classrooms
            if c.room_type == tc.course.room_type_required and c.capacity >= tc.actual_size
        ]
        if not candidate_classrooms:
            candidate_classrooms = [c for c in self.classrooms if c.capacity >= tc.actual_size]
        if not candidate_classrooms:
            candidate_classrooms = list(self.classrooms)

        candidate_positions = []
        for day in [1, 2, 4, 5, 3]:
            for start_period in self.get_valid_start_periods_by_duration_for_stage2(target_item['duration']):
                if not self.is_valid_time_block(start_period, target_item['duration']):
                    continue
                for classroom in candidate_classrooms:
                    if (
                            target_item['week_day'] == day
                            and target_item['start_period'] == start_period
                            and target_item['classroom_id'] == classroom.id
                    ):
                        continue
                    candidate_positions.append((day, start_period, classroom.id))

        if len(candidate_positions) > max_candidates:
            candidate_positions = random.sample(candidate_positions, max_candidates)

        best_candidate = None
        best_hard = old_hard
        best_soft = old_soft

        for day, start_period, classroom_id in candidate_positions:
            new_item = copy.deepcopy(target_item)
            new_item['week_day'] = day
            new_item['start_period'] = start_period
            new_item['classroom_id'] = classroom_id

            candidate_schedules = remaining + [new_item]
            new_item_conflicts = self._count_conflicts_for_single_item(
                candidate_schedules,
                len(candidate_schedules) - 1
            )
            new_hard = old_hard - old_item_conflicts + new_item_conflicts

            if new_hard < best_hard:
                new_soft = self.evaluate_soft_score_for_individual(candidate_schedules, soft_weights)
                best_hard = new_hard
                best_soft = new_soft
                best_candidate = candidate_schedules
            elif new_hard == best_hard and new_hard <= old_hard:
                new_soft = self.evaluate_soft_score_for_individual(candidate_schedules, soft_weights)
                if new_soft > best_soft:
                    best_soft = new_soft
                    best_candidate = candidate_schedules

        return best_candidate

    def select_hard_elites(self, population, top_n=2):
        return sorted(
            population,
            key=lambda x: (x['hard_conflicts'], -x['soft_score'])
        )[:top_n]

    def select_soft_elites(self, population, top_n=2):
        return sorted(
            population,
            key=lambda x: (-x['soft_score'], x['hard_conflicts'])
        )[:top_n]

    def get_individual_key(self, individual):
        schedules = individual['schedules']
        normalized = sorted(
            (
                item['teaching_class_id'],
                item['classroom_id'],
                item['week_day'],
                item['start_period'],
                item['duration'],
                item['weeks']
            )
            for item in schedules
        )
        return tuple(normalized)

    def build_modules_by_teaching_class(self, individual):
        modules = defaultdict(list)

        for item in individual['schedules']:
            modules[item['teaching_class_id']].append(copy.deepcopy(item))

        return modules

    def select_soft_modules(self, soft_parent, max_modules=8):
        soft_weights = soft_parent['soft_weights']
        modules = self.build_modules_by_teaching_class(soft_parent)

        scored_modules = []
        for teaching_class_id, module_items in modules.items():
            module_score = self.evaluate_module_soft_score(module_items, soft_weights)
            scored_modules.append((teaching_class_id, module_score, module_items))

        scored_modules.sort(key=lambda x: x[1], reverse=True)
        return scored_modules[:max_modules]

    def evaluate_module_soft_score(self, module_items, soft_weights):
        score = 0

        for item in module_items:
            tc = self.teaching_class_map.get(item['teaching_class_id'])
            classroom = self.classroom_map.get(item['classroom_id'])

            if not tc or not classroom:
                continue

            course_weight = self._get_course_weight_factor(tc.course)

            time_score = self._get_time_score(
                item['duration'],
                item['start_period']
            ) * course_weight

            room_ratio_score = self._evaluate_single_room_ratio(tc.actual_size, classroom.capacity)

            score += time_score * soft_weights['time_quality']
            score += room_ratio_score * soft_weights['room_ratio']

        unique_days = len({item['week_day'] for item in module_items})
        score += unique_days * soft_weights['same_day_repeat']

        return score

    def _evaluate_single_room_ratio(self, actual_size, capacity):
        if capacity <= 0:
            return -10

        ratio = actual_size / capacity

        if 0.6 <= ratio <= 0.9:
            return 3
        if ratio > 0.9:
            return -2
        if ratio < 0.3:
            return -5
        return -2

    def crossover_hard_soft(self, hard_parent, soft_parent, modules_to_inject=4, hard_tolerance=3):
        child = copy.deepcopy(hard_parent)
        child_schedules = copy.deepcopy(hard_parent['schedules'])
        child_soft_weights = copy.deepcopy(hard_parent['soft_weights'])

        current_hard = self._count_conflicts_for_individual(child_schedules)
        current_soft = self.evaluate_soft_score_for_individual(child_schedules, child_soft_weights)

        selected_modules = self.select_soft_modules(soft_parent, max_modules=10)
        injected_teaching_class_ids = []

        for teaching_class_id, _, soft_module in selected_modules:
            if len(injected_teaching_class_ids) >= modules_to_inject:
                break

            candidate_schedules = [
                copy.deepcopy(item)
                for item in child_schedules
                if item['teaching_class_id'] != teaching_class_id
            ]
            candidate_schedules.extend(copy.deepcopy(soft_module))

            new_hard = self._count_conflicts_for_individual(candidate_schedules)
            new_soft = self.evaluate_soft_score_for_individual(candidate_schedules, child_soft_weights)

            # 允许轻微硬恶化，但软必须提升
            if new_hard <= current_hard + hard_tolerance and new_soft > current_soft:
                child_schedules = candidate_schedules
                current_hard = new_hard
                current_soft = new_soft
                injected_teaching_class_ids.append(teaching_class_id)

        child['schedules'] = child_schedules
        child['soft_weights'] = child_soft_weights
        child['hard_conflicts'] = current_hard
        child['soft_score'] = current_soft
        child['schedule_count'] = len(child_schedules)

        return child, injected_teaching_class_ids

    def repair_after_crossover(self, child, focus_teaching_class_ids, max_repairs=2):
        repaired_indices = []
        schedules_data = copy.deepcopy(child['schedules'])
        soft_weights = child['soft_weights']
        protected_ids = set(focus_teaching_class_ids)

        for _ in range(max_repairs):
            conflict_indices = self.find_conflicting_schedule_indices(schedules_data)
            if not conflict_indices:
                break

            # 第一优先：修复非注入模块，尽量保护刚交叉进来的软优基因
            non_protected_indices = [
                idx for idx in conflict_indices
                if schedules_data[idx]['teaching_class_id'] not in protected_ids
            ]

            # 如果所有冲突都和受保护模块有关，才允许动受保护模块
            target_indices = non_protected_indices if non_protected_indices else conflict_indices
            if not target_indices:
                break

            target_index = random.choice(target_indices)

            old_hard = self._count_conflicts_for_individual(schedules_data)
            old_soft = self.evaluate_soft_score_for_individual(
                schedules_data,
                soft_weights
            )

            candidate_schedules = self.reassign_single_conflict_schedule(
                schedules_data,
                target_index,
                soft_weights
            )

            new_hard = self._count_conflicts_for_individual(candidate_schedules)
            new_soft = self.evaluate_soft_score_for_individual(
                candidate_schedules,
                soft_weights
            )

            # 只接受真正降低硬约束、且软约束没有明显恶化的修复
            soft_tolerance = int(old_soft * 0.002)

            if new_hard < old_hard and new_soft >= old_soft - soft_tolerance:
                schedules_data = candidate_schedules
                repaired_indices.append(target_index)

        child['schedules'] = schedules_data
        child['hard_conflicts'] = self._count_conflicts_for_individual(schedules_data)
        child['soft_score'] = self.evaluate_soft_score_for_individual(
            schedules_data,
            child['soft_weights']
        )
        child['schedule_count'] = len(schedules_data)
        child['protected_teaching_class_ids'] = list(protected_ids)
        child['repaired_indices'] = repaired_indices
        return child

    # =========================
    # 软约束评价
    # =========================

    def evaluate_soft_score_for_individual(self, schedules_data, soft_weights):
        score = 0

        score += self._evaluate_time_quality(schedules_data) * soft_weights['time_quality']
        score += self._evaluate_friday_empty_preference(schedules_data) * soft_weights['friday_empty_pref']
        score += self._evaluate_wednesday_empty_preference(schedules_data) * soft_weights['wednesday_empty_pref']
        score += self._evaluate_day_structure(schedules_data) * soft_weights['day_structure']
        score += self._evaluate_halfday_distribution(schedules_data) * soft_weights['halfday_distribution']
        score += self._evaluate_same_day_repeat(schedules_data) * soft_weights['same_day_repeat']
        score += self._evaluate_student_day_load(schedules_data) * soft_weights['student_day_load']
        score += self._evaluate_teacher_day_load(schedules_data) * soft_weights['teacher_day_load']
        score += self._evaluate_room_ratio(schedules_data) * soft_weights['room_ratio']

        return score

    def _evaluate_time_quality(self, schedules_data):
        score = 0

        for item in schedules_data:
            tc = self.teaching_class_map.get(item['teaching_class_id'])
            if not tc:
                continue

            course_weight = self._get_course_weight_factor(tc.course)
            base_score = self._get_time_score(item['duration'], item['start_period'])
            score += base_score * course_weight

        return score

    def _evaluate_friday_empty_preference(self, schedules_data):
        teacher_day_load, class_day_load = self._build_week_day_loads(schedules_data)
        score = 0

        for week_map in teacher_day_load.values():
            score += self._score_friday_empty_for_week_map(week_map)

        for week_map in class_day_load.values():
            score += self._score_friday_empty_for_week_map(week_map)

        return score

    def _evaluate_wednesday_empty_preference(self, schedules_data):
        teacher_day_load, class_day_load = self._build_week_day_loads(schedules_data)
        score = 0

        for week_map in teacher_day_load.values():
            score += self._score_wednesday_empty_for_week_map(week_map)

        for week_map in class_day_load.values():
            score += self._score_wednesday_empty_for_week_map(week_map)

        return score

    def _evaluate_day_structure(self, schedules_data):
        buckets = self._build_class_week_day_periods(schedules_data)
        score = 0

        for periods in buckets.values():
            has_morning = any(1 <= p <= 4 for p in periods)
            has_afternoon = any(5 <= p <= 8 for p in periods)
            has_night = any(9 <= p <= 12 for p in periods)

            if has_night and (has_morning or has_afternoon):
                score -= 4
            elif has_night and not (has_morning or has_afternoon):
                score -= 6
            else:
                score += 4

        return score

    def _evaluate_halfday_distribution(self, schedules_data):
        buckets = self._build_class_week_day_periods(schedules_data)
        score = 0

        for periods in buckets.values():
            if len(periods) < 6:
                continue

            has_morning = any(1 <= p <= 4 for p in periods)
            has_afternoon = any(5 <= p <= 8 for p in periods)
            has_night = any(9 <= p <= 12 for p in periods)

            if has_morning and has_afternoon and not has_night:
                score += 4
            elif has_night:
                score -= 4
            else:
                score -= 3

        return score

    def _evaluate_same_day_repeat(self, schedules_data):
        score = 0
        grouped = defaultdict(list)

        for item in schedules_data:
            key = (item['teaching_class_id'], item['week_day'])
            grouped[key].append(item)

        for items in grouped.values():
            if len(items) <= 1:
                continue

            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    if self.weeks_overlap(items[i]['weeks'], items[j]['weeks']):
                        score -= 5

        return score

    def _evaluate_student_day_load(self, schedules_data):
        class_day_load = self._build_class_week_day_duration(schedules_data)
        score = 0

        for week_map in class_day_load.values():
            for day_map in week_map.values():
                for total_load in day_map.values():
                    score += self._score_day_load(total_load)

        return score

    def _evaluate_teacher_day_load(self, schedules_data):
        teacher_day_load = self._build_teacher_week_day_duration(schedules_data)
        score = 0

        for week_map in teacher_day_load.values():
            for day_map in week_map.values():
                for total_load in day_map.values():
                    score += self._score_day_load(total_load)

        return score

    def _evaluate_room_ratio(self, schedules_data):
        score = 0

        for item in schedules_data:
            tc = self.teaching_class_map.get(item['teaching_class_id'])
            classroom = self.classroom_map.get(item['classroom_id'])

            if not tc or not classroom or classroom.capacity <= 0:
                continue

            ratio = tc.actual_size / classroom.capacity

            if 0.6 <= ratio <= 0.9:
                score += 3
            elif ratio > 0.9:
                score -= 2
            elif ratio < 0.3:
                score -= 5
            else:
                score -= 2

        return score

    # =========================
    # 硬约束统计
    # =========================

    def _build_conflict_index(self, schedules_data):
        parsed_items = []
        for idx, item in enumerate(schedules_data):
            tc = self.teaching_class_map.get(item['teaching_class_id'])
            if not tc:
                continue
            tc_id = tc.id
            if tc_id not in self._student_ids_cache:
                self._student_ids_cache[tc_id] = self.get_student_ids_by_teaching_class(tc)
            student_ids = self._student_ids_cache[tc_id]

            weeks_set = self.parse_weeks(item['weeks'])
            periods = set(range(item['start_period'], item['start_period'] + item['duration']))

            parsed_items.append({
                'index': idx,
                'teaching_class_id': item['teaching_class_id'],
                'classroom_id': item['classroom_id'],
                'teacher_id': tc.teacher_id,
                'student_ids': student_ids,
                'week_day': item['week_day'],
                'weeks_set': weeks_set,
                'periods': periods
            })

        day_buckets = defaultdict(list)
        for p in parsed_items:
            day_buckets[p['week_day']].append(p)

        conflict_pairs = []
        for day, items in day_buckets.items():
            n = len(items)
            for i in range(n):
                for j in range(i + 1, n):
                    a, b = items[i], items[j]
                    if not (a['periods'] & b['periods']):
                        continue
                    if not (a['weeks_set'] & b['weeks_set']):
                        continue
                    conflict_pairs.append((a, b))

        return parsed_items, conflict_pairs

    def _count_conflicts_for_individual(self, schedules_data):
        conflicts = 0
        parsed_items, conflict_pairs = self._build_conflict_index(schedules_data)

        for a, b in conflict_pairs:
            if a['classroom_id'] == b['classroom_id']:
                conflicts += 1
            if a['teacher_id'] == b['teacher_id']:
                conflicts += 1
            if a['student_ids'] & b['student_ids']:
                conflicts += 1
            if a['teaching_class_id'] == b['teaching_class_id']:
                conflicts += 1

        return conflicts

    def _count_conflicts_for_single_item(self, schedules_data, item_index):
        target_item = schedules_data[item_index]
        tc = self.teaching_class_map.get(target_item['teaching_class_id'])
        if not tc:
            return 0

        tc_id = tc.id
        if tc_id not in self._student_ids_cache:
            self._student_ids_cache[tc_id] = self.get_student_ids_by_teaching_class(tc)
        target_student_ids = self._student_ids_cache[tc_id]

        target_day = target_item['week_day']
        target_weeks = self.parse_weeks(target_item['weeks'])
        target_periods = set(range(target_item['start_period'],
                                   target_item['start_period'] + target_item['duration']))
        target_classroom = target_item['classroom_id']
        target_teacher = tc.teacher_id
        target_tc_id = target_item['teaching_class_id']

        conflicts = 0
        for i, item in enumerate(schedules_data):
            if i == item_index:
                continue

            if item['week_day'] != target_day:
                continue

            item_periods = set(range(item['start_period'],
                                     item['start_period'] + item['duration']))
            if not (target_periods & item_periods):
                continue

            item_weeks = self.parse_weeks(item['weeks'])
            if not (target_weeks & item_weeks):
                continue

            if item['classroom_id'] == target_classroom:
                conflicts += 1

            other_tc = self.teaching_class_map.get(item['teaching_class_id'])
            if other_tc:
                if other_tc.teacher_id == target_teacher:
                    conflicts += 1

                other_tc_id = other_tc.id
                if other_tc_id not in self._student_ids_cache:
                    self._student_ids_cache[other_tc_id] = self.get_student_ids_by_teaching_class(other_tc)
                if target_student_ids & self._student_ids_cache[other_tc_id]:
                    conflicts += 1

            if item['teaching_class_id'] == target_tc_id:
                conflicts += 1

        return conflicts

    def find_conflicting_schedule_indices(self, schedules_data):
        conflict_indices = set()
        _, conflict_pairs = self._build_conflict_index(schedules_data)

        for a, b in conflict_pairs:
            if a['classroom_id'] == b['classroom_id']:
                conflict_indices.add(a['index'])
                conflict_indices.add(b['index'])
            if a['teacher_id'] == b['teacher_id']:
                conflict_indices.add(a['index'])
                conflict_indices.add(b['index'])
            if a['student_ids'] & b['student_ids']:
                conflict_indices.add(a['index'])
                conflict_indices.add(b['index'])
            if a['teaching_class_id'] == b['teaching_class_id']:
                conflict_indices.add(a['index'])
                conflict_indices.add(b['index'])

        return list(conflict_indices)

    def items_conflict(self, a, b):
        if a['week_day'] != b['week_day']:
            return False

        if not self.periods_overlap(
            a['start_period'], a['duration'],
            b['start_period'], b['duration']
        ):
            return False

        if not self.weeks_overlap(a['weeks'], b['weeks']):
            return False

        tc_a = self.teaching_class_map.get(a['teaching_class_id'])
        tc_b = self.teaching_class_map.get(b['teaching_class_id'])

        if not tc_a or not tc_b:
            return False

        if a['classroom_id'] == b['classroom_id']:
            return True

        if tc_a.teacher_id == tc_b.teacher_id:
            return True

        student_ids_a = self.get_student_ids_by_teaching_class(tc_a)
        student_ids_b = self.get_student_ids_by_teaching_class(tc_b)
        if student_ids_a & student_ids_b:
            return True

        if a['teaching_class_id'] == b['teaching_class_id']:
            return True

        return False

    def reassign_single_conflict_schedule(self, schedules_data, target_index, soft_weights):
        original_schedules = copy.deepcopy(schedules_data)
        target_item = copy.deepcopy(original_schedules[target_index])

        remaining = [
            copy.deepcopy(item)
            for i, item in enumerate(original_schedules)
            if i != target_index
        ]

        tc = self.teaching_class_map.get(target_item['teaching_class_id'])
        if not tc:
            return original_schedules

        candidate_classrooms = [
            c for c in self.classrooms
            if c.room_type == tc.course.room_type_required and c.capacity >= tc.actual_size
        ]
        if not candidate_classrooms:
            candidate_classrooms = [
                c for c in self.classrooms
                if c.capacity >= tc.actual_size
            ]
        if not candidate_classrooms:
            candidate_classrooms = list(self.classrooms)

        old_hard = self._count_conflicts_for_individual(original_schedules)
        old_soft = self.evaluate_soft_score_for_individual(original_schedules, soft_weights)

        old_item_conflicts = self._count_conflicts_for_single_item(original_schedules, target_index)

        best_candidate = None
        best_hard = old_hard
        best_soft = old_soft

        all_candidates = []
        for day in self.get_stage2_allowed_days():
            for start_period in self.get_valid_start_periods_by_duration_for_stage2(target_item['duration']):
                if not self.is_valid_time_block(start_period, target_item['duration']):
                    continue
                for classroom in candidate_classrooms:
                    if (target_item['week_day'] == day
                            and target_item['start_period'] == start_period
                            and target_item['classroom_id'] == classroom.id):
                        continue
                    all_candidates.append((day, start_period, classroom.id))

        sampled = random.sample(all_candidates, min(35, len(all_candidates)))

        for day, start_period, classroom_id in sampled:
            new_item = copy.deepcopy(target_item)
            new_item['week_day'] = day
            new_item['start_period'] = start_period
            new_item['classroom_id'] = classroom_id

            candidate_schedules = remaining + [new_item]

            new_item_conflicts = self._count_conflicts_for_single_item(
                candidate_schedules, len(candidate_schedules) - 1
            )
            new_hard = old_hard - old_item_conflicts + new_item_conflicts

            if new_hard < best_hard:
                new_soft = self.evaluate_soft_score_for_individual(candidate_schedules, soft_weights)
                best_hard = new_hard
                best_soft = new_soft
                best_candidate = candidate_schedules
            elif new_hard == best_hard and new_hard < old_hard:
                new_soft = self.evaluate_soft_score_for_individual(candidate_schedules, soft_weights)
                if best_candidate is None or new_soft > best_soft:
                    best_soft = new_soft
                    best_candidate = candidate_schedules

        return best_candidate if best_candidate is not None else original_schedules

    def get_stage2_allowed_days(self):
        return [1, 2, 3, 4, 5]

    def get_valid_start_periods_by_duration_for_stage2(self, duration):
        if duration == 1:
            return [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

        if duration == 2:
            return [1, 3, 5, 7, 9, 11]

        if duration == 3:
            return [1, 2, 5, 6, 9, 10]

        if duration == 4:
            return [1, 5, 9]

        return []

    def _try_swap_two_items(self, schedules_data, idx_a, idx_b):
        """尝试交换两个排课条目的时间教室位置，返回交换后的新排课表和硬冲突数"""
        new_schedules = copy.deepcopy(schedules_data)
        a = new_schedules[idx_a]
        b = new_schedules[idx_b]

        a['week_day'], b['week_day'] = b['week_day'], a['week_day']
        a['start_period'], b['start_period'] = b['start_period'], a['start_period']
        a['classroom_id'], b['classroom_id'] = b['classroom_id'], a['classroom_id']

        tc_a = self.teaching_class_map.get(a['teaching_class_id'])
        tc_b = self.teaching_class_map.get(b['teaching_class_id'])

        if tc_a and tc_b:
            room_a = self.classroom_map.get(a['classroom_id'])
            room_b = self.classroom_map.get(b['classroom_id'])
            if room_a and room_a.capacity < tc_a.actual_size:
                return None, float('inf')
            if room_b and room_b.capacity < tc_b.actual_size:
                return None, float('inf')
            if room_a and room_a.room_type != tc_a.course.room_type_required:
                if room_a.capacity < tc_a.actual_size:
                    return None, float('inf')
            if room_b and room_b.room_type != tc_b.course.room_type_required:
                if room_b.capacity < tc_b.actual_size:
                    return None, float('inf')

        if not self.is_valid_time_block(a['start_period'], a['duration']):
            return None, float('inf')
        if not self.is_valid_time_block(b['start_period'], b['duration']):
            return None, float('inf')

        new_hard = self._count_conflicts_for_individual(new_schedules)
        return new_schedules, new_hard

    # =========================
    # 通用工具
    # =========================

    def select_best_individual(self, population):
        return sorted(
            population,
            key=lambda x: (x['hard_conflicts'], -x['soft_score'])
        )[0]

    def restore_best_individual(self, best_individual):
        self.clear_schedules()

        for item in best_individual['schedules']:
            self.save_schedule(
                teaching_class_id=item['teaching_class_id'],
                classroom_id=item['classroom_id'],
                week_day=item['week_day'],
                start_period=item['start_period'],
                duration=item['duration'],
                weeks=item['weeks']
            )

        self.commit_schedules()

    def _get_course_weight_factor(self, course):
        weight = 0

        if course.credit >= 4:
            weight += 10
        elif course.credit >= 3:
            weight += 8
        elif course.credit >= 2:
            weight += 5
        else:
            weight += 2

        if course.course_type == '必修':
            weight += 6
        elif course.course_type == '限选':
            weight += 3
        elif course.course_type == '选修':
            weight += 1

        if course.is_elective:
            weight -= 2

        return max(weight, 1) / 10.0

    def _get_time_score(self, duration, start_period):
        score_map = {
            1: {
                1: -6, 2: 4, 3: 8, 4: 4, 5: 8, 6: 4, 7: 6, 8: -2,
                9: -10, 10: -10, 11: -10, 12: -10
            },
            2: {
                1: -20, 3: 16, 5: 10, 7: 24, 9: 4, 11: -6
            },
            3: {
                1: -18, 2: 18, 5: 10, 6: 24, 9: -8, 10: -18
            },
            4: {
                1: -15, 5: 24, 9: -15
            }
        }

        return score_map.get(duration, {}).get(start_period, -30)

    def _score_day_load(self, total_load):
        if total_load < 3:
            return 3
        if total_load == 3:
            return 0
        if total_load == 4:
            return -2
        return -4

    def _score_friday_empty_for_week_map(self, week_map):
        score = 0

        for _, day_map in week_map.items():
            weekly_total = sum(day_map.values())
            friday_load = day_map.get(5, 0)

            if weekly_total <= 15:
                score += 4 if friday_load == 0 else -2
            elif weekly_total <= 21:
                score += 1 if friday_load == 0 else 0

        return score

    def _score_wednesday_empty_for_week_map(self, week_map):
        score = 0

        for _, day_map in week_map.items():
            weekly_total = sum(day_map.values())
            wednesday_load = day_map.get(3, 0)

            if weekly_total <= 15:
                score += 6 if wednesday_load == 0 else -4
            elif weekly_total <= 21:
                score += 4 if wednesday_load == 0 else -2
            elif weekly_total <= 28:
                score += 2 if wednesday_load == 0 else 0

        return score

    def _build_week_day_loads(self, schedules_data):
        teacher_day_load = self._build_teacher_week_day_duration(schedules_data)
        class_day_load = self._build_class_week_day_duration(schedules_data)
        return teacher_day_load, class_day_load

    def _build_teacher_week_day_duration(self, schedules_data):
        teacher_day_load = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))

        for item in schedules_data:
            tc = self.teaching_class_map.get(item['teaching_class_id'])
            if not tc:
                continue

            for week in self.parse_weeks(item['weeks']):
                teacher_day_load[tc.teacher_id][week][item['week_day']] += item['duration']

        return teacher_day_load

    def _build_class_week_day_duration(self, schedules_data):
        class_day_load = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))

        for item in schedules_data:
            for week in self.parse_weeks(item['weeks']):
                class_day_load[item['teaching_class_id']][week][item['week_day']] += item['duration']

        return class_day_load

    def _build_class_week_day_periods(self, schedules_data):
        buckets = defaultdict(set)

        for item in schedules_data:
            weeks = self.parse_weeks(item['weeks'])
            periods = set(range(item['start_period'], item['start_period'] + item['duration']))

            for week in weeks:
                key = (item['teaching_class_id'], week, item['week_day'])
                buckets[key].update(periods)

        return buckets

    def stage3_dynamic_optimize(self, seed_individual, iterations=50, fallback_individual=None):

        import copy
        import random

        hard_optimizer = HardConflictOptimizer(self)
        soft_optimizer = SoftConstraintOptimizer(self)

        current = copy.deepcopy(seed_individual)
        current['hard_conflicts'] = self._count_conflicts_for_individual(current['schedules'])
        current['soft_score'] = self.evaluate_soft_score_for_individual(
            current['schedules'],
            current['soft_weights']
        )
        current['schedule_count'] = len(current['schedules'])

        recently_moved = {}
        no_improve_rounds = 0
        best_ever = copy.deepcopy(current)

        if fallback_individual is not None:
            fallback = copy.deepcopy(fallback_individual)
            fallback['hard_conflicts'] = self._count_conflicts_for_individual(fallback['schedules'])
            fallback['soft_score'] = self.evaluate_soft_score_for_individual(
                fallback['schedules'],
                fallback['soft_weights']
            )
            fallback['schedule_count'] = len(fallback['schedules'])

            if (
                    fallback['hard_conflicts'] < best_ever['hard_conflicts']
                    or (
                    fallback['hard_conflicts'] == best_ever['hard_conflicts']
                    and fallback['soft_score'] > best_ever['soft_score']
            )
            ):
                best_ever = copy.deepcopy(fallback)

        for step in range(iterations):
            current_hard = current['hard_conflicts']

            expired_ids = [
                tc_id for tc_id, last_step in recently_moved.items()
                if step - last_step > 5
            ]
            for tc_id in expired_ids:
                del recently_moved[tc_id]

            banned_ids = set(recently_moved.keys())

            if current_hard > 130:
                mode = 'hard'
            elif current_hard > 100:
                mode = 'hard' if random.random() < 0.50 else 'soft'
            elif current_hard > 80:
                mode = 'hard' if random.random() < 0.15 else 'soft'
            else:
                mode = 'soft'

            if mode == 'hard':
                candidate, moved_ids = hard_optimizer.optimize(
                    current,
                    iterations=3,
                    max_targets_per_round=6,
                    soft_tolerance_ratio=0.003,
                    banned_teaching_class_ids=banned_ids
                )
            else:
                if current_hard > 100:
                    soft_iterations = 3
                elif current_hard > 80:
                    soft_iterations = 8
                else:
                    soft_iterations = 10

                candidate, moved_ids = soft_optimizer.optimize(
                    current,
                    iterations=soft_iterations,
                    max_targets_per_round=15,
                    banned_teaching_class_ids=banned_ids
                )

            soft_tolerance = max(300, int(abs(current['soft_score']) * 0.008))

            if mode == 'hard':
                accept_candidate = (
                        candidate['hard_conflicts'] < current['hard_conflicts']
                        and candidate['soft_score'] >= current['soft_score'] - soft_tolerance
                )
            else:
                hard_tolerance = soft_optimizer.get_soft_mode_hard_tolerance(
                    current['hard_conflicts']
                )

                accept_candidate = (
                        candidate['soft_score'] > current['soft_score']
                )

            if accept_candidate:

                current = candidate
                no_improve_rounds = 0
                for tc_id in moved_ids:
                    recently_moved[tc_id] = step
            else:
                no_improve_rounds += 1

            if (current['hard_conflicts'] < best_ever['hard_conflicts'] or
                (current['hard_conflicts'] == best_ever['hard_conflicts'] and
                 current['soft_score'] > best_ever['soft_score'])):
                best_ever = copy.deepcopy(current)

            if no_improve_rounds >= 5:
                conflict_indices = self.find_conflicting_schedule_indices(current['schedules'])
                conflict_tc_ids = []
                for idx in conflict_indices:
                    tc_id = current['schedules'][idx]['teaching_class_id']
                    if tc_id not in conflict_tc_ids:
                        conflict_tc_ids.append(tc_id)

                if conflict_tc_ids:
                    random.shuffle(conflict_tc_ids)
                    perturb_ids = conflict_tc_ids[:3]
                    perturbed = hard_optimizer.random_perturb_schedule(current, perturb_ids)

                    perturb_soft_tolerance = max(300, int(abs(current['soft_score']) * 0.005))

                    if (
                            perturbed['hard_conflicts'] <= current['hard_conflicts'] + 10
                            and perturbed['soft_score'] >= current['soft_score'] - perturb_soft_tolerance
                    ):
                        current = perturbed
                        for tc_id in perturb_ids:
                            recently_moved[tc_id] = step

                no_improve_rounds = 0

            print(
                f"第三阶段第 {step + 1} 轮："
                f"模式={mode}，"
                f"硬冲突={current['hard_conflicts']}，"
                f"软得分={current['soft_score']:.2f}，"
                f"连续无改进={no_improve_rounds}"
            )

        # 如果 current 不如 best_ever，回退
        if (best_ever['hard_conflicts'] < current['hard_conflicts'] or
            (best_ever['hard_conflicts'] == current['hard_conflicts'] and
             best_ever['soft_score'] > current['soft_score'])):
            current = best_ever
            print(f"第三阶段回退到历史最优：硬冲突={current['hard_conflicts']}，软得分={current['soft_score']:.2f}")

        return current

    def stage4_hard_finalize(self, seed_individual, iterations=150):
        import copy
        import random

        current = copy.deepcopy(seed_individual)
        current['hard_conflicts'] = self._count_conflicts_for_individual(current['schedules'])
        current['soft_score'] = self.evaluate_soft_score_for_individual(
            current['schedules'],
            current['soft_weights']
        )
        current['schedule_count'] = len(current['schedules'])

        no_improve_rounds = 0
        stage4_mode_level = 0
        mode_no_improve_rounds = 0
        strong_mode_rounds = 0
        expand_mode_rounds = 0
        force_gentle_probe = False
        probe_return_mode_level = None

        for step in range(iterations):

            if current['hard_conflicts'] == 0:
                break

            old_hard = current['hard_conflicts']
            old_soft = current['soft_score']

            actual_mode_level = stage4_mode_level

            if force_gentle_probe:
                actual_mode_level = 0

            if actual_mode_level == 0:
                soft_tolerance_ratio = 0.002
                max_candidates = 35
                max_swap_targets = 10
                mode_label = "温和探针" if force_gentle_probe else "温和修复"
            elif actual_mode_level == 1:
                soft_tolerance_ratio = 0.0055
                max_candidates = 80
                max_swap_targets = 20
                mode_label = "强硬修复"
            else:
                soft_tolerance_ratio = 0.0065
                max_candidates = 120
                max_swap_targets = 40
                mode_label = "扩大修复"

            soft_tolerance = max(200, int(abs(old_soft) * soft_tolerance_ratio))

            conflict_indices = self.find_conflicting_schedule_indices(current['schedules'])
            if not conflict_indices:
                break

            conflict_indices = sorted(
                conflict_indices,
                key=lambda idx: self._count_conflicts_for_single_item(current['schedules'], idx),
                reverse=True
            )
            conflict_indices = conflict_indices[:8]

            accepted = False
            best_candidate = None
            best_hard = old_hard
            best_soft = old_soft

            for target_index in conflict_indices:
                target_item = copy.deepcopy(current['schedules'][target_index])
                remaining = [
                    copy.deepcopy(item)
                    for i, item in enumerate(current['schedules'])
                    if i != target_index
                ]

                tc = self.teaching_class_map.get(target_item['teaching_class_id'])
                if not tc:
                    continue

                candidate_classrooms = [
                    c for c in self.classrooms
                    if c.room_type == tc.course.room_type_required and c.capacity >= tc.actual_size
                ]
                if not candidate_classrooms:
                    candidate_classrooms = [
                        c for c in self.classrooms
                        if c.capacity >= tc.actual_size
                    ]
                if not candidate_classrooms:
                    candidate_classrooms = list(self.classrooms)

                old_item_conflicts = self._count_conflicts_for_single_item(
                    current['schedules'],
                    target_index
                )

                all_candidates = []
                for day in self.get_stage2_allowed_days():
                    for start_period in self.get_valid_start_periods_by_duration_for_stage2(
                            target_item['duration']
                    ):
                        if not self.is_valid_time_block(start_period, target_item['duration']):
                            continue

                        for classroom in candidate_classrooms:
                            if (
                                    target_item['week_day'] == day
                                    and target_item['start_period'] == start_period
                                    and target_item['classroom_id'] == classroom.id
                            ):
                                continue

                            all_candidates.append((day, start_period, classroom.id))

                if max_candidates is not None and len(all_candidates) > max_candidates:
                    sampled_candidates = random.sample(all_candidates, max_candidates)
                else:
                    sampled_candidates = all_candidates

                for day, start_period, classroom_id in sampled_candidates:
                    new_item = copy.deepcopy(target_item)
                    new_item['week_day'] = day
                    new_item['start_period'] = start_period
                    new_item['classroom_id'] = classroom_id

                    candidate_schedules = remaining + [new_item]

                    new_item_conflicts = self._count_conflicts_for_single_item(
                        candidate_schedules,
                        len(candidate_schedules) - 1
                    )
                    new_hard = old_hard - old_item_conflicts + new_item_conflicts

                    if new_hard >= old_hard:
                        continue

                    new_soft = self.evaluate_soft_score_for_individual(
                        candidate_schedules,
                        current['soft_weights']
                    )

                    if new_soft < old_soft - soft_tolerance:
                        continue

                    if (
                            best_candidate is None
                            or new_hard < best_hard
                            or (
                            new_hard == best_hard
                            and new_soft > best_soft
                    )
                    ):
                        best_candidate = candidate_schedules
                        best_hard = new_hard
                        best_soft = new_soft

            if best_candidate is not None:
                current['schedules'] = best_candidate
                current['hard_conflicts'] = best_hard
                current['soft_score'] = best_soft
                current['schedule_count'] = len(best_candidate)
                accepted = True
            else:
                conflict_indices = self.find_conflicting_schedule_indices(current['schedules'])
                random.shuffle(conflict_indices)

                for target_index in conflict_indices:
                    other_indices = list(range(len(current['schedules'])))
                    random.shuffle(other_indices)

                    for other_idx in other_indices[:max_swap_targets]:
                        if other_idx == target_index:
                            continue

                        new_schedules, new_hard = self._try_swap_two_items(
                            current['schedules'],
                            target_index,
                            other_idx
                        )

                        if new_schedules is None or new_hard >= old_hard:
                            continue

                        new_soft = self.evaluate_soft_score_for_individual(
                            new_schedules,
                            current['soft_weights']
                        )

                        if new_soft < old_soft - soft_tolerance:
                            continue

                        current['schedules'] = new_schedules
                        current['hard_conflicts'] = new_hard
                        current['soft_score'] = new_soft
                        current['schedule_count'] = len(new_schedules)
                        accepted = True
                        break

                    if accepted:
                        break

            if not accepted and no_improve_rounds >= 20:
                conflict_indices = self.find_conflicting_schedule_indices(current['schedules'])

                if conflict_indices:
                    perturb_idx = random.choice(conflict_indices)
                    target_item = current['schedules'][perturb_idx]
                    tc = self.teaching_class_map.get(target_item['teaching_class_id'])

                    if tc:
                        candidate_classrooms = [
                            c for c in self.classrooms
                            if c.room_type == tc.course.room_type_required and c.capacity >= tc.actual_size
                        ]
                        if not candidate_classrooms:
                            candidate_classrooms = list(self.classrooms)

                        best_perturb = None
                        best_perturb_hard = current['hard_conflicts']

                        for _ in range(30):
                            day = random.choice(self.get_stage2_allowed_days())
                            start_period = random.choice(
                                self.get_valid_start_periods_by_duration_for_stage2(
                                    target_item['duration']
                                )
                            )
                            classroom = random.choice(candidate_classrooms)

                            if not self.is_valid_time_block(start_period, target_item['duration']):
                                continue

                            trial = copy.deepcopy(current['schedules'])
                            trial[perturb_idx]['week_day'] = day
                            trial[perturb_idx]['start_period'] = start_period
                            trial[perturb_idx]['classroom_id'] = classroom.id

                            trial_hard = self._count_conflicts_for_individual(trial)

                            if trial_hard < best_perturb_hard:
                                best_perturb_hard = trial_hard
                                best_perturb = trial

                        if best_perturb is not None:
                            current['schedules'] = best_perturb
                            current['hard_conflicts'] = best_perturb_hard
                            current['soft_score'] = self.evaluate_soft_score_for_individual(
                                best_perturb,
                                current['soft_weights']
                            )
                            current['schedule_count'] = len(best_perturb)
                            accepted = True
                            print(
                                f"  [第四阶段扰动] 对冲突索引{perturb_idx}试30个位置，"
                                f"硬冲突={current['hard_conflicts']}"
                            )

            hard_improved = accepted and current['hard_conflicts'] < old_hard

            if hard_improved:
                no_improve_rounds = 0
            else:
                no_improve_rounds += 1

            if force_gentle_probe:
                if hard_improved:
                    stage4_mode_level = 0
                    mode_no_improve_rounds = 0
                    strong_mode_rounds = 0
                    expand_mode_rounds = 0
                    print("  [第四阶段温和探针有效] 回到温和修复")
                else:
                    stage4_mode_level = probe_return_mode_level
                    mode_no_improve_rounds += 1
                    print("  [第四阶段温和探针无效] 返回原修复模式")

                force_gentle_probe = False
                probe_return_mode_level = None

            else:
                if hard_improved:
                    mode_no_improve_rounds = 0
                else:
                    mode_no_improve_rounds += 1

                if stage4_mode_level == 0:
                    strong_mode_rounds = 0
                    expand_mode_rounds = 0

                    if mode_no_improve_rounds >= 3:
                        stage4_mode_level = 1
                        mode_no_improve_rounds = 0
                        strong_mode_rounds = 0
                        print("  [第四阶段模式升级] 温和修复 -> 强硬修复")

                elif stage4_mode_level == 1:
                    strong_mode_rounds += 1
                    expand_mode_rounds = 0

                    if mode_no_improve_rounds >= 3:
                        stage4_mode_level = 2
                        mode_no_improve_rounds = 0
                        expand_mode_rounds = 0
                        print("  [第四阶段模式升级] 强硬修复 -> 扩大修复")
                    elif strong_mode_rounds >= 5:
                        force_gentle_probe = True
                        probe_return_mode_level = 1
                        strong_mode_rounds = 0
                        print("  [第四阶段温和探针准备] 强硬修复后尝试温和修复")

                else:
                    expand_mode_rounds += 1
                    strong_mode_rounds = 0

                    if expand_mode_rounds >= 5:
                        force_gentle_probe = True
                        probe_return_mode_level = 2
                        expand_mode_rounds = 0
                        print("  [第四阶段温和探针准备] 扩大修复后尝试温和修复")

            print(
                f"第四阶段第 {step + 1} 轮："
                f"模式={mode_label}，"
                f"硬冲突={current['hard_conflicts']}，"
                f"软得分={current['soft_score']:.2f}，"
                f"硬变化={current['hard_conflicts'] - old_hard}，"
                f"连续无改进={no_improve_rounds}"
            )

            if no_improve_rounds >= 30:
                break

        if current['hard_conflicts'] > 0:
            repaired, improved = self.stage4_global_exact_repair(current)

            if improved:
                current = repaired
                print(
                    f"[第四阶段全局收尾] "
                    f"硬冲突={current['hard_conflicts']}，"
                    f"软得分={current['soft_score']:.2f}"
                )

        return current

    def _build_stage1_individual(self, individual_id, alpha, soft_weights, label, parent_id=None):
        scheduler = GreedyScheduler(
            teaching_classes=self.teaching_classes,
            classrooms=self.classrooms,
            alpha=alpha,
            soft_weights=soft_weights
        )

        schedule_count, _, execution_time = scheduler.schedule()
        schedules_data = [s.to_dict() for s in scheduler.schedules]

        hard_conflicts = self._count_conflicts_for_individual(schedules_data)
        soft_score = self.evaluate_soft_score_for_individual(schedules_data, soft_weights)

        individual = {
            'id': individual_id,
            'parent_id': parent_id,
            'schedules': schedules_data,
            'alpha': alpha,
            'soft_weights': soft_weights,
            'hard_conflicts': hard_conflicts,
            'soft_score': soft_score,
            'execution_time': execution_time,
            'schedule_count': schedule_count
        }

        print(
            f"[{label}] alpha={alpha:.2f}，"
            f"排课记录数={schedule_count}，"
            f"硬冲突={hard_conflicts}，"
            f"软约束得分={soft_score:.2f}，"
            f"父个体={parent_id}"
        )
        print(f"          软约束权重={soft_weights}")

        return individual

    def random_low_alpha(self, base_alpha=None):
        upper = 0.12
        if base_alpha is not None:
            upper = min(upper, max(0.05, float(base_alpha)))
        return round(random.uniform(0.05, upper), 2)

    def select_stage3_balanced_seed(
            self,
            population,
            hard_best_individual=None,
            hard_window_ratio=0.08,
            min_hard_window=20
    ):
        if not population:
            return copy.deepcopy(hard_best_individual)

        hard_best = hard_best_individual or self.select_best_individual(population)
        best_hard = hard_best['hard_conflicts']
        hard_window = max(min_hard_window, int(best_hard * hard_window_ratio))
        hard_limit = best_hard + hard_window

        candidates = [
            ind for ind in population
            if ind['hard_conflicts'] <= hard_limit
        ]

        if not candidates:
            seed = hard_best
        else:
            seed = max(
                candidates,
                key=lambda x: (x['soft_score'], -x['hard_conflicts'])
            )

        print(
            "[阶段三入口选择] "
            f"硬最优(id={hard_best.get('id')}, hard={hard_best['hard_conflicts']}, soft={hard_best['soft_score']:.2f})；"
            f"平衡种子(id={seed.get('id')}, hard={seed['hard_conflicts']}, soft={seed['soft_score']:.2f})；"
            f"硬约束候选上限={hard_limit}"
        )

        return copy.deepcopy(seed)

    def stage4_global_exact_repair(self, individual):
        import copy

        current = copy.deepcopy(individual)
        old_hard = self._count_conflicts_for_individual(current['schedules'])
        old_soft = self.evaluate_soft_score_for_individual(
            current['schedules'],
            current['soft_weights']
        )

        conflict_indices = self.find_conflicting_schedule_indices(current['schedules'])

        if not conflict_indices:
            current['hard_conflicts'] = old_hard
            current['soft_score'] = old_soft
            current['schedule_count'] = len(current['schedules'])
            return current, False

        best_schedules = None
        best_hard = old_hard
        best_soft = old_soft

        for target_index in conflict_indices:
            target_item = copy.deepcopy(current['schedules'][target_index])
            remaining = [
                copy.deepcopy(item)
                for idx, item in enumerate(current['schedules'])
                if idx != target_index
            ]

            tc = self.teaching_class_map.get(target_item['teaching_class_id'])
            if not tc:
                continue

            candidate_classrooms = [
                c for c in self.classrooms
                if c.room_type == tc.course.room_type_required
                   and c.capacity >= tc.actual_size
            ]

            if not candidate_classrooms:
                candidate_classrooms = [
                    c for c in self.classrooms
                    if c.capacity >= tc.actual_size
                ]

            if not candidate_classrooms:
                candidate_classrooms = list(self.classrooms)

            for day in self.get_stage2_allowed_days():
                for start_period in self.get_valid_start_periods_by_duration_for_stage2(
                        target_item['duration']
                ):
                    if not self.is_valid_time_block(start_period, target_item['duration']):
                        continue

                    for classroom in candidate_classrooms:
                        if (
                                target_item['week_day'] == day
                                and target_item['start_period'] == start_period
                                and target_item['classroom_id'] == classroom.id
                        ):
                            continue

                        new_item = copy.deepcopy(target_item)
                        new_item['week_day'] = day
                        new_item['start_period'] = start_period
                        new_item['classroom_id'] = classroom.id

                        candidate_schedules = remaining + [new_item]
                        new_hard = self._count_conflicts_for_individual(candidate_schedules)

                        if new_hard >= old_hard:
                            continue

                        new_soft = self.evaluate_soft_score_for_individual(
                            candidate_schedules,
                            current['soft_weights']
                        )

                        if (
                                best_schedules is None
                                or new_hard < best_hard
                                or (
                                new_hard == best_hard
                                and new_soft > best_soft
                        )
                        ):
                            best_schedules = candidate_schedules
                            best_hard = new_hard
                            best_soft = new_soft

        if best_schedules is None:
            current['hard_conflicts'] = old_hard
            current['soft_score'] = old_soft
            current['schedule_count'] = len(current['schedules'])
            return current, False

        current['schedules'] = best_schedules
        current['hard_conflicts'] = best_hard
        current['soft_score'] = best_soft
        current['schedule_count'] = len(best_schedules)

        return current, True
