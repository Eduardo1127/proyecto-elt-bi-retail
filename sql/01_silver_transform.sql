-- ============================================================================
-- Capa Silver: Limpieza, estandarización, tipado y cuarentena de errores
-- Motor: SQLite 3.x
-- ============================================================================

-- 1. Catálogo de Productos limpio
DROP TABLE IF EXISTS silver_productos;
CREATE TABLE silver_productos AS
SELECT DISTINCT
    UPPER(TRIM(sku)) AS sku,
    TRIM(nombre_producto) AS nombre_producto,
    UPPER(SUBSTR(TRIM(departamento), 1, 1)) || LOWER(SUBSTR(TRIM(departamento), 2)) AS departamento,
    TRIM(categoria) AS categoria,
    TRIM(marca) AS marca,
    ROUND(CAST(TRIM(costo_unitario) AS REAL), 2) AS costo_unitario,
    ROUND(CAST(TRIM(precio_lista) AS REAL), 2) AS precio_lista
FROM bronze_catalogo_productos
WHERE TRIM(sku) != '';

-- 2. Catálogo de Tiendas limpio
DROP TABLE IF EXISTS silver_tiendas;
CREATE TABLE silver_tiendas AS
SELECT DISTINCT
    UPPER(TRIM(id_tienda)) AS id_tienda,
    TRIM(nombre_tienda) AS nombre_tienda,
    TRIM(formato) AS formato,
    TRIM(ciudad) AS ciudad,
    TRIM(region) AS region
FROM bronze_tiendas
WHERE TRIM(id_tienda) != '';

