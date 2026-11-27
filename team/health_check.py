"""Quick connection check for every Robin worker.

Triggered when the user sends the single word «فحص». Each check is short, has its own
timeout and never raises, so the user always gets one line per worker with a colour.
"""
import json
import os
import urllib.error
import urllib.request

GREEN, YELLOW, RED = "🟢", "🟡", "🔴"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def _post(url, headers, payload, timeout=25):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={**headers, "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def _get(url, headers, timeout=20):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def _http_reason(code):
    return {
        400: "الطلب غير مقبول (400)",
        401: "المفتاح غير صالح (401)",
        402: "نفد الرصيد (402)",
        403: "المفتاح مرفوض أو محظور (403)",
        404: "اسم الموديل غير موجود (404)",
        413: "الطلب أكبر من الحد (413)",
        429: "تجاوزت حد الاستخدام، انتظر قليلًا (429)",
    }.get(code, f"خطأ من الخدمة ({code})")


def check_gemini(model):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return RED, "Gemini", "المفتاح غير موضوع في الخادم"
    tried = []
    for name in dict.fromkeys([model or "gemini-3.1-flash-lite", "gemini-3.1-flash-lite"]):
        try:
            _post("https://generativelanguage.googleapis.com/v1beta/models/" + name + ":generateContent",
                  {"x-goog-api-key": key}, {"contents": [{"parts": [{"text": "قل: متصل"}]}]})
            if tried:
                return YELLOW, "Gemini", f"{tried[0]} لا يعمل الآن، والبديل {name} يعمل"
            return GREEN, "Gemini", f"يعمل ({name})"
        except urllib.error.HTTPError as exc:
            tried.append(f"{name}: {_http_reason(exc.code)}")
        except Exception as exc:
            tried.append(f"{name}: لم يرد ({type(exc).__name__})")
    return RED, "Gemini", "؛ ".join(tried)


def check_groq(model):
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        return RED, "Groq", "المفتاح غير موضوع في الخادم"
    name = model or "openai/gpt-oss-20b"
    try:
        _post("https://api.groq.com/openai/v1/chat/completions",
              {"Authorization": "Bearer " + key, "User-Agent": UA},
              {"model": name, "messages": [{"role": "user", "content": "قل: متصل"}], "max_tokens": 5})
        return GREEN, "Groq", f"يعمل ({name})"
    except urllib.error.HTTPError as exc:
        return RED, "Groq", f"{name}: {_http_reason(exc.code)}"
    except Exception as exc:
        return RED, "Groq", f"لم يرد ({type(exc).__name__})"


def check_openrouter():
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        try:
            entry = json.loads(os.environ.get("ROBIN_CUSTOM_SERVERS") or "{}").get("https://openrouter.ai/api/v1", {})
            key = entry.get("key", "").strip() if entry.get("type") == "openai" else ""
        except ValueError:
            key = ""
    if not key:
        return RED, "OpenRouter", "المفتاح غير موضوع في الخادم"
    try:
        data = _get("https://openrouter.ai/api/v1/key", {"Authorization": "Bearer " + key}).get("data", {})
    except urllib.error.HTTPError as exc:
        return RED, "OpenRouter", _http_reason(exc.code)
    except Exception as exc:
        return RED, "OpenRouter", f"لم يرد ({type(exc).__name__})"
    remaining = data.get("limit_remaining")
    if data.get("is_free_tier"):
        note = "المفتاح يعمل — بدون رصيد: الموديلات المجانية فقط (openrouter/free)، 50 طلبًا في اليوم"
        return YELLOW, "OpenRouter", note
    if remaining is not None and remaining <= 0:
        return RED, "OpenRouter", "نفد الرصيد"
    return GREEN, "OpenRouter", "المفتاح يعمل وفيه رصيد"


def check_blender():
    image = os.environ.get("ROBIN_RENDER_IMAGE", "")
    if image:
        return GREEN, "Blender", "يعمل عند الطلب فقط (صور، تنفيذ)، والتجهيز سريع"
    return YELLOW, "Blender", "يعمل عند الطلب فقط، والتجهيز قد يأخذ 5 دقائق"


def report(request):
    lines = ["نتيجة فحص الاتصال:"]
    for check in (lambda: check_gemini(request.get("gemini_model")),
                  lambda: check_groq(request.get("groq_model")),
                  check_openrouter,
                  check_blender):
        try:
            colour, name, reason = check()
        except Exception as exc:  # a broken check must never silence the others
            colour, name, reason = RED, "?", f"فشل الفحص ({type(exc).__name__})"
        lines.append(f"{colour} {name}: {reason}")
    return "\n".join(lines)
