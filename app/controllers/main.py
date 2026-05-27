from flask import Blueprint, render_template, jsonify, request
from app import db

from app.models.models import Student, Teacher, Course, TeachingClass, Classroom, Schedule
from app.algorithm.hybrid_scheduler import HybridScheduler

bp = Blueprint('main', __name__)


@bp.route('/')
def index():
    return render_template('admin.html')


# =========================
# 页面路由
# =========================

@bp.route('/student')
def student_entry_page():
    return render_template('student_entry.html')


@bp.route('/student/<int:student_id>')
def student_page(student_id):
    return render_template('student.html', student_id=student_id)


@bp.route('/teacher')
def teacher_entry_page():
    return render_template('teacher_entry.html')


@bp.route('/teacher/<int:teacher_id>')
def teacher_page(teacher_id):
    return render_template('teacher.html', teacher_id=teacher_id)


@bp.route('/admin')
def admin_page():
    return render_template('admin.html')


# =========================
# 学生端接口
# =========================

@bp.route('/api/student/<int:student_id>/schedule')
def get_student_schedule(student_id):
    student = Student.query.get_or_404(student_id)

    schedules = []
    for enrollment in student.enrollments:
        tc = enrollment.teaching_class
        if not tc:
            continue

        for schedule in tc.schedules:
            item = schedule.to_dict()
            item['selection_type'] = enrollment.selection_type
            item['teaching_class_code'] = tc.teaching_class_code
            schedules.append(item)

    return jsonify({
        'student': student.to_dict(),
        'schedules': schedules
    })


# =========================
# 教师端接口
# =========================

@bp.route('/api/teacher/<int:teacher_id>/schedule')
def get_teacher_schedule(teacher_id):
    teacher = Teacher.query.get_or_404(teacher_id)

    schedules = []
    teaching_classes = []

    for tc in teacher.teaching_classes:
        teaching_classes.append(tc.to_dict())
        for schedule in tc.schedules:
            item = schedule.to_dict()
            item['teaching_class_code'] = tc.teaching_class_code
            schedules.append(item)

    return jsonify({
        'teacher': teacher.to_dict(),
        'teaching_classes': teaching_classes,
        'schedules': schedules
    })


# =========================
# 教务端基础查询接口
# =========================

@bp.route('/api/courses')
def get_courses():
    courses = Course.query.all()
    return jsonify([c.to_dict() for c in courses])


@bp.route('/api/teaching-classes')
def get_teaching_classes():
    teaching_classes = TeachingClass.query.all()
    return jsonify([tc.to_dict() for tc in teaching_classes])


@bp.route('/api/classrooms')
def get_classrooms():
    classrooms = Classroom.query.all()
    return jsonify([c.to_dict() for c in classrooms])


@bp.route('/api/schedules')
def get_schedules():
    schedules = Schedule.query.all()
    return jsonify([s.to_dict() for s in schedules])


@bp.route('/api/summary')
def get_summary():
    return jsonify({
        'course_count': Course.query.count(),
        'teaching_class_count': TeachingClass.query.count(),
        'teacher_count': Teacher.query.count(),
        'classroom_count': Classroom.query.count(),
        'schedule_count': Schedule.query.count()
    })


# =========================
# 排课运行接口
# =========================

@bp.route('/api/schedule/run', methods=['POST'])
def run_schedule():
    teaching_classes = TeachingClass.query.all()
    classrooms = Classroom.query.all()

    scheduler = HybridScheduler(teaching_classes, classrooms)
    schedule_count, hard_conflicts, execution_time = scheduler.schedule()

    return jsonify({
        'success': True,
        'schedule_count': schedule_count,
        'hard_conflicts': hard_conflicts,
        'execution_time': execution_time
    })


@bp.route('/api/schedule/<int:schedule_id>', methods=['GET'])
def get_schedule_detail(schedule_id):
    schedule = Schedule.query.get_or_404(schedule_id)
    data = schedule.to_dict()
    tc = schedule.teaching_class
    if tc:
        data['teaching_class_code'] = tc.teaching_class_code
        data['actual_size'] = tc.actual_size
        data['course_room_type'] = tc.course.room_type_required if tc.course else None
    return jsonify(data)


