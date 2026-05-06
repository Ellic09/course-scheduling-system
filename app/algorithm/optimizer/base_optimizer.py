import copy
import random


class BaseOptimizer:
    def __init__(self, scheduler):
        self.scheduler = scheduler

    def copy_individual(self, individual):
        return copy.deepcopy(individual)

    def evaluate_individual(self, individual):
        individual['hard_conflicts'] = self.scheduler._count_conflicts_for_individual(
            individual['schedules']
        )
        individual['soft_score'] = self.scheduler.evaluate_soft_score_for_individual(
            individual['schedules'],
            individual['soft_weights']
        )
        individual['schedule_count'] = len(individual['schedules'])
        return individual

    def get_soft_tolerance(self, old_soft, ratio=0.002):
        return max(1, int(old_soft * ratio))

    def get_allowed_days(self):
        if hasattr(self.scheduler, 'get_stage2_allowed_days'):
            return self.scheduler.get_stage2_allowed_days()
        return [1, 2, 3, 4, 5]

    def get_valid_start_periods(self, duration):
        if hasattr(self.scheduler, 'get_valid_start_periods_by_duration_for_stage2'):
            return self.scheduler.get_valid_start_periods_by_duration_for_stage2(duration)

        if duration == 1:
            return [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
        if duration == 2:
            return [1, 3, 5, 7, 9, 11]
        if duration == 3:
            return [1, 2, 5, 6, 9, 10]
        if duration == 4:
            return [1, 5, 9]
        return []

    def get_candidate_classrooms(self, target_item):
        tc = self.scheduler.teaching_class_map.get(target_item['teaching_class_id'])
        if not tc:
            return list(self.scheduler.classrooms)

        matched = [
            c for c in self.scheduler.classrooms
            if c.room_type == tc.course.room_type_required and c.capacity >= tc.actual_size
        ]
        if matched:
            return matched

        fallback = [
            c for c in self.scheduler.classrooms
            if c.capacity >= tc.actual_size
        ]
        if fallback:
            return fallback

        return list(self.scheduler.classrooms)

    def count_conflicts_for_index(self, schedules_data, target_index):
        target_item = schedules_data[target_index]
        conflicts = 0

        for idx, item in enumerate(schedules_data):
            if idx == target_index:
                continue
            if self.scheduler.items_conflict(target_item, item):
                conflicts += 1

        return conflicts

    def get_conflict_indices_by_priority(self, schedules_data):
        conflict_indices = self.scheduler.find_conflicting_schedule_indices(schedules_data)

        scored = []
        for idx in conflict_indices:
            local_conflicts = self.count_conflicts_for_index(schedules_data, idx)
            scored.append((idx, local_conflicts))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [idx for idx, _ in scored]

    def build_candidate_item(self, target_item, day, start_period, classroom_id):
        new_item = copy.deepcopy(target_item)
        new_item['week_day'] = day
        new_item['start_period'] = start_period
        new_item['classroom_id'] = classroom_id
        return new_item

    def filter_recent_targets(self, schedules_data, target_indices, banned_teaching_class_ids=None):
        if not banned_teaching_class_ids:
            return target_indices

        filtered = [
            idx for idx in target_indices
            if schedules_data[idx]['teaching_class_id'] not in banned_teaching_class_ids
        ]

        return filtered if filtered else target_indices

    def random_perturb_schedule(self, individual, target_teaching_class_ids):
        current = self.evaluate_individual(self.copy_individual(individual))
        schedules_data = copy.deepcopy(current['schedules'])

        for tc_id in target_teaching_class_ids:
            target_indices = [
                idx for idx, item in enumerate(schedules_data)
                if item['teaching_class_id'] == tc_id
            ]

            for target_index in target_indices:
                target_item = schedules_data[target_index]
                candidate_classrooms = self.get_candidate_classrooms(target_item)

                random.shuffle(candidate_classrooms)
                day_candidates = self.get_allowed_days()[:]
                random.shuffle(day_candidates)

                start_candidates = self.get_valid_start_periods(target_item['duration'])[:]
                random.shuffle(start_candidates)

                moved = False
                for day in day_candidates:
                    for start_period in start_candidates:
                        if not self.scheduler.is_valid_time_block(start_period, target_item['duration']):
                            continue

                        for classroom in candidate_classrooms:
                            if (
                                target_item['week_day'] == day
                                and target_item['start_period'] == start_period
                                and target_item['classroom_id'] == classroom.id
                            ):
                                continue

                            schedules_data[target_index]['week_day'] = day
                            schedules_data[target_index]['start_period'] = start_period
                            schedules_data[target_index]['classroom_id'] = classroom.id
                            moved = True
                            break

                        if moved:
                            break
                    if moved:
                        break

        current['schedules'] = schedules_data
        return self.evaluate_individual(current)
