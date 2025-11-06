# main.py
from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from celery import Celery
import uuid
import os

from document_parser import ScriptParser
from content_analyzer import ContentAnalyzer
from report_generator import ReportGenerator

app = FastAPI(title="Script Rating Analyzer")

# Настройки CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Очередь задач Celery
celery_app = Celery('tasks', broker='redis://localhost:6379/0')

# Глобальные инициализации
script_parser = ScriptParser()
content_analyzer = ContentAnalyzer()
report_generator = ReportGenerator()

class ProcessingSession:
    def __init__(self):
        self.sessions = {}
    
    def create_session(self, file_id):
        self.sessions[file_id] = {
            'status': 'processing',
            'result': None,
            'progress': 0
        }
        return file_id
    
    def update_progress(self, file_id, progress):
        if file_id in self.sessions:
            self.sessions[file_id]['progress'] = progress
    
    def complete_session(self, file_id, result):
        if file_id in self.sessions:
            self.sessions[file_id].update({
                'status': 'completed',
                'result': result,
                'progress': 100
            })

session_manager = ProcessingSession()

@app.post("/api/upload")
async def upload_script(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """Загрузка сценария для анализа"""
    file_id = str(uuid.uuid4())
    session_manager.create_session(file_id)
    
    # Сохраняем файл временно
    file_path = f"temp/{file_id}_{file.filename}"
    os.makedirs("temp", exist_ok=True)
    
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)
    
    # Запускаем анализ в фоне
    background_tasks.add_task(analyze_script, file_id, file_path, file.filename)
    
    return JSONResponse({
        "file_id": file_id,
        "status": "processing"
    })

@app.get("/api/status/{file_id}")
async def get_status(file_id: str):
    """Проверка статуса обработки"""
    if file_id not in session_manager.sessions:
        return JSONResponse({"error": "Session not found"}, status_code=404)
    
    return session_manager.sessions[file_id]

@app.post("/api/reanalyze/{file_id}")
async def reanalyze_script(file_id: str, modifications: dict):
    """Повторный анализ после правок"""
    # Обновляем данные и перезапускаем анализ
    pass

def analyze_script(file_id: str, file_path: str, filename: str):
    """Основная функция анализа"""
    try:
        session_manager.update_progress(file_id, 10)
        
        # 1. Парсинг документа
        script_data = script_parser.parse_document(file_path)
        session_manager.update_progress(file_id, 30)
        
        # 2. Анализ контента
        analysis_result = content_analyzer.analyze_script(script_data)
        session_manager.update_progress(file_id, 70)
        
        # 3. Генерация отчета
        report = report_generator.generate_report(analysis_result, script_data)
        session_manager.update_progress(file_id, 90)
        
        # 4. Сохраняем результат
        session_manager.complete_session(file_id, report)
        session_manager.update_progress(file_id, 100)
        
        # Очистка временных файлов
        os.remove(file_path)
        
    except Exception as e:
        session_manager.sessions[file_id]['status'] = 'error'
        session_manager.sessions[file_id]['error'] = str(e)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)