import copy

from app.algorithm.optimizer.base_optimizer import BaseOptimizer


class HardConflictOptimizer(BaseOptimizer):
    def optimize(
        self,
        individual,
        iterations=10,
        max_targets_per_round=3,
        soft_tolerance_ratio=0.002,
        banned_teaching_class_ids=None
    ):
        current = self.evaluate_individual(self.copy_individual(individual))
        moved_ids = set()

        for _ in range(iterations):
            priority_indices = self.get_conflict_indices_by_priority(current['schedules'])
            priority_indices = self.filter_recent_targets(
                current['schedules'],
                priority_indices,
                banned_teaching_class_ids=banned_teaching_class_ids
            )

            if not priority_indices:
                break

            improved = False

            for target_index in priority_indices[:max_targets_per_round]:
                candidate = self.repair_single_conflict(
                    current,
                    target_index,
                    soft_tolerance_ratio=soft_tolerance_ratio
                )

                if candidate['hard_conflicts'] < current['hard_conflicts']:
                    moved_ids.add(current['schedules'][target_index]['teaching_class_id'])
                    current = candidate
                    improved = True
                    break

            if not improved:
                break

        return current, moved_ids

    def repair_single_conflict(self, individual, target_index, soft_tolerance_ratio=0.002):
        current = self.evaluate_individual(self.copy_individual(individual))
        schedules_data = copy.deepcopy(current['schedules'])

        target_item = copy.deepcopy(schedules_data[target_index])
        remaining = [
            copy.deepcopy(item)
            for idx, item in enumerate(schedules_data)
            if idx != target_index
        ]

        old_hard = current['hard_conflicts']
        old_soft = current['soft_score']
        soft_tolerance = self.get_soft_tolerance(old_soft, soft_tolerance_ratio)

        best_schedules = None
        best_hard = old_hard
        best_soft = old_soft

        candidate_classrooms = self.get_candidate_classrooms(target_item)

        for day in self.get_allowed_days():
            for start_period in self.get_valid_start_periods(target_item['duration']):
                if not self.scheduler.is_valid_time_block(start_period, target_item['duration']):
                    continue

                for classroom in candidate_classrooms:
                    if (
                        target_item['week_day'] == day
                        and target_item['start_period'] == start_period
                        and target_item['classroom_id'] == classroom.id
                    ):
                        continue

                    new_item = self.build_candidate_item(
                        target_item=target_item,
                        day=day,
                        start_period=start_period,
                        classroom_id=classroom.id
                    )

                    candidate_schedules = copy.deepcopy(remaining) + [new_item]

                    new_hard = self.scheduler._count_conflicts_for_individual(candidate_schedules)
                    new_soft = self.scheduler.evaluate_soft_score_for_individual(
                        candidate_schedules,
                        current['soft_weights']
                    )

                    if new_hard < best_hard and new_soft >= old_soft - soft_tolerance:
                        best_hard = new_hard
                        best_soft = new_soft
                        best_schedules = candidate_schedules
                    elif (
                        new_hard == best_hard
                        and new_hard < old_hard
                        and new_soft > best_soft
                        and new_soft >= old_soft - soft_tolerance
                    ):
                        best_soft = new_soft
                        best_schedules = candidate_schedules

        if best_schedules is None:
            return current

        new_individual = self.copy_individual(current)
        new_individual['schedules'] = best_schedules
        return self.evaluate_individual(new_individual)
