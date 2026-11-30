"""Free Urdu TTS server (OpenAI-compatible /v1/audio/speech) using OmniVoice Urdu (Apache-2.0).
Voices: urdu_male, urdu_female. Run: python server.py  (listens on 127.0.0.1:4123)"""
import io, re, subprocess, threading
import numpy as np, soundfile as sf, torch, uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from omnivoice import OmniVoice

MODEL_ID = "mlwithabdullah/omnivoice-urdu-12000"
VOICES = {"urdu_male": "male, middle-aged, low pitch", "urdu_female": "female, young adult, moderate pitch"}
SR = 24000
model = OmniVoice.from_pretrained(MODEL_ID, device_map="cuda:0" if torch.cuda.is_available() else "cpu")
lock = threading.Lock()
app = FastAPI()

class Req(BaseModel):
    input: str
    voice: str = "urdu_male"
    model: str = "omnivoice-urdu"
    speed: float = 1.0
    response_format: str = "mp3"

def sentences(text):
    parts = re.split(r"(?<=[۔!?؟\.])\s+|\n+", text.strip())
    out, cur = [], ""
    for p in filter(None, (s.strip() for s in parts)):
        if len(cur) + len(p) < 160: cur = (cur + " " + p).strip()
        else:
            if cur: out.append(cur)
            cur = p
    return out + ([cur] if cur else [])

@app.get("/v1/audio/voices")
def voices(): return {"voices": list(VOICES)}

@app.post("/v1/audio/speech")
def speech(r: Req):
    v = r.voice.rsplit("-", 1)[0] if r.voice.endswith(("-Male", "-Female")) else r.voice
    if v not in VOICES: raise HTTPException(400, f"unknown voice {r.voice}; use {list(VOICES)}")
    chunks = []
    with lock:
        for i, s in enumerate(sentences(r.input)):
            torch.manual_seed(5)
            a = np.asarray(model.generate(text=s, language="ur", instruct=VOICES[v], speed=0.95 * r.speed)[0]).squeeze()
            chunks += [a, np.zeros(int(SR * 0.25), dtype=a.dtype)]
    buf = io.BytesIO(); sf.write(buf, np.concatenate(chunks), SR, format="WAV")
    if r.response_format == "wav": return Response(buf.getvalue(), media_type="audio/wav")
    mp3 = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-af", "highpass=f=70,loudnorm=I=-16:TP=-1.5",
                          "-ar", "44100", "-b:a", "160k", "-f", "mp3", "pipe:1"], input=buf.getvalue(), capture_output=True, check=True).stdout
    return Response(mp3, media_type="audio/mpeg")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=4123)
