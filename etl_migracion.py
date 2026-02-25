import pandas as pd
import pyarrow.parquet as pq
from sqlalchemy import create_engine
from sqlalchemy import text
import time
import gc # Garbage Collector para liberar RAM

engine = create_engine('mysql+pymysql://dw_admin:dw_password@127.0.0.1:3307/market_price_dw')

print("0. Limpiando la base de datos para una corrida fresca...")
with engine.begin() as conn:
    # Apagamos las llaves foráneas temporalmente para poder limpiar las dimensiones
    conn.execute(text("SET FOREIGN_KEY_CHECKS=0;"))
    
    # Vaciamos todas las tablas
    conn.execute(text("TRUNCATE TABLE Fact_Market_Prices;"))
    conn.execute(text("TRUNCATE TABLE Dim_Product;"))
    conn.execute(text("TRUNCATE TABLE Dim_Store;"))
    conn.execute(text("TRUNCATE TABLE Dim_Source;"))
    conn.execute(text("TRUNCATE TABLE Dim_Date;"))
    conn.execute(text("TRUNCATE TABLE Dim_Data_Quality;"))
    
    # Volvemos a encender las reglas de llaves foráneas
    conn.execute(text("SET FOREIGN_KEY_CHECKS=1;"))

print("¡Base de datos limpia! Iniciando lectura de Parquet...")

file_path = 'registers_completo_unificado.parquet'

print("Iniciando migración optimizada...")
start_time = time.time()

# ==============================================================================
# FASE 1: CONSTRUCCIÓN DE DIMENSIONES (Leyendo solo columnas específicas)
# ==============================================================================
print("\n--- FASE 1: Construyendo Dimensiones ---")
# Al usar 'columns=', Pandas NO carga el archivo completo, ahorrando muchísima RAM.

# --- DIM_PRODUCT ---
cols_prod = ['name', 'brand', 'brand_group', 'type', 'tier', 'size', 'size_width', 
             'size_ratio', 'size_rim', 'perf', 'constr', 'load_index', 'speed_rating']
print("Leyendo columnas de Producto...")
dim_product = pd.read_parquet(file_path, columns=cols_prod).drop_duplicates().reset_index(drop=True)
dim_product.index += 1
dim_product.insert(0, 'product_key', dim_product.index)
dim_product['segment'] = 'Consumo'

# --- DIM_STORE ---
cols_store = ['resource', 'store', 'city', 'state', 'zone', 'rate_tax']
print("Leyendo columnas de Tienda...")
dim_store = pd.read_parquet(file_path, columns=cols_store).drop_duplicates().reset_index(drop=True)
dim_store.index += 1
dim_store.insert(0, 'store_key', dim_store.index)
dim_store['country'] = 'Mexico'

# --- DIM_SOURCE ---
cols_source = ['channel', 'user_name', 'user_group', 'subresource']
print("Leyendo columnas de Source...")
dim_source = pd.read_parquet(file_path, columns=cols_source).drop_duplicates().reset_index(drop=True)
dim_source.index += 1
dim_source.insert(0, 'source_key', dim_source.index)

# --- DIM_DATE ---
cols_date = ['date_full', 'date_year', 'date_month', 'date_day']
print("Leyendo columnas de Fecha...")
dim_date = pd.read_parquet(file_path, columns=cols_date).drop_duplicates().reset_index(drop=True)
dim_date['date_full'] = pd.to_datetime(dim_date['date_full'])
dim_date['date_key'] = dim_date['date_full'].dt.strftime('%Y%m%d').astype(int)
dim_date['is_weekend'] = dim_date['date_full'].dt.dayofweek.isin([5, 6])

dim_date = dim_date.drop_duplicates(subset=['date_key']).reset_index(drop=True)

# --- DIM_DATA_QUALITY ---
cols_quality = ['enabled']
print("Leyendo columnas de Calidad...")
dim_quality = pd.read_parquet(file_path, columns=cols_quality).drop_duplicates().reset_index(drop=True)
dim_quality.index += 1
dim_quality.insert(0, 'quality_key', dim_quality.index)
dim_quality.rename(columns={'enabled': 'status_code'}, inplace=True)
dim_quality['is_enabled'] = dim_quality['status_code'] == 1
dim_quality['status_description'] = dim_quality['status_code'].apply(lambda x: 'Habilitado' if x == 1 else 'Deshabilitado')

print("\nCargando dimensiones a MySQL...")
dim_product.to_sql('Dim_Product', con=engine, if_exists='append', index=False)
dim_store.to_sql('Dim_Store', con=engine, if_exists='append', index=False)
dim_source.to_sql('Dim_Source', con=engine, if_exists='append', index=False)
dim_date.to_sql('Dim_Date', con=engine, if_exists='append', index=False)
dim_quality.to_sql('Dim_Data_Quality', con=engine, if_exists='append', index=False)


# ==============================================================================
# FASE 2: PROCESAMIENTO DE FACT TABLE EN BATCHES
# ==============================================================================
print("\n--- FASE 2: Procesando Fact Table en Batches ---")

# ParquetFile nos permite leer el archivo en fragmentos sin cargarlo todo a la RAM
parquet_file = pq.ParquetFile(file_path)
batch_size = 50000  # Ajusta este número si sigue consumiendo mucha RAM
batch_num = 1

for batch in parquet_file.iter_batches(batch_size=batch_size):
    print(f"Procesando Batch {batch_num}...")
    
    # Convertimos solo este pequeño fragmento a Pandas
    df_chunk = batch.to_pandas()
    
    # Limpieza: Solo filas con precio
    df_chunk = df_chunk[df_chunk['price_mn_fr'].notna()]
    
    if df_chunk.empty:
        batch_num += 1
        continue
        
    # Cruces (JOINs)
    df_fact = pd.merge(df_chunk, dim_product, on=cols_prod, how='left')
    df_fact = pd.merge(df_fact, dim_store, on=cols_store, how='left')
    df_fact = pd.merge(df_fact, dim_source, on=cols_source, how='left')
    df_fact['date_key'] = pd.to_datetime(df_fact['date_full']).dt.strftime('%Y%m%d').astype(int)
    
    df_fact.rename(columns={'enabled': 'status_code'}, inplace=True)
    df_fact = pd.merge(df_fact, dim_quality[['quality_key', 'status_code']], on='status_code', how='left')

    # Seleccionamos las columnas finales
    columnas_fact = [
        'product_key', 'store_key', 'source_key', 'date_key', 'quality_key',
        'price_mn_fr', 'price_mn_tx', 'price_og_fr', 'price_og_tx',
        'price_rv_fr', 'price_rv_tx', 'rate_exchange',
        'stock', 'number_tires', 'scrap_link', 'screen_shot', 'comment'
    ]
    fact_market_prices = df_fact[columnas_fact]
    
    # Insertamos este lote a MySQL
    fact_market_prices.to_sql('Fact_Market_Prices', con=engine, if_exists='append', index=False)
    
    # Liberamos memoria explícitamente antes del siguiente ciclo
    del df_chunk, df_fact, fact_market_prices
    gc.collect() 
    
    batch_num += 1

print(f"\n¡ÉXITO! Migración completada en {round(time.time() - start_time, 2)} segundos.")