@bp.route('/api/schedule/<int:schedule_id>/available-slots', methods=['GET'])
def get_available_slots(schedule_id):
    schedule = Schedule.query.get_or_404(schedule_id)
    tc = schedule.teaching_class
    if not tc:
        return jsonify({'error': '教学班不存在'}), 400

    duration = schedule.duration
    current_classroom_id = request.args.get(
        'classroom_id',
        schedule.classroom_id,
        type=int
    )
    current_weeks = request.args.get('weeks', schedule.weeks)

    classroom = Classroom.query.get(current_classroom_id)

    room_type_ok = True
    room_capacity_ok = True
    if classroom:
        course = tc.course
        if course and course.room_type_required and classroom.room_type:
            room_type_ok = course.room_type_required == classroom.room_type
        if tc.actual_size and classroom.capacity:
            room_capacity_ok = classroom.capacity >= tc.actual_size

    available = []

    for day in range(1, 6):
        for start in range(1, 12 - duration + 2):
            if not is_valid_time_block(start, duration):
                continue
            schedule_data = {
                'teaching_class_id': schedule.teaching_class_id,
                'classroom_id': current_classroom_id,
                'week_day': day,
                'start_period': start,
                'duration': duration,
                'weeks': current_weeks
            }

            conflicts = detect_single_schedule_conflicts(
                schedule_data,
                exclude_id=schedule.id
            )

            available.append({
                'week_day': day,
                'start_period': start,
                'has_conflict': bool(conflicts),
                'conflicts': conflicts,
                'teacher_conflict': any(c['type'] == '教师冲突' for c in conflicts),
                'room_conflict': any(c['type'] == '教室冲突' for c in conflicts),
                'class_conflict': any(c['type'] == '教学班冲突' for c in conflicts),
                'student_conflict': any(c['type'] == '学生冲突' for c in conflicts),
                'room_type_ok': room_type_ok,
                'room_capacity_ok': room_capacity_ok
            })

    return jsonify({
        'available_slots': available,
        'room_type_ok': room_type_ok,
        'room_capacity_ok': room_capacity_ok
    })

