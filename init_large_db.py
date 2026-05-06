from app import create_app, db
from app.models.models import Student, Teacher, Course, TeachingClass, Enrollment, Classroom
import random
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


def create_seed_data():
    app = create_app()

    with app.app_context():
        db.drop_all()
        db.create_all()

        print("开始创建新模型测试数据...")
        random.seed(42)

        # =====================
        # 1. 教师
        # =====================
        teacher_plan = {
            '软件学院': 18,
            '数学学院': 8,
            '外语学院': 6,
            '马克思主义学院': 6,
            '体育教学部': 3,
            '公共教学部': 4
        }

        title_pool = ['教授', '副教授', '讲师', '讲师', '助教']
        teachers = []

        teacher_index = 1
        for department, count in teacher_plan.items():
            for _ in range(count):
                teacher = Teacher(
                    teacher_id=f'T{2027000 + teacher_index}',
                    name=f'{department[:2]}教师{teacher_index:03d}',
                    department=department,
                    title=random.choice(title_pool),
                    phone=f'138{random.randint(10000000, 99999999)}',
                    email=f'teacher{teacher_index}@university.edu',
                    status='在职'
                )
                db.session.add(teacher)
                teachers.append(teacher)
                teacher_index += 1

        db.session.commit()
        print(f"教师数量：{len(teachers)}")

        # =====================
        # 2. 学生
        # =====================
        student_groups = [
            ('2024', '英软', 38),
            ('2024', '日软', 38),
            ('2024', '精英', 35),
            ('2024', '普通1', 40),
            ('2024', '普通2', 40),

            ('2023', '英软', 38),
            ('2023', '日软', 38),
            ('2023', '精英', 35),
            ('2023', '普通1', 40),
            ('2023', '普通2', 40),

            ('2022', '英软', 38),
            ('2022', '日软', 38),
            ('2022', '精英', 35),
            ('2022', '普通1', 40),
            ('2022', '普通2', 40),

            ('2021', '英软', 38),
            ('2021', '日软', 38),
            ('2021', '精英', 35),
            ('2021', '普通1', 40),
            ('2021', '普通2', 40),
        ]

        students = []
        student_buckets = {}
        student_index = 1

        for grade, group_name, count in student_groups:
            bucket_key = f'{grade}-{group_name}'
            student_buckets[bucket_key] = []

            for _ in range(count):
                student = Student(
                    student_id=f'S{202700000 + student_index}',
                    name=f'学生{student_index:04d}',
                    gender=random.choice(['男', '女']),
                    grade=grade,
                    major='软件工程',
                    status='在读'
                )
                db.session.add(student)
                students.append(student)
                student_buckets[bucket_key].append(student)
                student_index += 1

        db.session.commit()
        print(f"学生数量：{len(students)}")

        # =====================
        # 3. 课程
        # 按国内高校软件工程常见课程学分/学时近似配置
        # =====================
        course_specs = [
            # code, name, credit, weekly_hours, total_hours, course_type, is_elective, room_type, session_count, session_pattern, week_type, start_week, end_week
            ('C001', '程序设计基础', 4.0, 4, 64, '必修', False, '机房', 2, '2,2', '全周', 1, 5),
            ('C002', '面向对象程序设计', 3.5, 3, 56, '必修', False, '机房', 2, '2,1', '全周', 1, 5),
            ('C003', '数据结构', 4.0, 4, 64, '必修', False, '普通教室', 2, '2,2', '全周', 1, 5),
            ('C004', '数据库原理', 3.0, 3, 48, '必修', False, '机房', 2, '2,1', '全周', 1, 5),
            ('C005', '操作系统', 3.5, 3, 56, '必修', False, '普通教室', 2, '2,1', '全周', 1, 5),
            ('C006', '计算机网络', 3.5, 3, 56, '必修', False, '普通教室', 2, '2,1', '全周', 1, 5),
            ('C007', '软件工程', 3.0, 3, 48, '必修', False, '普通教室', 2, '2,1', '全周', 1, 5),

            # 调整：改成 3 节连续、从第 2 周开始，更像机房实践课
            ('C008', '软件测试', 2.0, 3, 32, '限选', False, '机房', 1, '3', '部分周', 2, 5),

            # 调整：改成 4 节连续、从第 2 周开始，更像整块上机实践课
            ('C009', 'Web开发技术', 2.0, 4, 32, '限选', False, '机房', 1, '4', '部分周', 2, 5),

            ('C010', '高等数学', 4.0, 4, 64, '必修', False, '普通教室', 2, '2,2', '全周', 1, 5),
            ('C011', '线性代数', 3.0, 3, 48, '必修', False, '普通教室', 2, '2,1', '全周', 1, 5),
            ('C012', '概率论与数理统计', 3.0, 3, 48, '必修', False, '普通教室', 2, '2,1', '全周', 1, 5),
            ('C013', '离散数学', 4.0, 4, 64, '必修', False, '普通教室', 2, '2,2', '全周', 1, 5),

            ('C014', '大学英语', 2.0, 2, 32, '必修', False, '普通教室', 1, '2', '全周', 1, 5),
            ('C015', '英语口语', 1.0, 1, 16, '限选', False, '普通教室', 1, '1', '单周', 1, 5),
            ('C016', '日语口语', 1.0, 1, 16, '限选', False, '普通教室', 1, '1', '双周', 1, 5),

            # 调整：体育改成一次 2 节，更像真实高校体育课
            ('C017', '体育', 1.0, 2, 16, '必修', False, '体育场馆', 1, '2', '全周', 1, 5),

            ('C018', '思想道德与法治', 2.0, 2, 32, '必修', False, '普通教室', 1, '2', '全周', 1, 5),
            ('C019', '中国近现代史纲要', 2.0, 2, 32, '必修', False, '普通教室', 1, '2', '全周', 1, 5),
            ('C020', '马克思主义基本原理', 3.0, 3, 48, '必修', False, '普通教室', 2, '2,1', '全周', 1, 5),
            ('C021', '毛泽东思想和中国特色社会主义理论体系概论', 3.0, 3, 48, '必修', False, '普通教室', 2, '2,1',
             '部分周', 1, 3),
            ('C022', '习近平新时代中国特色社会主义思想概论', 3.0, 3, 48, '必修', False, '普通教室', 2, '2,1', '部分周',
             4, 5),
            ('C023', '形势与政策', 1.0, 1, 16, '必修', False, '普通教室', 1, '1', '双周', 1, 5),

            ('C024', '中国文化概论', 2.0, 2, 32, '选修', True, '普通教室', 1, '2', '全周', 1, 5),
            ('C025', '茶文化', 2.0, 2, 32, '选修', True, '普通教室', 1, '2', '部分周', 1, 3),
            ('C026', '象棋艺术', 2.0, 2, 32, '选修', True, '普通教室', 1, '2', '部分周', 4, 5),

            # 调整：改成第 3 周开始、一次 3 节，更像讲座/讨论/workshop 型课程
            ('C027', '创新创业基础', 2.0, 3, 32, '选修', True, '普通教室', 1, '3', '部分周', 3, 5),

            ('C028', '大学生心理健康', 2.0, 2, 32, '选修', True, '普通教室', 1, '2', '部分周', 1, 3),
            ('C029', '艺术鉴赏', 2.0, 2, 32, '选修', True, '普通教室', 1, '2', '双周', 1, 5),
        ]

        courses = {}
        for item in course_specs:
            code, name, credit, weekly_hours, total_hours, course_type, is_elective, room_type_required, session_count, session_pattern, week_type, start_week, end_week = item

            course = Course(
                course_code=code,
                name=name,
                credit=credit,
                hours_per_week=weekly_hours,
                total_hours=total_hours,
                course_type=course_type,
                is_elective=is_elective,
                room_type_required=room_type_required,
                session_count=session_count,
                session_pattern=session_pattern,
                week_type=week_type,
                start_week=start_week,
                end_week=end_week
            )
            db.session.add(course)
            db.session.flush()
            courses[code] = course

        db.session.commit()
        print(f"课程数量：{len(courses)}")

        # =====================
        # 4. 教室
        # =====================
        classroom_templates = [
            ('R101', '教101', '教学楼A', 40, '普通教室', '黑板、投影', '可用'),
            ('R102', '教102', '教学楼A', 40, '普通教室', '黑板、投影', '可用'),
            ('R201', '教201', '教学楼A', 50, '普通教室', '多媒体', '可用'),
            ('R202', '教202', '教学楼A', 50, '普通教室', '多媒体', '可用'),
            ('R301', '教301', '教学楼A', 60, '普通教室', '多媒体', '可用'),
            ('R302', '教302', '教学楼A', 60, '普通教室', '多媒体', '可用'),
            ('LAB101', '机房101', '实验楼C', 50, '机房', '计算机', '可用'),
            ('LAB102', '机房102', '实验楼C', 50, '机房', '计算机', '可用'),
            ('LAB201', '机房201', '实验楼C', 60, '机房', '计算机', '可用'),
            ('GYM01', '体育场馆1', '体育馆', 120, '体育场馆', '体育器材', '可用'),
        ]

        classrooms = []
        for room_code, name, building, capacity, room_type, equipment, status in classroom_templates:
            classroom = Classroom(
                room_code=room_code,
                name=name,
                building=building,
                capacity=capacity,
                room_type=room_type,
                equipment=equipment,
                status=status
            )
            db.session.add(classroom)
            classrooms.append(classroom)

        db.session.commit()
        print(f"教室数量：{len(classrooms)}")

        # =====================
        # 5. 教学班
        # =====================
        software_teachers = [t for t in teachers if t.department == '软件学院']
        math_teachers = [t for t in teachers if t.department == '数学学院']
        foreign_teachers = [t for t in teachers if t.department == '外语学院']
        politics_teachers = [t for t in teachers if t.department == '马克思主义学院']
        pe_teachers = [t for t in teachers if t.department == '体育教学部']
        public_teachers = [t for t in teachers if t.department == '公共教学部']

        def choose_teacher(course_name):
            if course_name in ['大学英语', '英语口语', '日语口语']:
                return random.choice(foreign_teachers)
            if course_name in ['高等数学', '线性代数', '概率论与数理统计', '离散数学']:
                return random.choice(math_teachers)
            if course_name == '体育':
                return random.choice(pe_teachers)
            if course_name in ['思想道德与法治', '中国近现代史纲要', '马克思主义基本原理',
                               '毛泽东思想和中国特色社会主义理论体系概论',
                               '习近平新时代中国特色社会主义思想概论', '形势与政策']:
                return random.choice(politics_teachers)
            if course_name in ['中国文化概论', '茶文化', '象棋艺术', '创新创业基础',
                               '大学生心理健康', '艺术鉴赏']:
                return random.choice(public_teachers)
            return random.choice(software_teachers)

        teaching_classes = []
        teaching_class_buckets = {}
        tc_index = 1

        grade_plans = {
            '2024': ['C001', 'C010', 'C013', 'C014', 'C017', 'C018', 'C023'],
            '2023': ['C002', 'C003', 'C004', 'C011', 'C012', 'C014', 'C019', 'C017'],
            '2022': ['C005', 'C006', 'C007', 'C008', 'C009', 'C020'],
            '2021': ['C007', 'C021', 'C022']
        }

        elective_choices = ['C024', 'C025', 'C026', 'C027', 'C028', 'C029']

        for grade, group_name, student_count in student_groups:
            bucket_key = f'{grade}-{group_name}'
            teaching_class_buckets[bucket_key] = []

            plan_codes = list(grade_plans[grade])

            if group_name == '英软':
                plan_codes.append('C015')
            elif group_name == '日软':
                plan_codes.append('C016')

            plan_codes.append(random.choice(elective_choices))

            if group_name == '精英':
                if grade == '2024':
                    plan_codes.extend(['C002', 'C011'])
                elif grade == '2023':
                    plan_codes.extend(['C005'])
                elif grade == '2022':
                    plan_codes.extend(['C004'])
                elif grade == '2021':
                    plan_codes.extend(['C027'])

            for code in plan_codes:
                course = courses[code]
                teacher = choose_teacher(course.name)

                tc = TeachingClass(
                    teaching_class_code=f'TC{tc_index:04d}',
                    course_id=course.id,
                    teacher_id=teacher.id,
                    actual_size=student_count,
                    teaching_mode='选修' if course.is_elective else '正常',
                    status='开课'
                )
                db.session.add(tc)
                db.session.flush()

                teaching_classes.append(tc)
                teaching_class_buckets[bucket_key].append(tc)
                tc_index += 1

        db.session.commit()
        print(f"教学班数量：{len(teaching_classes)}")

        # =====================
        # 6. 选课关系
        # =====================
        enrollments = []
        for bucket_key, tc_list in teaching_class_buckets.items():
            stu_list = student_buckets[bucket_key]

            for stu in stu_list:
                for tc in tc_list:
                    selection_type = '选修' if tc.course.is_elective else '必修'
                    enrollment = Enrollment(
                        student_id=stu.id,
                        teaching_class_id=tc.id,
                        selection_type=selection_type,
                        status='已选'
                    )
                    db.session.add(enrollment)
                    enrollments.append(enrollment)

        db.session.commit()
        print(f"选课关系数量：{len(enrollments)}")

        print("基础数据创建完成！")
        print(f"教师：{len(teachers)}")
        print(f"学生：{len(students)}")
        print(f"课程：{len(courses)}")
        print(f"教学班：{len(teaching_classes)}")
        print(f"选课关系：{len(enrollments)}")
        print(f"教室：{len(classrooms)}")


if __name__ == '__main__':
    create_seed_data()
