# Cevaldom OTC → BigQuery Pipeline

Scrapes all 5 OTC tabs Mon–Fri at 4 PM (Santo Domingo), loads rows into BigQuery,
and emails the Excel file automatically.

---

## 📁 Repo structure

```
your-repo/
├── .github/
│   └── workflows/
│       └── cevaldom_otc.yml     ← automation
├── cevaldom_otc_scraper.py      ← scraper + BigQuery loader
├── consultas_otc.sql            ← ready-to-use SQL queries
├── historico/                   ← auto-created Excel archive
└── README.md
```

---

## 🗄️ BigQuery table schema

| Column              | Type      | Description                          |
|---------------------|-----------|--------------------------------------|
| scrape_date         | DATE      | Date the scraper ran (partition key) |
| scrape_timestamp    | TIMESTAMP | Exact run time (Santo Domingo TZ)    |
| tipo_tabla          | STRING    | CONTADO / A PLAZO / etc.             |
| emisor              | STRING    |                                      |
| nemotecnico         | STRING    |                                      |
| isin                | STRING    |                                      |
| monto_nominal       | STRING    |                                      |
| moneda              | STRING    |                                      |
| cantidad_valores    | STRING    |                                      |
| yield_valor         | STRING    |                                      |
| precio_limpio       | STRING    |                                      |
| fecha_pacto         | STRING    |                                      |
| hora_pacto          | STRING    |                                      |
| registro_otc        | STRING    | Unique operation ID                  |
| mercado             | STRING    |                                      |
| fecha_liquidacion   | STRING    |                                      |
| tipo_operacion      | STRING    |                                      |
| estado              | STRING    |                                      |

---

## 🚀 Setup (~30 minutes total)

### PART A – Google Cloud (BigQuery)

#### Step 1 – Create a GCP project
1. Go to https://console.cloud.google.com
2. Click **Select a project → New Project**
3. Name: `cevaldom-otc` → **Create**
4. Note your **Project ID** (looks like `cevaldom-otc-123456`)

#### Step 2 – Enable BigQuery API
1. Go to https://console.cloud.google.com/apis/library/bigquery.googleapis.com
2. Click **Enable**

#### Step 3 – Create BigQuery dataset
1. Go to https://console.cloud.google.com/bigquery
2. Click your project → **Create dataset**
3. Dataset ID: `cevaldom`
4. Location: `us-central1` (or `southamerica-east1` for São Paulo, closer latency)
5. Click **Create dataset**
   *(The table `otc_operaciones` is created automatically on first run)*

#### Step 4 – Create a Service Account
This is the "robot user" that GitHub will use to write to BigQuery.

1. Go to https://console.cloud.google.com/iam-admin/serviceaccounts
2. Click **Create Service Account**
3. Name: `github-scraper`
4. Click **Create and Continue**
5. Role: **BigQuery Data Editor** → click **Continue → Done**
6. Click the service account you just created → **Keys** tab
7. **Add Key → Create new key → JSON** → Download the file
8. Open the downloaded JSON file — you'll need its contents in Step B-3

---

### PART B – GitHub

#### Step 1 – Create a private repo
1. Go to https://github.com → **New repository**
2. Name: `cevaldom-otc`, set to **Private** → **Create**

#### Step 2 – Upload files
Upload all 4 files to the repo root:
- `cevaldom_otc_scraper.py`
- `consultas_otc.sql`
- `README.md`
- Create folder `.github/workflows/` and upload `cevaldom_otc.yml` inside it

#### Step 3 – Add secrets
Go to **Settings → Secrets and variables → Actions → New repository secret**

| Secret name              | Value                                              |
|--------------------------|----------------------------------------------------|
| `GCP_SERVICE_ACCOUNT_KEY`| Paste the **entire contents** of the JSON key file |
| `BQ_PROJECT`             | Your GCP Project ID (e.g. `cevaldom-otc-123456`)  |
| `GMAIL_USER`             | Your Gmail address                                 |
| `GMAIL_APP_PASSWORD`     | Gmail App Password (see below)                     |
| `RECIPIENT_EMAIL`        | Email to receive daily reports                     |

**Getting Gmail App Password:**
1. https://myaccount.google.com/security → enable 2-Step Verification
2. https://myaccount.google.com/apppasswords → App name: `cevaldom`
3. Copy the 16-character password

#### Step 4 – Test manually
1. Repo → **Actions** tab
2. Click **Cevaldom OTC Daily Scraper**
3. Click **Run workflow → Run workflow**
4. Watch the logs (~3 min)
5. Check BigQuery console and your email ✅

---

## 🔍 Querying your data

### BigQuery web console
Go to https://console.cloud.google.com/bigquery and run any query from `consultas_otc.sql`.

### Connect to Tableau / Power BI
BigQuery has native connectors for both. Use your GCP project credentials.

### Connect with Python (pandas)
```python
from google.cloud import bigquery
import pandas as pd

client = bigquery.Client(project="your-project-id")

query = """
    SELECT *
    FROM `your-project.cevaldom.otc_operaciones`
    WHERE scrape_date = CURRENT_DATE()
"""
df = client.query(query).to_dataframe()
print(df.head())
```

---

## 💰 Cost estimate
| Resource         | Free tier          | Your usage         |
|------------------|--------------------|--------------------|
| BigQuery storage | 10 GB free         | ~1 MB/day → years  |
| BigQuery queries | 1 TB/month free    | <1 GB/month        |
| GitHub Actions   | 2,000 min/month    | ~75 min/month      |
| **Total**        | **$0**             |                    |
