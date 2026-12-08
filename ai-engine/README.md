# AI model inference

From the repository root, install the AI engine dependencies into the active
Python environment:

```powershell
python -m pip install -r ai-engine/requirements.txt
```

Run prediction on a WAV audio file:

```powershell
python ai-engine/inference/predict.py "C:\path\to\audio.wav"
```

The first run downloads the model from Hugging Face and may take several
minutes. The inference script runs on CPU.