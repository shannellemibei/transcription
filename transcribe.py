import speech_recognition as sr
import os
import sys
from gtts import gTTS
from pydub import AudioSegment
from pydub.playback import play
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter
import tempfile
from pathlib import Path

class AudioTranscriber:
    def __init__(self):
        self.recognizer = sr.Recognizer()
    
    def transcribe_file(self, audio_file):
        """Transcribe any audio file to text"""
        print(f"Processing: {audio_file}")
        
        # Convert to WAV if needed
        if not audio_file.endswith('.wav'):
            audio = AudioSegment.from_file(audio_file)
            temp_wav = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
            audio.export(temp_wav.name, format='wav')
            wav_file = temp_wav.name
        else:
            wav_file = audio_file
        
        # Transcribe
        with sr.AudioFile(wav_file) as source:
            audio_data = self.recognizer.record(source)
        
        try:
            text = self.recognizer.recognize_google(audio_data)
            print("Transcription complete!")
            return text
        except sr.UnknownValueError:
            return "Could not understand audio"
        except sr.RequestError as e:
            return f"Error: {e}"
        finally:
            # Clean up temp file
            if wav_file != audio_file:
                os.unlink(wav_file)
    
    def save_to_pdf(self, text, audio_file):
        """Save text to PDF"""
        output_name = Path(audio_file).stem + "_transcription.pdf"
        
        doc = SimpleDocTemplate(output_name, pagesize=letter)
        styles = getSampleStyleSheet()
        
        content = []
        content.append(Paragraph(f"Transcription of: {Path(audio_file).name}", styles['Title']))
        content.append(Paragraph(text, styles['Normal']))
        
        doc.build(content)
        print(f"PDF saved: {output_name}")
        return output_name
    
    def read_aloud(self, text):
        """Read text aloud"""
        print("Reading transcription...")
        
        tts = gTTS(text=text, lang='en')
        temp_audio = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False)
        tts.save(temp_audio.name)
        
        sound = AudioSegment.from_file(temp_audio.name)
        play(sound)
        
        os.unlink(temp_audio.name)
    
    def process(self, audio_file):
        """Main processing function"""
        # 1. Transcribe
        text = self.transcribe_file(audio_file)
        print(f"\nTranscription:\n{'-'*50}\n{text}\n{'-'*50}")
        
        # 2. Save to PDF
        self.save_to_pdf(text, audio_file)
        
        # 3. Read aloud
        self.read_aloud(text)

def main():
    if len(sys.argv) != 2:
        print("Usage: python transcriber.py <audio_file>")
        print("Supports: WAV, MP3, FLAC, M4A, OGG, OPUS, etc.")
        return
    
    audio_file = sys.argv[1]
    
    if not os.path.exists(audio_file):
        print(f"File not found: {audio_file}")
        return
    
    transcriber = AudioTranscriber()
    transcriber.process(audio_file)

if __name__ == "__main__":
    main()