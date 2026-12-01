"""Builds the branch exam question bank from the confirmed content.

python gen.py <repo>/assets/content <out>/questions.json
"""
import json
import math
import random
import re
import sys

src, out = sys.argv[1], sys.argv[2]
rnd = random.Random(20261201)
MARKS = re.compile('[‎‏‪-‮⁦-⁩]')


def clean(s):
    return MARKS.sub('', str(s or '')).strip()


def fmt(v):
    v = round(float(v), 2)
    if v == int(v):
        return f'{int(v):,}'
    return f'{v:,.2f}'.rstrip('0').rstrip('.')


def clip(s, n=170):
    s = clean(s)
    return s if len(s) <= n else s[: n - 1].rsplit(' ', 1)[0] + '…'


files = {}
for f in ['packages', 'internet', 'procedures', 'numbers', 'wallet', 'glossary', 'company']:
    files[f] = [i for i in json.load(open(f'{src}/{f}.json', encoding='utf-8'))['items']
                if i.get('status') == 'confirmed']

Q = []
seen_q = set()


def add(cat, q, answer, pool, explain='', src_title=''):
    answer = clean(answer)
    q = clean(q)
    if not answer or not q or q in seen_q:
        return
    # The answer must not be readable in the question itself.
    num = re.sub(r'[^\d.]', '', answer.split(' ')[0])
    if answer in q or (num and len(num) >= 1 and re.search(rf'(?<![\d.]){re.escape(num)}(?![\d.])', q)
                       and cat in ('pkg',) and re.match(r'^[\d.,]+', answer)):
        return

    def words(x):
        return set(re.findall(r'[\w&*#]+', x))

    wa = words(answer)
    opts = []
    for d in pool:
        d = clean(d)
        if not d or d == answer or d in opts:
            continue
        # Never two answers that could both be right.
        if d in answer or answer in d:
            continue
        wd = words(d)
        if wa and wd and len(wa & wd) / len(wa | wd) > 0.5:
            continue
        opts.append(d)
    rnd.shuffle(opts)
    # Wrong answers that look like the right one (same unit, same kind of
    # value, similar length), so the shape never gives the answer away.
    def shape(x):
        words = re.findall(r'[^\d\s.,()]+', x)
        return (words[-1] if words else '', bool(re.search(r'\d', x)))
    ua, da = shape(answer)
    def score(x):
        u, dg = shape(x)
        sc = (2 if u == ua else 0) + (1 if dg == da else 0)
        sc -= abs(len(x) - len(answer)) / max(len(answer), 1)
        return -sc
    opts.sort(key=score)
    opts = opts[:3]
    if len(opts) < 3:
        return
    seen_q.add(q)
    Q.append({'id': f'q{len(Q) + 1}', 'cat': cat, 'q': q, 'a': answer, 'd': opts,
              'x': clean(explain), 's': clean(src_title)})


def num_pool(v, unit=''):
    v = float(v)
    outs = set()
    for k in (0.7, 0.8, 0.85, 1.15, 1.2, 1.3, 1.5, 0.5, 2):
        n = v * k
        n = round(n) if v >= 10 else round(n, 2)
        if n > 0 and abs(n - v) > 1e-6:
            outs.add(fmt(n) + unit)
    return list(outs)


def facts(it):
    return [(clean(f['label_ar']), clean(f['value']), f.get('kind'), f.get('unit'))
            for f in it.get('facts', []) if clean(f.get('value')) not in ('', '-', '—')]


def disp(value, unit):
    return f'{value} {unit}' if unit else value


# ---- Packages --------------------------------------------------------------
pkgs = [i for i in files['packages'] + files['internet'] if i.get('type') == 'package']
by_cat = {}
for p in pkgs:
    by_cat.setdefault(clean(p.get('category_ar')), []).append(p)


def siblings(p):
    return [s for s in by_cat.get(clean(p.get('category_ar')), []) if s['id'] != p['id']]


