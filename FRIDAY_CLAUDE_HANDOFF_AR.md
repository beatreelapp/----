# تسليم العمل إلى Claude يوم الجمعة — الشخصية الجديدة

## الحالة بتاريخ 25 نوفمبر 2026
- مشروع GitHub الوحيد المسموح: `beatreelapp/----`. لا تلمس بقية المستودعات، وبالأخص BeatReel.
- موقع المعاينة: https://beatreelapp.github.io/----/
- GitHub Actions يتصل بـ Modal عبر `MODAL_TOKEN_ID` و`MODAL_TOKEN_SECRET` في Actions Secrets؛ لا تطبع قيمهما.
- تجربة Blender v0.1 نجحت في التشغيل، لكنها مجرد بلوكات مبسطة ولا تحقق الواقعية المطلوبة.
- تجري تجربة v0.2 باستخدام أصل Blender Studio الرسمي `Body Female - Realistic` من المكتبة `human-base-meshes-bundle-v1.4.1.zip` (CC0).
- سكربت البناء: `modal/build_official_body_v02.py`. التشغيل: `modal/run_official_body_v02.py`. Workflow: `.github/workflows/official-body-v02.yml`.
- المفتش: `modal/inspect_human_bundle_blender.py` و`modal/run_human_inspector.py`. ما زال يحتاج مراجعة المخرجات.
- لا تفترض نجاح v0.2 دون نتيجة ناجحة في Actions وملفات .blend و.glb وتقرير وصور.

## القواعد التي لا تقبل التفاوض
اقرأ `CHARACTER_NON_NEGOTIABLE_RULES_AR.md` قبل أي تعديل:
1. الجسم منفصل عن الملابس تماماً؛ لا تدمج ولا تلصق الملابس بالجسم.
2. وضعية T دقيقة: الذراعان ممدودتان، الساقان متباعدتان قليلاً، الأصابع غير متلاصقة.
3. شعر مرفوع / منفصل.
4. نسب واقعية وجسم أنثوي جذاب ومتوازن، خصر واضح؛ لا تضحية بصحة التشريح لصالح الانطباع البصري.
5. بناء الشبكة الصحيحة ثم تفاصيل الوجه والبشرة، والأسنان وفق فحص مكتبة الأصول، ثم rig/weight painting واختبارات الحركة.
6. الروبن الأصلية ليست هذه الشخصية، ولا يجوز الكتابة فوق ملفاتها.

## أول عمل في الجلسة التالية
1. افحص نجاح اختبار Official Body Base v0.2، واقرأ تقرير `body_report_v02.json` وصور الجهات الثلاث.
2. تأكد أن الجسم هو أصل Realistic Female الفعلي، لا جسم v0.1 المكوّن من أشكال بدائية.
3. قيّم T-Pose، سلامة الشبكة، توازن الخصر والحوض، التصادم، والمواد؛ اكتب الأخطاء مع قياسات وصور.
4. أصلح عيوب البناء على نسخة جديدة، ثم أنشئ ملف Blender قابل للتحرير مع GLB للمعاينة.
5. لا تعد المستخدم بواقعية نهائية حتى تكتمل المراجعة.

## اقتصاد الرصيد
Modal له حد استخدام وضعه المستخدم في لوحة الحساب. لا تبدأ Jobs متكررة أو GPU أو تخزين دائم دون ضرورة. GitHub Actions artifacts مؤقتة؛ يجب حفظ نسخ المراحل المهمة خارجها بطريقة آمنة مناسبة قبل انتهاء الاحتفاظ.

## المراجع
- Blender official asset bundle, CC0: https://www.blender.org/download/demo-files/
- User-provided reference: adult female character turnaround in metallic blue two-piece swimsuit, long raised ponytail. Ensure any visual fidelity work is based on the actual reference file, not a guessed description.
