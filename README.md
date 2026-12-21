# Pipeline ELT + Dashboard BI para Autoservicio (Retail)

Proyecto integral de **Ingeniería de Datos y Business Intelligence** orientado al sector de autoservicio/retail. Implementa una arquitectura **Medallion (Bronze → Silver → Gold)** con **Python + SQL (SQLite)**, control automático de calidad de datos con tabla de cuarentena, pruebas automatizadas, modelo estrella y un **dashboard ejecutivo de 3 páginas en Power BI** con tema corporativo personalizado.

---

## Vistas del Dashboard en Power BI

### 1. Resumen Ejecutivo Comercial
KPIs principales (**Venta Neta**, **Margen %**, **Total Tickets**, **Ticket Promedio**, **Crecimiento MoM %**), tendencia mensual, desempeño por departamento y segmentadores interactivos (`formato`, `region`, `mes_nombre`).

![Resumen Ejecutivo](docs/capturas/01_resumen_ejecutivo.jpg)

### 2. Operación de Tiendas, Quiebres de Stock y Merma
Desempeño consolidado por tienda y formato, comparativo de ventas por día de la semana, **Top 5 productos por costo de merma** y **Top 5 productos con mayor quiebre de stock** (usando código de color semántico: azul marino = ingresos, ámbar = merma, coral = alertas de desabasto).

![Operación y Merma](docs/capturas/02_operacion_y_merma.jpg)

### 3. Gobierno y Calidad de Datos
Total de registros procesados, **% de registros rechazados** y desglose por motivo de rechazo aislado en cuarentena antes de publicar los indicadores.

![Calidad de Datos](docs/capturas/03_calidad_de_datos.png)

---

## Principales Hallazgos de Negocio

- **Venta Neta acumulada (ago–nov 2026):** **$903.91 mil** con **Margen bruto de 32.14%** y **Ticket Promedio de $565.65**.
- **Estacionalidad semanal:** **Sábado y Domingo** (~$190 mil c/u) casi duplican la venta promedio de entre semana (~$92–$119 mil).
- **Liderazgo por categoría:** `Electrónica` lidera en ingresos (**$339 mil**), seguida de `Abarrotes` (**$145 mil**) y `Perecederos` (**$131 mil**).
- **Riesgo operativo focalizado:** `Sucursal Centro` genera la mayor venta pero presenta el mayor `% Quiebre Stock` (**10.65%**); `Sucursal Cumbres` registra la mayor merma (**$5,173.00**). Además, `Yogurt Natural 900g` aparece simultáneamente en el **Top 5 de merma** y en el **Top 5 de quiebres de stock**.
- **Calidad de datos verificada:** De **6,632 registros** procesados, se aislaron **37 registros inválidos (0.56%)** en cuarentena — principalmente **`DUPLICADO_EXACTO` (25)** — evitando contaminar los KPIs ejecutivos.

---

## Arquitectura del Flujo ELT

```mermaid
flowchart LR
    A["Fuentes Crudas (data/raw/*.csv)"] -->|"Python (extract_load.py)"| B["Capa Bronze (SQLite texto crudo + auditoría)"]
    B -->|"SQL (01_silver_transform.sql)"| C["Capa Silver (Limpia y tipada)"]
    B -->|"SQL Reglas + ROW_NUMBER()"| Q["Cuarentena (Registros rechazados)"]
    C -->|"SQL (02_gold_model.sql)"| D["Capa Gold (Modelo Estrella)"]
    D -->|"Python Export (data/gold/*.csv)"| E["Power BI Desktop (Dashboards y DAX)"]
    C --> F["Quality Gate (data_quality.py)"]
    D --> F
    F -->|"Reporte automático"| G["docs/reporte_calidad.md"]
```

---

## Estructura del Proyecto

