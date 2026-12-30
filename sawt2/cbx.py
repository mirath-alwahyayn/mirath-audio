import json, os, torch, soundfile as sf
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
J = json.load(open('jumal.json')); os.makedirs('out', exist_ok=True)
m = ChatterboxMultilingualTTS.from_pretrained(device='cpu')
for k, x in J.items():
    for s in range(3):
        try:
            torch.manual_seed(s); w = m.generate(x, language_id='ar', exaggeration=(.4, .5, .35)[s], cfg_weight=(.5, .3, .5)[s], temperature=.7); sf.write(f'out/cbx_{k}_{s}.flac', w.squeeze().numpy(), m.sr)
        except Exception as e: print(k, s, repr(e)[:300], flush=True)
