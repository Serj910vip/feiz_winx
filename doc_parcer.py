# document_parser.py
import pdfplumber
from docx import Document
import re
from typing import Dict, List, Any
import chardet

class ScriptParser:
    def __init__(self):
        self.scene_pattern = re.compile(r'^(ИНТ\.|ЭКСТ\.|INT\.|EXT\.)', re.IGNORECASE)
        self.character_pattern = re.compile(r'^\s*[A-ZА-ЯЁ\s]+\s*$')
    
    def parse_document(self, file_path: str) -> Dict[str, Any]:
        """Парсит документ и возвращает структурированные данные"""
        if file_path.endswith('.pdf'):
            return self._parse_pdf(file_path)
        elif file_path.endswith('.docx'):
            return self._parse_docx(file_path)
        else:
            raise ValueError("Unsupported file format")
    
    def _parse_pdf(self, file_path: str) -> Dict[str, Any]:
        """Парсинг PDF файла"""
        script_data = {
            'metadata': {},
            'scenes': [],
            'total_pages': 0
        }
        
        with pdfplumber.open(file_path) as pdf:
            script_data['total_pages'] = len(pdf.pages)
            full_text = ""
            
            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    full_text += f"\n--- Page {page_num + 1} ---\n{text}"
            
            script_data['raw_text'] = full_text
            script_data['scenes'] = self._extract_scenes(full_text)
        
        return script_data
    
    def _parse_docx(self, file_path: str) -> Dict[str, Any]:
        """Парсинг DOCX файла"""
        doc = Document(file_path)
        script_data = {
            'metadata': {},
            'scenes': [],
            'total_pages': len(doc.paragraphs) // 50  # Примерная оценка
        }
        
        full_text = ""
        for para in doc.paragraphs:
            full_text += para.text + "\n"
        
        script_data['raw_text'] = full_text
        script_data['scenes'] = self._extract_scenes(full_text)
        
        return script_data
    
    def _extract_scenes(self, text: str) -> List[Dict[str, Any]]:
        """Извлекает сцены из текста"""
        lines = text.split('\n')
        scenes = []
        current_scene = None
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # Проверка на начало сцены
            if self.scene_pattern.match(line):
                if current_scene:
                    scenes.append(current_scene)
                
                current_scene = {
                    'id': len(scenes) + 1,
                    'header': line,
                    'lines': [],
                    'start_line': i,
                    'type': 'INT.' if 'ИНТ' in line or 'INT' in line else 'EXT.'
                }
            elif current_scene and line:
                # Анализ строк внутри сцены
                line_data = self._analyze_line(line, i)
                current_scene['lines'].append(line_data)
        
        if current_scene:
            scenes.append(current_scene)
        
        return scenes
    
    def _analyze_line(self, line: str, line_num: int) -> Dict[str, Any]:
        """Анализирует тип строки (персонаж, реплика, ремарка)"""
        line_data = {
            'text': line,
            'line_number': line_num,
            'type': 'action'
        }
        
        # Проверка на имя персонажа
        if self.character_pattern.match(line) and len(line) < 50:
            line_data['type'] = 'character'
        
        # Проверка на ремарку
        elif line.startswith('(') and line.endswith(')'):
            line_data['type'] = 'parenthetical'
        
        # Проверка на реплику (после имени персонажа)
        elif len(line) > 0 and not line[0].isupper():
            line_data['type'] = 'dialogue'
        
        return line_data