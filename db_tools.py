#数据库文件
import sys
from app import create_app, db
from app.models import Teacher, Classroom, Course, Schedule
from sqlalchemy import func

def create_app_context():
    app = create_app()
    return app.app_context()

def show_statistics():
    print("\n" + "="*50)
    print("数据库统计信息")
    print("="*50)
    
    with create_app_context():
        teachers_count = Teacher.query.count()
        classrooms_count = Classroom.query.count()
        courses_count = Course.query.count()
        schedules_count = Schedule.query.count()
        
        print(f"教师数量: {teachers_count}")
        print(f"教室数量: {classrooms_count}")
        print(f"课程数量: {courses_count}")
        print(f"排课记录: {schedules_count}")
        print("="*50 + "\n")

def show_teachers():
    with create_app_context():
        teachers = Teacher.query.all()
        print("\n教师列表:")
        print("-" * 60)
        for t in teachers:
            print(f"ID: {t.id:3d} | 姓名: {t.name:10s} | 职工号: {t.teacher_id}")
        print("-" * 60)

def show_classrooms():
    with create_app_context():
        classrooms = Classroom.query.all()
        print("\n教室列表:")
        print("-" * 60)
        for c in classrooms:
            print(f"ID: {c.id:3d} | 名称: {c.name:15s} | 类型: {c.room_type:10s} | 容量: {c.capacity}")
        print("-" * 60)

def show_courses():
    with create_app_context():
        courses = Course.query.limit(20).all()
        print("\n课程列表(前20条):")
        print("-" * 80)
        for c in courses:
            teacher = Teacher.query.get(c.teacher_id)
            print(f"ID: {c.id:3d} | 课程: {c.name:20s} | 教师: {teacher.name if teacher else 'N/A':8s} | 学时: {c.hours_per_week}")
        print("-" * 80)

def show_schedules():
    with create_app_context():
        schedules = Schedule.query.limit(20).all()
        print("\n排课记录(前20条):")
        print("-" * 100)
        for s in schedules:
            course = Course.query.get(s.course_id)
            classroom = Classroom.query.get(s.classroom_id)
            day_names = ['周一', '周二', '周三', '周四', '周五']
            print(f"ID: {s.id:3d} | 课程: {course.name if course else 'N/A':15s} | "
                  f"教室: {classroom.name if classroom else 'N/A':10s} | "
                  f"{day_names[s.week_day-1] if 1 <= s.week_day <= 5 else '?'} 第{s.time_slot}节")
        print("-" * 100)

def clear_schedules():
    with create_app_context():
        count = Schedule.query.count()
        Schedule.query.delete()
        db.session.commit()
        print(f"\n已清空 {count} 条排课记录")

def clear_all():
    confirm = input("\n警告: 此操作将清空所有数据! 确认吗? (yes/no): ")
    if confirm.lower() == 'yes':
        with create_app_context():
            Schedule.query.delete()
            Course.query.delete()
            Classroom.query.delete()
            Teacher.query.delete()
            db.session.commit()
            print("已清空所有数据")
    else:
        print("操作已取消")

def interactive_menu():
    while True:
        print("\n" + "="*50)
        print("数据库管理工具")
        print("="*50)
        print("1. 查看统计信息")
        print("2. 查看教师列表")
        print("3. 查看教室列表")
        print("4. 查看课程列表")
        print("5. 查看排课记录")
        print("6. 清空排课记录")
        print("7. 清空所有数据(危险)")
        print("0. 退出")
        print("="*50)
        
        choice = input("请选择操作 (0-7): ").strip()
        
        if choice == '1':
            show_statistics()
        elif choice == '2':
            show_teachers()
        elif choice == '3':
            show_classrooms()
        elif choice == '4':
            show_courses()
        elif choice == '5':
            show_schedules()
        elif choice == '6':
            clear_schedules()
        elif choice == '7':
            clear_all()
        elif choice == '0':
            print("再见!")
            break
        else:
            print("无效选择,请重试")

if __name__ == '__main__':
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == 'stats':
            show_statistics()
        elif command == 'teachers':
            show_teachers()
        elif command == 'classrooms':
            show_classrooms()
        elif command == 'courses':
            show_courses()
        elif command == 'schedules':
            show_schedules()
        elif command == 'clear':
            clear_schedules()
        else:
            print(f"未知命令: {command}")
            print("可用命令: stats, teachers, classrooms, courses, schedules, clear")
    else:
        interactive_menu()
