from typing import List, Dict
from app.models import Schedule
from app import db

class ConflictDetector:

    @staticmethod
    def check_all_conflicts():
        classroom_conflicts = []
        teacher_conflicts = []
        class_conflicts = []
        
        schedules = Schedule.query.all()
        
        for i, s1 in enumerate(schedules):
            for j, s2 in enumerate(schedules):
                if i >= j:
                    continue
                
                if (s1.week_day == s2.week_day and 
                    s1.time_slot == s2.time_slot):
                    
                    if s1.classroom_id == s2.classroom_id:
                        classroom_conflicts.append({
                            'type': '教室冲突',
                            'schedule1': s1.to_dict(),
                            'schedule2': s2.to_dict(),
                            'message': f"教室 {s1.classroom.name} 在星期{s1.week_day} 第{s1.time_slot}节有冲突"
                        })
                    
                    if s1.teacher_id == s2.teacher_id:
                        teacher_conflicts.append({
                            'type': '教师冲突',
                            'schedule1': s1.to_dict(),
                            'schedule2': s2.to_dict(),
                            'message': f"教师 {s1.teacher.name} 在星期{s1.week_day} 第{s1.time_slot}节有冲突"
                        })
                    
                    if s1.class_id == s2.class_id:
                        class_conflicts.append({
                            'type': '班级冲突',
                            'schedule1': s1.to_dict(),
                            'schedule2': s2.to_dict(),
                            'message': f"班级 {s1.class_obj.name} 在星期{s1.week_day} 第{s1.time_slot}节有冲突"
                        })
        
        return {
            'classroom_conflicts': classroom_conflicts,
            'teacher_conflicts': teacher_conflicts,
            'class_conflicts': class_conflicts
        }
    
    @staticmethod
    def check_single_schedule(schedule_data: Dict, exclude_id=None):
        conflicts = []
        
        query = Schedule.query.filter(
            Schedule.week_day == schedule_data['week_day'],
            Schedule.time_slot == schedule_data['time_slot']
        )
        
        if exclude_id:
            query = query.filter(Schedule.id != exclude_id)
        
        existing_schedules = query.all()
        
        for existing in existing_schedules:
            if existing.classroom_id == schedule_data.get('classroom_id'):
                conflicts.append({
                    'type': '教室冲突',
                    'existing_schedule': existing.to_dict(),
                    'message': f"教室已被 {existing.course.name} 占用"
                })
            
            if existing.teacher_id == schedule_data.get('teacher_id'):
                conflicts.append({
                    'type': '教师冲突',
                    'existing_schedule': existing.to_dict(),
                    'message': f"教师在此时段已有 {existing.course.name} 课程"
                })
            
            if existing.class_id == schedule_data.get('class_id'):
                conflicts.append({
                    'type': '班级冲突',
                    'existing_schedule': existing.to_dict(),
                    'message': f"班级在此时段已有 {existing.course.name} 课程"
                })
        
        return conflicts
    
    @staticmethod
    def get_available_slots(course_id: int):
        from app.models import Course
        
        course = Course.query.get(course_id)
        if not course:
            return []
        
        available_slots = []
        
        for week_day in range(1, 6):
            for time_slot in range(1, 6):
                conflicts = ConflictDetector.check_single_schedule({
                    'teacher_id': course.teacher_id,
                    'class_id': course.class_id,
                    'classroom_id': None,
                    'week_day': week_day,
                    'time_slot': time_slot
                })
                
                if not conflicts:
                    available_slots.append({
                        'week_day': week_day,
                        'time_slot': time_slot
                    })
        
        return available_slots
    
    @staticmethod
    def get_available_classrooms(week_day: int, time_slot: int, min_capacity: int = 0):
        from app.models import Classroom
        
        occupied_classroom_ids = [s.classroom_id for s in Schedule.query.filter_by(
            week_day=week_day,
            time_slot=time_slot
        ).all()]
        
        available_classrooms = Classroom.query.filter(
            Classroom.status == True,
            Classroom.capacity >= min_capacity,
            ~Classroom.id.in_(occupied_classroom_ids)
        ).all()
        
        return [c.to_dict() for c in available_classrooms]


def validate_schedule(schedule_id: int):
    schedule = Schedule.query.get(schedule_id)
    if not schedule:
        return {'valid': False, 'message': '排课记录不存在'}
    
    conflicts = ConflictDetector.check_single_schedule(
        {
            'teacher_id': schedule.teacher_id,
            'class_id': schedule.class_id,
            'classroom_id': schedule.classroom_id,
            'week_day': schedule.week_day,
            'time_slot': schedule.time_slot
        },
        exclude_id=schedule_id
    )
    
    if conflicts:
        return {
            'valid': False,
            'conflicts': conflicts,
            'message': '存在冲突'
        }
    
    return {'valid': True, 'message': '验证通过'}
