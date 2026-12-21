# Reporte de Calidad de Datos y Conciliación ELT

- **Última ejecución:** 2026-12-17 22:59:50 UTC
- **Estado general:** APROBADO

## Controles Automáticos

| Control | Estado | Detalle |
|---|---|---|
| Conciliación Ventas (Bronze = Silver + Cuarentena) | PASS | Bronze=4038, Silver=4003, Cuarentena=35 |
| Conciliación Inventario (Bronze = Silver + Cuarentena) | PASS | Bronze=2594, Silver=2592, Cuarentena=2 |
| Unicidad de llaves primarias en Dimensiones | PASS | Duplicados -> productos=0, tiendas=0, calendario=0 |
| Integridad referencial en gold_fact_ventas | PASS | Huérfanos -> sku=0, tienda=0, fecha=0 |
| Consistencia financiera (venta_neta > 0, cuadre aritmético) | PASS | Registros con anomalía financiera=0 |

## Resumen Ejecutivo (Capa Gold)

- **Tickets válidos:** 1,598
- **Venta neta total:** $903,913.12
- **Margen bruto total:** $290,500.62

## Desglose de Registros en Cuarentena

| Dataset | Motivo de rechazo | Registros |
|---|---|---:|
| inventario_diario | `FECHA_INVALIDA` | 1 |
| inventario_diario | `STOCK_NEGATIVO_O_INVALIDO` | 1 |
| ventas_pos | `DUPLICADO_EXACTO` | 25 |
| ventas_pos | `CANTIDAD_NO_VALIDA` | 3 |
| ventas_pos | `PRECIO_NO_VALIDO` | 2 |
| ventas_pos | `DESCUENTO_INVALIDO` | 1 |
| ventas_pos | `FECHA_INVALIDA` | 1 |
| ventas_pos | `SKU_NO_EXISTE_EN_CATALOGO` | 1 |
| ventas_pos | `SKU_NULO` | 1 |
| ventas_pos | `TIENDA_NO_EXISTE` | 1 |
