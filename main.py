from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse, FileResponse
import speech_recognition as sr
import os
import tempfile
import uuid
from gtts import gTTS
from pydub import AudioSegment
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter
from pathlib import Path
import shutil

app = FastAPI(title="Audio Transcription API", version="1.0.0")

class TranscriptionService:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.temp_dir = "temp_files"
        os.makedirs(self.temp_dir, exist_ok=True)
    
    def transcribe_audio(self, audio_file_path):
        """Transcribe audio file to text"""
        # Convert to WAV if needed
        if not audio_file_path.endswith('.wav'):
            audio = AudioSegment.from_file(audio_file_path)
            temp_wav = tempfile.NamedTemporaryFile(suffix='.wav', delete=False, dir=self.temp_dir)
            audio.export(temp_wav.name, format='wav')
            wav_file = temp_wav.name
        else:
            wav_file = audio_file_path
        
        # Transcribe
        with sr.AudioFile(wav_file) as source:
            audio_data = self.recognizer.record(source)
        
        try:
            text = self.recognizer.recognize_google(audio_data)
            return text
        except sr.UnknownValueError:
            return "Could not understand audio"
        except sr.RequestError as e:
            raise HTTPException(status_code=500, detail=f"Speech recognition error: {e}")
        finally:
            # Clean up temp WAV file
            if wav_file != audio_file_path and os.path.exists(wav_file):
                os.unlink(wav_file)
    
    def create_pdf(self, text, filename):
        """Create PDF from transcribed text"""
        pdf_path = os.path.join(self.temp_dir, f"{filename}_transcription.pdf")
        
        doc = SimpleDocTemplate(pdf_path, pagesize=letter)
        styles = getSampleStyleSheet()
        
        content = []
        content.append(Paragraph(f"Transcription of: {filename}", styles['Title']))
        content.append(Paragraph(text, styles['Normal']))
        
        doc.build(content)
        return pdf_path
    
    def create_audio_response(self, text, filename):
        """Create audio file from transcribed text"""
        audio_path = os.path.join(self.temp_dir, f"{filename}_response.mp3")
        
        tts = gTTS(text=text, lang='en')
        tts.save(audio_path)
        
        return audio_path

# Initialize service
transcription_service = TranscriptionService()

@app.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    """
    Transcribe uploaded audio file
    Returns: JSON with transcribed text and file URLs
    """
    
    # Validate file type
    allowed_extensions = ['.wav', '.mp3', '.flac', '.m4a', '.ogg', '.opus', '.aiff']
    file_ext = Path(file.filename).suffix.lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file format. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Generate unique filename
    unique_id = str(uuid.uuid4())[:8]
    original_name = Path(file.filename).stem
    
    # Save uploaded file
    temp_audio_path = os.path.join(transcription_service.temp_dir, f"{unique_id}_{file.filename}")
    
    try:
        with open(temp_audio_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Transcribe audio
        transcribed_text = transcription_service.transcribe_audio(temp_audio_path)
        
        # Create PDF
        pdf_path = transcription_service.create_pdf(transcribed_text, f"{unique_id}_{original_name}")
        
        # Create audio response
        audio_response_path = transcription_service.create_audio_response(transcribed_text, f"{unique_id}_{original_name}")
        
        return JSONResponse(content={
            "success": True,
            "transcription": transcribed_text,
            "files": {
                "pdf_url": f"/download/pdf/{unique_id}_{original_name}",
                "audio_url": f"/download/audio/{unique_id}_{original_name}"
            },
            "file_id": unique_id
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    
    finally:
        # Clean up original uploaded file
        if os.path.exists(temp_audio_path):
            os.unlink(temp_audio_path)

@app.get("/download/pdf/{file_id}")
async def download_pdf(file_id: str):
    """Download PDF transcription"""
    pdf_path = os.path.join(transcription_service.temp_dir, f"{file_id}_transcription.pdf")
    
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF file not found")
    
    return FileResponse(
        pdf_path, 
        media_type='application/pdf', 
        filename=f"{file_id}_transcription.pdf"
    )

@app.get("/download/audio/{file_id}")
async def download_audio(file_id: str):
    """Download audio response"""
    audio_path = os.path.join(transcription_service.temp_dir, f"{file_id}_response.mp3")
    
    if not os.path.exists(audio_path):
        raise HTTPException(status_code=404, detail="Audio file not found")
    
    return FileResponse(
        audio_path, 
        media_type='audio/mpeg', 
        filename=f"{file_id}_response.mp3"
    )

@app.get("/")
async def root():
    """API information"""
    return {
        "message": "Audio Transcription API",
        "version": "1.0.0",
        "endpoints": {
            "transcribe": "POST /transcribe - Upload audio file for transcription",
            "download_pdf": "GET /download/pdf/{file_id} - Download PDF transcription",
            "download_audio": "GET /download/audio/{file_id} - Download audio response"
        },
        "supported_formats": [".wav", ".mp3", ".flac", ".m4a", ".ogg", ".opus", ".aiff"]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8091)