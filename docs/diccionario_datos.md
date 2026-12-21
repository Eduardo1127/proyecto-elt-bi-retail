# Diccionario de Datos — ELT Autoservicio

## 1. Capa Bronze (`data/warehouse.db`)
Tablas cargadas tal como llegan desde `data/raw/` con todas sus columnas en formato `TEXT` más metadatos de auditoría (`_row_number`, `_source_file`, `_loaded_at`).

| Tabla | Fuente | Descripción |
|---|---|---|
| `bronze_catalogo_productos` | `catalogo_productos.csv` | Catálogo crudo de SKUs, categorías, costos y precios lista. |
| `bronze_tiendas` | `tiendas.csv` | Maestro crudo de sucursales, formatos y regiones. |
| `bronze_ventas_pos` | `ventas_pos.csv` | Transacciones POS crudas por ticket y SKU (incluye errores y duplicados). |
| `bronze_inventario_diario` | `inventario_diario.csv` | Fotografías de inventario, stock mínimo y merma por tienda y SKU. |

---

## 2. Capa Silver (`data/warehouse.db`)

### `silver_ventas` (Registros válidos y deduplicados)
| Columna | Tipo | Regla de calidad / transformación |
|---|---|---|
| `id_ticket` | TEXT | `UPPER(TRIM(id_ticket))`, no vacío. |
| `fecha` | TEXT | Estandarizada a `YYYY-MM-DD` (acepta `YYYY-MM-DD` y `DD/MM/YYYY` válidos). |
| `id_tienda` | TEXT | `UPPER(TRIM(id_tienda))`, existente en `silver_tiendas`. |
| `sku` | TEXT | `UPPER(TRIM(sku))`, existente en `silver_productos`. |
| `cantidad` | INTEGER | Entero estrictamente mayor a `0`. |
| `precio_unitario` | REAL | Decimal estrictamente mayor a `0`. |
| `descuento_monto` | REAL | Decimal `>= 0` y `<= cantidad * precio_unitario`. |

### `silver_ventas_quarantine` (Auditoría de rechazados)
Conserva los valores crudos originales más `motivo_rechazo`:
- `TICKET_NULO`, `SKU_NULO`, `TIENDA_NULA`
- `FECHA_INVALIDA`
- `CANTIDAD_NO_VALIDA`, `PRECIO_NO_VALIDO`, `DESCUENTO_INVALIDO`
- `SKU_NO_EXISTE_EN_CATALOGO`, `TIENDA_NO_EXISTE`
- `DUPLICADO_EXACTO` (detectado por `ROW_NUMBER()` sobre `(id_ticket, fecha, id_tienda, sku)`)

---

## 3. Capa Gold (`data/gold/*.csv` y `data/warehouse.db`)

### `gold_dim_productos`
| Columna | Tipo | Descripción |
|---|---|---|
| `sku` | TEXT (PK) | Identificador único del producto. |
| `nombre_producto` | TEXT | Descripción comercial limpia. |
| `departamento` | TEXT | Departamento normalizado (ej. `Abarrotes`, `Lacteos`, `Perecederos`). |
| `categoria` | TEXT | Categoría del producto. |
| `marca` | TEXT | Marca comercial. |
| `costo_unitario` | REAL | Costo unitario de compra. |
| `precio_lista` | REAL | Precio de lista sugerido. |
| `margen_teorico_pct` | REAL | `(precio_lista - costo_unitario) / precio_lista`. |

### `gold_dim_tiendas`
| Columna | Tipo | Descripción |
|---|---|---|
| `id_tienda` | TEXT (PK) | Identificador único de sucursal (`T-001`..`T-006`). |
| `nombre_tienda` | TEXT | Nombre de la sucursal. |
| `formato` | TEXT | `Hipermercado`, `Supermercado` o `Express`. |
| `ciudad` | TEXT | Ciudad de operación. |
| `region` | TEXT | Región comercial (`Centro`, `Norte`, `Occidente`). |

### `gold_dim_calendario`
| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | TEXT (PK) | Fecha ISO `YYYY-MM-DD`. |
| `anio` | INTEGER | Año calendario. |
| `mes_num` | INTEGER | Mes numérico (`1`–`12`). |
| `mes_nombre` | TEXT | Nombre del mes en español. |
| `anio_mes` | TEXT | Año-mes (`YYYY-MM`). |
| `trimestre` | TEXT | `Q1`–`Q4`. |
| `semana_anio` | INTEGER | Número de semana del año. |
| `dia_semana_num` | INTEGER | `1` (Lunes) a `7` (Domingo). |
| `dia_semana_nombre` | TEXT | Nombre del día. |
| `es_fin_de_semana` | INTEGER | `1` si es Sábado/Domingo, `0` si es entre semana. |

### `gold_fact_ventas`
| Columna | Tipo | Descripción |
|---|---|---|
| `id_ticket` | TEXT | Folio de ticket POS. |
| `fecha` | TEXT (FK) | Relaciona con `gold_dim_calendario[fecha]`. |
| `id_tienda` | TEXT (FK) | Relaciona con `gold_dim_tiendas[id_tienda]`. |
| `sku` | TEXT (FK) | Relaciona con `gold_dim_productos[sku]`. |
| `cantidad` | INTEGER | Unidades vendidas. |
| `precio_unitario` | REAL | Precio unitario aplicado en caja. |
| `descuento_monto` | REAL | Descuento monetario en la línea. |
| `venta_bruta` | REAL | `cantidad * precio_unitario`. |
| `venta_neta` | REAL | `venta_bruta - descuento_monto`. |
| `costo_total` | REAL | `cantidad * costo_unitario`. |
| `margen_bruto` | REAL | `venta_neta - costo_total`. |

### `gold_fact_inventario`
| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | TEXT (FK) | Fecha del corte de inventario. |
| `id_tienda` | TEXT (FK) | Sucursal. |
| `sku` | TEXT (FK) | Producto. |
| `stock_final` | INTEGER | Existencia al cierre del día. |
| `stock_minimo` | INTEGER | Nivel mínimo objetivo por formato de tienda. |
| `merma_unidades` | INTEGER | Unidades mermadas o dañadas. |
| `es_quiebre_stock` | INTEGER | `1` si `stock_final = 0`, `0` en caso contrario. |
| `es_bajo_minimo` | INTEGER | `1` si `0 < stock_final < stock_minimo`. |
| `costo_merma` | REAL | `merma_unidades * costo_unitario`. |

### `gold_kpi_resumen_calidad`
Tabla resumen con conteos de registros `VALIDO` y `RECHAZADO` por `dataset` y `motivo_rechazo`.
