
class SchedulerManager:

    ALGORITHMS = {
        'hybrid': {
            'name': '多算法融合',
            'description': '贪心初始解 -> 遗传优化 -> 局部搜索 -> 冲突修复 -> 软约束优化',
            'params': {}
        }
    }

    @staticmethod
    def get_available_algorithms():
        return [
            {
                'id': key,
                'name': algo['name'],
                'description': algo['description']
            }
            for key, algo in SchedulerManager.ALGORITHMS.items()
        ]

    @staticmethod
    def schedule_with_algorithm(algorithm_id, courses, classrooms, **kwargs):
        if algorithm_id not in SchedulerManager.ALGORITHMS:
            return {
                'success': False,
                'message': f'未知算法: {algorithm_id}'
            }

        algo_info = SchedulerManager.ALGORITHMS[algorithm_id]

        if algorithm_id == 'hybrid':
            try:
                from app.algorithm.hybrid_scheduler import HybridScheduler
                scheduler = HybridScheduler(courses, classrooms)
                schedule_count, conflicts, execution_time = scheduler.schedule()
                return {
                    'success': True,
                    'schedule_count': schedule_count,
                    'conflicts': conflicts,
                    'execution_time': execution_time,
                    'algorithm': algo_info['name']
                }
            except Exception as e:
                import traceback
                traceback.print_exc()
                return {
                    'success': False,
                    'message': f'融合算法执行失败: {str(e)}'
                }
        
        return {
            'success': False,
            'message': f'未知算法: {algorithm_id}'
        }

    @staticmethod
    def compare_algorithms(courses, classrooms):
        results = []

        for algo_id in SchedulerManager.ALGORITHMS:
            result = SchedulerManager.schedule_with_algorithm(
                algo_id, courses, classrooms
            )

            results.append({
                'algorithm_id': algo_id,
                'algorithm_name': SchedulerManager.ALGORITHMS[algo_id]['name'],
                'success': result.get('success', False),
                'schedule_count': result.get('schedule_count', 0),
                'conflicts': result.get('conflicts', 0),
                'execution_time': result.get('execution_time', 0),
                'message': result.get('message', '')
            })

        return results

    @staticmethod
    def auto_select_best(courses, classrooms):
        greedy_result = SchedulerManager.schedule_with_algorithm(
            'greedy', courses, classrooms
        )

        if greedy_result['success'] and greedy_result['conflicts'] == 0:
            return greedy_result

        ortools_result = SchedulerManager.schedule_with_algorithm(
            'ortools', courses, classrooms
        )

        return ortools_result
