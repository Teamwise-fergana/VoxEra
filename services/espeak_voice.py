"""Run the synchronous eSpeak NG callback in an isolated worker."""
import ctypes as c
from pathlib import Path
import sys
import espeakng_loader as loader

def render(lang,kind,text):
    lib=loader.load_library()
    rate=lib.espeak_Initialize(2,0,str(Path(loader.get_data_path()).parent).encode(),0)
    if rate<=0:raise RuntimeError("eSpeak NG init")
    chunks=[]
    @c.CFUNCTYPE(c.c_int,c.POINTER(c.c_short),c.c_int,c.c_void_p)
    def callback(data,n,events):
        if data and n:chunks.append(c.string_at(data,n*2))
        return 0
    lib.espeak_SetSynthCallback(callback)
    voice=lang+dict(male='+m3',female='+f3',child='+f4')[kind]
    if lib.espeak_SetVoiceByName(voice.encode()) and lib.espeak_SetVoiceByName(lang.encode()):
        raise RuntimeError("Voice missing")
    lib.espeak_SetParameter(1,155,0)
    buf=c.create_string_buffer(text.encode('utf8'))
    if lib.espeak_Synth(buf,c.c_size_t(len(buf)),0,1,0,1,None,None):
        raise RuntimeError("Speech failed")
    lib.espeak_Synchronize()
    lib.espeak_Terminate()
    return b''.join(chunks)

if __name__=='__main__':
    sys.stdout.buffer.write(render(sys.argv[1],sys.argv[2],sys.stdin.buffer.read().decode('utf8')))
