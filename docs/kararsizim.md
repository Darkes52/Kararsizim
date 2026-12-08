# Kararsızım — Proje Planı ve Claude Code Rehberi

> Bu dosya, **Kararsızım** web uygulamasının tüm detaylarını içerir. Dosya `docs/kararsizim.md` konumunda durur; Claude Code ile çalışırken her fazda ilgili bölümü referans göster.
> Örnek kullanım: `@docs/kararsizim.md dosyasını oku ve Faz 1'i uygula.`

---

## 1. Proje Özeti

**Kararsızım**, kullanıcıların kararsız kaldıkları konularda topluluğa danışmak için anket açtığı, herkese açık bir oylama platformudur.

- Örnek soru: *"Bugün sinemaya mı gitsem, restorana mı?"*
- Her ankette **en az 2, en fazla 5** seçenek bulunur.
- **Takip (follow) mekanizması yoktur.** Platformdaki tüm anketler herkese görünür.
- **Üye olmayanlar** anketleri görebilir ve oy kullanabilir.
- **Anket oluşturmak** için üyelik zorunludur.
- Anketlerde oluşturan kişinin **kullanıcı adı** görünür; **e-posta adresi hiçbir yerde görünmez.**

**Hedef:** Önce çalışan, sade bir **prototip**. Gereksiz karmaşıklıktan kaçınılacak; özellikler sonraki adımlarda eklenecek.

---

## 2. Teknoloji Yığını

| Katman | Teknoloji | Not |
|---|---|---|
| Dil | Python 3.14 | |
| Backend | Django 5.2 (LTS) | Django template'leri ile sunucu tarafı render |
| Veritabanı | Supabase (PostgreSQL) | **Sadece Postgres olarak** kullanılacak. Supabase Auth / supabase-js **kullanılmayacak**. |
| Kimlik doğrulama | Django'nun kendi auth sistemi | Özel `User` modeli (e-posta + kullanıcı adı) |
| Frontend | Saf HTML + CSS + JavaScript | Framework yok, build adımı yok, aynı repo içinde (`templates/` + `static/`) |
| Statik dosyalar | WhiteNoise | |
| Deployment | Vercel (Python runtime) | |

**Python paketleri (requirements.txt):**
```
Django>=5.2,<5.3
psycopg[binary]>=3.2
dj-database-url>=2.2
python-dotenv>=1.0
whitenoise>=6.7
```

**Kullanılmayacaklar (prototip için bilinçli olarak dışarıda):** Django REST Framework, React/Vue, Tailwind build süreci, Celery, Redis, Docker, e-posta doğrulama, sosyal giriş.

---

## 3. Proje Klasör Yapısı

```
kararsizim/
├── docs/
│   └── kararsizim.md         # bu dosya
├── manage.py
├── requirements.txt
├── vercel.json
├── .env.example
├── .gitignore
├── config/                   # Django proje ayarları
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py               # Vercel giriş noktası (app = application)
├── accounts/                 # kullanıcı modeli, kayıt, giriş, çıkış
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   └── admin.py
├── polls/                    # anket, seçenek, oy
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   └── utils.py              # anonim oy kimliği vb.
├── templates/
│   ├── base.html
│   ├── partials/
│   │   ├── navbar.html
│   │   └── poll_card.html
│   ├── accounts/
│   │   ├── register.html
│   │   └── login.html
│   └── polls/
│       ├── home.html
│       ├── detail.html
│       ├── create.html
│       └── user_polls.html
└── static/
    ├── css/style.css
    ├── js/main.js
    └── img/ (logo, favicon)
```

---

## 4. Veri Modeli

### 4.1 `accounts.User` (özel kullanıcı modeli — `AbstractUser`'dan türetilir)
| Alan | Tip | Kural |
|---|---|---|
| `username` | CharField(30) | Benzersiz, 3–30 karakter, sadece İngilizce harf/rakam/`_`/`.` (en az bir harf veya rakam); büyük-küçük harf duyarsız benzersiz olmalı |
| `email` | EmailField | **Benzersiz, zorunlu**, asla public sayfalarda gösterilmez |
| `password` | (Django) | Django'nun şifre doğrulayıcıları açık, min. 8 karakter |
| `date_joined` | (Django) | |

