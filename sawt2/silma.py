import json, os, inspect, soundfile as sf
from importlib.resources import files
from silma_tts.api import SilmaTTS
J = json.load(open('jumal.json')); os.makedirs('out', exist_ok=True)
t = SilmaTTS(device='cpu', enable_normalizer=False, force_tashkeel=False)
R = str(files('silma_tts').joinpath('infer/ref_audio_samples/silma-ref-voice-commercial.wav')); T = 'ويدقق النظر في القرآن الكريم وسائر الكتب السماوية ويتبع مسالك الرسل العظام عليهم الصلاة والسلام.'
for k, x in J.items():
    for s in range(6):
        try:
            w, sr, _ = t.infer(R, T, x, seed=100 + s, speed=(.9, .82)[s % 2], nfe_step=32, normalize_numbers=False, force_tashkeel=False); sf.write(f'out/silma_{k}_{s}.flac', w, sr)
        except Exception as e: print(k, s, repr(e)[:300], flush=True)
