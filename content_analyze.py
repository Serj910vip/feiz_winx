# content_analyzer.py
import re
from typing import Dict, List, Any
from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
import torch
import pymorphy3
from razdel import tokenize

class ContentAnalyzer:
    def __init__(self):
        self.morph = pymorphy3.MorphAnalyzer()
        self._init_dictionaries()
        self._init_models()
    
    def _init_dictionaries(self):
        """Инициализация словарей для быстрого поиска"""
        self.violence_words = {
            'убийство', 'убить', 'мертв', 'труп', 'кровь', 'кровавый',
            'выстрел', 'стрелять', 'оружие', 'нож', 'драка', 'бить',
            'насилие', 'избиение', 'удар', 'рана', 'умирать'
        }
        
        self.profanity_words = {
            # Матерные слова (здесь приведен цензурированный пример)
            'бл**', 'х*й', 'п*зда', 'е**ть', 'м*дак'
        }
        
        self.drug_alcohol_words = {
            'водка', 'пиво', 'вино', 'алкоголь', 'пьяный', 'наркотик',
            'героин', 'кокаин', 'марихуана', 'курение', 'сигарета',
            'алкогольный', 'опьянение', 'запой'
        }
        
        self.sexual_words = {
            'секс', 'сексуальный', 'любовь', 'поцелуй', 'обнимать',
            'голый', 'обнаженный', 'интим', 'постель', 'спать'
        }
        
        self.fear_words = {
            'страх', 'бояться', 'ужас', 'жуткий', 'кошмар',
            'призрак', 'монстр', 'смерть', 'тёмный', 'пугающий'
        }
    
    def _init_models(self):
        """Инициализация NLP моделей"""
        try:
            # Компактная модель для классификации тональности/эмоций
            self.sentiment_classifier = pipeline(
                "text-classification",
                model="cointegrated/rubert-tiny2-sentiment-balanced",
                device=0 if torch.cuda.is_available() else -1
            )
            
            # Модель для NER (распознавание сущностей)
            self.ner_classifier = pipeline(
                "ner",
                model="sberbank-ai/ruBert-large-ner-ontonotes",
                device=0 if torch.cuda.is_available() else -1
            )
            
        except Exception as e:
            print(f"Model loading warning: {e}")
            self.sentiment_classifier = None
            self.ner_classifier = None
    
    def analyze_script(self, script_data: Dict[str, Any]) -> Dict[str, Any]:
        """Основной метод анализа сценария"""
        scenes_with_issues = []
        category_stats = {
            'violence': {'count': 0, 'severity': 'None', 'scenes': []},
            'profanity': {'count': 0, 'severity': 'None', 'scenes': []},
            'drugs_alcohol': {'count': 0, 'severity': 'None', 'scenes': []},
            'sexual_content': {'count': 0, 'severity': 'None', 'scenes': []},
            'fear': {'count': 0, 'severity': 'None', 'scenes': []}
        }
        
        for scene in script_data['scenes']:
            scene_analysis = self._analyze_scene(scene)
            
            if scene_analysis['has_issues']:
                scenes_with_issues.append(scene_analysis)
                
                # Обновляем статистику по категориям
                for category in category_stats.keys():
                    if scene_analysis['categories'].get(category, {}).get('found', False):
                        category_stats[category]['count'] += 1
                        category_stats[category]['scenes'].append({
                            'scene_id': scene['id'],
                            'severity': scene_analysis['categories'][category]['severity'],
                            'examples': scene_analysis['categories'][category]['examples']
                        })
        
        # Определяем итоговый рейтинг
        final_rating = self._determine_rating(category_stats, scenes_with_issues)
        
        return {
            'final_rating': final_rating,
            'category_stats': category_stats,
            'problematic_scenes': scenes_with_issues,
            'total_scenes': len(script_data['scenes']),
            'problematic_percentage': len(scenes_with_issues) / len(script_data['scenes']) * 100
        }
    
    def _analyze_scene(self, scene: Dict[str, Any]) -> Dict[str, Any]:
        """Анализ отдельной сцены"""
        scene_text = " ".join([line['text'] for line in scene['lines']])
        scene_analysis = {
            'scene_id': scene['id'],
            'scene_header': scene['header'],
            'has_issues': False,
            'categories': {}
        }
        
        # Анализ по категориям
        categories = [
            ('violence', self.violence_words),
            ('profanity', self.profanity_words),
            ('drugs_alcohol', self.drug_alcohol_words),
            ('sexual_content', self.sexual_words),
            ('fear', self.fear_words)
        ]
        
        for category_name, word_dict in categories:
            category_result = self._analyze_category(scene_text, category_name, word_dict)
            scene_analysis['categories'][category_name] = category_result
            
            if category_result['found']:
                scene_analysis['has_issues'] = True
        
        return scene_analysis
    
    def _analyze_category(self, text: str, category: str, word_dict: set) -> Dict[str, Any]:
        """Анализ текста на наличие контента определенной категории"""
        # Приводим текст к нижнему регистру
        text_lower = text.lower()
        
        # Токенизация и лемматизация
        tokens = [token.text for token in tokenize(text_lower)]
        lemmas = [self.morph.parse(token)[0].normal_form for token in tokens]
        
        # Поиск ключевых слов
        found_words = []
        for word in word_dict:
            if word in text_lower or word in lemmas:
                found_words.append(word)
        
        # Определение серьезности
        severity = self._determine_severity(category, found_words, text)
        
        return {
            'found': len(found_words) > 0,
            'severity': severity,
            'keywords_found': found_words,
            'examples': self._extract_examples(text, found_words),
            'count': len(found_words)
        }
    
    def _determine_severity(self, category: str, found_words: List[str], context: str) -> str:
        """Определяет степень серьезности нарушения"""
        if not found_words:
            return 'None'
        
        word_count = len(found_words)
        
        # Базовые правила по количеству найденных слов
        if word_count == 0:
            return 'None'
        elif word_count <= 2:
            base_severity = 'Mild'
        elif word_count <= 5:
            base_severity = 'Moderate'
        else:
            base_severity = 'Severe'
        
        # Особые правила для определенных категорий
        if category == 'profanity' and word_count > 0:
            return 'Severe'  # Любая ненормативная лексика - серьезно
        
        # Здесь можно добавить нейросетевую оценку контекста
        if self.sentiment_classifier:
            try:
                sentiment = self.sentiment_classifier(context[:512])[0]
                if sentiment['label'] == 'negative' and sentiment['score'] > 0.8:
                    if base_severity == 'Mild':
                        return 'Moderate'
            except:
                pass
        
        return base_severity
    
    def _extract_examples(self, text: str, keywords: List[str]) -> List[str]:
        """Извлекает примеры предложений с найденными ключевыми словами"""
        examples = []
        sentences = re.split(r'[.!?]', text)
        
        for sentence in sentences:
            if any(keyword in sentence.lower() for keyword in keywords):
                examples.append(sentence.strip())
                if len(examples) >= 3:  # Ограничиваем количество примеров
                    break
        
        return examples
    
    def _determine_rating(self, category_stats: Dict, problematic_scenes: List) -> str:
        """Определяет итоговый возрастной рейтинг"""
        # Проверка ненормативной лексики
        if category_stats['profanity']['count'] > 0:
            return '18+'
        
        # Проверка серьезных нарушений
        severe_categories = []
        for category, stats in category_stats.items():
            if any(scene['severity'] == 'Severe' for scene in stats['scenes']):
                severe_categories.append(category)
        
        if severe_categories:
            if 'violence' in severe_categories or 'sexual_content' in severe_categories:
                return '18+'
            else:
                return '16+'
        
        # Проверка умеренных нарушений
        moderate_categories = []
        for category, stats in category_stats.items():
            if any(scene['severity'] == 'Moderate' for scene in stats['scenes']):
                moderate_categories.append(category)
        
        if moderate_categories:
            return '12+'
        
        # Проверка легких нарушений
        mild_categories = []
        for category, stats in category_stats.items():
            if any(scene['severity'] == 'Mild' for scene in stats['scenes']):
                mild_categories.append(category)
        
        if mild_categories:
            return '6+'
        
        return '0+'