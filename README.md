# Market Price Intelligence - Data Warehouse PoC

Prueba de Concepto (PoC) para la migración de una base de datos operativa plana (Flat Table) a una arquitectura analítica dimensional (Star Schema) diseñada para optimizar reportes de Business Intelligence.

## Arquitectura
* **Base de Datos:** MySQL (Dockerizado)
* **Modelado:** Esquema Estrella (Star Schema) tipo Kimball.
* **ETL:** Python (Pandas + PyArrow) procesando grandes volúmenes en memoria mediante *Batching*.

## Resultados del Benchmark (Rendimiento)

Se midió el tiempo de respuesta de una consulta analítica pesada utilizando 5M registros.

| Tipo de Consulta | Flat Table (Anterior) | Esquema Estrella (Nuevo) | Mejora |
| :--- | :--- | :--- | :--- |
| **Agrupación Global (SELECT *)** | Lost Connection (Colapso) | 2 min 1.84 sec | **Estabilidad** |
| **Consulta Filtrada (WHERE)** | 4.12 segundos | **0.02 segundos** | **200x Más Rápido** |

*El modelo dimensional incluye un Índice Cubriente (Covering Index) y el patrón 'Predicate Pushdown' para lograr respuestas en milisegundos en búsquedas específicas de la aplicación web.*

## Cómo ejecutar este proyecto localmente

1. **Levantar el Data Warehouse:**
   ```bash
   docker compose up -d
   ```

   Esto levantará MySQL en el puerto 3307 y ejecutará automáticamente init.sql para crear las dimensiones, la tabla de hechos y los índices.

3. Instalar dependencias:

 ```bash
pip install -r requirements.txt
```


4. Ejecutar el Pipeline ETL:
```bash
python etl_migracion.py
```
