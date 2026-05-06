from app import db


class Student(db.Model):
    __tablename__ = 'students'
    __table_args__ = {'comment': '学生表'}

    id = db.Column(db.Integer, primary_key=True, comment='主键')
    student_id = db.Column(db.String(20), unique=True, nullable=False, comment='学号')
    name = db.Column(db.String(50), nullable=False, comment='学生姓名')
    gender = db.Column(db.String(10), comment='性别')
    grade = db.Column(db.String(10), comment='年级')
    major = db.Column(db.String(50), comment='专业')
    status = db.Column(db.String(20), default='在读', comment='学籍状态')

    enrollments = db.relationship(
        'Enrollment',
        back_populates='student',
        cascade='all, delete-orphan'
    )

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'name': self.name,
            'gender': self.gender,
            'grade': self.grade,
            'major': self.major,
            'status': self.status
        }


class Teacher(db.Model):
    __tablename__ = 'teachers'
    __table_args__ = {'comment': '教师表'}

    id = db.Column(db.Integer, primary_key=True, comment='主键')
    teacher_id = db.Column(db.String(20), unique=True, nullable=False, comment='教师工号')
    name = db.Column(db.String(50), nullable=False, comment='教师姓名')
    department = db.Column(db.String(50), comment='所属院系或部门')
    title = db.Column(db.String(20), comment='职称')
    phone = db.Column(db.String(20), comment='联系电话')
    email = db.Column(db.String(100), comment='电子邮箱')
    status = db.Column(db.String(20), default='在职', comment='教师状态')

    teaching_classes = db.relationship(
        'TeachingClass',
        back_populates='teacher',
        cascade='all, delete-orphan'
    )

    def to_dict(self):
        return {
            'id': self.id,
            'teacher_id': self.teacher_id,
            'name': self.name,
            'department': self.department,
            'title': self.title,
            'phone': self.phone,
            'email': self.email,
            'status': self.status
        }


class Course(db.Model):
    __tablename__ = 'courses'
    __table_args__ = {'comment': '课程表'}

    id = db.Column(db.Integer, primary_key=True, comment='主键')
    course_code = db.Column(db.String(20), unique=True, nullable=False, comment='课程编号')
    name = db.Column(db.String(100), nullable=False, comment='课程名称')
    credit = db.Column(db.Float, nullable=False, default=1.0, comment='学分')
    hours_per_week = db.Column(db.Integer, nullable=False, default=2, comment='周学时')
    total_hours = db.Column(db.Integer, default=32, comment='总学时')
    course_type = db.Column(db.String(20), default='必修', comment='课程类型')
    is_elective = db.Column(db.Boolean, default=False, comment='是否为选修课')
    room_type_required = db.Column(db.String(30), default='普通教室', comment='所需教室类型')

    # 默认排课模板
    session_count = db.Column(db.Integer, default=1, comment='一周上课次数')
    session_pattern = db.Column(db.String(20), default='2', comment='每次连续节数模式')
    week_type = db.Column(db.String(20), default='全周', comment='默认周次类型')
    start_week = db.Column(db.Integer, default=1, comment='默认起始周')
    end_week = db.Column(db.Integer, default=5, comment='默认结束周')

    teaching_classes = db.relationship(
        'TeachingClass',
        back_populates='course',
        cascade='all, delete-orphan'
    )

    def to_dict(self):
        return {
            'id': self.id,
            'course_code': self.course_code,
            'name': self.name,
            'credit': self.credit,
            'hours_per_week': self.hours_per_week,
            'total_hours': self.total_hours,
            'course_type': self.course_type,
            'is_elective': self.is_elective,
            'room_type_required': self.room_type_required,
            'session_count': self.session_count,
            'session_pattern': self.session_pattern,
            'week_type': self.week_type,
            'start_week': self.start_week,
            'end_week': self.end_week
        }


