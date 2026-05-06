import random
import time
from collections import Counter

from app.algorithm.scheduler_base import BaseScheduler


class GreedyScheduler(BaseScheduler):

    def __init__(self, teaching_classes, classrooms, alpha=0.2, soft_weights=None):
        super().__init__(teaching_classes, classrooms)
        self.alpha = alpha
        self.soft_weights = soft_weights or {
            'time_quality': 10,
            'day_structure': 7,
            'same_day_repeat': 7,
            'student_day_load': 5,
            'teacher_day_load': 5,
            'room_ratio': 2
        }

    def schedule(self):
        # 第一阶段：先把软约束拉满，最后再统一统计硬约束
        start_time = time.time()

        self.clear_schedules()
        self.conflicts = 0

        tasks = self.expand_teaching_classes()
        total_task_count = len(tasks)

        teacher_load = Counter(
            task['teaching_class'].teacher_id
            for task in tasks
        )

        sorted_tasks = sorted(
            tasks,
            key=lambda task: self.calculate_task_difficulty(task, teacher_load),
            reverse=True
        )

        for task in sorted_tasks:
            self.assign_teaching_task(task)

        self.execution_time = time.time() - start_time
        self.conflicts = self.evaluate_stage1_hard_violations(total_task_count)

        return len(self.schedules), self.conflicts, self.execution_time

    def calculate_task_difficulty(self, task, teacher_load):
        tc = task['teaching_class']
        course = tc.course

        importance_score = self._get_course_importance_score(course)
        room_score = self._get_room_scarcity_score(course)
        weekly_hours_score = self._get_weekly_hours_score(course.hours_per_week)
        session_count_score = self._get_session_count_score(course.session_count)
        duration_score = self._get_duration_score(task['duration'])
        week_score = self._get_week_complexity_score(course.week_type)
        student_score = self._get_student_count_score(tc.actual_size)
        teacher_score = self._get_teacher_load_score(teacher_load.get(tc.teacher_id, 0))

        return (
            importance_score * 0.35 +
            room_score * 0.22 +
            weekly_hours_score * 0.10 +
            session_count_score * 0.08 +
            duration_score * 0.07 +
            week_score * 0.05 +
            student_score * 0.07 +
            teacher_score * 0.06
        )

    def _get_course_importance_score(self, course):
        if course.credit >= 4:
            return 10
        if course.credit >= 3:
            return 8
        if course.credit >= 2:
            return 5
        return 2

    def _get_room_scarcity_score(self, course):
        if course.room_type_required in ['实验室', '机房']:
            return 10
        if course.room_type_required == '多媒体教室':
            return 5
        return 1

    def _get_weekly_hours_score(self, hours_per_week):
        if hours_per_week >= 4:
            return 10
        if hours_per_week == 3:
            return 8
        if hours_per_week == 2:
            return 5
        return 2

    def _get_session_count_score(self, session_count):
        if session_count >= 3:
            return 10
        if session_count == 2:
            return 7
        return 3

    def _get_duration_score(self, duration):
        if duration >= 4:
            return 10
        if duration == 3:
            return 8
        if duration == 2:
            return 6
        return 2

    def _get_week_complexity_score(self, week_type):
        if week_type == '部分周':
            return 10
        if week_type in ['单周', '双周']:
            return 7
        return 1

    def _get_student_count_score(self, actual_size):
        if actual_size >= 81:
            return 10
        if actual_size >= 51:
            return 8
        if actual_size >= 31:
            return 5
        return 2

    def _get_teacher_load_score(self, load):
        if load >= 7:
            return 10
        if load >= 4:
            return 8
        if load >= 2:
            return 5
        return 2

    def get_course_weight(self, course):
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

    def get_allowed_days(self, task=None):
        if task is None:
            return [1, 2, 4]

        projected_load = self.get_projected_weekly_load(task)

        if projected_load > 28:
            return [1, 2, 3, 4, 5]
        if projected_load > 21:
            return [1, 2, 4, 5]
        return [1, 2, 4]

    def get_projected_weekly_load(self, task):
        tc = task['teaching_class']
        weeks = self.parse_weeks(task['weeks'])
        duration = task['duration']
        student_ids = self.get_student_ids_by_teaching_class(tc)

        max_load = duration

        for week in weeks:
            class_load = duration
            teacher_load = duration
            student_loads = {student_id: duration for student_id in student_ids}

            for schedule in self.schedules:
                if week not in self.parse_weeks(schedule.weeks):
                    continue

                if schedule.teaching_class_id == tc.id:
                    class_load += schedule.duration

                if schedule.teaching_class and schedule.teaching_class.teacher_id == tc.teacher_id:
                    teacher_load += schedule.duration

                if schedule.teaching_class:
                    existing_student_ids = self.get_student_ids_by_teaching_class(schedule.teaching_class)
                    for student_id in student_ids & existing_student_ids:
                        student_loads[student_id] += schedule.duration

            max_student_load = max(student_loads.values(), default=duration)
            max_load = max(max_load, class_load, teacher_load, max_student_load)

        return max_load

    def get_valid_start_periods_by_duration(self, duration):
        if duration == 1:
            return [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

        if duration == 2:
            return [1, 3, 5, 7, 9, 11]

        if duration == 3:
            return [1, 2, 5, 6, 9, 10]

        if duration == 4:
            return [1, 5, 9]

        return []

    def assign_teaching_task(self, task):
        tc = task['teaching_class']
        duration = task['duration']
        weeks = task['weeks']

        candidate_classrooms = self.get_candidate_classrooms(task)
        if not candidate_classrooms:
            return False

        candidates = []

        for day in self.get_allowed_days(task):
            for start_period in self.get_valid_start_periods_by_duration(duration):
                # 仍然保留课时结构合法性
                if not self.is_valid_time_block(start_period, duration):
                    continue

                for classroom in candidate_classrooms:
                    score = self.calculate_heuristic_score(
                        task=task,
                        day=day,
                        start_period=start_period,
                        classroom=classroom
                    )

                    candidates.append({
                        'day': day,
                        'start_period': start_period,
                        'classroom': classroom,
                        'score': score
                    })

        if not candidates:
            return False

        candidates.sort(key=lambda item: item['score'], reverse=True)

        top_count = max(1, int(len(candidates) * self.alpha))
        chosen = random.choice(candidates[:top_count])

        self.save_schedule(
            teaching_class_id=tc.id,
            classroom_id=chosen['classroom'].id,
            week_day=chosen['day'],
            start_period=chosen['start_period'],
            duration=duration,
            weeks=weeks
        )

        return True

    def calculate_heuristic_score(self, task, day, start_period, classroom):
        tc = task['teaching_class']
        course = tc.course
        duration = task['duration']
        weeks = task['weeks']
        student_ids = self.get_student_ids_by_teaching_class(tc)
        course_weight = self.get_course_weight(course)

        score = 100

        time_score = self.get_time_score(duration, start_period) * course_weight
        day_structure_score = self.get_day_structure_score(day, start_period, duration, weeks)
        same_day_repeat_score = self.get_same_day_repeat_score(tc.id, day)
        student_day_load_score = self.get_student_day_load_score(student_ids, duration, day, weeks)
        teacher_day_load_score = self.get_teacher_day_load_score(tc.teacher_id, duration, day, weeks)
        room_ratio_score = self.get_room_ratio_score(tc.actual_size, classroom.capacity)

        score += time_score * self.soft_weights['time_quality']
        score += day_structure_score * self.soft_weights['day_structure']
        score += same_day_repeat_score * self.soft_weights['same_day_repeat']
        score += student_day_load_score * self.soft_weights['student_day_load']
        score += teacher_day_load_score * self.soft_weights['teacher_day_load']
        score += room_ratio_score * self.soft_weights['room_ratio']

        return score

    def get_time_score(self, duration, start_period):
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

    def get_day_structure_score(self, day, start_period, duration, weeks):
        day_periods = self.get_day_periods(day, weeks)
        new_periods = day_periods | set(range(start_period, start_period + duration))

        has_morning = any(1 <= p <= 4 for p in new_periods)
        has_afternoon = any(5 <= p <= 8 for p in new_periods)
        has_night = any(9 <= p <= 12 for p in new_periods)

        total_periods = len(new_periods)
        score = 0

        if has_night and (has_morning or has_afternoon):
            score -= 4
        elif has_night and not (has_morning or has_afternoon):
            score -= 6
        else:
            score += 4

        if total_periods >= 6:
            if has_morning and has_afternoon and not has_night:
                score += 4
            elif (has_morning and not has_afternoon) or (has_afternoon and not has_morning):
                score -= 3
            elif has_night:
                score -= 4

        return score

    def get_same_day_repeat_score(self, teaching_class_id, day):
        for s in self.schedules:
            if s.teaching_class_id == teaching_class_id and s.week_day == day:
                return -5
        return 0

    def get_student_day_load_score(self, student_ids, duration, day, weeks):
        current_load = 0

        for s in self.schedules:
            if s.week_day != day:
                continue
            if not self.weeks_overlap(s.weeks, weeks):
                continue

            existing_student_ids = self.get_student_ids_by_teaching_class(s.teaching_class)
            if student_ids & existing_student_ids:
                current_load += s.duration

        total_load = current_load + duration

        if total_load < 3:
            return 3
        if total_load == 3:
            return 0
        if total_load == 4:
            return -2
        return -4

    def get_teacher_day_load_score(self, teacher_id, duration, day, weeks):
        current_load = 0

        for s in self.schedules:
            if s.week_day != day:
                continue
            if not self.weeks_overlap(s.weeks, weeks):
                continue
            if s.teaching_class and s.teaching_class.teacher_id == teacher_id:
                current_load += s.duration

        total_load = current_load + duration

        if total_load < 3:
            return 3
        if total_load == 3:
            return 0
        if total_load == 4:
            return -2
        return -4

    def get_room_ratio_score(self, actual_size, capacity):
        if capacity <= 0:
            return -10

        # 第一阶段不把容量不足当硬过滤，但要重罚
        if capacity < actual_size:
            return -20

        ratio = actual_size / capacity

        if 0.6 <= ratio <= 0.9:
            return 3
        if ratio > 0.9:
            return -2
        if ratio < 0.3:
            return -5
        return -2

    def get_day_periods(self, day, weeks):
        periods = set()

        for s in self.schedules:
            if s.week_day != day:
                continue
            if not self.weeks_overlap(s.weeks, weeks):
                continue

            periods.update(range(s.start_period, s.start_period + s.duration))

        return periods

    def get_candidate_classrooms(self, task):
        tc = task['teaching_class']
        course = tc.course

        return [
            c for c in self.classrooms
            if c.room_type == course.room_type_required
               and c.capacity >= tc.actual_size
        ]
