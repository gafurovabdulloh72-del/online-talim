# Turk Tili Kursi — Online platforma

Och rang, qizil urg'u, hero/landing dizaynidagi to'liq ishlaydigan kurs platformasi.
Python (Flask) + SQLite + HTML/CSS/JS. Admin paneli, modal orqali ro'yxatdan o'tish,
video darslar, modullar, imtihonlar va tahrirlanadigan matnlar bilan.

---

## 1. Kompyuterda ishga tushirish (test uchun)

```bash
# 1. Kutubxonalarni o'rnating
pip install -r requirements.txt

# 2. Saytni ishga tushiring
python app.py
```

Brauzerda oching:
- Sayt:        http://127.0.0.1:5000
- Admin panel: http://127.0.0.1:5000/admin

**Admin login:** `941434499`
**Admin parol:** `Abdulloh1222`

Birinchi ishga tushirganda baza (`kurs.db`) avtomatik yaratiladi va
namuna kurslar (Bepul darsimiz + Turk tili kursi) qo'shiladi.

---

## 2. Imkoniyatlar

### Foydalanuvchi uchun
- Bosh sahifada hero bo'lim, statistikalar (o'quvchilar/darslar/baho — admin tahrirlaydi)
- Bepul darsni bosganda **modal oyna** ochiladi: "Bepul darsni ko'rish uchun ro'yxatdan o'ting" —
  sahifa o'zgarmaydi, ustiga karta chiqadi (parolni ko'rsatish ko'z tugmasi bilan)
- Ro'yxatdan o'tgach faqat **bepul** deb belgilangan darslar ochiq bo'ladi
- Pullik kursni admin ruxsat bergach to'liq ko'radi; ruxsatsiz darslar "qulflangan" ko'rinadi
- Video, modullar, dars progressi, imtihon topshirish

### Admin uchun (`/admin`)
- Bo'lim/kurs qo'shish, tahrirlash, o'chirish (bepul yoki pullik)
- Modul qo'shish/tahrirlash/o'chirish — istalgancha
- Dars qo'shish/tahrirlash/o'chirish — video link yoki fayl yuklash
- Har bir darsni "bepul" deb belgilash — bosh sahifadagi "Bepul darslar" katakchalarida
  avtomatik chiqadi (qaysi kursga tegishli bo'lishidan qat'i nazar)
- Har bir darsdan keyin imtihon qo'shish yoki qo'shmaslik (ixtiyoriy)
- Foydalanuvchi qo'shish, parol berish, pullik kursga ruxsat ochish
- **Saytdagi har qanday matnni tahrirlash** (hero sarlavha, statistikalar, login, footer va h.k.) — `/admin/texts`

---

## 3. Video joylash

Admin panelda dars qo'shganda 2 xil yo'l bor:
1. **YouTube/Vimeo link** — embed shaklida qo'ying:
   `https://www.youtube.com/embed/VIDEO_ID`
   (oddiy YouTube linkni qo'ysangiz ham avtomatik embedga o'tadi)
2. **Video fayl yuklash** — `.mp4` faylni to'g'ridan-to'g'ri yuklang
   (fayl `static/uploads/` ga saqlanadi).

> Katta videolar uchun YouTube (yopiq/unlisted) tavsiya etiladi — server joyi va tezligi uchun yaxshiroq.

> **Eslatma:** Namuna (demo) ma'lumotlardagi videolar — bu shunchaki YouTube havola
> placeholder'i. O'zingizning haqiqiy darslaringizni qo'yganda, admin panelda
> shu darsni tahrirlab, haqiqiy YouTube/Vimeo embed havolasini yoki video faylni
> yuklang.

---

## 4.1. Bosh sahifadagi matnlarni o'zgartirish

`/admin/texts` bo'limida quyidagilarni tahrirlash mumkin: hero sarlavha va kichik matn,
ikkita tugma matni, statistikalar (o'quvchilar/darslar/baho — bular qo'lda kiritiladigan
raqamlar, real vaqtda hisoblanmaydi), "Bepul darslar" va "Kurslar" bo'lim sarlavhalari,
modal oyna matni, footer va h.k. Har qanday matnni o'zgartirsangiz, saytda darrov
ko'rinadi (sahifani qayta yuklash kifoya).

---

## 4. Imtihon qo'shish

Dars yonidagi **Imtihon** tugmasini bosing → "+ Savol qo'shish" →
savol, variantlar va to'g'ri javobni belgilang → "Imtihonni saqlash".
Imtihonsiz qoldirish uchun — "Hammasini tozalash" tugmasi.

---

## 5. Internetga chiqarish (boshqalar ulanishi uchun)

Sayt Python serverini talab qiladi, shuning uchun oddiy hosting yetmaydi.
Tavsiya etiladigan variantlar:

### A) Eng oson — Render.com (bepul rejasi bor)
1. Loyihani GitHub'ga yuklang.
2. Render.com'da **New → Web Service** → repozitoriyni ulang.
3. Sozlamalar:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
4. Environment'ga `SECRET_KEY` qo'shing (ixtiyoriy lekin tavsiya).
5. Deploy bosing — sizga `https://...onrender.com` linki beriladi.
   Shu linkni hammaga berishingiz mumkin.

### B) PythonAnywhere / Railway / Fly.io
Xuddi shunday — `gunicorn app:app` orqali ishga tushiriladi.

### C) O'z VPS serveringizda (Ubuntu)
```bash
pip install -r requirements.txt
gunicorn -w 2 -b 0.0.0.0:8000 app:app
# oldiga Nginx qo'yib, domenni ulang
```

> **Muhim:** Productionda `app.py` ichidagi `SECRET_KEY` ni o'zgartiring
> va `debug=True` ni `False` qiling.

---

## 6. Fayllar tuzilishi

```
turk_kurs/
├── app.py              # Backend (Flask) — barcha logika va baza
├── requirements.txt    # Python kutubxonalari
├── kurs.db             # SQLite baza (avtomatik yaratiladi)
├── templates/          # HTML sahifalar
│   ├── base.html, catalog.html, course.html
│   ├── login.html, register.html, exam.html
│   └── admin/          # Admin panel sahifalari
└── static/
    ├── css/style.css   # Dizayn + animatsiyalar
    ├── js/main.js      # Interaktivlik
    └── uploads/        # Yuklangan videolar/rasmlar
```

---

## 7. Xavfsizlik eslatmalari

- Admin login/parol `app.py` boshida turibdi — o'zgartirib qo'ying.
- `SECRET_KEY` ni environment variable orqali bering.
- Productionda HTTPS (Render/Nginx avtomatik beradi) ishlating.
- Baza zaxirasini (`kurs.db`) vaqti-vaqti bilan saqlab turing.
