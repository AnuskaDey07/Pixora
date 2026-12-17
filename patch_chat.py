"""Run from the Pixora folder. Edits Chat.vue, planner.py and tool_registry.py."""
from pathlib import Path

VUE = "frontend/src/views/Chat.vue"
PLAN = "backend/app/services/planner.py"
REG = "backend/app/services/tool_registry.py"

SCALE_FN = r'''def _scale_from_text(text: str) -> float | None:
    """'by 50%', '2x', 'twice', 'half' -> scale factor."""
    t = text.lower()
    down = re.search(r"reduce|shrink|smaller|decrease", t)
    pct = re.search(r"(\d+(?:\.\d+)?)\s*(%|percent)", t)
    if pct:
        v = float(pct[1]) / 100
        if re.search(r"(reduce|shrink|decrease)\D{0,20}by|smaller", t):
            return 1 - v if v < 1 else None
        if re.search(r"(increase|enlarge)\D{0,20}by|bigger|larger", t):
            return 1 + v
        return v or None
    times = re.search(r"(\d+(?:\.\d+)?)\s*(x|times)\b", t)
    if times and float(times[1]) > 0:
        return 1 / float(times[1]) if down else float(times[1])
    if re.search(r"\b(twice|double)\b", t):
        return 0.5 if down else 2.0
    if re.search(r"\bhalf\b|\bhalve\b", t):
        return 0.5
    return None


'''

SCALE_CLAUSE = r'''    if _scale_from_text(c) and re.search(r"scale|size|shrink|enlarge|big|small|large|halve", c):
        return [{"tool": "resize", "params": {}}]
'''

SCALE_STEP = '''raw = _grounded(s.get("params"), text)
        scale = _scale_from_text(text) if tool == "resize" else None
        if scale:
            raw = {k: v for k, v in raw.items() if k == "format"}
            raw["scale"] = scale
        params, err = reg.validate_params(tool, raw, image)'''

ATTACH = '''<label class="m-1 px-3 h-10 flex items-center rounded-xl border border-white/10 cursor-pointer text-sm text-slate-400 max-w-[10rem]">
              <span class="truncate">{{ file ? file.name : '+ Image' }}</span>
              <input type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="pickFile" />
            </label>
            <textarea'''

SEND = '''function pickFile(e: Event) {
  const el = e.target as HTMLInputElement
  file.value = el.files?.[0] ?? null
  el.value = ''
}

async function handleSend() {
  if (!input.value.trim() || chat.isLoading) return
  const text = input.value
  const picked = file.value
  input.value = ''
  file.value = null
  await chat.sendMessage(text, picked)
}

'''

EDITS = {
    VUE: [
        ("const chatContainer = ref<HTMLElement | null>(null)",
         "const chatContainer = ref<HTMLElement | null>(null)\nconst file = ref<File | null>(null)"),
        ('v-if="msg.image_id"', 'v-if="msg.image_url"'),
        (':src="`/api/images/${msg.image_id}/file`"', ':src="msg.image_url"'),
        ("Thinking...", "{{ chat.status }}"),
        ("<textarea", ATTACH),
    ],
    PLAN: [
        ("def _clause(c: str) -> list[dict]:", SCALE_FN + "def _clause(c: str) -> list[dict]:"),
        ('    m = re.search(r"\\b(png|jpe?g|webp)\\b", c)',
         SCALE_CLAUSE + '    m = re.search(r"\\b(png|jpe?g|webp)\\b", c)'),
        ('params, err = reg.validate_params(tool, _grounded(s.get("params"), text), image)', SCALE_STEP),
    ],
    REG: [
        ('"height": {"type": "int", "min": 16, "max": 4096},',
         '"height": {"type": "int", "min": 16, "max": 4096},\n            "scale": {"type": "float", "min": 0.05, "max": 8},'),
        ('missing = [k for k in spec.get("required", []) if not out.get(k)]',
         'missing = [k for k in spec.get("required", []) if not out.get(k)]\n    if out.get("scale"):\n        missing = []'),
    ],
}

new_files = {}
for path, edits in EDITS.items():
    raw = Path(path).read_bytes().decode("utf-8")
    text = raw.replace("\r\n", "\n")
    if "pickFile" in text or "_scale_from_text" in text or '"scale"' in text:
        raise SystemExit(f"{path} looks already patched. Nothing changed.")
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"Could not match in {path}: {old!r}. Nothing changed.")
        text = text.replace(old, new)
    if path == VUE:
        start = text.index("async function handleSend()")
        end = text.index("function handleKeydown")
        text = text[:start] + SEND + text[end:]
    new_files[path] = text.replace("\n", "\r\n") if "\r\n" in raw else text

for path, text in new_files.items():
    Path(path).write_bytes(text.encode("utf-8"))
    print("patched", path)