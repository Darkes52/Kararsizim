# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Proje

**Kararsızım**: kullanıcıların 2–5 seçenekli anket açtığı, herkesin (üye olmayanlar dahil) oyladığı bir web uygulaması prototipi. Django 5.2 + sunucu tarafı template'ler + saf HTML/CSS/JS; veritabanı Supabase (yalnızca Postgres), yayın Vercel.

**Ürün kararlarının, veri modelinin, URL'lerin, tasarım rehberinin ve faz planının tek kaynağı [docs/kararsizim.md](docs/kararsizim.md).** Özellik yazmadan önce ilgili bölümü oku; bir karar değişirse o dosyayı da güncelle.

Geliştirme fazlar halinde ilerler (Bölüm 9). Yalnızca istenen fazın kapsamını uygula; hangi fazda olunduğunu koda bakarak belirle.

## Komutlar

Python 3.14, sanal ortam `.venv` (Windows). Linter veya formatter kurulu değil.

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```
```powershell
.venv\Scripts\python manage.py runserver
```
```powershell
.venv\Scripts\python manage.py check
```
```powershell
.venv\Scripts\python manage.py makemigrations
```
```powershell
.venv\Scripts\python manage.py migrate
```
```powershell
.venv\Scripts\python manage.py test
```

Tek bir uygulama, sınıf veya test metodu:

```powershell
.venv\Scripts\python manage.py test polls.tests.SinifAdi.test_metot_adi
```

## Veritabanı: hangi komut nereye bağlanır

[config/settings.py](config/settings.py) veritabanını şöyle seçer:

- `manage.py test` → her zaman SQLite.
- Diğer komutlar, `.env` içinde `DATABASE_URL` doluysa → **gerçek Supabase** (transaction pooler, port 6543). Parola ayrı `DATABASE_PASSWORD` satırında olabilir. `migrate` canlı veritabanını değiştirir.
- `DATABASE_URL` boş ve `DEBUG=True` → sessizce yerel `db.sqlite3`. `migrate` öncesi hangisine bağlı olduğunu doğrula.
- `DEBUG=False` iken `DATABASE_URL` veya `SECRET_KEY` eksikse uygulama bilerek açılmaz.

Supabase `public` şemasını Data API ile dışarı açtığı için, tüm Django tablolarında RLS açık olmalı (policy eklenmeden). Bunu `polls/security.py` her `migrate` sonunda otomatik yapar. Django `postgres` rolüyle bağlandığından etkilenmez. Supabase Auth ve supabase-js kullanılmaz; kimlik doğrulama Django'nundur.

## Birden çok dosyayı ilgilendiren kurallar

- **Özel kullanıcı modeli:** `accounts.User` ve `AUTH_USER_MODEL`, projedeki ilk `migrate`'ten önce tanımlanmış olmalı.
- **Oy kimliği:** her oy bir `voter_key` taşır (`u:<id>` üye, `a:<uuid>` imzalı `kz_voter` çerezi) ve `(poll, voter_key)` benzersizdir. Üye için çerezdeki misafir anahtarı da kontrol edilir (docs Bölüm 4.5).
- **E-posta gizliliği:** e-posta adresi public template'lerde, JSON yanıtlarında veya log'da yer almaz; yalnızca kişinin kendi `/hesabim/` sayfalarında görünür.
- **Statik dosyalar:** lokalde WhiteNoise `static/` klasöründen doğrudan sunar; Vercel'de build sırasında `collectstatic` çalışır ve CDN sunar. Ortam `VERCEL` değişkeniyle ayrılır.

## Çalışma kuralları

- Kod ve değişken adları İngilizce, kullanıcıya görünen tüm metinler Türkçe.
- Yeni bağımlılık eklemeden önce sor; frontend framework'ü veya build aracı ekleme.
- Her faz sonunda testleri çalıştır, kısa bir özet ver ve commit mesajı öner.
