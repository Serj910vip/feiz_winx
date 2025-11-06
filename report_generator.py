# report_generator.py
from typing import Dict, Any
import json

class ReportGenerator:
    def generate_report(self, analysis_result: Dict[str, Any], script_data: Dict[str, Any]) -> Dict[str, Any]:
        """Генерирует финальный отчет"""
        
        report = {
            'summary': self._generate_summary(analysis_result),
            'detailed_analysis': analysis_result,
            'recommendations': self._generate_recommendations(analysis_result),
            'visualization_data': self._prepare_visualization_data(analysis_result, script_data),
            'export_formats': {
                'json': json.dumps(analysis_result, ensure_ascii=False, indent=2),
                'html': self._generate_html_report(analysis_result)
            }
        }
        
        return report
    
    def _generate_summary(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Генерирует сводку отчета"""
        total_scenes = analysis['total_scenes']
        problematic_scenes = len(analysis['problematic_scenes'])
        
        return {
            'final_rating': analysis['final_rating'],
            'total_scenes_analyzed': total_scenes,
            'problematic_scenes_count': problematic_scenes,
            'problematic_percentage': analysis['problematic_percentage'],
            'main_issues': self._get_main_issues(analysis['category_stats'])
        }
    
    def _get_main_issues(self, category_stats: Dict[str, Any]) -> List[str]:
        """Определяет основные проблемы"""
        issues = []
        for category, stats in category_stats.items():
            if stats['count'] > 0:
                issues.append({
                    'category': category,
                    'count': stats['count'],
                    'severity': stats['severity']
                })
        
        return sorted(issues, key=lambda x: x['count'], reverse=True)
    
    def _generate_recommendations(self, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Генерирует рекомендации по исправлению"""
        recommendations = []
        target_rating = '6+'  # Пример целевого рейтинга
        
        current_rating = analysis['final_rating']
        
        if current_rating != target_rating:
            recommendations.append({
                'type': 'rating_reduction',
                'current_rating': current_rating,
                'target_rating': target_rating,
                'actions': self._get_rating_reduction_actions(analysis['category_stats'])
            })
        
        # Рекомендации по конкретным сценам
        for scene in analysis['problematic_scenes']:
            scene_recommendations = self._get_scene_recommendations(scene)
            if scene_recommendations:
                recommendations.extend(scene_recommendations)
        
        return recommendations
    
    def _get_rating_reduction_actions(self, category_stats: Dict[str, Any]) -> List[str]:
        """Возвращает действия для снижения рейтинга"""
        actions = []
        
        for category, stats in category_stats.items():
            if stats['count'] > 0:
                if category == 'profanity':
                    actions.append(f"Удалить всю ненормативную лексику ({stats['count']} случаев)")
                elif category == 'violence':
                    actions.append(f"Смягчить сцены насилия ({stats['count']} сцен)")
                elif category == 'sexual_content':
                    actions.append(f"Убрать откровенные сцены ({stats['count']} сцен)")
        
        return actions
    
    def _get_scene_recommendations(self, scene: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Генерирует рекомендации для конкретной сцены"""
        recommendations = []
        
        for category, data in scene['categories'].items():
            if data['found']:
                recommendations.append({
                    'scene_id': scene['scene_id'],
                    'category': category,
                    'severity': data['severity'],
                    'recommendation': self._get_category_recommendation(category, data),
                    'examples': data['examples'][:2]  # Первые 2 примера
                })
        
        return recommendations
    
    def _get_category_recommendation(self, category: str, data: Dict[str, Any]) -> str:
        """Возвращает рекомендацию для категории"""
        recommendations = {
            'violence': f"Смягчить описание насилия (найдено {data['count']} упоминаний)",
            'profanity': "Заменить ненормативную лексику на цензурные аналоги",
            'drugs_alcohol': f"Убрать или смягчить упоминания ({data['count']} случаев)",
            'sexual_content': "Сделать сцену менее откровенной",
            'fear': f"Снизить уровень напряженности ({data['count']} упоминаний)"
        }
        
        return recommendations.get(category, "Рассмотреть возможность изменения контента")
    
    def _prepare_visualization_data(self, analysis: Dict[str, Any], script_data: Dict[str, Any]) -> Dict[str, Any]:
        """Подготавливает данные для визуализации"""
        timeline_data = []
        
        for scene in script_data['scenes']:
            scene_analysis = next(
                (s for s in analysis['problematic_scenes'] if s['scene_id'] == scene['id']),
                None
            )
            
            timeline_data.append({
                'scene_id': scene['id'],
                'header': scene['header'],
                'is_problematic': scene_analysis is not None,
                'rating_impact': self._get_scene_rating_impact(scene_analysis),
                'categories': scene_analysis['categories'] if scene_analysis else {}
            })
        
        return {
            'timeline': timeline_data,
            'category_stats': analysis['category_stats'],
            'rating_distribution': self._calculate_rating_distribution(timeline_data)
        }
    
    def _get_scene_rating_impact(self, scene_analysis: Dict[str, Any]) -> str:
        """Определяет влияние сцены на рейтинг"""
        if not scene_analysis:
            return 'none'
        
        max_severity = 'Mild'
        for category, data in scene_analysis['categories'].items():
            if data['found']:
                severity = data['severity']
                if severity == 'Severe':
                    return 'high'
                elif severity == 'Moderate':
                    max_severity = 'Moderate'
        
        return 'low' if max_severity == 'Mild' else 'medium'
    
    def _calculate_rating_distribution(self, timeline_data: List[Dict[str, Any]]) -> Dict[str, int]:
        """Рассчитывает распределение сцен по уровням влияния"""
        distribution = {'none': 0, 'low': 0, 'medium': 0, 'high': 0}
        
        for scene in timeline_data:
            distribution[scene['rating_impact']] += 1
        
        return distribution
    
    def _generate_html_report(self, analysis: Dict[str, Any]) -> str:
        """Генерирует HTML отчет (упрощенная версия)"""
        html = f"""
        <html>
        <head>
            <title>Анализ возрастного рейтинга</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .summary {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
                .category {{ margin: 10px 0; padding: 10px; border-left: 4px solid #ccc; }}
                .severity-high {{ border-color: #ff4444; }}
                .severity-medium {{ border-color: #ffaa00; }}
                .severity-low {{ border-color: #44ff44; }}
            </style>
        </head>
        <body>
            <h1>Отчет анализа возрастного рейтинга</h1>
            
            <div class="summary">
                <h2>Сводка</h2>
                <p><strong>Итоговый рейтинг:</strong> {analysis['final_rating']}</p>
                <p><strong>Проанализировано сцен:</strong> {analysis['total_scenes']}</p>
                <p><strong>Проблемных сцен:</strong> {len(analysis['problematic_scenes'])} ({analysis['problematic_percentage']:.1f}%)</p>
            </div>
            
            <h2>Детальный анализ по категориям</h2>
        """
        
        for category, stats in analysis['category_stats'].items():
            if stats['count'] > 0:
                severity_class = f"severity-{stats['severity'].lower()}"
                html += f"""
                <div class="category {severity_class}">
                    <h3>{category.title()} - {stats['severity']}</h3>
                    <p>Найдено в {stats['count']} сценах</p>
                </div>
                """
        
        html += "</body></html>"
        return html