for p in pkgs:
    t = clean(p['title_ar'])
    sib = siblings(p)
    others = [s for s in pkgs if s['id'] != p['id']]
    fs = facts(p)
    price_facts = [f for f in fs if f[2] == 'price']
    if price_facts:
        l, v, _, u = price_facts[0]
        pool = [disp(f[1], f[3]) for s in sib for f in facts(s) if f[2] == 'price' and f[0] == l]
        pool += num_pool(re.sub(r'[^\d.]', '', v.split()[0]) or 0, ' ' + (u or 'ج')) if re.match(r'^[\d.,]+$', v) else []
        add('pkg', f'{t}: {l} كام؟', disp(v, u), pool,
            f'{l} في {t} = {disp(v, u)}.', t)
    if p.get('price_total_egp') and p.get('price_egp'):
        tot, pr = p['price_total_egp'], p['price_egp']
        lab = next((f[0] for f in price_facts if 'شامل' in f[0]), 'شامل الضريبة')
        if 'الضرائب والرسوم' in lab:
            q = f'باقة {t} (فاتورة): العميل هيدفع كام في الشهر شامل الضرائب والرسوم؟'
        else:
            q = f'عميل عايز يشترك في {t}. يشحن كارت بكام؟'
        add('pkg', q, fmt(tot) + ' ج',
            [fmt(s['price_total_egp']) + ' ج' for s in sib if s.get('price_total_egp')] +
            [fmt(pr) + ' ج', fmt(pr * 1.14) + ' ج', fmt(tot * 1.1) + ' ج'],
            f'{lab}: {fmt(tot)} ج (سعر الباقة {fmt(pr)} ج).', t)
    for l, v, k, u in fs:
        if l.startswith('الحصة') and k == 'quantity':
            pool = [disp(f[1], f[3]) for s in sib + others for f in facts(s) if f[0] == l]
            add('pkg', f'{t}: {l} كام؟', disp(v, u), pool, f'{l} في {t}: {disp(v, u)}.', t)
            break
    for l, v, k, u in fs:
        if k == 'code' and 'اشتراك' in l:
            pool = [f[1] for s in sib + others for f in facts(s) if f[2] == 'code']
            add('codes', f'كود الاشتراك في {t}؟', v, pool, f'{t} بالكود {v}.', t)
            break
    for l, v, k, u in fs:
        if k == 'duration' and l == 'الصلاحية':
            pool = [disp(f[1], f[3]) for s in sib + others for f in facts(s) if f[0] == 'الصلاحية']
            add('pkg', f'صلاحية {t} قد إيه؟', disp(v, u), pool, f'الصلاحية: {disp(v, u)}.', t)
            break

# Best package for a budget (scenarios), per family that states card prices.
for cat, items in by_cat.items():
    priced = [p for p in items if p.get('price_total_egp') and (p.get('quota_mix') or p.get('quota_gb'))]
    if len(priced) < 4:
        continue
    key = 'quota_mix' if all(p.get('quota_mix') for p in priced) else 'quota_gb'
    if not all(p.get(key) for p in priced):
        continue
    priced.sort(key=lambda p: p['price_total_egp'])
    for i in range(1, len(priced)):
        budget = math.floor(priced[i]['price_total_egp'] + 5)
        fit = [p for p in priced if p['price_total_egp'] <= budget]
        best = max(fit, key=lambda p: p[key])
        unit = 'ميكس' if key == 'quota_mix' else 'جيجا'
        add('scen', f'عميل معاه {budget} جنيه بس للشحن، وعايز أكبر حصة ({unit}) من {cat}. ترشّحله أنهي باقة؟',
            clean(best['title_ar']), [clean(p['title_ar']) for p in priced],
            f'{clean(best["title_ar"])} بيشحن {fmt(best["price_total_egp"])} ج وهي أكبر حصة في حدود {budget} ج.', cat)

# ---- Codes and numbers -----------------------------------------------------
nums = files['numbers']
code_items = [i for i in nums if i.get('codes')]
phone_items = [i for i in nums if i.get('phones')]
all_codes = [c for i in code_items for c in i['codes']]
for it in code_items:
    t, c = clean(it['title_ar']), it['codes'][0]
    add('codes', f'العميل عايز: {t}. يطلب أنهي كود؟', c, all_codes, f'{t}: {c}.', t)
    add('codes', f'الكود {c} بيعمل إيه؟', t, [clean(o['title_ar']) for o in code_items], f'{c} = {t}.', t)
all_phones = [p for i in phone_items for p in i['phones']]
for it in phone_items:
    t, ph = clean(it['title_ar']), it['phones'][0]
    add('codes', f'{t}: العميل يكلّم أنهي رقم؟', ph, all_phones + ['16511', '7333', '888', '0800'], f'{t}: {ph}.', t)