- `settings.AUTH_USER_MODEL = "accounts.User"` — **ilk migration'dan önce** ayarlanmalı.
- Giriş: **e-posta + parola** ile yapılır (özel authentication backend veya formda e-postadan kullanıcıyı bulma).

### 4.2 `polls.Poll`
| Alan | Tip | Kural |
|---|---|---|
| `author` | FK → User | `on_delete=CASCADE`, `related_name="polls"` |
| `question` | CharField(200) | Zorunlu, min. 5 karakter |
| `description` | TextField(500) | Opsiyonel, kısa açıklama |
| `created_at` | DateTimeField | `auto_now_add` |
| `is_active` | BooleanField | Varsayılan `True` (sahibi anketi kapatabilir) |

- Sıralama varsayılanı: `-created_at`.
- Yardımcı: `total_votes` (annotate ile hesaplanır, alan olarak tutulmaz).

### 4.3 `polls.Option`
| Alan | Tip | Kural |
|---|---|---|
| `poll` | FK → Poll | `related_name="options"`, CASCADE |
| `text` | CharField(100) | Zorunlu |
| `order` | PositiveSmallIntegerField | 0–4, gösterim sırası |

- Bir ankette **2–5 seçenek** zorunlu (form + view seviyesinde doğrulanır).
- Aynı ankette tekrar eden seçenek metni olamaz (büyük/küçük harf duyarsız).

### 4.4 `polls.Vote`
| Alan | Tip | Kural |
|---|---|---|
| `poll` | FK → Poll | CASCADE (sorgu kolaylığı için) |
| `option` | FK → Option | CASCADE |
| `user` | FK → User, null=True | Giriş yapmış kullanıcı ise dolu |
| `voter_key` | CharField(64) | `"u:<user_id>"` veya `"a:<anonim_uuid>"` |
| `created_at` | DateTimeField | `auto_now_add` |

- **Kısıt:** `UniqueConstraint(fields=["poll", "voter_key"])` → bir kişi bir ankete yalnızca 1 oy.
- Oy değiştirme prototipte **yok** (ileride eklenebilir).

### 4.5 Anonim oy mantığı (prototip seviyesi)
- Üye olmayan ziyaretçiye ilk oyunda `kz_voter` adlı, **imzalı** (`set_signed_cookie`), 1 yıl geçerli, `HttpOnly`, `SameSite=Lax` bir UUID çerezi atanır.
- `voter_key = "a:" + uuid`.
- Giriş yapmış kullanıcı için `voter_key = "u:" + user.id`.
- Giriş yapmış kişinin tarayıcısında `kz_voter` çerezi varsa o anahtarla verilmiş oy da kontrol edilir; misafirken oy verdiği ankete üye olarak ikinci kez oy veremez.
- Not: Çerez silinerek tekrar oy verilebilir; prototip için kabul edilebilir. İleride IP hash + rate limit eklenecek (bkz. Bölüm 10).

---

## 5. Sayfalar ve URL'ler

