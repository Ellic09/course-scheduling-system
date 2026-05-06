import copy

from app.algorithm.optimizer.base_optimizer import BaseOptimizer


class SoftConstraintOptimizer(BaseOptimizer):
    def optimize(
        self,
        individual,
        iterations=10,
        max_targets_per_round=3,
        banned_teaching_class_ids=None
    ):
        current = self.evaluate_individual(self.copy_individual(individual))
        moved_ids = set()

        for _ in range(iterations):
            target_indices = self.get_soft_target_indices(
                current['schedules'],
                current['soft_weights']
            )
            target_indices = self.filter_recent_targets(
                current['schedules'],
                target_indices,
                banned_teaching_class_ids=banned_teaching_class_ids
            )

            if not target_indices:
                break

            improved = False

            for target_index in target_indices[:max_targets_per_round]:
                candidate = self.improve_single_schedule(current, target_index)

                if candidate['soft_score'] > current['soft_score']:
                    moved_ids.add(current['schedules'][target_index]['teaching_class_id'])
                    current = candidate
                    improved = True
                    break

            if not improved:
                swap_candidate, swap_moved_ids = self.improve_by_swap_two_schedules(
                    current,
                    target_indices,
                    max_pairs=80
                )

                if swap_candidate['soft_score'] > current['soft_score']:
                    current = swap_candidate
                    moved_ids.update(swap_moved_ids)
                    improved = True

            if not improved:
                break

        return current, moved_ids

    def get_soft_mode_hard_tolerance(self, old_hard):
        if old_hard <= 100:
            return 3
        if old_hard <= 150:
            return 2
        if old_hard <= 200:
            return 1
        return 0

    def get_soft_target_indices(self, schedules_data, soft_weights):
        base_soft = self.scheduler.evaluate_soft_score_for_individual(
            schedules_data,
            soft_weights
        )

        scored = []

        for idx, item in enumerate(schedules_data):
            remaining = [
                copy.deepcopy(other)
                for other_idx, other in enumerate(schedules_data)
                if other_idx != idx
            ]

            soft_without_item = self.scheduler.evaluate_soft_score_for_individual(
                remaining,
                soft_weights
            )

            soft_damage = base_soft - soft_without_item

            local_quality = self.evaluate_single_item_soft_quality(
                target_item=item,
                schedules_data=schedules_data,
                soft_weights=soft_weights
            )

            scored.append((idx, soft_damage, local_quality))

        scored.sort(key=lambda x: (x[1], x[2]))

        return [idx for idx, _, _ in scored]

    def evaluate_single_item_soft_quality(self, target_item, schedules_data, soft_weights):
        tc = self.scheduler.teaching_class_map.get(target_item['teaching_class_id'])
        classroom = self.scheduler.classroom_map.get(target_item['classroom_id'])

        if not tc or not classroom:
            return -999999

        course_weight = self.scheduler._get_course_weight_factor(tc.course)

        time_score = self.scheduler._get_time_score(
            target_item['duration'],
            target_item['start_period']
        ) * course_weight * soft_weights['time_quality']

        room_ratio_score = self.evaluate_room_ratio_score(
            tc.actual_size,
            classroom.capacity
        ) * soft_weights['room_ratio']

        same_day_penalty = self.evaluate_same_day_repeat_penalty(
            target_item,
            schedules_data
        ) * soft_weights['same_day_repeat']

        return time_score + room_ratio_score + same_day_penalty

    def evaluate_room_ratio_score(self, actual_size, capacity):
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

    def evaluate_same_day_repeat_penalty(self, target_item, schedules_data):
        penalty = 0

        for item in schedules_data:
            if item is target_item:
                continue
            if item['teaching_class_id'] != target_item['teaching_class_id']:
                continue
            if item['week_day'] != target_item['week_day']:
                continue
            if self.scheduler.weeks_overlap(item['weeks'], target_item['weeks']):
                penalty -= 5

        return penalty

    def improve_single_schedule(self, individual, target_index):
        current = self.evaluate_individual(self.copy_individual(individual))
        schedules_data = copy.deepcopy(current['schedules'])

        target_item = copy.deepcopy(schedules_data[target_index])
        remaining = [
            copy.deepcopy(item)
            for idx, item in enumerate(schedules_data)
            if idx != target_index
        ]

        old_soft = current['soft_score']

        best_schedules = None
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

                    new_soft = self.scheduler.evaluate_soft_score_for_individual(
                        candidate_schedules,
                        current['soft_weights']

                    )

                    if new_soft > best_soft:
                        best_soft = new_soft
                        best_schedules = candidate_schedules

        if best_schedules is None:
            return current

        new_individual = self.copy_individual(current)
        new_individual['schedules'] = best_schedules
        return self.evaluate_individual(new_individual)

    def improve_by_swap_two_schedules(
        self,
        individual,
        target_indices,
        max_pairs=80
    ):
        current = self.evaluate_individual(self.copy_individual(individual))
        schedules_data = copy.deepcopy(current['schedules'])

        old_soft = current['soft_score']

        best_schedules = None
        best_soft = old_soft
        best_pair = None
        checked_pairs = 0

        limited_indices = target_indices[:30]

        for i in range(len(limited_indices)):
            for j in range(i + 1, len(limited_indices)):
                if checked_pairs >= max_pairs:
                    break

                idx_a = limited_indices[i]
                idx_b = limited_indices[j]

                item_a = schedules_data[idx_a]
                item_b = schedules_data[idx_b]

                if item_a['teaching_class_id'] == item_b['teaching_class_id']:
                    continue

                candidate_schedules = copy.deepcopy(schedules_data)

                candidate_schedules[idx_a]['week_day'] = item_b['week_day']
                candidate_schedules[idx_a]['start_period'] = item_b['start_period']
                candidate_schedules[idx_a]['classroom_id'] = item_b['classroom_id']

                candidate_schedules[idx_b]['week_day'] = item_a['week_day']
                candidate_schedules[idx_b]['start_period'] = item_a['start_period']
                candidate_schedules[idx_b]['classroom_id'] = item_a['classroom_id']

                if not self.scheduler.is_valid_time_block(
                    candidate_schedules[idx_a]['start_period'],
                    candidate_schedules[idx_a]['duration']
                ):
                    continue

                if not self.scheduler.is_valid_time_block(
                    candidate_schedules[idx_b]['start_period'],
                    candidate_schedules[idx_b]['duration']
                ):
                    continue

                new_soft = self.scheduler.evaluate_soft_score_for_individual(
                    candidate_schedules,
                    current['soft_weights']
                )

                if new_soft > best_soft:
                    best_soft = new_soft
                    best_schedules = candidate_schedules
                    best_pair = (idx_a, idx_b)

                checked_pairs += 1

            if checked_pairs >= max_pairs:
                break

        if best_schedules is None:
            return current, set()

        new_individual = self.copy_individual(current)
        new_individual['schedules'] = best_schedules
        new_individual = self.evaluate_individual(new_individual)

        moved_ids = {
            schedules_data[best_pair[0]]['teaching_class_id'],
            schedules_data[best_pair[1]]['teaching_class_id'],
        }

        return new_individual, moved_ids
