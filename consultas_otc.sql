-- ============================================================
--  Cevaldom OTC – Consultas SQL de referencia
--  Tabla: `your-project.cevaldom.otc_operaciones`
--  Reemplaza `your-project` con tu GCP Project ID
-- ============================================================


-- ── 1. Ver los últimos registros cargados ───────────────────
SELECT *
FROM `your-project.cevaldom.otc_operaciones`
WHERE scrape_date = CURRENT_DATE('America/Santo_Domingo')
ORDER BY hora_pacto DESC
LIMIT 100;


-- ── 2. Todas las operaciones de hoy por tipo de tabla ───────
SELECT
  tipo_tabla,
  COUNT(*)        AS operaciones,
  COUNT(DISTINCT emisor) AS emisores
FROM `your-project.cevaldom.otc_operaciones`
WHERE scrape_date = CURRENT_DATE('America/Santo_Domingo')
GROUP BY tipo_tabla
ORDER BY operaciones DESC;


-- ── 3. Volumen diario (últimos 30 días) ─────────────────────
SELECT
  scrape_date,
  tipo_tabla,
  COUNT(*) AS operaciones
FROM `your-project.cevaldom.otc_operaciones`
WHERE scrape_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY scrape_date, tipo_tabla
ORDER BY scrape_date DESC, tipo_tabla;


-- ── 4. Top 10 emisores por número de operaciones ────────────
SELECT
  emisor,
  COUNT(*)   AS operaciones,
  MIN(scrape_date) AS primera_fecha,
  MAX(scrape_date) AS ultima_fecha
FROM `your-project.cevaldom.otc_operaciones`
WHERE emisor IS NOT NULL
GROUP BY emisor
ORDER BY operaciones DESC
LIMIT 10;


-- ── 5. Operaciones CONTADO del mes actual ───────────────────
SELECT
  scrape_date,
  emisor,
  nemotecnico,
  isin,
  monto_nominal,
  moneda,
  yield_valor,
  precio_limpio,
  fecha_pacto,
  registro_otc
FROM `your-project.cevaldom.otc_operaciones`
WHERE tipo_tabla   = 'CONTADO'
  AND scrape_date >= DATE_TRUNC(CURRENT_DATE(), MONTH)
ORDER BY scrape_date DESC, hora_pacto DESC;


-- ── 6. Buscar por emisor específico ─────────────────────────
SELECT
  scrape_date,
  tipo_tabla,
  nemotecnico,
  monto_nominal,
  moneda,
  yield_valor,
  estado
FROM `your-project.cevaldom.otc_operaciones`
WHERE UPPER(emisor) LIKE '%BHD%'   -- cambia por el emisor que necesitas
ORDER BY scrape_date DESC
LIMIT 200;


-- ── 7. Yield promedio por emisor (últimos 90 días) ──────────
SELECT
  emisor,
  tipo_tabla,
  AVG(SAFE_CAST(REPLACE(yield_valor, '%', '') AS FLOAT64)) AS yield_promedio,
  COUNT(*) AS observaciones
FROM `your-project.cevaldom.otc_operaciones`
WHERE scrape_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 90 DAY)
  AND yield_valor IS NOT NULL
  AND yield_valor != ''
GROUP BY emisor, tipo_tabla
HAVING observaciones >= 3
ORDER BY yield_promedio DESC;


-- ── 8. Detección de duplicados (mismo REGISTRO OTC en varios días) ──
SELECT
  registro_otc,
  COUNT(DISTINCT scrape_date) AS dias_aparecio,
  MIN(scrape_date)            AS primera_vez,
  MAX(scrape_date)            AS ultima_vez
FROM `your-project.cevaldom.otc_operaciones`
WHERE registro_otc IS NOT NULL
GROUP BY registro_otc
HAVING dias_aparecio > 1
ORDER BY dias_aparecio DESC;


-- ── 9. Operaciones por moneda ────────────────────────────────
SELECT
  moneda,
  tipo_tabla,
  COUNT(*) AS operaciones
FROM `your-project.cevaldom.otc_operaciones`
WHERE scrape_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY moneda, tipo_tabla
ORDER BY operaciones DESC;


-- ── 10. Vista de los últimos 5 días hábiles ─────────────────
SELECT
  scrape_date,
  tipo_tabla,
  emisor,
  nemotecnico,
  monto_nominal,
  moneda,
  yield_valor,
  estado
FROM `your-project.cevaldom.otc_operaciones`
WHERE scrape_date IN (
  SELECT DISTINCT scrape_date
  FROM `your-project.cevaldom.otc_operaciones`
  ORDER BY scrape_date DESC
  LIMIT 5
)
ORDER BY scrape_date DESC, tipo_tabla, emisor;
