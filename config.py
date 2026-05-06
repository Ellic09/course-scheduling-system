#配置信息
import os


BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SQLALCHEMY_DATABASE_URI = f'sqlite:///{os.path.join(BASE_DIR, "database", "scheduling.db")}'
SQLALCHEMY_TRACK_MODIFICATIONS = False

SECRET_KEY = 'your-secret-key-here'

ALGORITHM_CONFIG = {
    'population_size': 80,
    'max_generations': 150,
    'crossover_rate': 0.85,
    'mutation_rate': 0.2,
    'elite_size': 15
}

TIME_SLOTS = {
    'days': ['周一', '周二', '周三', '周四', '周五'],
    'periods': [
        (1, '8:00-9:40'),
        (2, '10:00-11:40'),
        (3, '14:00-15:40'),
        (4, '16:00-17:40'),
        (5, '19:00-20:40')
    ]
}