# ---- Procedures, wallet, rules ---------------------------------------------


def procedure_questions(items, cat):
    for it in items:
        t = clean(it['title_ar'])
        others = [o for o in items if o['id'] != it['id']]
        is_case = 'case' in it['id'] or t.startswith('عميل')
        if is_case and it.get('summary_ar'):
            add('scen', f'{t}. تعمل إيه؟', clip(it['summary_ar']),
                [clip(o['summary_ar']) for o in others if ('case' in o['id'] or clean(o['title_ar']).startswith('عميل')) and o.get('summary_ar')],
                clip(it['summary_ar'], 400), t)
        for l, v, k, u in facts(it):
            # Trivia nobody is examined on (app store ids, links, emails),
            # and document lists whose options would all be "the ID card".
            if re.search(r'معرّف|معرف|رابط|لينك|إيميل|ايميل|موقع|iOS|Android|المستندات', l):
                continue
            pool = [disp(f[1], f[3]) for o in others for f in facts(o) if f[0] == l]
            if len(set(pool)) < 3:
                pool += [disp(f[1], f[3]) for o in others for f in facts(o) if f[2] == k and f[0] != l][:12]
            if re.match(r'^[\d.,]+$', v):
                pool += num_pool(v.replace(',', ''), (' ' + u) if u else '')
            add(cat, f'{t}: {l}؟', clip(disp(v, u), 140), [clip(x, 140) for x in pool], f'{l}: {disp(v, u)}.', t)
        steps = [clean(s) for s in it.get('steps_ar', [])]
        if len(steps) >= 2:
            firsts = [clean(o['steps_ar'][0]) for o in others if o.get('steps_ar')]
            add(cat, f'{t}: أول خطوة إيه؟', clip(steps[0], 140),
                [clip(s, 140) for s in steps[1:] + firsts], f'الخطوات بالترتيب: ' + ' ← '.join(clip(s, 60) for s in steps), t)
        if not is_case and it.get('summary_ar') and not it.get('facts'):
            add(cat, f'{t}: إيه الصح؟', clip(it['summary_ar']),
                [clip(o['summary_ar']) for o in others if o.get('summary_ar')], clip(it['summary_ar'], 400), t)


procedure_questions(files['procedures'], 'proc')
procedure_questions(files['wallet'], 'wallet')

# ---- Terms and company -------------------------------------------------------
terms = files['glossary'] + files['company']
for it in terms:
    if it.get('summary_ar'):
        add('terms', f'{clean(it["title_ar"])}: يعني إيه / بيعمل إيه؟', clip(it['summary_ar']),
            [clip(o['summary_ar']) for o in terms if o['id'] != it['id'] and o.get('summary_ar')],
            clip(it['summary_ar'], 400), clean(it['title_ar']))

# ---- Calculations (official rules the app uses) ------------------------------


def card_for(price):
    return math.ceil(price * 100 / 0.7 - 1e-6) / 100


for price in (13.3, 21, 35, 52, 69, 92, 120, 180):
    c = card_for(price)
    add('calc', f'باقة سعرها {fmt(price)} ج بيتخصم من الرصيد. العميل يشحن كارت بكام؟', fmt(c) + ' ج',
        [fmt(price * 1.14) + ' ج', fmt(price * 1.22) + ' ج', fmt(price + 10) + ' ج', fmt(c + 5) + ' ج'],
        f'الرصيد = الكارت × 0.7، يبقى الكارت = {fmt(price)} ÷ 0.7 = {fmt(c)} ج.', 'نسبة الشحن الرسمية')
for card in (10, 25, 50, 100, 200):
    b = card * 0.7
    add('calc', f'كارت شحن بـ {card} ج بيدي رصيد كام؟', fmt(b) + ' ج',
        [fmt(card * 0.86) + ' ج', fmt(card) + ' ج', fmt(card * 0.78) + ' ج', fmt(card * 0.65) + ' ج'],
        f'كل 100 ج كارت = 70 ج رصيد، يبقى {card} ج = {fmt(b)} ج.', 'نسبة الشحن الرسمية')


def postpaid(fee):
    return round(fee * 1.08 * 1.14 + 10 + 1.34, 2)


