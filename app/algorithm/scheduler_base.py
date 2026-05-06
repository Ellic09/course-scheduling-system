from abc import ABC, abstractmethod
from collections import defaultdict

from app import db
from app.models.models import Schedule


class BaseScheduler(ABC):

    def __init__(self, teaching_classes, classrooms):
        # 初始化排课输入和运行状态
        self.teaching_classes = teaching_classes
        self.classrooms = classrooms
        self.schedules = []
        self.conflicts = 0
        self.execution_time = 0

    @abstractmethod
    def schedule(self):
        pass

    def clear_schedules(self):
        # 清空已有排课结果
        Schedule.query.delete()
        db.session.commit()
        self.schedules = []

    def save_schedule(self, teaching_class_id, classroom_id,
                      week_day, start_period, duration=1, weeks='1-5'):
        # 保存一条排课记录
        schedule = Schedule(
            teaching_class_id=teaching_class_id,
            classroom_id=classroom_id,
            week_day=week_day,
            start_period=start_period,
            duration=duration,
            weeks=weeks
        )
        db.session.add(schedule)
        db.session.flush()
        self.schedules.append(schedule)

    def commit_schedules(self):
        # 提交排课结果
        db.session.commit()

    def parse_weeks(self, weeks_str):
        # 解析周次字符串
        if not weeks_str:
            return set()

        weeks = set()
        for part in weeks_str.split(','):
            part = part.strip()
            if not part:
                continue

            if '-' in part:
                start_week, end_week = part.split('-')
                weeks.update(range(int(start_week), int(end_week) + 1))
            else:
                weeks.add(int(part))

        return weeks

    def build_weeks_by_course(self, course):
        # 根据课程默认属性生成周次字符串
        start_week = course.start_week or 1
        end_week = course.end_week or 5
        week_type = course.week_type or '全周'

        if week_type == '全周':
            return f'{start_week}-{end_week}'

        if week_type == '单周':
            return ','.join(
                str(w) for w in range(start_week, end_week + 1)
                if w % 2 == 1
            )

        if week_type == '双周':
            return ','.join(
                str(w) for w in range(start_week, end_week + 1)
                if w % 2 == 0
            )

        return f'{start_week}-{end_week}'

    def build_session_durations(self, course):
        # 根据 session_pattern 生成每次上课节数
        pattern = (course.session_pattern or '').strip()

        if not pattern:
            return [course.hours_per_week]

        durations = []
        for part in pattern.split(','):
            part = part.strip()
            if part:
                durations.append(int(part))

        return durations if durations else [course.hours_per_week]

    def expand_teaching_classes(self):
        # 将教学班展开为多个待排课任务
        tasks = []

        for tc in self.teaching_classes:
            course = tc.course
            weeks = self.build_weeks_by_course(course)
            durations = self.build_session_durations(course)

            for index, duration in enumerate(durations, start=1):
                tasks.append({
                    'teaching_class': tc,
                    'session_index': index,
                    'duration': duration,
                    'weeks': weeks
                })

        return tasks

    def weeks_overlap(self, weeks1, weeks2):
        # 判断两组周次是否重叠
        return len(self.parse_weeks(weeks1) & self.parse_weeks(weeks2)) > 0

    def periods_overlap(self, start1, duration1, start2, duration2):
        # 判断两段节次是否重叠
        periods1 = set(range(start1, start1 + duration1))
        periods2 = set(range(start2, start2 + duration2))
        return len(periods1 & periods2) > 0

    def is_valid_time_block(self, start_period, duration):
        # 判断候选时间块是否合法
        end_period = start_period + duration - 1

        if end_period > 12:
            return False

        blocks = [
            (1, 4),
            (5, 8),
            (9, 12)
        ]

        for block_start, block_end in blocks:
            if start_period >= block_start and end_period <= block_end:
                return True

        return False

    def get_student_ids_by_teaching_class(self, teaching_class):
        # 获取教学班的学生集合
        return {
            enrollment.student_id
            for enrollment in teaching_class.enrollments
        }

    def check_conflict(self, week_day, start_period, duration,
                       weeks='1-5', classroom_id=None, teacher_id=None,
                       teaching_class_id=None, student_ids=None):
        # 检查候选安排是否与已有结果冲突
        for s in self.schedules:
            if s.week_day != week_day:
                continue

            if not self.weeks_overlap(s.weeks, weeks):
                continue

            if not self.periods_overlap(
                s.start_period, s.duration,
                start_period, duration
            ):
                continue

            if classroom_id is not None and s.classroom_id == classroom_id:
                return True

            if teacher_id is not None and s.teaching_class and s.teaching_class.teacher_id == teacher_id:
                return True

            if teaching_class_id is not None and s.teaching_class_id == teaching_class_id:
                return True

            if student_ids:
                existing_student_ids = self.get_student_ids_by_teaching_class(s.teaching_class)
                if student_ids & existing_student_ids:
                    return True

        return False

    def count_conflicts(self):
        # 统计当前排课结果中的冲突数量
        conflicts = 0
        items = []

        for s in self.schedules:
            tc = s.teaching_class
            student_ids = self.get_student_ids_by_teaching_class(tc) if tc else set()

            items.append({
                'week_day': s.week_day,
                'start_period': s.start_period,
                'duration': s.duration,
                'weeks': s.weeks,
                'classroom_id': s.classroom_id,
                'teacher_id': tc.teacher_id if tc else None,
                'student_ids': student_ids
            })

        n = len(items)
        for i in range(n):
            for j in range(i + 1, n):
                a = items[i]
                b = items[j]

                if a['week_day'] != b['week_day']:
                    continue

                if not self.weeks_overlap(a['weeks'], b['weeks']):
                    continue

                if not self.periods_overlap(
                    a['start_period'], a['duration'],
                    b['start_period'], b['duration']
                ):
                    continue

                if a['classroom_id'] == b['classroom_id']:
                    conflicts += 1

                if a['teacher_id'] is not None and a['teacher_id'] == b['teacher_id']:
                    conflicts += 1

                if a['student_ids'] & b['student_ids']:
                    conflicts += 1

        return conflicts

    def get_weekly_loads(self):
        # 统计教师和教学班在每周的总节数
        teacher_weekly_load = defaultdict(lambda: defaultdict(int))
        class_weekly_load = defaultdict(lambda: defaultdict(int))

        for s in self.schedules:
            tc = s.teaching_class
            if not tc:
                continue

            week_set = self.parse_weeks(s.weeks)
            for week in week_set:
                teacher_weekly_load[tc.teacher_id][week] += s.duration
                class_weekly_load[tc.id][week] += s.duration

        return teacher_weekly_load, class_weekly_load

    def get_algorithm_info(self):
        # 返回算法概要信息
        return {
            'name': self.__class__.__name__,
            'schedules': len(self.schedules),
            'conflicts': self.conflicts,
            'execution_time': self.execution_time
        }
    def get_total_task_count(self):
        # 返回总任务数
        return len(self.expand_teaching_classes())

    def count_unscheduled_tasks(self, total_task_count=None):
        # 统计未排进去的任务数
        if total_task_count is None:
            total_task_count = self.get_total_task_count()

        return max(0, total_task_count - len(self.schedules))

    def evaluate_stage1_hard_violations(self, total_task_count=None):
        # 第一阶段结束后统一统计硬约束情况
        pairwise_conflicts = self.count_conflicts()
        unscheduled_count = self.count_unscheduled_tasks(total_task_count)
        return pairwise_conflicts + unscheduled_count
