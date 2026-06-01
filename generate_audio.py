# -*- coding: utf-8 -*-
"""
مولد صوت نهائي بمفتاح ربط مباشر.
- يولد MP3 للجمل المهمة.
- يكتب خريطة صوت داخل index.html حتى لا تضيع الملفات بسبب اختلاف التشكيل أو الهاش.
- ينشئ صفحة sound_test.html لاختبار الملفات.
"""
import asyncio
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = ROOT / "index.html"
AUDIO_DIR = ROOT / "audio"
CSV_FILE = ROOT / "voice_script.csv"
FAILED_FILE = ROOT / "failed_audio.txt"

VOICES = [
    "ar-SA-HamedNeural",
    "ar-SA-ZariyahNeural",
    "ar-EG-ShakirNeural",
    "ar-EG-SalmaNeural",
]
RATE = "-8%"
PITCH = "+0Hz"

try:
    import edge_tts
except Exception:
    print("مكتبة edge-tts غير مثبتة.")
    print("شغّل الأمر: py -m pip install -U edge-tts")
    input("اضغط Enter للخروج...")
    raise SystemExit

AR_RE = re.compile(r"[\u0600-\u06FF]")
TASHKEEL_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
EMOJI_RE = re.compile(r"[⭐🎉✅❌🔊🖼️🧩🔢🧠✍️🏆🏫✈️🤝🏘️📚✒️❓🏃🎵🗣️💺🎒📝☝️🌟🚫👂🦉]")
SKIP_EXACT = {"؟", ".", "،", "!", "صح", "خطأ", "رجوع", "تحقق", "التالي", "إيقاف", "استمع"}

