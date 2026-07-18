# MediMatch — İlaç Sorgulama Sistemi

MediMatch; Excel/CSV ilaç verilerini MongoDB ve Elasticsearch'e aktaran, ilaç arama,
ATC/etkin madde tabanlı muadil bulma ve ilaç-ilaç etkileşimi kontrolü sunan bir
FastAPI servisidir. Kibana veri görünümleri Docker kurulumu sırasında otomatik oluşur.

> Bu yazılım eğitim ve portföy amaçlıdır; klinik karar veya sağlık profesyoneli
> değerlendirmesinin yerine geçmez.

## Mimari

- **Pandas:** CSV/XLSX okuma, sütun eşleme, temizleme ve parça bazlı aktarım
- **MongoDB:** ilaçların ve etkileşim kayıtlarının kalıcı/kanonik deposu
- **Elasticsearch:** yazım toleranslı metin araması ve ATC/etkin madde filtreleri
- **FastAPI:** arama, muadil ve etkileşim REST API'si
- **Kibana:** `medimatch-drugs` ve `medimatch-interactions` veri görünümleri
- **Docker Compose:** tüm servislerin tek komutla çalıştırılması

## Hızlı başlangıç

```bash
cp .env.example .env
docker compose up -d --build
```

Kurumsal proxy/antivirüs nedeniyle PyPI sertifika doğrulaması build sırasında hata
verirse yalnızca o build için güvenilir host argümanı kullanılabilir:

```powershell
docker compose build --build-arg "PIP_TRUSTED_HOST=pypi.org files.pythonhosted.org"
docker compose up -d
```

Windows PowerShell'de ilk satır yerine:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
```

Servisler:

- Kullanıcı arayüzü: http://localhost:8000
- API dokümantasyonu: http://localhost:8000/docs
- Sağlık kontrolü: http://localhost:8000/health
- Elasticsearch: http://localhost:9200
- Kibana: http://localhost:5601

## Veri aktarımı

Tıp Atlası phpMyAdmin JSON dışa aktarımını önce MediMatch CSV biçimine dönüştürün:

```bash
python scripts/convert_ilac_json.py --input data/ilac.json --output data/drugs.csv
```

Bu işlem ham JSON'u değiştirmez; barkod, ATC, etkin madde, ürün adı, kategori ve
açıklama alanlarını UTF-8 CSV olarak üretir ve veri kalite sayılarını raporlar.

Dosyaları `data/` klasörüne koyup araç profilindeki importer servisini çalıştırın:

```bash
docker compose --profile tools run --rm importer \
  --drugs /data/drugs.xlsx \
  --interactions /data/interactions.csv \
  --chunk-size 1000
```

Bu projede yüklenen gerçek DDI dosyaları:

- `data/DDI_data.csv`: 222.696 ham ilaç-ilaç etkileşim satırı, 114 farklı `interaction_type`
- `data/DDI_types.xlsx`: 114 orijinal DDI tipi
- `data/DDI_types_merged.xlsx`: 20 birleştirilmiş ana DDI kategorisi

DrugBank v5.1 tabanlı Mendeley DDI dosyasını aktarmak için:

```bash
docker compose --profile tools run --rm importer \
  --interactions /data/DDI_data.csv \
  --chunk-size 5000
```

Komut tekrar çalıştırılabilir; kayıtlar `drug_id` ve `interaction_id` üzerinden upsert
edilir. CSV dosyaları gerçek parçalar hâlinde okunur. Excel dosyaları Pandas/openpyxl
sınırlaması nedeniyle belleğe alındıktan sonra aktarım parçalarına bölünür.

### İlaç dosyası sütunları

Zorunlu alan yalnızca ilaç adıdır. Kimlik verilmezse deterministik bir kimlik üretilir.
Türkçe ve İngilizce yaygın sütun adları otomatik tanınır.

| Alan | Örnek kabul edilen sütunlar |
|---|---|
| Kimlik | `drug_id`, `ilac_id`, `id` |
| İlaç adı | `name`, `drug_name`, `ilac_adi`, `urun_adi` |
| Barkod | `barcode`, `barkod`, `gtin` |
| DrugBank ID | `drugbank_id`, `drugbank`, `db_id` |
| Etkin madde | `active_ingredient`, `etkin_madde`, `etken_madde` |
| ATC | `atc_code`, `atc`, `atc_kodu` |
| Diğer | `strength`, `dosage_form`, `route`, `manufacturer`, `prescription_type` |

Birden fazla etkin madde veya ATC kodu `;` ya da `|` ile ayrılabilir. Tanınmayan
sütunlar MongoDB belgesindeki `metadata` alanında korunur.

### Etkileşim dosyası sütunları

`drug_a`, `drug_b` ve `interaction_type` zorunludur. Alternatif olarak
`drug1`/`drug2`, `ilac_1`/`ilac_2`, `source_drug`/`target_drug` adları kullanılabilir.
İsteğe bağlı alanlar: `drug_a_id`, `drug_b_id`, `description`, `severity`, `source`.

## API örnekleri

```bash
# Metin araması
curl "http://localhost:8000/api/v1/drugs/search?q=parasetamol"

# ATC öneki ve etkin madde filtresi
curl "http://localhost:8000/api/v1/drugs/search?atc_code=N02&active_ingredient=parasetamol"

# İlaç detayı ve muadilleri
curl "http://localhost:8000/api/v1/drugs/869000000001"
curl "http://localhost:8000/api/v1/drugs/869000000001/equivalents"

# İki ilaç arasındaki etkileşim
curl "http://localhost:8000/api/v1/interactions?drug_a=Warfarin&drug_b=Aspirin"

# Bir listedeki tüm benzersiz çiftleri kontrol et
curl -X POST "http://localhost:8000/api/v1/interactions/check" \
  -H "Content-Type: application/json" \
  -d '{"drugs":["Warfarin","Aspirin","Ibuprofen"]}'
```

Muadil skoru etkin madde eşleşmesine 70, ATC eşleşmesine 30, doz ve forma beşer
puan verir. Bu skor teknik bir benzerlik göstergesidir, tıbbi eşdeğerlik onayı değildir.

## Yerel geliştirme ve test

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements-dev.txt
pytest
ruff check .
```

API'nin yerel çalışması için MongoDB ve Elasticsearch adreslerini `.env` içinde
`localhost` olarak değiştirin veya yalnızca altyapıyı Docker ile başlatın:

```bash
docker compose up -d mongo elasticsearch kibana kibana-setup
uvicorn app.main:app --reload
```