class TeachingClass(db.Model):
    __tablename__ = 'teaching_classes'
    __table_args__ = {'comment': '教学班表'}

    id = db.Column(db.Integer, primary_key=True, comment='主键')
    teaching_class_code = db.Column(db.String(30), unique=True, nullable=False, comment='教学班编号')
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False, comment='所属课程ID')
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False, comment='任课教师ID')
    actual_size = db.Column(db.Integer, default=0, comment='实际选课人数')
    teaching_mode = db.Column(db.String(20), default='正常', comment='教学班类型')
    status = db.Column(db.String(20), default='开课', comment='开课状态')

    course = db.relationship('Course', back_populates='teaching_classes')
    teacher = db.relationship('Teacher', back_populates='teaching_classes')

    enrollments = db.relationship(
        'Enrollment',
        back_populates='teaching_class',
        cascade='all, delete-orphan'
    )

    schedules = db.relationship(
        'Schedule',
        back_populates='teaching_class',
        cascade='all, delete-orphan'
    )

    def to_dict(self):
        return {
            'id': self.id,
            'teaching_class_code': self.teaching_class_code,
            'course_id': self.course_id,
            'teacher_id': self.teacher_id,
            'actual_size': self.actual_size,
            'teaching_mode': self.teaching_mode,
            'status': self.status,
            'course_name': self.course.name if self.course else None,
            'teacher_name': self.teacher.name if self.teacher else None
        }


class Enrollment(db.Model):
    __tablename__ = 'enrollments'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'teaching_class_id', name='uq_student_teaching_class'),
        {'comment': '学生与教学班选课关系表'}
    )

    id = db.Column(db.Integer, primary_key=True, comment='主键')
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, comment='学生ID')
    teaching_class_id = db.Column(db.Integer, db.ForeignKey('teaching_classes.id'), nullable=False, comment='教学班ID')
    selection_type = db.Column(db.String(20), default='必修', comment='选课类型')
    status = db.Column(db.String(20), default='已选', comment='选课状态')

    student = db.relationship('Student', back_populates='enrollments')
    teaching_class = db.relationship('TeachingClass', back_populates='enrollments')

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'teaching_class_id': self.teaching_class_id,
            'selection_type': self.selection_type,
            'status': self.status
        }


class Classroom(db.Model):
    __tablename__ = 'classrooms'
    __table_args__ = {'comment': '教室表'}

    id = db.Column(db.Integer, primary_key=True, comment='主键')
    room_code = db.Column(db.String(20), unique=True, nullable=False, comment='教室编号')
    name = db.Column(db.String(50), nullable=False, comment='教室名称')
    building = db.Column(db.String(50), comment='所属楼栋')
    capacity = db.Column(db.Integer, nullable=False, comment='教室容量')
    room_type = db.Column(db.String(20), default='普通教室', comment='教室类型')
    equipment = db.Column(db.String(200), comment='设备信息')
    status = db.Column(db.String(20), default='可用', comment='教室状态')

    schedules = db.relationship(
        'Schedule',
        back_populates='classroom',
        cascade='all, delete-orphan'
    )

    def to_dict(self):
        return {
            'id': self.id,
            'room_code': self.room_code,
            'name': self.name,
            'building': self.building,
            'capacity': self.capacity,
            'room_type': self.room_type,
            'equipment': self.equipment,
            'status': self.status
        }


class Schedule(db.Model):
    __tablename__ = 'schedules'
    __table_args__ = {'comment': '排课结果表'}

    id = db.Column(db.Integer, primary_key=True, comment='主键')
    teaching_class_id = db.Column(db.Integer, db.ForeignKey('teaching_classes.id'), nullable=False, comment='教学班ID')
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False, comment='教室ID')
    week_day = db.Column(db.Integer, nullable=False, comment='星期几')
    start_period = db.Column(db.Integer, nullable=False, comment='开始节次')
    duration = db.Column(db.Integer, nullable=False, default=1, comment='连续节数')
    weeks = db.Column(db.String(100), default='1-5', comment='实际上课周次')

    teaching_class = db.relationship('TeachingClass', back_populates='schedules')
    classroom = db.relationship('Classroom', back_populates='schedules')

    def to_dict(self):
        return {
            'id': self.id,
            'teaching_class_id': self.teaching_class_id,
            'classroom_id': self.classroom_id,
            'week_day': self.week_day,
            'start_period': self.start_period,
            'duration': self.duration,
            'weeks': self.weeks,
            'course_id': self.teaching_class.course_id if self.teaching_class else None,
            'teacher_id': self.teaching_class.teacher_id if self.teaching_class else None,
            'course_name': self.teaching_class.course.name if self.teaching_class and self.teaching_class.course else None,
            'teacher_name': self.teaching_class.teacher.name if self.teaching_class and self.teaching_class.teacher else None,
            'classroom_name': self.classroom.name if self.classroom else None
        }