for fee in (120, 180, 270, 460, 820, 1170):
    tot = postpaid(fee)
    add('calc', f'باقة فاتورة رسومها {fmt(fee)} ج قبل الضريبة. العميل هيدفع كام في الشهر؟', fmt(tot) + ' ج',
        [fmt(fee * 1.14) + ' ج', fmt(round(fee * 1.08 * 1.14, 2)) + ' ج', fmt(fee * 1.22 + 10) + ' ج', fmt(fee + 11.34) + ' ج'],
        f'{fmt(fee)} × 1.08 (ضريبة الجدول) × 1.14 (القيمة المضافة) + 10 ج تنمية موارد + 1.34 ج دمغة = {fmt(tot)} ج.',
        'ضرائب الفاتورة')
add('calc', 'ضرايب ورسوم باقات الفاتورة بتتحسب إزاي؟',
    'الرسوم + 8% ضريبة جدول، وعليهم 14% قيمة مضافة، + 10 ج تنمية موارد + 1.34 ج دمغة',
    ['الرسوم + 14% بس', 'الرسوم × 1.3 زي الكارت', 'الرسوم + 22% + 10 ج',
     'الرسوم + 8% + 14% من غير رسوم ثابتة'],
    'نفس القاعدة لباقات إيميرالد وبريمو.', 'ضرائب الفاتورة')

