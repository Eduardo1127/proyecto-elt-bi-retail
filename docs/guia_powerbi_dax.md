# Guía Paso a Paso: Conectar Power BI Desktop y Medidas DAX

## Paso 1: Cargar la Capa Gold en Power BI Desktop
1. Abre **Power BI Desktop**.
2. Ve a **Inicio → Obtener datos → Texto/CSV** e importa los 6 archivos de `data/gold/`:
   - `gold_dim_productos.csv`
   - `gold_dim_tiendas.csv`
   - `gold_dim_calendario.csv`
   - `gold_fact_ventas.csv`
   - `gold_fact_inventario.csv`
   - `gold_kpi_resumen_calidad.csv`
3. Haz clic en **Cargar** (como la capa Gold ya viene limpia y tipada desde SQL, casi no necesitas transformar nada en Power Query).
   * *Tip:* Verifica en Power Query que la columna `fecha` quede con tipo **Fecha** en `gold_dim_calendario`, `gold_fact_ventas` y `gold_fact_inventario`.

---

## Paso 2: Configurar el Modelo Estrella (Vista de Modelo)
En la **Vista de Modelo** de Power BI, crea estas relaciones **Uno a Varios (`1:*`)**, dirección de filtro **Única** (de Dimensión hacia Hecho):

* `gold_dim_calendario[fecha]` (1) ──▶ (*) `gold_fact_ventas[fecha]`
* `gold_dim_calendario[fecha]` (1) ──▶ (*) `gold_fact_inventario[fecha]`
* `gold_dim_productos[sku]` (1) ──▶ (*) `gold_fact_ventas[sku]`
* `gold_dim_productos[sku]` (1) ──▶ (*) `gold_fact_inventario[sku]`
* `gold_dim_tiendas[id_tienda]` (1) ──▶ (*) `gold_fact_ventas[id_tienda]`
* `gold_dim_tiendas[id_tienda]` (1) ──▶ (*) `gold_fact_inventario[id_tienda]`

*(Deja `gold_kpi_resumen_calidad` como tabla independiente para tu página de Calidad de Datos).*

Marca `gold_dim_calendario` como **Tabla de fechas** (clic derecho → *Marcar como tabla de fechas* → columna `fecha`).

---

## Paso 3: Medidas DAX Recomendadas
Crea una tabla vacía llamada `_Medidas` (*Inicio → Especificar datos*) y agrega estas medidas:

```dax
Venta Neta = SUM(gold_fact_ventas[venta_neta])

Venta Bruta = SUM(gold_fact_ventas[venta_bruta])

Descuento Total = SUM(gold_fact_ventas[descuento_monto])

Margen Bruto = SUM(gold_fact_ventas[margen_bruto])

Margen % = DIVIDE([Margen Bruto], [Venta Neta], 0)

Unidades Vendidas = SUM(gold_fact_ventas[cantidad])

Total Tickets = DISTINCTCOUNT(gold_fact_ventas[id_ticket])

Ticket Promedio = DIVIDE([Venta Neta], [Total Tickets], 0)

Unidades por Ticket = DIVIDE([Unidades Vendidas], [Total Tickets], 0)

Venta Mes Anterior =
CALCULATE(
    [Venta Neta],
    DATEADD(gold_dim_calendario[fecha], -1, MONTH)
)

Crecimiento MoM % =
DIVIDE([Venta Neta] - [Venta Mes Anterior], [Venta Mes Anterior], 0)

Registros Inventario = COUNTROWS(gold_fact_inventario)

Quiebres de Stock = SUM(gold_fact_inventario[es_quiebre_stock])

% Quiebre Stock = DIVIDE([Quiebres de Stock], [Registros Inventario], 0)

Costo Merma = SUM(gold_fact_inventario[costo_merma])

% Registros Rechazados =
DIVIDE(
    CALCULATE(SUM(gold_kpi_resumen_calidad[total_registros]), gold_kpi_resumen_calidad[estado] = "RECHAZADO"),
    SUM(gold_kpi_resumen_calidad[total_registros]),
    0
)
```

---

## Paso 4: Estructura de 3 Páginas para tu Portafolio

1. **Página 1 — Resumen Ejecutivo Comercial:**
   - **Tarjetas KPI:** `Venta Neta`, `Margen %`, `Total Tickets`, `Ticket Promedio`, `Crecimiento MoM %`.
   - **Gráfica de línea:** `Venta Neta` por `anio_mes` (tendencia mensual).
   - **Barras horizontales:** `Venta Neta` y `Margen %` por `departamento` (detectar categorías de alto volumen vs. alto margen).
   - **Segmentadores:** `region`, `formato`, `mes_nombre`.

2. **Página 2 — Operación de Tiendas, Quiebres de Stock y Merma:**
   - **Matriz:** `nombre_tienda` / `formato` vs. `Venta Neta`, `% Quiebre Stock` y `Costo Merma`.
   - **Barras:** Top 5 productos con mayor `Costo Merma` (perecederos/lácteos) y Top 5 con más `Quiebres de Stock`.
   - **Comparativo:** `Venta Neta` entre semana vs. fin de semana (`es_fin_de_semana`).

3. **Página 3 — Gobierno y Calidad de Datos (tu diferenciador):**
   - **Tarjetas:** Total de registros procesados y `% Registros Rechazados`.
   - **Gráfica de barras:** `total_registros` por `motivo_rechazo` (filtrando `estado = "RECHAZADO"`).
   - **Mensaje en entrevista:** *"No solo construyo gráficas; antes de publicar los KPIs, el pipeline separa registros inválidos en cuarentena para no contaminar los reportes de Dirección."*