@bp.route('/api/schedule/<int:schedule_id>', methods=['PUT'])
def update_schedule(schedule_id):
    schedule = Schedule.query.get_or_404(schedule_id)
    data = request.get_json()

    new_week_day = data.get('week_day')
    new_start_period = data.get('start_period')
    new_classroom_id = data.get('classroom_id')
    new_weeks = data.get('weeks')

    if new_week_day is not None:
        if not (1 <= new_week_day <= 5):
            return jsonify({'success': False, 'message': '星期无效'}), 400
        schedule.week_day = new_week_day

    if new_start_period is not None:
        if not (1 <= new_start_period <= 12):
            return jsonify({'success': False, 'message': '节次无效'}), 400

        if not is_valid_time_block(new_start_period, schedule.duration):
            return jsonify({'success': False, 'message': '节次组合不合法'}), 400

        schedule.start_period = new_start_period

    if new_classroom_id is not None:
        classroom = Classroom.query.get(new_classroom_id)
        if not classroom:
            return jsonify({'success': False, 'message': '教室不存在'}), 400

        tc = schedule.teaching_class
        course = tc.course if tc else None

        if course and course.room_type_required and classroom.room_type:
            if classroom.room_type != course.room_type_required:
                return jsonify({
                    'success': False,
                    'message': '教室类型与课程要求不匹配'
                }), 400

        if tc and tc.actual_size and classroom.capacity:
            if classroom.capacity < tc.actual_size:
                return jsonify({
                    'success': False,
                    'message': '教室容量不足'
                }), 400

        schedule.classroom_id = new_classroom_id

    if new_weeks is not None:
        schedule.weeks = new_weeks

    try:
        schedule_data = {
            'teaching_class_id': schedule.teaching_class_id,
            'classroom_id': schedule.classroom_id,
            'week_day': schedule.week_day,
            'start_period': schedule.start_period,
            'duration': schedule.duration,
            'weeks': schedule.weeks
        }

        conflicts = detect_single_schedule_conflicts(
            schedule_data,
            exclude_id=schedule.id
        )

        if conflicts:
            return jsonify({
                'success': False,
                'message': '调整后存在课表冲突',
                'conflicts': conflicts
            }), 400

        db.session.commit()
        return jsonify({'success': True, 'schedule': schedule.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/api/schedule/<int:schedule_id>', methods=['DELETE'])
def delete_schedule(schedule_id):
    schedule = Schedule.query.get_or_404(schedule_id)
    try:
        db.session.delete(schedule)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/api/schedules/conflicts', methods=['GET'])
def get_schedule_conflicts():
    schedules = Schedule.query.all()
    conflicts = []

    for i in range(len(schedules)):
        for j in range(i + 1, len(schedules)):
            s1 = schedules[i]
            s2 = schedules[j]

            if s1.week_day != s2.week_day:
                continue

            if not weeks_overlap(s1.weeks, s2.weeks):
                continue

            if not periods_overlap(
                    s1.start_period,
                    s1.duration,
                    s2.start_period,
                    s2.duration
            ):
                continue

            tc1 = s1.teaching_class
            tc2 = s2.teaching_class

            student_ids_1 = get_student_ids_by_teaching_class(tc1)
            student_ids_2 = get_student_ids_by_teaching_class(tc2)

            if s1.classroom_id == s2.classroom_id:
                conflicts.append({
                    'type': '教室冲突',
                    'schedule_id_1': s1.id,
                    'schedule_id_2': s2.id,
                    'detail': '同一教室在相同周次、星期和节次内被重复占用'
                })

            if tc1 and tc2 and tc1.teacher_id == tc2.teacher_id:
                conflicts.append({
                    'type': '教师冲突',
                    'schedule_id_1': s1.id,
                    'schedule_id_2': s2.id,
                    'detail': '同一教师在相同周次、星期和节次内被重复安排'
                })

            if s1.teaching_class_id == s2.teaching_class_id:
                conflicts.append({
                    'type': '教学班冲突',
                    'schedule_id_1': s1.id,
                    'schedule_id_2': s2.id,
                    'detail': '同一教学班在相同周次、星期和节次内被重复安排'
                })

            if student_ids_1 & student_ids_2:
                conflicts.append({
                    'type': '学生冲突',
                    'schedule_id_1': s1.id,
                    'schedule_id_2': s2.id,
                    'detail': '存在相同学生在相同周次、星期和节次内参加多门课程'
                })

    return jsonify({
        'conflicts': conflicts,
        'count': len(conflicts)
    })


def format_week_day(day):
    map_ = {1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日'}
    return map_.get(day, '--')

def parse_weeks(weeks_str):
    if not weeks_str:
        return set()

    result = set()
    for part in str(weeks_str).split(','):
        part = part.strip()
        if not part:
            continue

        if '-' in part:
            start, end = part.split('-', 1)
            result.update(range(int(start), int(end) + 1))
        else:
            result.add(int(part))

    return result


def weeks_overlap(weeks1, weeks2):
    return bool(parse_weeks(weeks1) & parse_weeks(weeks2))


def periods_overlap(start1, duration1, start2, duration2):
    periods1 = set(range(start1, start1 + duration1))
    periods2 = set(range(start2, start2 + duration2))
    return bool(periods1 & periods2)

def is_valid_time_block(start_period, duration):
    end_period = start_period + duration - 1

    if start_period < 1 or end_period > 12:
        return False

    valid_blocks = [(1, 4), (5, 8), (9, 12)]

    return any(
        start_period >= block_start and end_period <= block_end
        for block_start, block_end in valid_blocks
    )

def get_student_ids_by_teaching_class(teaching_class):
    if not teaching_class:
        return set()

    return {
        enrollment.student_id
        for enrollment in teaching_class.enrollments
    }

def detect_single_schedule_conflicts(schedule_data, exclude_id=None):
    conflicts = []

    target_tc = TeachingClass.query.get(schedule_data['teaching_class_id'])
    if not target_tc:
        return conflicts

    target_student_ids = get_student_ids_by_teaching_class(target_tc)

    query = Schedule.query

    if exclude_id is not None:
        query = query.filter(Schedule.id != exclude_id)

    existing_schedules = query.all()

    for existing in existing_schedules:
        if existing.week_day != schedule_data['week_day']:
            continue

        if not weeks_overlap(existing.weeks, schedule_data['weeks']):
            continue

        if not periods_overlap(
                existing.start_period,
                existing.duration,
                schedule_data['start_period'],
                schedule_data['duration']
        ):
            continue

        existing_tc = existing.teaching_class
        existing_student_ids = get_student_ids_by_teaching_class(existing_tc)

        if existing.classroom_id == schedule_data['classroom_id']:
            conflicts.append({
                'type': '教室冲突',
                'schedule_id': existing.id,
                'message': '同一教室在相同周次和节次内被重复占用'
            })

        if existing_tc and existing_tc.teacher_id == target_tc.teacher_id:
            conflicts.append({
                'type': '教师冲突',
                'schedule_id': existing.id,
                'message': '同一教师在相同周次和节次内被重复安排'
            })

        if existing.teaching_class_id == schedule_data['teaching_class_id']:
            conflicts.append({
                'type': '教学班冲突',
                'schedule_id': existing.id,
                'message': '同一教学班在相同周次和节次内被重复安排'
            })

        if target_student_ids & existing_student_ids:
            conflicts.append({
                'type': '学生冲突',
                'schedule_id': existing.id,
                'message': '存在相同学生在相同周次和节次内参加多门课程'
            })

    return conflicts
