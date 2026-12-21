-- ============================================================================
-- Capa Gold: Modelo Estrella (Star Schema) listo para Power BI y Analítica
-- Motor: SQLite 3.x
-- ============================================================================

-- 1. Dimensión Productos
DROP TABLE IF EXISTS gold_dim_productos;
CREATE TABLE gold_dim_productos AS
SELECT
    sku,
    nombre_producto,
    departamento,
    categoria,
    marca,
    costo_unitario,
    precio_lista,
    ROUND((precio_lista - costo_unitario) / precio_lista, 4) AS margen_teorico_pct
FROM silver_productos;

-- 2. Dimensión Tiendas
DROP TABLE IF EXISTS gold_dim_tiendas;
CREATE TABLE gold_dim_tiendas AS
SELECT
    id_tienda,
    nombre_tienda,
    formato,
    ciudad,
    region
FROM silver_tiendas;

-- 3. Dimensión Calendario (CTE recursiva cubriendo todo el rango de fechas)
DROP TABLE IF EXISTS gold_dim_calendario;
CREATE TABLE gold_dim_calendario AS
WITH RECURSIVE rango AS (
    SELECT MIN(fecha) AS min_f, MAX(fecha) AS max_f
    FROM (
        SELECT fecha FROM silver_ventas
        UNION ALL
        SELECT fecha FROM silver_inventario
    )
),
fechas(fecha) AS (
    SELECT min_f FROM rango
    UNION ALL
    SELECT date(fecha, '+1 day')
    FROM fechas, rango
    WHERE fecha < max_f
)
SELECT
    fecha,
    CAST(strftime('%Y', fecha) AS INTEGER) AS anio,
    CAST(strftime('%m', fecha) AS INTEGER) AS mes_num,
    CASE CAST(strftime('%m', fecha) AS INTEGER)
        WHEN 1 THEN 'Enero'
        WHEN 2 THEN 'Febrero'
        WHEN 3 THEN 'Marzo'
        WHEN 4 THEN 'Abril'
        WHEN 5 THEN 'Mayo'
        WHEN 6 THEN 'Junio'
        WHEN 7 THEN 'Julio'
        WHEN 8 THEN 'Agosto'
        WHEN 9 THEN 'Septiembre'
        WHEN 10 THEN 'Octubre'
        WHEN 11 THEN 'Noviembre'
        WHEN 12 THEN 'Diciembre'
    END AS mes_nombre,
    strftime('%Y-%m', fecha) AS anio_mes,
    'Q' || CAST(((CAST(strftime('%m', fecha) AS INTEGER) - 1) / 3) + 1 AS TEXT) AS trimestre,
    CAST(strftime('%W', fecha) AS INTEGER) + 1 AS semana_anio,
    CASE CAST(strftime('%w', fecha) AS INTEGER)
        WHEN 0 THEN 7
        ELSE CAST(strftime('%w', fecha) AS INTEGER)
    END AS dia_semana_num,
    CASE CAST(strftime('%w', fecha) AS INTEGER)
        WHEN 1 THEN 'Lunes'
        WHEN 2 THEN 'Martes'
        WHEN 3 THEN 'Miercoles'
        WHEN 4 THEN 'Jueves'
        WHEN 5 THEN 'Viernes'
        WHEN 6 THEN 'Sabado'
        WHEN 0 THEN 'Domingo'
    END AS dia_semana_nombre,
    CASE WHEN CAST(strftime('%w', fecha) AS INTEGER) IN (0, 6) THEN 1 ELSE 0 END AS es_fin_de_semana
FROM fechas;

-- 4. Tabla de Hechos: Ventas
DROP TABLE IF EXISTS gold_fact_ventas;
CREATE TABLE gold_fact_ventas AS
SELECT
    v.id_ticket,
    v.fecha,
    v.id_tienda,
    v.sku,
    v.cantidad,
    v.precio_unitario,
    v.descuento_monto,
    ROUND(v.cantidad * v.precio_unitario, 2) AS venta_bruta,
    ROUND((v.cantidad * v.precio_unitario) - v.descuento_monto, 2) AS venta_neta,
    ROUND(v.cantidad * p.costo_unitario, 2) AS costo_total,
    ROUND(((v.cantidad * v.precio_unitario) - v.descuento_monto) - (v.cantidad * p.costo_unitario), 2) AS margen_bruto
FROM silver_ventas v
INNER JOIN silver_productos p
    ON v.sku = p.sku;

-- 5. Tabla de Hechos: Inventario y Merma
DROP TABLE IF EXISTS gold_fact_inventario;
CREATE TABLE gold_fact_inventario AS
SELECT
    i.fecha,
    i.id_tienda,
    i.sku,
    i.stock_final,
    i.stock_minimo,
    i.merma_unidades,
    CASE WHEN i.stock_final = 0 THEN 1 ELSE 0 END AS es_quiebre_stock,
    CASE WHEN i.stock_final > 0 AND i.stock_final < i.stock_minimo THEN 1 ELSE 0 END AS es_bajo_minimo,
    ROUND(i.merma_unidades * p.costo_unitario, 2) AS costo_merma
FROM silver_inventario i
INNER JOIN silver_productos p
    ON i.sku = p.sku;

-- 6. Tabla Resumen de Calidad de Datos (para pestaña de monitoreo en Power BI)
DROP TABLE IF EXISTS gold_kpi_resumen_calidad;
CREATE TABLE gold_kpi_resumen_calidad AS
SELECT
    'ventas_pos' AS dataset,
    'VALIDO' AS estado,
    'OK' AS motivo_rechazo,
    COUNT(*) AS total_registros
FROM silver_ventas
UNION ALL
SELECT
    'ventas_pos' AS dataset,
    'RECHAZADO' AS estado,
    motivo_rechazo,
    COUNT(*) AS total_registros
FROM silver_ventas_quarantine
GROUP BY motivo_rechazo
UNION ALL
SELECT
    'inventario_diario' AS dataset,
    'VALIDO' AS estado,
    'OK' AS motivo_rechazo,
    COUNT(*) AS total_registros
FROM silver_inventario
UNION ALL
SELECT
    'inventario_diario' AS dataset,
    'RECHAZADO' AS estado,
    motivo_rechazo,
    COUNT(*) AS total_registros
FROM silver_inventario_quarantine
GROUP BY motivo_rechazo;
