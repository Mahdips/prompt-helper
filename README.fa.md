<p align="left"><a href="README.md">English</a></p>

<div dir="rtl">

<p align="center">
  <img src="assets/prompt-helper.svg" alt="لوگوی Prompt Helper" width="84" height="84" />
</p>

# Prompt Helper (دستیار پرامپت چندزبانه)

یک ابزار دسکتاپ سبک با رابط کاربری شیشه‌ای تیره برای **لینوکس** و **ویندوز** که متن خام را به **هر زبانی** به یک **پرامپت هوش مصنوعی ساختاریافته** تبدیل می‌کند — به‌صورت پیش‌فرض فقط خروجی پرامپت می‌سازد و در تنظیمات می‌توانید خروجی **فارسی** و **انگلیسی** را به‌صورت جداگانه فعال کنید.

[![Release](https://img.shields.io/github/v/release/Mahdips/prompt-helper?style=flat-square)](https://github.com/Mahdips/prompt-helper/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/Mahdips/prompt-helper/ci.yml?branch=main&style=flat-square)](https://github.com/Mahdips/prompt-helper/actions/workflows/ci.yml)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg?style=flat-square)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)
![Platform](https://img.shields.io/badge/Platform-Linux%20%7C%20Windows-64748b?style=flat-square)

**[دانلود آخرین نسخه](https://github.com/Mahdips/prompt-helper/releases/latest)** · **[تغییرات (Changelog)](CHANGELOG.md)** · **[مشارکت (Contributing)](CONTRIBUTING.md)** · **[امنیت (Security)](SECURITY.md)** · **[English](README.md)**

---

![نمای بازشده Prompt Helper با ورودی چندزبانه و کارت‌های خروجی پرامپت، فارسی راست‌به‌چپ و انگلیسی](docs/assets/screenshot-expanded.png)

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/screenshot-compact.png" alt="نمای فشرده پیش‌فرض Prompt Helper در حالت فقط پرامپت" width="360" />
      <br /><sub>نمای فشرده پیش‌فرض (فقط پرامپت)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/screenshot-settings.png" alt="پنجره تنظیمات Prompt Helper با گزینه‌های جداگانه خروجی و دکمه‌های هماهنگ با تم" width="360" />
      <br /><sub>پنجره تنظیمات با کلیدهای جداگانه خروجی</sub>
    </td>
  </tr>
</table>

## چرا Prompt Helper؟

نوشتن ایده‌های خام به زبان مادری یا ترکیبی از چند زبان اغلب خروجی‌های نامنظمی از مدل‌های هوش مصنوعی می‌دهد و بازنویسی دستی آن‌ها تمرکز را قطع می‌کند. Prompt Helper به‌شکل یک پنجره شناور شیشه‌ای کوچک در دسترس شماست: متن را به **هر زبانی** بنویسید، `Ctrl+Enter` بزنید و با یک کلیک پرامپت تمیز را کپی کنید.

- **ورودی آزاد به هر زبانی**: فارسی، فینگلیش، انگلیسی، عربی، اسپانیایی، فرانسوی، آلمانی، روسی، زبان‌های شرق آسیا یا متن ترکیبی بدون هیچ محدودیتی.
- **پیش‌فرض فقط-پرامپت**: با کلیک روی **Convert** فقط خروجی **AI Prompt** تولید می‌شود تا پاسخ سریع‌تر و مصرف توکن کمتر باشد.
- **تنظیمات جداگانه خروجی‌ها**: خروجی **فارسی (راست‌به‌چپ)** و **انگلیسی** به‌طور مستقل از منوی **Outputs** در هدر یا **Settings → Outputs** قابل فعال/غیرفعال‌سازی هستند.
- **چیدمان شیشه‌ای واکنش‌گرا**: پنجره به‌صورت فشرده و بدون فضای خالی اضافی باز می‌شود، هنگام تولید خروجی متناسب با تعداد کارت‌ها باز می‌شود و با **Clear** دوباره جمع می‌شود.
- **پشتیبانی از چند ارائه‌دهنده**: جابه‌جایی سریع از هدر بین OpenAI، Google Gemini، OpenRouter، Groq، Ollama، LM Studio یا هر API سازگار با OpenAI (استریم SSE با UTF-8 دقیق، پروکسی اختیاری، تلاش مجدد خودکار و بدون سقف مصنوعی توکن خروجی).
- **تجربه دسکتاپ سریع**: میانبر سراسری در GNOME، دکمه همیشه-رو (**Pin**)، آیکون System Tray و تک‌نمونه‌ای (Single-instance).
- **امنیت و حریم خصوصی محلی**: کلیدهای API فقط روی سیستم خودتان (`0600` در لینوکس) ذخیره می‌شوند، هرگز در کد ثابت نیستند و در لاگ‌ها و گزارش خطا حذف می‌شوند.

## شروع سریع

اجرا از سورس در Ubuntu / Debian:

</div>

```bash
sudo apt install python3-pyqt6 python3-requests python3-socks
git clone https://github.com/Mahdips/prompt-helper.git
cd prompt-helper
python3 prompt_helper.py
```

<div dir="rtl">

نتیجه مورد انتظار: پنجره شناور فشرده و تیره با عنوان **Prompt Helper** باز شده و آماده دریافت متن است.

## نصب و راه‌اندازی

### پیش‌نیازها
- **سیستم‌عامل**: لینوکس (Wayland یا X11) یا ویندوز 10 / 11 (64 بیتی)
- **پایتون** *(فقط برای اجرا از سورس یا بیلد محلی)*: Python 3.10 به بالا همراه با `PyQt6>=6.5.0`، `requests>=2.31.0` و `PySocks>=1.7.1`

### روش ۱: بسته‌های آماده ریلیز (پیشنهادی)

آخرین فایل‌ها را از صفحه **[Releases](https://github.com/Mahdips/prompt-helper/releases/latest)** دانلود کنید (صحت فایل‌ها با `SHA256SUMS.txt` قابل بررسی است):

- **اوبونتو / دبیان (`.deb`)**:

</div>

```bash
sudo dpkg -i prompt-helper_1.0.0_amd64.deb
prompt-helper
```

<div dir="rtl">

- **نسخه قابل حمل لینوکس (`.tar.gz`)**:

</div>

```bash
tar -xzf PromptHelper-linux-amd64.tar.gz
./PromptHelper/PromptHelper
```

<div dir="rtl">

- **نصب‌کننده ویندوز (`.exe`)**: فایل `PromptHelper-Setup-1.0.0-win64.exe` را اجرا کنید.
- **نسخه قابل حمل ویندوز (`.zip`)**: فایل `PromptHelper-windows-x64.zip` را استخراج کرده و `PromptHelper\PromptHelper.exe` را اجرا کنید.

### روش ۲: اجرا از سورس

**لینوکس (Ubuntu / Debian):**

</div>

```bash
sudo apt install python3-pyqt6 python3-requests python3-socks
python3 prompt_helper.py
```

<div dir="rtl">

**سایر توزیع‌های لینوکس (Fedora / Arch):**

</div>

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python prompt_helper.py
```

<div dir="rtl">

**ویندوز (PowerShell):**

</div>

```powershell
py -m pip install -r requirements.txt
py prompt_helper.py
```

<div dir="rtl">

> **مهاجرت از Finglish Helper**: اجرای `python3 finglish.py` همچنان کار می‌کند و تنظیمات قبلی شما را از `~/.config/finglish-helper/config.json` به‌صورت خودکار و بدون تغییر یا حذف فایل قدیمی وارد می‌کند.

### روش ۳: ساخت بسته‌ها به‌صورت محلی

**لینوکس (`.tar.gz` و `.deb`):**

</div>

```bash
pip install -r requirements.txt pyinstaller
bash packaging/linux/build_linux.sh
```

<div dir="rtl">

**ویندوز (`.zip` و نصب‌کننده Inno Setup `.exe`):**

</div>

```powershell
py -m pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
```

<div dir="rtl">

## نحوه استفاده

### کاربردهای رایج

1. **تبدیل متن چندزبانه به پرامپت**: متن را به هر زبانی بنویسید یا جای‌گذاری کنید و **Convert** (یا `Ctrl+Enter`) را بزنید. دکمه **Copy** در صورت انتخاب بخشی از متن همان بخش را و در غیر این صورت کل خروجی را کپی می‌کند.
2. **فعال‌سازی خروجی فارسی یا انگلیسی**: از دکمه **Outputs (1)** در هدر یا **Settings → Outputs** هر یک از خروجی‌های فارسی و انگلیسی را جداگانه روشن یا خاموش کنید.
3. **اتصال به ارائه‌دهنده هوش مصنوعی**: از منوی پروفایل هدر (`OpenAI ▾`) یا **Settings → Providers** یک پیش‌تنظیم انتخاب کنید، کلید API را وارد کنید (برای آدرس‌های محلی مثل Ollama نیازی به کلید نیست) و اتصال را با **Test Connection** بررسی کنید.
4. **اجرا از ترمینال یا اتصال به میانبر مدیر پنجره**:

</div>

```bash
prompt-helper --minimized    # شروع مخفی در System Tray
prompt-helper --toggle       # نمایش یا مخفی‌کردن نمونه در حال اجرا
prompt-helper --version      # نمایش نسخه و خروج
```

<div dir="rtl">

### میانبرهای صفحه‌کلید

| میانبر | عملکرد |
| --- | --- |
| `Ctrl+Enter` | تبدیل متن ورودی |
| `Esc` | مخفی‌کردن در System Tray یا بستن |
| `Ctrl+Alt+P` *(قابل تغییر در GNOME لینوکس)* | میانبر سراسری نمایش/مخفی‌کردن پنجره |

## پیکربندی

Prompt Helper از فایل `.env` یا کلیدهای ثابت در کد استفاده **نمی‌کند**. تمام تنظیمات فقط به‌صورت محلی در JSON ذخیره می‌شوند:

- **لینوکس**: `~/.config/prompt-helper/config.json` (با دسترسی `0600`؛ در صورت وجود فایل قدیمی `~/.config/finglish-helper/config.json` در اجرای اول وارد می‌شود)
- **ویندوز**: `%APPDATA%\Prompt Helper\config.json`

| تنظیم | ضروری | پیش‌فرض | توضیح |
| --- | --- | --- | --- |
| `active_profile_id` | بله | `default` | شناسه پروفایل ارائه‌دهنده فعال |
| `profiles[].base_url` | بله | `https://api.openai.com/v1` | آدرس پایه API سازگار با OpenAI (آدرس‌های محلی بدون کلید کار می‌کنند) |
| `profiles[].api_key` | فقط سرورهای راه دور | `""` | کلید API (فقط روی سیستم محلی ذخیره می‌شود) |
| `profiles[].model` | بله | `gpt-4o-mini` | نام مدل ارسالی در درخواست‌ها |
| `profiles[].timeout` | خیر | `60` | مهلت زمانی درخواست به ثانیه (`5` تا `600`) |
| `profiles[].proxy` | خیر | `""` | آدرس پروکسی اختیاری HTTP/HTTPS/SOCKS5 |
| `profiles[].use_stream` | خیر | `false` | دریافت جریانی پاسخ (SSE) با رمزگشایی دقیق UTF-8 |
| `profiles[].use_json_mode` | خیر | `true` | درخواست خروجی JSON ساختاریافته با fallback خودکار |
| `profiles[].disable_thinking` | خیر | `false` | درخواست کاهش استدلال داخلی در مدل‌های پشتیبانی‌شده |
| `enable_persian_output` | خیر | `false` | تولید کارت خروجی فارسی (راست‌به‌چپ) |
| `enable_english_output` | خیر | `false` | تولید کارت خروجی انگلیسی |
| `always_on_top` | خیر | `false` | نگه‌داشتن پنجره بالای سایر پنجره‌ها |
| `autostart` | خیر | `false` | اجرای خودکار هنگام ورود به سیستم |
| `shortcut` | خیر (GNOME) | `<Primary><Alt>p` | میانبر سراسری GNOME با فراخوانی `--toggle` |
| `accent_color` | خیر | `#8b5cf6` | رنگ تأکید رابط کاربری (`#8b5cf6`، `#3b82f6`، `#06b6d4`، `#10b981`، `#f43f5e`) |
| `surface_opacity` | خیر | `0.86` | شفافیت سطح شیشه‌ای (`0.55` تا `0.98`) |
| `window_width` / `window_height` | خیر | `420` / `232` | ابعاد ذخیره‌شده پنجره شناور (حداقل `340` × `200`) |

## عیب‌یابی و پرسش‌های متداول

- **بنر «No API key set for this remote profile» نمایش داده می‌شود**: از **Settings → Providers** کلید API را برای سرویس‌های آنلاین وارد کنید. سرویس‌های محلی (`127.0.0.1`، `localhost`، `::1` مانند Ollama و LM Studio) بدون کلید کار می‌کنند.
- **میانبر سراسری در GNOME/Wayland کار نمی‌کند**: در Wayland برنامه‌ها اجازه ثبت مستقیم کلید سراسری ندارند؛ Prompt Helper از طریق `gsettings` میانبر را در GNOME ثبت می‌کند و به میانبرهای قبلی شما دست نمی‌زند. در صورت تداخل، هشدار آن در **Settings → General & Appearance** نمایش داده می‌شود.
- **اجرای تست‌ها به‌صورت محلی**:

</div>

```bash
QT_QPA_PLATFORM=xcb xvfb-run -a python3 -m unittest discover -s tests -v
```

<div dir="rtl">

## امنیت و حریم خصوصی

- **داده‌های ذخیره‌شده روی سیستم**: پروفایل‌ها (شامل کلید API) و تنظیمات ظاهری فقط در `~/.config/prompt-helper/config.json` (لینوکس با مجوز `0600`) یا `%APPDATA%\Prompt Helper\config.json` (ویندوز) نگهداری می‌شوند.
- **داده‌های ارسالی به بیرون**: تنها متنی که خودتان با **Convert**، **Fetch** یا **Test Connection** ارسال می‌کنید مستقیماً به `base_url` پروفایل فعال (یا پروکسی تنظیم‌شده) فرستاده می‌شود. هیچ تله‌متری یا سرور واسط دیگری وجود ندارد.
- **حذف اطلاعات حساس در گزارش‌ها**: لاگ‌های برنامه و دکمه **Copy Sanitized Debug Info** کلیدهای API، توکن‌های Bearer و اطلاعات حساس URL را به‌صورت خودکار پاک می‌کنند.

## مشارکت و مجوز

برای گزارش باگ، پیشنهاد ویژگی یا ارسال Pull Request به [CONTRIBUTING.md](CONTRIBUTING.md) و برای گزارش خصوصی مسائل امنیتی به [SECURITY.md](SECURITY.md) مراجعه کنید.

این پروژه با [مجوز MIT + NO CLAUDE (MITNC-1.0)](LICENSE) منتشر می‌شود. این مجوز حقوقی مشابه MIT می‌دهد و شرکت Anthropic و سایر طرف‌های تعریف‌شده در بند ۲ را مستثنا می‌کند. در بازنشر پروژه و آثار مشتق از آن باید این استثنا حفظ شود.

</div>