- `src/generate_raw_data.py`: Genera datos realistas de autoservicio (POS, productos, tiendas e inventario) con errores operativos controlados.
- `src/extract_load.py`: Extrae los CSV crudos sin inferir tipos y los carga en tablas `bronze_*` con columnas de trazabilidad (`_row_number`, `_source_file`, `_loaded_at`).
- `sql/01_silver_transform.sql`: Normaliza textos, estandariza fechas (`YYYY-MM-DD` y `DD/MM/YYYY`), valida formatos numéricos, elimina duplicados exactos con `ROW_NUMBER()` y aísla registros inválidos en cuarentena.
- `sql/02_gold_model.sql`: Construye el modelo estrella (`gold_dim_productos`, `gold_dim_tiendas`, `gold_dim_calendario`, `gold_fact_ventas`, `gold_fact_inventario`) y el resumen de calidad (`gold_kpi_resumen_calidad`).
- `src/transform.py`: Ejecuta los scripts SQL y exporta la capa Gold a `data/gold/*.csv` en codificación `utf-8-sig` para Power BI.
- `src/data_quality.py`: Valida conciliación de filas (`Bronze = Silver + Cuarentena`), llaves primarias, integridad referencial y consistencia financiera.
- `main.py`: Orquestador de todo el pipeline de principio a fin.
- `tests/test_pipeline.py`: Pruebas unitarias de extremo a extremo.
- `docs/diccionario_datos.md`: Catálogo técnico de tablas, columnas y reglas de negocio.
- `docs/guia_powerbi_dax.md`: Guía paso a paso para conectar Power BI y copiar medidas DAX listas para usar.
- `docs/reporte_calidad.md`: Reporte automático de calidad generado por el pipeline.
- `docs/capturas/`: Capturas finales de las 3 páginas del dashboard en Power BI.
- `dashboard/tema_corporativo_moderno.json`: Tema personalizado en JSON aplicado en Power BI Desktop (paleta corporativa, tarjetas redondeadas con sombra, etiquetas de datos y formato de tablas).

---

## Cómo Ejecutarlo

1. **Correr el pipeline ELT completo:**
   ```powershell
   python main.py
   ```
   *(Opcional: `python main.py --regenerate-raw` para volver a generar los archivos crudos.)*

2. **Correr las pruebas automatizadas:**
   ```powershell
   python -m unittest discover -s tests -v
   ```

3. **Abrir en Power BI Desktop:**
   Sigue la guía en [docs/guia_powerbi_dax.md](docs/guia_powerbi_dax.md) para cargar `data/gold/*.csv` y construir las visualizaciones.

---

## Uso de Inteligencia Artificial y Validación Técnica

En este proyecto se utilizó apoyo de herramientas de IA para acelerar la generación de código repetitivo (boilerplate), documentación y casos de prueba, aplicando verificación técnica manual sobre cada resultado:

1. **Protección contra casteos silenciosos en SQLite:** `CAST('N/A' AS REAL)` en SQLite devuelve `0.0` en lugar de error; se validó el formato numérico explícitamente con patrones `GLOB` antes de castear para que `'N/A'` y `'dos'` caigan en cuarentena.
2. **Bloqueo de archivos en Windows:** `with sqlite3.connect(...)` en Python solo confirma transacciones, no cierra la conexión. Se centralizó en `src/db.py` un manejador que garantiza `.close()` para evitar bloqueos al limpiar archivos temporales en pruebas.
3. **Conciliación exacta:** Ningún registro desaparece en silencio; toda fila de Bronze termina en Silver o en Cuarentena con su `motivo_rechazo` explícito.
4. **Auditoría en Power Query y DAX:** Durante la construcción del dashboard se detectó y corrigió un doble paso de *Encabezados promovidos* en `gold_kpi_resumen_calidad` (que omitía los `4,003` registros válidos de ventas), una referencia circular temporal en medidas DAX, y la separación correcta entre filtros a nivel de página vs. filtros a nivel de objeto visual (`estado = "RECHAZADO"`).
