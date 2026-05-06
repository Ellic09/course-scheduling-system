import unittest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app, db
from app.models import Teacher, Classroom, Class, Course, Schedule
from app.algorithm.conflict_detector import ConflictDetector


class BaseTestCase(unittest.TestCase):
    
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.client = self.app.test_client()
        
        with self.app.app_context():
            db.create_all()
    
    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()


class TeacherModelTestCase(BaseTestCase):
    
    def test_create_teacher(self):
        with self.app.app_context():
            teacher = Teacher(
                name='测试教师',
                teacher_id='T999',
                department='计算机学院',
                title='教授'
            )
            db.session.add(teacher)
            db.session.commit()
            
            self.assertIsNotNone(teacher.id)
            self.assertEqual(teacher.name, '测试教师')
    
    def test_teacher_to_dict(self):
        with self.app_app_context():
            teacher = Teacher(
                name='测试教师',
                teacher_id='T999',
                department='计算机学院'
            )
            db.session.add(teacher)
            db.session.commit()
            
            teacher_dict = teacher.to_dict()
            self.assertIn('name', teacher_dict)
            self.assertEqual(teacher_dict['name'], '测试教师')


class ClassroomModelTestCase(BaseTestCase):
    
    def test_create_classroom(self):
        with self.app.app_context():
            classroom = Classroom(
                name='测试教室',
                building='测试楼',
                capacity=60,
                room_type='多媒体教室'
            )
            db.session.add(classroom)
            db.session.commit()
            
            self.assertIsNotNone(classroom.id)
            self.assertEqual(classroom.name, '测试教室')


class CourseModelTestCase(BaseTestCase):
    
    def test_create_course(self):
        with self.app.app_context():
            teacher = Teacher(name='张老师', teacher_id='T001')
            class_obj = Class(name='测试班', class_id='C001')
            db.session.add_all([teacher, class_obj])
            db.session.commit()
            
            course = Course(
                name='测试课程',
                course_code='CS999',
                credit=2.0,
                hours_per_week=2,
                teacher_id=teacher.id,
                class_id=class_obj.id
            )
            db.session.add(course)
            db.session.commit()
            
            self.assertIsNotNone(course.id)
            self.assertEqual(course.status, '未排课')


class ConflictDetectorTestCase(BaseTestCase):
    
    def test_conflict_detection(self):
        with self.app.app_context():
            teacher = Teacher(name='张老师', teacher_id='T001')
            class_obj = Class(name='测试班', class_id='C001')
            classroom = Classroom(name='A101', building='教学楼A', capacity=60)
            course = Course(name='测试课程', course_code='CS001', 
                          teacher_id=1, class_id=1)
            
            db.session.add_all([teacher, class_obj, classroom, course])
            db.session.commit()
            
            schedule1 = Schedule(
                course_id=1, classroom_id=1, teacher_id=1, class_id=1,
                week_day=1, time_slot=1
            )
            schedule2 = Schedule(
                course_id=1, classroom_id=1, teacher_id=1, class_id=1,
                week_day=1, time_slot=1
            )
            
            db.session.add_all([schedule1, schedule2])
            db.session.commit()
            
            conflicts = ConflictDetector.check_all_conflicts()
            self.assertGreater(len(conflicts), 0)


class APITestCase(BaseTestCase):
    
    def test_get_teachers(self):
        response = self.client.get('/api/teachers')
        self.assertEqual(response.status_code, 200)
    
    def test_add_teacher(self):
        data = {
            'name': '测试教师',
            'teacher_id': 'T999',
            'department': '计算机学院'
        }
        response = self.client.post('/api/teachers', 
                                   json=data,
                                   content_type='application/json')
        self.assertEqual(response.status_code, 200)
        
        with self.app.app_context():
            teacher = Teacher.query.filter_by(teacher_id='T999').first()
            self.assertIsNotNone(teacher)


if __name__ == '__main__':
    unittest.main(verbosity=2)
