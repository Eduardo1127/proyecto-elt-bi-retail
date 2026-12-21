"""Generador reproducible de datos crudos (sucios) para un autoservicio / retail.

Crea archivos CSV en `data/raw/` simulando errores reales de operación:
- Espacios en blanco y variaciones de mayúsculas/minúsculas en SKUs.
- Formatos de fecha mezclados (YYYY-MM-DD y DD/MM/YYYY) y fechas inválidas.
- Valores no numéricos ("N/A"), cantidades <= 0 y descuentos inválidos.
- SKUs o tiendas inexistentes y registros exactamente duplicados.
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path
import random

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"


PRODUCTOS = [
    ("SKU-1001", "Leche Entera 1L", "Lacteos", "Leche", "Alpina", 18.50, 26.00),
    ("SKU-1002", "Yogurt Natural 900g", "Lacteos", "Yogurt", "Lala", 28.00, 41.50),
    ("SKU-1003", "Queso Panela 400g", "Lacteos", "Quesos", "Fud", 42.00, 59.00),
    ("SKU-1004", "Huevo Blanco 18 pzas", "Perecederos", "Huevo", "San Juan", 39.00, 54.00),
    ("SKU-1005", "Manzana Roja kg", "Perecederos", "Frutas", "Huerta Norte", 31.00, 48.00),
    ("SKU-1006", "Platano Chiapas kg", "Perecederos", "Frutas", "Tropical", 14.00, 24.50),
    ("SKU-1007", "Pechuga de Pollo kg", "Perecederos", "Carnes", "Bachoco", 88.00, 124.00),
    ("SKU-1008", "Pan de Caja Blanco 680g", "Abarrotes", "Panaderia", "Bimbo", 34.00, 47.00),
    ("SKU-1009", "Arroz Super Extra 1kg", "Abarrotes", "Granos", "Verde Valle", 22.00, 33.00),
    ("SKU-1010", "Frijol Negro 1kg", "Abarrotes", "Granos", "Verde Valle", 29.00, 43.00),
    ("SKU-1011", "Aceite Vegetal 900ml", "Abarrotes", "Aceites", "Nutrioli", 35.00, 49.50),
    ("SKU-1012", "Cafe Soluble 200g", "Abarrotes", "Cafe", "Nescafe", 78.00, 115.00),
    ("SKU-1013", "Atun en Agua 140g", "Abarrotes", "Enlatados", "Dolores", 15.50, 23.00),
    ("SKU-1014", "Refresco Cola 2L", "Bebidas", "Refrescos", "Coca-Cola", 26.00, 38.00),
    ("SKU-1015", "Agua Natural 1.5L", "Bebidas", "Agua", "Bonafont", 9.50, 16.00),
    ("SKU-1016", "Jugo de Naranja 1L", "Bebidas", "Jugos", "Jumex", 21.00, 32.00),
    ("SKU-1017", "Cerveza Clara 6-pack", "Bebidas", "Cervezas", "Modelo", 79.00, 114.00),
    ("SKU-1018", "Detergente Polvo 1kg", "Limpieza", "Lavanderia", "Ariel", 37.00, 54.00),
    ("SKU-1019", "Papel Higienico 12 rollos", "Higiene", "Papel", "Petalo", 68.00, 96.00),
    ("SKU-1020", "Shampoo Reparacion 650ml", "Higiene", "Cuidado Capilar", "Pantene", 62.00, 89.00),
    ("SKU-1021", "Pasta Dental 150ml", "Higiene", "Cuidado Bucal", "Colgate", 24.00, 36.50),
    ("SKU-1022", "Audifonos Inalambricos", "Electronica", "Audio", "Xiaomi", 260.00, 449.00),
    ("SKU-1023", "Cable USB-C Carga Rapida", "Electronica", "Accesorios", "Anker", 95.00, 179.00),
    ("SKU-1024", "Foco LED 10W Pack 2", "Electronica", "Iluminacion", "Philips", 55.00, 95.00),
]

TIENDAS = [
    ("T-001", "Sucursal Centro", "Hipermercado", "CDMX", "Centro"),
    ("T-002", "Sucursal Polanco", "Supermercado", "CDMX", "Centro"),
    ("T-003", "Sucursal Express Roma", "Express", "CDMX", "Centro"),
    ("T-004", "Sucursal Valle", "Hipermercado", "Monterrey", "Norte"),
    ("T-005", "Sucursal Cumbres", "Supermercado", "Monterrey", "Norte"),
    ("T-006", "Sucursal Providencia", "Supermercado", "Guadalajara", "Occidente"),
]


def _write_csv(path: Path, headers: list[str], rows: list[list[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def generate_all(seed: int = 42, num_days: int = 120) -> dict[str, int]:
    """Genera los 4 archivos CSV crudos en data/raw/ con errores controlados."""
    rng = random.Random(seed)
    start_date = date(2026, 8, 1)

    # 1. Catálogo de productos (con algo de ruido en texto)
    prod_rows: list[list[object]] = []
    for sku, nombre, depto, cat, marca, costo, precio in PRODUCTOS:
        dirty_nombre = f"  {nombre} " if rng.random() < 0.25 else nombre
        dirty_depto = depto.lower() if rng.random() < 0.2 else depto
        prod_rows.append([sku, dirty_nombre, dirty_depto, cat, marca, costo, precio])
    _write_csv(
        RAW_DIR / "catalogo_productos.csv",
        ["sku", "nombre_producto", "departamento", "categoria", "marca", "costo_unitario", "precio_lista"],
        prod_rows,
    )

    # 2. Catálogo de tiendas
    tienda_rows = [list(t) for t in TIENDAS]
    _write_csv(
        RAW_DIR / "tiendas.csv",
        ["id_tienda", "nombre_tienda", "formato", "ciudad", "region"],
        tienda_rows,
    )

    # 3. Ventas POS (~2,400 registros válidos + errores intencionales)
    ventas_rows: list[list[object]] = []
    ticket_seq = 10000
    for day_offset in range(num_days):
        current_day = start_date + timedelta(days=day_offset)
        # Más tickets en fin de semana
        is_weekend = current_day.weekday() >= 5
        tickets_today = rng.randint(14, 22) if is_weekend else rng.randint(8, 14)

        for _ in range(tickets_today):
            ticket_seq += 1
            id_ticket = f"TCK-{ticket_seq}"
            id_tienda = rng.choice(TIENDAS)[0]
            items_in_ticket = rng.randint(1, 4)
            chosen_prods = rng.sample(PRODUCTOS, k=items_in_ticket)

            for prod in chosen_prods:
                sku, _, depto, _, _, _, precio = prod
                cantidad = rng.randint(1, 5)
                descuento_pct = rng.choice([0.0, 0.0, 0.0, 0.05, 0.10, 0.15])
                descuento_monto = round(cantidad * precio * descuento_pct, 2)

                # Formato de fecha mixto (algunos DD/MM/YYYY)
                fecha_str = (
                    current_day.strftime("%d/%m/%Y")
                    if rng.random() < 0.20
                    else current_day.strftime("%Y-%m-%d")
                )
                # Espacios/minúsculas ocasionales en SKU para probar limpieza
                sku_val = f" {sku.lower()} " if rng.random() < 0.08 else sku

                ventas_rows.append(
                    [id_ticket, fecha_str, id_tienda, sku_val, cantidad, precio, descuento_monto]
                )

    # Inyectar duplicados exactos (25 filas)
    for row in rng.sample(ventas_rows, k=25):
        ventas_rows.append(list(row))

    # Inyectar errores de calidad específicos y auditables
    dirty_cases = [
        ["TCK-99001", "2026-10-15", "T-001", "", 2, 26.00, 0.0],             # SKU vacío
        ["TCK-99002", "2026-10-15", "T-002", "SKU-9999", 1, 50.00, 0.0],     # SKU inexistente
        ["TCK-99003", "2026-10-16", "T-999", "SKU-1001", 3, 26.00, 0.0],     # Tienda inexistente
        ["TCK-99004", "2026-99-99", "T-001", "SKU-1001", 1, 26.00, 0.0],     # Fecha inválida
        ["TCK-99005", "2026-10-17", "T-003", "SKU-1008", 0, 47.00, 0.0],     # Cantidad 0
        ["TCK-99006", "2026-10-17", "T-003", "SKU-1008", -2, 47.00, 0.0],    # Cantidad negativa
        ["TCK-99007", "2026-10-18", "T-004", "SKU-1014", 2, "N/A", 0.0],     # Precio no numérico
        ["TCK-99008", "2026-10-18", "T-004", "SKU-1014", 2, -38.00, 0.0],    # Precio negativo
        ["TCK-99009", "2026-10-19", "T-005", "SKU-1022", 1, 449.00, 600.0],  # Descuento mayor a venta bruta
        ["TCK-99010", "2026-10-20", "T-006", "SKU-1005", "dos", 48.00, 0.0], # Cantidad no numérica
    ]
    ventas_rows.extend(dirty_cases)
    rng.shuffle(ventas_rows)

    _write_csv(
        RAW_DIR / "ventas_pos.csv",
        ["id_ticket", "fecha", "id_tienda", "sku", "cantidad", "precio_unitario", "descuento_monto"],
        ventas_rows,
    )

    # 4. Inventario diario (muestra semanal cada 7 días para mantener tamaño ágil)
    inv_rows: list[list[object]] = []
    for day_offset in range(0, num_days, 7):
        current_day = start_date + timedelta(days=day_offset)
        fecha_str = current_day.strftime("%Y-%m-%d")
        for id_tienda, _, formato, _, _ in TIENDAS:
            base_mult = 2.0 if formato == "Hipermercado" else (1.3 if formato == "Supermercado" else 0.7)
            for sku, _, depto, _, _, _, _ in PRODUCTOS:
                stock_min = int(8 * base_mult)
                # Simular ~7% de quiebre de stock (stock_final = 0)
                stock_final = 0 if rng.random() < 0.07 else rng.randint(2, int(45 * base_mult))
                # Merma mayor en perecederos/lácteos
                if depto in ("Perecederos", "Lacteos"):
                    merma = rng.choices([0, 1, 2, 3], weights=[0.55, 0.25, 0.12, 0.08])[0]
                else:
                    merma = rng.choices([0, 1], weights=[0.93, 0.07])[0]
                inv_rows.append([fecha_str, id_tienda, sku, stock_final, stock_min, merma])

    # Inyectar un par de filas inválidas en inventario
    inv_rows.append(["2026-10-01", "T-001", "SKU-1001", -5, 10, 0])   # Stock negativo
    inv_rows.append(["fecha_mala", "T-002", "SKU-1002", 12, 10, 1])   # Fecha inválida

    _write_csv(
        RAW_DIR / "inventario_diario.csv",
        ["fecha", "id_tienda", "sku", "stock_final", "stock_minimo", "merma_unidades"],
        inv_rows,
    )

    return {
        "catalogo_productos": len(prod_rows),
        "tiendas": len(tienda_rows),
        "ventas_pos": len(ventas_rows),
        "inventario_diario": len(inv_rows),
    }


if __name__ == "__main__":
    counts = generate_all()
    print("Datos crudos generados en data/raw/:")
    for name, count in counts.items():
        print(f"  - {name}.csv: {count} filas")