-- 3. Staging de Ventas POS: normalización + clasificación de errores
DROP TABLE IF EXISTS _stg_ventas_evaluadas;
CREATE TABLE _stg_ventas_evaluadas AS
WITH base AS (
    SELECT
        _row_number,
        _source_file,
        _loaded_at,
        UPPER(TRIM(id_ticket)) AS id_ticket_clean,
        TRIM(fecha) AS fecha_raw,
        UPPER(TRIM(id_tienda)) AS id_tienda_clean,
        UPPER(TRIM(sku)) AS sku_clean,
        TRIM(cantidad) AS cantidad_raw,
        TRIM(precio_unitario) AS precio_raw,
        TRIM(descuento_monto) AS descuento_raw,
        -- Normalización de fecha soportando YYYY-MM-DD y DD/MM/YYYY
        CASE
            WHEN TRIM(fecha) GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                THEN date(TRIM(fecha))
            WHEN TRIM(fecha) GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
                THEN date(
                    SUBSTR(TRIM(fecha), 7, 4) || '-' ||
                    SUBSTR(TRIM(fecha), 4, 2) || '-' ||
                    SUBSTR(TRIM(fecha), 1, 2)
                )
            ELSE NULL
        END AS fecha_iso,
        -- Validación estricta de formato numérico decimal (con signo opcional)
        CASE
            WHEN TRIM(cantidad) != ''
             AND (CASE WHEN SUBSTR(TRIM(cantidad), 1, 1) = '-' THEN SUBSTR(TRIM(cantidad), 2) ELSE TRIM(cantidad) END) != ''
             AND (CASE WHEN SUBSTR(TRIM(cantidad), 1, 1) = '-' THEN SUBSTR(TRIM(cantidad), 2) ELSE TRIM(cantidad) END) NOT GLOB '*[^0-9]*'
                THEN CAST(TRIM(cantidad) AS INTEGER)
            ELSE NULL
        END AS cantidad_num,
        CASE
            WHEN TRIM(precio_unitario) != ''
             AND (CASE WHEN SUBSTR(TRIM(precio_unitario), 1, 1) = '-' THEN SUBSTR(TRIM(precio_unitario), 2) ELSE TRIM(precio_unitario) END) NOT IN ('', '.')
             AND (CASE WHEN SUBSTR(TRIM(precio_unitario), 1, 1) = '-' THEN SUBSTR(TRIM(precio_unitario), 2) ELSE TRIM(precio_unitario) END) NOT GLOB '*[^0-9.]*'
             AND (LENGTH(TRIM(precio_unitario)) - LENGTH(REPLACE(TRIM(precio_unitario), '.', ''))) <= 1
                THEN ROUND(CAST(TRIM(precio_unitario) AS REAL), 2)
            ELSE NULL
        END AS precio_num,
        CASE
            WHEN TRIM(descuento_monto) != ''
             AND (CASE WHEN SUBSTR(TRIM(descuento_monto), 1, 1) = '-' THEN SUBSTR(TRIM(descuento_monto), 2) ELSE TRIM(descuento_monto) END) NOT IN ('', '.')
             AND (CASE WHEN SUBSTR(TRIM(descuento_monto), 1, 1) = '-' THEN SUBSTR(TRIM(descuento_monto), 2) ELSE TRIM(descuento_monto) END) NOT GLOB '*[^0-9.]*'
             AND (LENGTH(TRIM(descuento_monto)) - LENGTH(REPLACE(TRIM(descuento_monto), '.', ''))) <= 1
                THEN ROUND(CAST(TRIM(descuento_monto) AS REAL), 2)
            ELSE NULL
        END AS descuento_num
    FROM bronze_ventas_pos
),
con_reglas AS (
    SELECT
        b.*,
        CASE
            WHEN b.id_ticket_clean = '' THEN 'TICKET_NULO'
            WHEN b.sku_clean = '' THEN 'SKU_NULO'
            WHEN b.id_tienda_clean = '' THEN 'TIENDA_NULA'
            WHEN b.fecha_iso IS NULL THEN 'FECHA_INVALIDA'
            WHEN b.cantidad_num IS NULL OR b.cantidad_num <= 0 THEN 'CANTIDAD_NO_VALIDA'
            WHEN b.precio_num IS NULL OR b.precio_num <= 0 THEN 'PRECIO_NO_VALIDO'
            WHEN b.descuento_num IS NULL OR b.descuento_num < 0 OR b.descuento_num > (b.cantidad_num * b.precio_num)
                THEN 'DESCUENTO_INVALIDO'
            WHEN NOT EXISTS (SELECT 1 FROM silver_productos p WHERE p.sku = b.sku_clean)
                THEN 'SKU_NO_EXISTE_EN_CATALOGO'
            WHEN NOT EXISTS (SELECT 1 FROM silver_tiendas t WHERE t.id_tienda = b.id_tienda_clean)
                THEN 'TIENDA_NO_EXISTE'
            ELSE NULL
        END AS error_validacion
    FROM base b
),
con_dedup AS (
    SELECT
        c.*,
        CASE
            WHEN c.error_validacion IS NOT NULL THEN c.error_validacion
            WHEN ROW_NUMBER() OVER (
                PARTITION BY c.id_ticket_clean, c.fecha_iso, c.id_tienda_clean, c.sku_clean
                ORDER BY c._row_number ASC
            ) > 1 THEN 'DUPLICADO_EXACTO'
            ELSE NULL
        END AS motivo_rechazo
    FROM con_reglas c
)
SELECT * FROM con_dedup;

-- 4. Tabla Silver Ventas (solo registros válidos y únicos)
DROP TABLE IF EXISTS silver_ventas;
CREATE TABLE silver_ventas AS
SELECT
    _row_number,
    id_ticket_clean AS id_ticket,
    fecha_iso AS fecha,
    id_tienda_clean AS id_tienda,
    sku_clean AS sku,
    cantidad_num AS cantidad,
    precio_num AS precio_unitario,
    descuento_num AS descuento_monto,
    _loaded_at
FROM _stg_ventas_evaluadas
WHERE motivo_rechazo IS NULL;

-- 5. Tabla Silver Ventas Cuarentena (auditoría de rechazados)
DROP TABLE IF EXISTS silver_ventas_quarantine;
CREATE TABLE silver_ventas_quarantine AS
SELECT
    _row_number,
    id_ticket_clean AS id_ticket_raw,
    fecha_raw,
    id_tienda_clean AS id_tienda_raw,
    sku_clean AS sku_raw,
    cantidad_raw,
    precio_raw,
    descuento_raw,
    motivo_rechazo,
    _source_file,
    _loaded_at
FROM _stg_ventas_evaluadas
WHERE motivo_rechazo IS NOT NULL;

DROP TABLE IF EXISTS _stg_ventas_evaluadas;