# ---- Customer handling and complaints (from the branch procedures) ----------
service = [
    ('عميل متضايق وصوته عالي في الفرع. الترتيب الصح للتعامل معاه إيه؟',
     'الاعتراف بالمشكلة، ثم التعاطف، ثم الحل، ثم المتابعة',
     ['الحل على طول من غير ما تسمعه', 'تحوّله لخدمة العملاء 333', 'تطلب منه يهدى الأول وبعدين تتكلم',
      'التعاطف، ثم الوعد بحل في نفس اليوم'],
     'خطوات تهدئة العميل المتضايق: الاعتراف ← التعاطف ← الحل ← المتابعة.', 'التعامل مع العملاء'),
    ('أنهي جملة ماينفعش تقولها للعميل أبدًا؟', '"دي سياسة الشركة وخلاص"',
     ['"خليني أتأكد لحضرتك من المعلومة دي بالظبط"', '"هفتح لحضرتك شكوى وده رقمها"',
      '"أنا فاهم ضيق حضرتك، وحقك تمامًا"'],
     'ماتقولش: "مش شغلي"، "دي سياسة الشركة وخلاص"، أو أي وعد برسوم أو مدة مش متأكد منها.', 'التعامل مع العملاء'),
    ('العميل سألك عن رسوم أو مدة إنت مش متأكد منها. تعمل إيه؟',
     'تقوله إنك هتتأكد من المعلومة بالظبط عشان ماتديلوش معلومة غلط',
     ['تديله رقم تقريبي', 'تقوله يسأل خدمة العملاء', 'توعده بأقل مدة عشان يرتاح', 'تقوله مش متاح'],
     'في الحاجات اللي مش متأكد منها: "خليني أتأكد لحضرتك من المعلومة دي بالظبط علشان ماأديكش معلومة غلط."',
     'التعامل مع العملاء'),
    ('أول حاجة تطلبها من العميل قبل أي إجراء على الخط؟', 'البطاقة الأصلية عشان تتأكد من بيانات الخط',
     ['صورة البطاقة على الموبايل', 'رقم الخط وبس', 'آخر فاتورة', 'كود الـ PUK'],
     '"ممكن البطاقة الأصلية لو سمحت علشان أتأكد من بيانات الخط؟"', 'التعامل مع العملاء'),
    ('العميل اشتكى ومشكلته ماتحلتش في الفرع. تعمل إيه؟',
     'تفتحله شكوى وتديله رقمها، ولو ماتحلتش في المدة من حقه يصعّد لـ NTRA على 155',
     ['تقوله يرجع بكرا', 'تحوّله لفرع تاني', 'تقوله يكلم 333 وخلاص', 'توعده إنها هتتحل النهارده'],
     'الشكوى للشركة الأول وخد رقمها؛ لو ماتحلتش تتصعد لـ NTRA (155).', 'مسار الشكاوى والتصعيد'),
    ('الجهاز القومي (NTRA) بيفحص شكوى العميل في قد إيه؟', '5 أيام عمل بحد أقصى',
     ['24 ساعة', '30 يوم', '14 يوم عمل'], 'NTRA بتفحص الشكوى في 5 أيام عمل بحد أقصى.', 'مسار الشكاوى والتصعيد'),
    ('رقم الخط الساخن للجهاز القومي لتنظيم الاتصالات؟', '155', ['333', '888', '777'],
     'NTRA: تليفون 155، منصة complaints.tra.gov.eg، تطبيق My NTRA.', 'مسار الشكاوى والتصعيد'),
    ('ينفع تفعّل للعميل خدمة إضافية (VAS) من غير ما يطلبها؟', 'لأ، لازم موافقته المسبقة، ولو اتفعّلت تتلغي ويتفتح طلب استرداد',
     ['أيوه لو مجانية أول شهر', 'أيوه لو عليها عرض', 'أيوه لو الباقة بتسمح'],
     'مايجوزش تفعيل أي خدمة من غير موافقة مسبقة.', 'الخدمات المضافة'),
    ('عميل جاله اتصال بيطلب منه الـ PIN بتاع المحفظة. تقوله إيه؟',
     'الشركة عمرها ما بتطلب الـ PIN، ويغيّره فورًا', ['يديله الـ PIN لو المتصل من الشركة', 'يقفل المحفظة نهائيًا', 'يعمل بدل فاقد'],
     'نبّهه أن الشركة لا تطلب الـ PIN أبدًا، واقترح عليه تغيير الـ PIN فورًا.', 'المحفظة'),
    ('عميل فاتورة اتأخر في السداد. قبل ما الخدمة تقف لازم يتبلّغ قبلها بقد إيه؟', 'أسبوع على الأقل',
     ['يوم واحد', 'مفيش إخطار', 'شهر'], 'حقوق عميل الفاتورة: إخطار أسبوع على الأقل قبل الإيقاف.', 'حقوق عميل الفاتورة'),
    ('عميل فاتورة طالب فاتورة تفصيلية. الإلكترونية بكام؟', 'مجانًا', ['10 ج', 'نص قيمة الفاتورة', '5 ج'],
     'الفاتورة التفصيلية إلكترونية مجانًا، أو ورقية برسوم.', 'حقوق عميل الفاتورة'),
    ('عميل معترض على فاتورته. أول خطوة؟', 'تطبع الفاتورة التفصيلية وتراجعها معاه بند بند',
     ['تشيل المبلغ المعترض عليه على طول', 'تحوّله لـ NTRA', 'تقوله يدفع وبعدين يشتكي'],
     'الاعتراض على الفاتورة: راجع التفصيلية بند بند، ولو فيه خطأ افتح شكوى وادّي العميل رقمها.', 'الاعتراض على الفاتورة'),
    ('العميل خلّص طلبه. تختم إزاي؟', 'تسأله لو فيه أي حاجة تانية تقدر تساعده فيها وتشكره على زيارته',
     ['تنادي اللي بعده على طول', 'تديله رقم خدمة العملاء', 'تطلب منه يقيّم الخدمة على التطبيق'],
     'الختام: "في أي حاجة تانية أقدر أساعد حضرتك فيها؟ شكرًا لزيارتك."', 'التعامل مع العملاء'),
    ('عميل زعلان من بصمة الوجه وبيقول "ليه كل ده؟". تشرحله إزاي؟',
     'إنه قرار من الجهاز القومي عشان يحمي بياناته ومحدش يطلع خط باسمه من غيره',
     ['إنها سياسة الشركة وخلاص', 'إنها اختيارية', 'إنها للخطوط الجديدة بس ومش لازم'],
     'الإجراء بقرار من الجهاز القومي لتنظيم الاتصالات علشان يحمي بيانات العميل.', 'التعامل مع العملاء'),
]
for q, a, d, x, src_ in service:
    add('service', q, a, d, x, src_)

CATS = {
    'pkg': 'الباقات والأسعار', 'codes': 'الأكواد والأرقام', 'proc': 'إجراءات الفرع',
    'wallet': 'المحفظة (e& money)', 'scen': 'سيناريوهات العملاء', 'calc': 'حسابات الشحن والفاتورة',
    'terms': 'مصطلحات وخدمات', 'service': 'التعامل مع العملاء والشكاوى',
}
json.dump({'cats': CATS, 'questions': Q}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
from collections import Counter
print(len(Q), dict(Counter(q['cat'] for q in Q)))