| URL | View | Erişim | Açıklama |
|---|---|---|---|
| `/` | `home` | Herkes | Anket akışı. Sekmeler: **Yeni** (varsayılan) ve **Popüler** (toplam oya göre). Sayfalama: 10'ar. |
| `/anket/<id>/` | `poll_detail` | Herkes | Soru, açıklama, yazarın kullanıcı adı, seçenekler; oy verdiyse sonuçlar |
| `/anket/<id>/oy/` | `vote` (POST) | Herkes | Oy kaydı. JSON döner (fetch ile), JS yoksa form fallback → redirect |
| `/anket/yeni/` | `poll_create` | **Sadece üyeler** | Anket oluşturma formu |
| `/anket/<id>/kapat/` | `poll_close` (POST) | Sadece sahibi | Anketi oylamaya kapatır |
| `/anket/<id>/sil/` | `poll_delete` (POST) | Sadece sahibi | Onay sonrası siler |
| `/u/<username>/` | `user_polls` | Herkes | O kullanıcının anketleri (sadece kullanıcı adı görünür) |
| `/kayit/` | `register` | Misafir | E-posta, kullanıcı adı, parola, parola tekrar |
| `/giris/` | `login` | Misafir | E-posta + parola |
| `/cikis/` | `logout` (POST) | Üye | |
| `/hesabim/` | `account` | Üye | Kendi bilgileri: kullanıcı adı, e-posta, üyelik tarihi, sayılar |
| `/hesabim/duzenle/` | `edit_profile` | Üye | Kullanıcı adı ve e-posta değiştirme (mevcut parola istenir) |
| `/hesabim/parola/` | `password` | Üye | Parola değiştirme |
| `/hesabim/sil/` | `delete_account` | Üye (yönetici hariç) | Parola onayıyla hesabı ve anketlerini siler; verdiği oylar isimsiz kalır |
| `/oylarim/` | `voted_polls` | Üye | Oy verdiği anketler |
| `/admin/` | Django admin | Superuser | |

**Davranış kuralları:**
- Üye olmayan kişi "Anket Oluştur"a tıklarsa → `/giris/?next=/anket/yeni/` sayfasına yönlendirilir, üstte "Anket oluşturmak için giriş yap ya da üye ol" mesajı.
- Kayıt sonrası otomatik giriş yapılır ve ana sayfaya yönlendirilir.
- Kapalı ankete oy verilemez; "Bu anket oylamaya kapandı" etiketi gösterilir.
- Seçeneğe dokunulduğu anda oy kaydedilir; ayrı bir "Oy Ver" butonu ya da onay adımı yoktur.
- Şifre sıfırlama prototipte yok; gerekirse parola admin panelinden değiştirilir.
- Oy verilmemiş ankette sonuçlar gizli; seçenekler tıklanabilir butonlar şeklinde. Oy verildikten sonra her seçenek için **yüzde çubuğu + oy sayısı** gösterilir, kullanıcının seçtiği vurgulanır.
- Anket sahibi kendi anketinin sonuçlarını oy vermeden de görebilir.
- Kapanan anketin sonuçlarını oy vermemiş olanlar dahil herkes görebilir.
- Prototipte "şikayet et" özelliği yok; uygunsuz anketler admin panelinden silinir.
- `email` alanı public sayfalarda ve JSON yanıtlarında kullanılmaz; yalnızca kişinin kendi `/hesabim/` sayfalarında görünür.

---

## 6. Arayüz / Tasarım Rehberi

**Hedef kitle:** Genç kullanıcılar. **His:** Eğlenceli, enerjik ama temiz ve ferah.

### 6.1 Genel ilkeler
- **Açık arka plan** + **canlı renkler**, renklerin açık tonları (tint) yüzeylerde kullanılır.
- Bol boşluk, yuvarlatılmış köşeler (kartlar `16px`, butonlar `999px` pill), yumuşak gölgeler.
- Mobil öncelikli (mobile-first) tasarım; tek sütun → geniş ekranda ortalanmış max `720px` içerik.
- Tüm metinler **Türkçe**.

### 6.2 Renk paleti (CSS değişkenleri)
```css
:root {
  --bg: #FBF8FF;            /* çok açık lila-beyaz arka plan */
  --surface: #FFFFFF;
  --text: #1E1B2E;
  --text-muted: #6B6780;
  --border: #ECE6F7;

  --primary: #7C3AED;       /* canlı mor */
  --primary-tint: #F1EAFE;
  --accent-pink: #EC4899;
  --accent-pink-tint: #FDE7F3;
  --accent-orange: #F97316;
  --accent-orange-tint: #FFEEDD;
  --accent-cyan: #06B6D4;
  --accent-cyan-tint: #DDF7FC;
  --accent-lime: #84CC16;
  --accent-lime-tint: #EEF9D8;

  --gradient: linear-gradient(135deg, #7C3AED 0%, #EC4899 55%, #F97316 100%);
  --radius: 16px;
  --shadow: 0 6px 24px rgba(124, 58, 237, 0.08);
}
```
- 5 seçenek için sırayla 5 renk kullanılır: mor, pembe, turuncu, camgöbeği, yeşil. Her seçenek butonu kendi renginin **tint** arka planına, sonuç çubuğu ise **tam rengine** sahiptir.
- Ana CTA ("Anket Oluştur", "Üye Ol") butonları `--gradient` arka planlı, beyaz yazılı.

