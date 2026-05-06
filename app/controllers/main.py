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
    current_classroom_id = request.args.get('classroom_id', schedule.classroom_id, type=int)
    classroom = Classroom.query.get(current_classroom_id)

    room_type_ok = True
    room_capacity_ok = True
    if classroom:
        course = tc.course
        if course and course.room_type_required and classroom.room_type:
            room_type_ok = course.room_type_required == classroom.room_type
        if tc.actual_size and classroom.capacity:
            room_capacity_ok = classroom.capacity >= tc.actual_size

    all_schedules = Schedule.query.filter(Schedule.id != schedule_id).all()

    teacher_occupied = set()
    room_occupied = set()
    class_occupied = set()

    for s in all_schedules:
        if s.teaching_class_id == tc.id:
            for p in range(s.duration):
                class_occupied.add((s.week_day, s.start_period + p))
        if s.teaching_class and s.teaching_class.teacher_id == tc.teacher_id:
            for p in range(s.duration):
                teacher_occupied.add((s.week_day, s.start_period + p))
        if s.classroom_id == current_classroom_id:
            for p in range(s.duration):
                room_occupied.add((s.week_day, s.start_period + p))

    available = []
    for day in range(1, 6):
        for start in range(1, 12 - duration + 2):
            teacher_conflict = False
            room_conflict = False
            class_conflict = False

            for p in range(duration):
                period = start + p
                if (day, period) in teacher_occupied:
                    teacher_conflict = True
                if (day, period) in room_occupied:
                    room_conflict = True
                if (day, period) in class_occupied:
                    class_conflict = True

            if not class_conflict:
                available.append({
                    'week_day': day,
                    'start_period': start,
                    'teacher_conflict': teacher_conflict,
                    'room_conflict': room_conflict,
                    'room_type_ok': room_type_ok,
                    'room_capacity_ok': room_capacity_ok,
                    'has_conflict': teacher_conflict or room_conflict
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
        if not (1 <= new_week_day <= 7):
            return jsonify({'success': False, 'message': '星期无效'}), 400
        schedule.week_day = new_week_day

    if new_start_period is not None:
        if not (1 <= new_start_period <= 12):
            return jsonify({'success': False, 'message': '节次无效'}), 400
        schedule.start_period = new_start_period

    if new_classroom_id is not None:
        classroom = Classroom.query.get(new_classroom_id)
        if not classroom:
            return jsonify({'success': False, 'message': '教室不存在'}), 400
        schedule.classroom_id = new_classroom_id

    if new_weeks is not None:
        schedule.weeks = new_weeks

    try:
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

    teacher_slots = {}
    room_slots = {}
    class_slots = {}
    conflicts = []

    for s in schedules:
        for p in range(s.duration):
            period = s.start_period + p

            t_key = (s.teaching_class.teacher_id if s.teaching_class else None, s.week_day, period)
            if t_key in teacher_slots:
                conflicts.append({
                    'type': '教师冲突',
                    'schedule_id_1': teacher_slots[t_key],
                    'schedule_id_2': s.id,
                    'detail': f'教师ID {t_key[0]} 在{format_week_day(t_key[1])}第{period}节有重复排课'
                })
            else:
                teacher_slots[t_key] = s.id

            r_key = (s.classroom_id, s.week_day, period)
            if r_key in room_slots:
                conflicts.append({
                    'type': '教室冲突',
                    'schedule_id_1': room_slots[r_key],
                    'schedule_id_2': s.id,
                    'detail': f'教室ID {r_key[0]} 在{format_week_day(r_key[1])}第{period}节有重复排课'
                })
            else:
                room_slots[r_key] = s.id

            c_key = (s.teaching_class_id, s.week_day, period)
            if c_key in class_slots:
                conflicts.append({
                    'type': '教学班冲突',
                    'schedule_id_1': class_slots[c_key],
                    'schedule_id_2': s.id,
                    'detail': f'教学班ID {c_key[0]} 在{format_week_day(c_key[1])}第{period}节有重复排课'
                })
            else:
                class_slots[c_key] = s.id

    return jsonify({'conflicts': conflicts, 'count': len(conflicts)})


def format_week_day(day):
    map_ = {1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日'}
    return map_.get(day, '--')