def clean_speech_text(txt: str) -> str:
    txt = str(txt or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\$\{[^}]+\}", " ", txt)
    txt = EMOJI_RE.sub(" ", txt)
    txt = txt.replace("&nbsp;", " ").replace("&amp;", "و")
    txt = txt.replace(":", "، ").replace("：", "، ")
    txt = txt.replace("_____", " فراغ ").replace("____", " فراغ ")
    txt = txt.replace("ـ", "")
    txt = re.sub(r"[\[\]{}<>`|=+*_#~^]", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt

def audio_key(txt: str) -> str:
    txt = clean_speech_text(txt)
    txt = TASHKEEL_RE.sub("", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt

def simplify_for_tts(txt: str) -> str:
    txt = clean_speech_text(txt)
    txt = TASHKEEL_RE.sub("", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt

def should_skip(txt: str) -> bool:
    s = clean_speech_text(txt)
    if not s or s in SKIP_EXACT:
        return True
    if not AR_RE.search(s):
        return True
    if len(audio_key(s)) < 4:
        return True
    if any(x in s for x in ["function", "const", "return", "onclick", "class="]):
        return True
    return False

def fnv_hash(txt: str) -> str:
    txt = audio_key(txt)
    h = 2166136261
    for ch in txt:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return format(h, "x")

def quoted_values(html: str, key: str) -> list[str]:
    vals = []
    for m in re.finditer(rf"{re.escape(key)}\s*:\s*'([^'\\]*(?:\\.[^'\\]*)*)'", html, re.S):
        vals.append(m.group(1))
    for m in re.finditer(rf'{re.escape(key)}\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', html, re.S):
        vals.append(m.group(1))
    return vals

def extract_strings_from_index() -> list[str]:
    html = INDEX.read_text(encoding="utf-8")
    found = []
    for key in ["t", "prompt", "sentence", "question", "title", "desc"]:
        found.extend(quoted_values(html, key))
    for pat in [
        r"baselSet\([^,]+,\s*'([^']+)'\)",
        r"baselSpeak\(\s*'([^']+)'\s*\)",
        r"speak\(\s*'([^']+)'",
    ]:
        for m in re.finditer(pat, html, re.S):
            found.append(m.group(1))
    for m in re.finditer(r"\['([^']{4,180})'\s*,\s*(?:true|false)\]", html):
        found.append(m.group(1))
    for m in re.finditer(r"items\s*:\s*\[([^\]]+)\]", html, re.S):
        for s in re.findall(r"'([^']{4,180})'", m.group(1)):
            found.append(s)
    found += [
        "هذا اختبار الصوت. إذا سمعتني فالصوت يعمل الآن.",
        "مرحبًا يا بطل، أنا باسل. سأقرأ معك وأشجعك في كل نشاط.",
        "اختر اللعبة التالية يا بطل، وسأبقى معك خطوة بخطوة.",
        "اضغط زر الاستماع أولًا، ثم اختر الإجابة الصحيحة.",
        "اختر الكلمة، ثم ضعها تحت الصورة المناسبة.",
        "رتب الخطوات من البداية إلى النهاية بهدوء.",
        "افتح بطاقتين متشابهتين.",
        "عدد محاولات فتح البطاقات لا يحسب خطأ.",
    ]
    seen = set()
    out = []
    for s in found:
        cleaned = clean_speech_text(s)
        key = audio_key(cleaned)
        if should_skip(cleaned):
            continue
        if key not in seen and len(cleaned) <= 260:
            seen.add(key)
            out.append(cleaned)
    return out

def write_csv(rows):
    with CSV_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["filename", "text_to_record", "audio_key"])
        w.writeheader()
        for text in rows:
            w.writerow({"filename":"voice_"+fnv_hash(text)+".mp3", "text_to_record":text, "audio_key":audio_key(text)})

async def try_generate(out: Path, text: str, voice: str):
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=RATE, pitch=PITCH)
    await communicate.save(str(out))
    if not out.exists() or out.stat().st_size < 800:
        raise RuntimeError("No audio was received")

async def generate_one(filename: str, text: str):
    AUDIO_DIR.mkdir(exist_ok=True)
    out = AUDIO_DIR / filename
    if out.exists() and out.stat().st_size > 800:
        print("موجود:", filename)
        return True
    candidates = []
    original = clean_speech_text(text)
    simple = simplify_for_tts(text)
    if original:
        candidates.append(original)
    if simple and simple != original:
        candidates.append(simple)
    last_error = None
    for candidate in candidates:
        for voice in VOICES:
            try:
                print("إنشاء:", filename, "|", voice)
                await try_generate(out, candidate, voice)
                return True
            except Exception as e:
                last_error = e
                try:
                    if out.exists() and out.stat().st_size < 800:
                        out.unlink()
                except Exception:
                    pass
                await asyncio.sleep(0.2)
    with FAILED_FILE.open("a", encoding="utf-8") as f:
        f.write(f"{filename}\t{text}\t{last_error}\n")
    print("فشل:", filename, "-", last_error)
    return False

def patch_index_voice_map(sound_map: dict[str,str]):
    text = INDEX.read_text(encoding="utf-8")
    # Remove old map block if exists
    text = re.sub(r"\n?window\.VOICE_MAP\s*=\s*\{.*?\};\s*\n", "\n", text, flags=re.S)
    map_js = "\nwindow.VOICE_MAP = " + json.dumps(sound_map, ensure_ascii=False, indent=2) + ";\n"
    insert_after = "let currentAudioPlayer = null;"
    if insert_after in text:
        text = text.replace(insert_after, insert_after + map_js, 1)
    else:
        text = text.replace("function naturalVoiceHash", map_js + "\nfunction naturalVoiceHash", 1)
    # Add/replace audioKeyJS function and map-aware naturalVoicePath
    text = re.sub(r"function audioKeyJS\(txt\)\{.*?\}\n", "", text, flags=re.S)
    audio_key_js = r"""
function audioKeyJS(txt){
  return String(txt || '')
    .replace(/<[^>]+>/g,' ')
    .replace(/\$\{[^}]+\}/g,' ')
    .replace(/[⭐🎉✅❌🔊🖼️🧩🔢🧠✍️🏆🏫✈️🤝🏘️📚✒️❓🏃🎵🗣️💺🎒📝☝️🌟🚫👂🦉]/g,' ')
    .replace(/&nbsp;/g,' ')
    .replace(/&amp;/g,'و')
    .replace(/[:：]/g,'، ')
    .replace(/_____/g,' فراغ ')
    .replace(/____/g,' فراغ ')
    .replace(/ـ/g,'')
    .replace(/[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]/g,'')
    .replace(/[\[\]{}<>`|=+*_#~^]/g,' ')
    .replace(/\s+/g,' ')
    .trim();
}
"""
    text = text.replace("function naturalVoicePath(txt){", audio_key_js + "\nfunction naturalVoicePath(txt){", 1)
    text = re.sub(r"function naturalVoicePath\(txt\)\{.*?\n\}", "function naturalVoicePath(txt){\n  const key = audioKeyJS(txt);\n  if(window.VOICE_MAP && window.VOICE_MAP[key]) return window.VOICE_MAP[key];\n  return 'audio/voice_' + naturalVoiceHash(txt) + '.mp3';\n}", text, count=1, flags=re.S)
    INDEX.write_text(text, encoding="utf-8")

def write_sound_test(sound_map: dict[str,str]):
    rows = []
    for key, path in sound_map.items():
        rows.append(f'<div style="margin:12px;padding:12px;border:1px solid #ddd;border-radius:8px"><button onclick="new Audio(\'{path}\').play()">Play</button> <b>{key}</b><br><small>{path}</small></div>')
    html = """<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>اختبار الصوت</title><body style="font-family:Tahoma;padding:20px"><h1>اختبار ملفات الصوت</h1><p>اضغط Play على أي جملة. إذا اشتغل الصوت هنا ولم يشتغل في المشروع، فالمشكلة من المتصفح/الكاش.</p>""" + "\n".join(rows[:60]) + "</body></html>"
    (ROOT / "sound_test.html").write_text(html, encoding="utf-8")

async def main():
    if FAILED_FILE.exists():
        FAILED_FILE.unlink()
    rows = extract_strings_from_index()
    write_csv(rows)
    print("عدد الجمل المهمة:", len(rows))
    print("سيتم إنشاء ملفات الصوت داخل مجلد audio.")
    sound_map = {}
    failed = 0
    for text in rows:
        fn = "voice_" + fnv_hash(text) + ".mp3"
        ok = await generate_one(fn, text)
        if ok:
            sound_map[audio_key(text)] = "audio/" + fn
        else:
            failed += 1
    patch_index_voice_map(sound_map)
    write_sound_test(sound_map)
    print("تم تحديث index.html بخريطة الصوت المباشرة.")
    print("عدد الأصوات الناجحة:", len(sound_map))
    print("عدد الجمل التي لم يتولد لها صوت:", failed)
    if failed:
        print("راجع failed_audio.txt للجمل الفاشلة. سيستخدم المشروع صوت المتصفح لها.")
    print("افتح sound_test.html أولًا لاختبار الصوت، ثم افتح index.html.")
    input("اضغط Enter للخروج...")

if __name__ == "__main__":
    asyncio.run(main())