### 6.3 Tipografi
- Font: **Plus Jakarta Sans** (Google Fonts), yedek: `system-ui, sans-serif`.
- Başlıklar `700–800` ağırlık, gövde `400–500`.
- Logo: "Kararsızım" kelimesi gradient metin (`background-clip: text`) + küçük 🤔 ya da "?" ikonu.

### 6.4 Bileşenler
- **Navbar:** Solda logo, sağda: (misafir) "Giriş Yap" + "Üye Ol"; (üye) "Anket Oluştur" (gradient pill), "👤 Hesabım", "Çıkış Yap".
- **Anket kartı:** Soru (kalın), yazar `@kullaniciadi` · göreli zaman ("3 saat önce" → `timesince`), toplam oy rozeti, seçenekler önizlemesi ya da "Oyla →" butonu.
- **Oylama:** Seçeneğe tıklanınca fetch ile POST; başarılıysa çubuklar 0'dan yüzdesine **animasyonla** dolar (CSS `transition: width .6s ease`).
- **Anket oluşturma formu:** Başlangıçta 2 seçenek alanı; "+ Seçenek ekle" butonu (5'e ulaşınca gizlenir); 2'den fazla seçenekte her alanın yanında "×" kaldır butonu. Canlı karakter sayacı.
- **Boş durum:** "Henüz anket yok. İlk kararsızlığı sen paylaş!" + CTA.
- **Mesajlar (Django messages):** Sağ üstte veya üstte renkli, birkaç saniyede kaybolan toast.
- Erişilebilirlik: yeterli kontrast, `:focus-visible` halkası, butonlarda `aria-label`, form hataları alanın altında.

---

## 7. Güvenlik ve Ayarlar

- `SECRET_KEY`, `DEBUG`, `DATABASE_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` **ortam değişkenlerinden** okunur (`.env` lokal, Vercel Environment Variables canlı).
- `.env` git'e **eklenmez**; `.env.example` eklenir.
- Tüm POST işlemlerinde CSRF koruması (fetch isteklerinde `X-CSRFToken` header'ı, değer çerezden okunur).
- Canlıda: `DEBUG=False`, `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`.
- Kullanıcı girdileri template'lerde otomatik escape edilir; `|safe` kullanılmaz.
- Sahiplik kontrolleri (kapatma/silme) view seviyesinde `poll.author == request.user`.

### Supabase özel notları
- Bağlantı: Supabase **Connection pooler (Transaction mode, port 6543)** URL'i `DATABASE_URL` olarak kullanılır (Vercel serverless için uygun).
- Transaction pooler ile uyum için ayarlar:
  ```python
  DATABASES["default"]["CONN_MAX_AGE"] = 0
  DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
  ```
- `sslmode=require` kullanılır.
- **Önemli:** Supabase, `public` şemasındaki tabloları Data API (PostgREST) üzerinden dışarıya açabilir. Django tabloları oluştuktan sonra tüm tablolarda **RLS etkinleştirilir (policy eklenmeden)** ya da proje ayarlarından Data API kapatılır. Django `postgres` rolüyle bağlandığı için RLS'ten etkilenmez.
- Supabase **geliştirmenin başından itibaren** kullanılır; `DATABASE_URL` lokalde `.env` dosyasından okunur.
- Testler Supabase'de değil, geçici bir **SQLite** veritabanında çalışır.
- RLS, `polls/security.py` tarafından her `migrate` sonunda tüm Django tablolarında otomatik etkinleştirilir.
- Migration'lar **lokalden** çalıştırılır: `python manage.py migrate` (Vercel build sırasında değil).

---

## 8. Deployment (Vercel)

- Vercel, `manage.py` ve `WSGI_APPLICATION` üzerinden Django'yu kendiliğinden tanır; eski `builds`/`routes` yapısı kullanılmaz.
- `vercel.json` yalnızca bölgeyi belirler: `fra1` (Supabase Frankfurt'ta).
- `.python-version` Python 3.14'ü sabitler (Vercel varsayılanı 3.12'dir).
- `STATIC_ROOT` tanımlı olduğu için Vercel build sırasında `collectstatic` çalıştırır ve statik dosyaları CDN'den sunar.
- Vercel Environment Variables: `SECRET_KEY`, `DATABASE_URL`, `DATABASE_PASSWORD`. Build de ayarları okuduğu için bunlar ilk deploy'dan önce girilmelidir.
- `DEBUG` verilmez (varsayılan `False`). Güvenli çerez ve proxy ayarları `VERCEL=1` iken kendiliğinden açılır; `ALLOWED_HOSTS` varsayılanı `.vercel.app` olur. Özel alan adı eklenirse `ALLOWED_HOSTS` ayrıca verilir.
- Migration'lar build sırasında değil, lokalden çalıştırılır.
- Kaynak kod GitHub'dadır; Vercel projesi repo'ya bağlanır.

---

## 9. Geliştirme Fazları ve Claude Code Promptları

> Her fazı **ayrı ayrı** çalıştır. Bir faz bitip kabul kriterleri sağlanmadan bir sonrakine geçme. Her faz sonunda git commit at.

---

### Faz 0 — Proje Kurulumu

**Prompt:**
```
@docs/kararsizim.md dosyasını oku. Faz 0'ı uygula:
- .venv sanal ortamını Python 3.14 ile yeniden oluştur (py -3.14), requirements.txt oluşturup paketleri kur.
- PyCharm'ın örnek dosyası main.py'yi sil; .idea/ ve .venv/ klasörlerini .gitignore'a ekle.
- "config" adında Django projesi, "accounts" ve "polls" adında iki uygulama oluştur.
- Plandaki klasör yapısını kur (templates/, static/css, static/js).
- settings.py'yi ortam değişkenlerinden okuyacak şekilde düzenle (python-dotenv, dj-database-url).
  DATABASE_URL Supabase transaction pooler adresidir (ayarlar için Bölüm 7); testler SQLite kullansın. DATABASE_URL boşsa sadece DEBUG=True iken SQLite'a düşsün.
  .env dosyasına DATABASE_URL'i ben yazacağım.
- LANGUAGE_CODE="tr", TIME_ZONE="Europe/Istanbul".
- WhiteNoise'u ekle. .env.example ve .gitignore oluştur. git init yap.
- Henüz migration çalıştırma (özel User modeli Faz 1'de gelecek).
- Sonunda runserver'ın hatasız açıldığını doğrula.
```
**Kabul kriterleri:** `python manage.py check` hatasız; proje yapısı plana uygun; `.env` git'te yok.

---

### Faz 1 — Veri Modelleri ve Admin

**Prompt:**
```
@docs/kararsizim.md Bölüm 4'e göre Faz 1'i uygula:
- accounts.User özel modelini oluştur (email benzersiz ve zorunlu, username kuralları),
  AUTH_USER_MODEL'i ayarla.
- polls uygulamasında Poll, Option, Vote modellerini plandaki alan ve kısıtlarla oluştur
  (Vote için poll+voter_key UniqueConstraint).
- Migration'ları oluştur, Supabase üzerinde çalıştır ve tüm tablolarda RLS'i etkinleştir (policy eklemeden).
- Tüm modelleri Django admin'e kaydet (Poll admin'inde Option inline olsun,
  liste görünümünde toplam oy sayısı görünsün).
- Modeller için temel testler yaz (2-5 seçenek kuralı, tek oy kısıtı).
```
**Kabul kriterleri:** Admin'den anket + seçenek eklenebiliyor; aynı `voter_key` ile ikinci oy DB seviyesinde reddediliyor; testler geçiyor.

---

### Faz 2 — Kayıt, Giriş, Çıkış

**Prompt:**
```
@docs/kararsizim.md Bölüm 4.1 ve 5'e göre Faz 2'yi uygula:
- Kayıt formu: e-posta, kullanıcı adı, parola, parola tekrar. E-posta ve kullanıcı adı
  benzersizliği (büyük/küçük harf duyarsız) kontrol edilsin, hata mesajları Türkçe olsun.
- Giriş e-posta + parola ile yapılsın. Çıkış POST ile.
- Kayıt sonrası otomatik giriş + ana sayfaya yönlendirme.
- Giriş yapmış kullanıcı /kayit/ ve /giris/ sayfalarına giderse ana sayfaya yönlendirilsin.
- base.html ve navbar'ı oluştur (şimdilik sade stil; asıl tasarım Faz 5'te).
- E-posta hiçbir public template'te kullanılmasın.
- Testleri yaz.
```
**Kabul kriterleri:** Kayıt/giriş/çıkış çalışıyor; tekrar eden e-posta/kullanıcı adı reddediliyor; navbar'da `@kullaniciadi` görünüyor.

---

### Faz 3 — Anket Oluşturma ve Listeleme

**Prompt:**
```
@docs/kararsizim.md Bölüm 5'e göre Faz 3'ü uygula:
- /anket/yeni/ : sadece üyeler (login_required, misafir uygun mesajla /giris/?next=... sayfasına).
  Form: soru, opsiyonel açıklama, 2-5 seçenek. Seçenekler JS ile dinamik eklenip çıkarılabilsin
  (başlangıçta 2 alan, en fazla 5). Sunucu tarafında da 2-5 kuralı ve tekrar eden seçenek
  kontrolü yapılsın. Kaydetme transaction.atomic içinde olsun.
- / : anket akışı, "Yeni" ve "Popüler" sekmeleri (?sirala=yeni|populer), 10'arlı sayfalama,
  N+1 sorgu olmaması için select_related/prefetch_related/annotate kullan.
- /anket/<id>/ : detay sayfası (oylama Faz 4'te; şimdilik seçenekleri listele).
- /u/<username>/ : kullanıcının anketleri.
- Sahibi için anketi kapatma ve silme (POST + onay).
- Testleri yaz.
```
**Kabul kriterleri:** Üye anket açabiliyor; misafir yönlendiriliyor; 1 veya 6 seçenekli anket reddediliyor; ana sayfa ve kullanıcı sayfası listeliyor.

---

### Faz 4 — Oylama (Üye + Misafir)

**Prompt:**
```
@docs/kararsizim.md Bölüm 4.4, 4.5 ve 5'e göre Faz 4'ü uygula:
- polls/utils.py içinde voter_key üreten yardımcı fonksiyon yaz
  (üye: "u:<id>", misafir: imzalı "kz_voter" UUID çerezi → "a:<uuid>").
- POST /anket/<id>/oy/ : seçilen option o ankete ait mi, anket aktif mi kontrol et;
  IntegrityError ile çift oyu yakala. fetch isteğine JSON yanıt dön
  (her seçenek için oy sayısı, yüzde, kullanıcının seçtiği option id), JS olmayan form
  gönderiminde detay sayfasına redirect et.
- Detay sayfası: oy verilmediyse seçenek butonları, verildiyse sonuç çubukları.
  Anket sahibi sonuçları her zaman görsün. Kapalı anket oylanamaz.
- static/js/main.js: fetch ile oy gönder (CSRF header), sonuçları sayfa yenilenmeden çiz,
  çubukları animasyonla doldur.
- Ana sayfa kartlarında kullanıcının oy verdiği anketler "Oy verdin ✓" rozeti taşısın.
- Testleri yaz (misafir oyu, üye oyu, çift oy, kapalı anket, başka ankete ait option).
```
**Kabul kriterleri:** Misafir ve üye oy verebiliyor; aynı kişi ikinci kez oy veremiyor; sonuçlar doğru yüzdelerle anında görünüyor.

---

### Faz 5 — Arayüz Tasarımı

**Prompt:**
```
@docs/kararsizim.md Bölüm 6'daki tasarım rehberine göre Faz 5'i uygula:
- static/css/style.css'i plandaki CSS değişkenleri, renk paleti ve Plus Jakarta Sans fontu
  ile baştan yaz. Framework kullanma.
- Navbar, anket kartı, seçenek butonları (her seçenek kendi renginin tint'i), sonuç çubukları,
  gradient CTA butonları, formlar, toast mesajları, boş durum ve sayfalama bileşenlerini stillendir.
- Mobil öncelikli ve responsive olsun (375px, 768px, 1280px'de kontrol et).
- Hover/focus durumları ve küçük mikro animasyonlar ekle; prefers-reduced-motion'a saygı göster.
- Gradient "Kararsızım" logosu ve favicon ekle.
- Bittiğinde sayfaları tarayıcıda açıp ekran görüntüsüyle kontrol et.
```
**Kabul kriterleri:** Tüm sayfalar tasarım rehberine uygun, mobilde düzgün, kontrast yeterli.

---

### Faz 6 — Supabase Bağlantısı ve Vercel Deployment

**Prompt:**
```
@docs/kararsizim.md Bölüm 7 ve 8'e göre Faz 6'yı uygula:
- Supabase'de bekleyen migration olmadığını ve tüm tablolarda RLS'in açık olduğunu kontrol et.
- createsuperuser için bana komutu ver (parolayı ben gireceğim).
- Bölüm 8'deki Vercel dosyalarını hazırla (önce Vercel'in güncel Django dokümanını kontrol et).
- Canlı güvenlik ayarlarını (DEBUG=False, secure cookie, proxy SSL header,
  ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS) ortam değişkenine bağla.
- Vercel'e eklenmesi gereken ortam değişkenlerinin listesini çıkar.
- Deploy adımlarını adım adım yaz; deploy'u ben onaylamadan yapma.
```
**Kabul kriterleri:** Canlı URL'de kayıt, giriş, anket oluşturma, misafir ve üye oylama çalışıyor; statik dosyalar yükleniyor; Supabase Data API üzerinden tablolar okunamıyor.

---

## 10. Sonraki Adımlar (Prototip Sonrası — Şimdilik Yapılmayacak)

- Oy değiştirme / geri alma
- Anket bitiş süresi (ör. 1 saat, 1 gün) ve otomatik kapanma
- Kategoriler/etiketler ve arama
- Anket paylaşım linki + Open Graph önizleme görseli
- Anket başına yorumlar
- Kötüye kullanım önlemleri: IP hash, rate limit, reCAPTCHA/Turnstile, raporlama
- E-posta doğrulama ve şifre sıfırlama
- Avatar ve herkese açık profil bilgisi
- Karanlık mod
- PWA desteği

---

## 11. Claude Code İçin Genel Çalışma Kuralları

- Her fazda yalnızca o fazın kapsamını uygula; sonraki fazların işini önceden yapma.
- Kod ve değişken adları **İngilizce**, kullanıcıya görünen tüm metinler **Türkçe**.
- Yeni bağımlılık eklemeden önce sor; plan dışı framework/kütüphane ekleme.
- Her fazın sonunda `python manage.py test` çalıştır ve sonucu raporla.
- Gizli bilgileri (SECRET_KEY, DATABASE_URL, parolalar) koda yazma, loglama ya da commit'leme.
- E-posta adresleri hiçbir public sayfada, JSON yanıtında veya log'da görünmemeli.
- Her faz sonunda kısa bir özet ve bir commit mesajı öner.