-- 6. Staging y limpieza de Inventario Diario
DROP TABLE IF EXISTS _stg_inventario_evaluado;
CREATE TABLE _stg_inventario_evaluado AS
WITH base AS (
    SELECT
        _row_number,
        _source_file,
        _loaded_at,
        TRIM(fecha) AS fecha_raw,
        UPPER(TRIM(id_tienda)) AS id_tienda_clean,
        UPPER(TRIM(sku)) AS sku_clean,
        TRIM(stock_final) AS stock_raw,
        TRIM(stock_minimo) AS stock_min_raw,
        TRIM(merma_unidades) AS merma_raw,
        CASE
            WHEN TRIM(fecha) GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                THEN date(TRIM(fecha))
            ELSE NULL
        END AS fecha_iso,
        CASE
            WHEN TRIM(stock_final) != '' AND TRIM(stock_final) NOT GLOB '*[^0-9]*'
                THEN CAST(TRIM(stock_final) AS INTEGER)
            ELSE NULL
        END AS stock_num,
        CASE
            WHEN TRIM(stock_minimo) != '' AND TRIM(stock_minimo) NOT GLOB '*[^0-9]*'
                THEN CAST(TRIM(stock_minimo) AS INTEGER)
            ELSE NULL
        END AS stock_min_num,
        CASE
            WHEN TRIM(merma_unidades) != '' AND TRIM(merma_unidades) NOT GLOB '*[^0-9]*'
                THEN CAST(TRIM(merma_unidades) AS INTEGER)
            ELSE NULL
        END AS merma_num
    FROM bronze_inventario_diario
),
con_reglas AS (
    SELECT
        b.*,
        CASE
            WHEN b.fecha_iso IS NULL THEN 'FECHA_INVALIDA'
            WHEN b.stock_num IS NULL OR b.stock_num < 0 THEN 'STOCK_NEGATIVO_O_INVALIDO'
            WHEN b.stock_min_num IS NULL OR b.stock_min_num < 0 THEN 'STOCK_MINIMO_INVALIDO'
            WHEN b.merma_num IS NULL OR b.merma_num < 0 THEN 'MERMA_INVALIDA'
            WHEN NOT EXISTS (SELECT 1 FROM silver_productos p WHERE p.sku = b.sku_clean)
                THEN 'SKU_NO_EXISTE_EN_CATALOGO'
            WHEN NOT EXISTS (SELECT 1 FROM silver_tiendas t WHERE t.id_tienda = b.id_tienda_clean)
                THEN 'TIENDA_NO_EXISTE'
            ELSE NULL
        END AS error_validacion
    FROM base b
),
con_dedup AS (
    SELECT
        c.*,
        CASE
            WHEN c.error_validacion IS NOT NULL THEN c.error_validacion
            WHEN ROW_NUMBER() OVER (
                PARTITION BY c.fecha_iso, c.id_tienda_clean, c.sku_clean
                ORDER BY c._row_number ASC
            ) > 1 THEN 'DUPLICADO_EXACTO'
            ELSE NULL
        END AS motivo_rechazo
    FROM con_reglas c
)
SELECT * FROM con_dedup;

DROP TABLE IF EXISTS silver_inventario;
CREATE TABLE silver_inventario AS
SELECT
    _row_number,
    fecha_iso AS fecha,
    id_tienda_clean AS id_tienda,
    sku_clean AS sku,
    stock_num AS stock_final,
    stock_min_num AS stock_minimo,
    merma_num AS merma_unidades,
    _loaded_at
FROM _stg_inventario_evaluado
WHERE motivo_rechazo IS NULL;

DROP TABLE IF EXISTS silver_inventario_quarantine;
CREATE TABLE silver_inventario_quarantine AS
SELECT
    _row_number,
    fecha_raw,
    id_tienda_clean AS id_tienda_raw,
    sku_clean AS sku_raw,
    stock_raw,
    stock_min_raw,
    merma_raw,
    motivo_rechazo,
    _source_file,
    _loaded_at
FROM _stg_inventario_evaluado
WHERE motivo_rechazo IS NOT NULL;

DROP TABLE IF EXISTS _stg_inventario_evaluado;
