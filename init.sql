CREATE DATABASE IF NOT EXISTS market_price_dw;
USE market_price_dw;

CREATE TABLE `Fact_Market_Prices` (
  `fact_key` int AUTO_INCREMENT PRIMARY KEY,
  `product_key` int NOT NULL,
  `store_key` int NOT NULL,
  `source_key` int NOT NULL,
  `date_key` int NOT NULL,
  `quality_key` int NOT NULL COMMENT 'Sustituye a la variable ''enabled''',
  `price_mn_fr` decimal(10,2) COMMENT 'Precio Real Sin Tax',
  `price_mn_tx` decimal(10,2) COMMENT 'Precio Real Con Tax',
  `price_og_fr` decimal(10,2) COMMENT 'Precio Original Sin Tax',
  `price_og_tx` decimal(10,2) COMMENT 'Precio Original Con Tax',
  `price_rv_fr` decimal(10,2) COMMENT 'Precio Auditado Sin Tax',
  `price_rv_tx` decimal(10,2) COMMENT 'Precio Auditado Con Tax',
  `rate_exchange` decimal(10,4) COMMENT 'Para calcular USD al vuelo',
  `screen_shot` varchar(512) COMMENT 'URL o path del screenshot para auditoría',
  `scrap_link` varchar(512) COMMENT 'URL de donde se extrajo el precio',
  `promotion` boolean COMMENT 'Indica si el precio observado es parte de una promoción',
  `comment` varchar(128) COMMENT 'Comentarios adicionales del observador, si los hay',
  `stock` int COMMENT 'Cantidad de producto en stock, si se observa',
  `number_tires` int COMMENT 'Número de llantas para las que se observa el precio, si aplica',
  `id_generator` int COMMENT 'ID del proceso o algoritmo que generó el registro, para trazabilidad',
  `created_at` timestamp DEFAULT (now()),
  `updated_at` timestamp DEFAULT (now())
);

CREATE TABLE `Dim_Product` (
  `product_key` int PRIMARY KEY AUTO_INCREMENT,
  `name` varchar(32) COMMENT 'Source: name. Business ID',
  `brand` varchar(32) COMMENT 'Source: brand. Normalized',
  `brand_group` varchar(32) COMMENT 'Source: brand_group',
  `type` varchar(5) COMMENT 'Source: type',
  `tier` tinyint(4) COMMENT 'Source: tier',
  `segment` varchar(255) COMMENT 'Values: ''Consumo'', ''Comercial''',
  `size` varchar(16) COMMENT 'Source: size',
  `size_width` float COMMENT 'Source: size_width',
  `size_ratio` float COMMENT 'Source: size_ratio',
  `size_rim` float COMMENT 'Source: size_rim',
  `perf` varchar(5) COMMENT 'Source: perf',
  `constr` varchar(7) COMMENT 'Source: constr',
  `position` varchar(32) COMMENT 'Source: position',
  `application` varchar(32) COMMENT 'Source: aplication',
  `load_range` varchar(4) COMMENT 'Source: load_range',
  `load_index` int(11) COMMENT 'Source: load_index',
  `speed_rating` varchar(5) COMMENT 'Source: speed_rating',
  `vehicle` varchar(32) COMMENT 'Source: vehicle'
);

CREATE TABLE `Dim_Store` (
  `store_key` int PRIMARY KEY AUTO_INCREMENT,
  `resource` varchar(32) COMMENT 'Source: resource',
  `store` varchar(32) COMMENT 'Source: store',
  `city` varchar(32) COMMENT 'Source: city',
  `state` varchar(32) COMMENT 'Source: state',
  `zone` varchar(32) COMMENT 'Source: zone',
  `country` varchar(255) COMMENT 'Source: country',
  `rate_tax` decimal(5,2) COMMENT 'Tax rate applicable to the store''s location, crucial for price calculations'
);

CREATE TABLE `Dim_Source` (
  `source_key` int PRIMARY KEY AUTO_INCREMENT,
  `user_name` varchar(64) COMMENT 'Source: user_name',
  `user_group` varchar(32) COMMENT 'Source: user_group',
  `subresource` varchar(50) COMMENT 'Source: subresource',
  `channel` varchar(32) COMMENT 'Source: channel'
);

CREATE TABLE `Dim_Date` (
  `date_key` int PRIMARY KEY COMMENT 'Format YYYYMMDD (e.g. 20260218)',
  `date_full` date COMMENT 'Source: date_full',
  `date_year` int(4) COMMENT 'Source: date_year',
  `date_month` int(2) COMMENT 'Source: date_month',
  `date_day` int(2) COMMENT 'Source: date_day',
  `day_name` varchar(10) COMMENT 'Source: day_name',
  `month_name` varchar(12) COMMENT 'Source: month_name',
  `is_weekend` boolean,
  `week_of_year` int,
  `quarter` int
);

CREATE TABLE `Dim_Data_Quality` (
  `quality_key` int PRIMARY KEY AUTO_INCREMENT,
  `status_code` int COMMENT 'El valor original: 1, 2, 3...',
  `status_description` varchar(255) COMMENT 'Ej: ''Habilitado'', ''Precio Fuera de Rango'', ''Duplicado''',
  `is_enabled` boolean COMMENT '1=True, Otros=False. Facilita filtrar WHERE is_enabled = true'
);

ALTER TABLE `Fact_Market_Prices` ADD FOREIGN KEY (`product_key`) REFERENCES `Dim_Product` (`product_key`);

ALTER TABLE `Fact_Market_Prices` ADD FOREIGN KEY (`store_key`) REFERENCES `Dim_Store` (`store_key`);

ALTER TABLE `Fact_Market_Prices` ADD FOREIGN KEY (`source_key`) REFERENCES `Dim_Source` (`source_key`);

ALTER TABLE `Fact_Market_Prices` ADD FOREIGN KEY (`date_key`) REFERENCES `Dim_Date` (`date_key`);

ALTER TABLE `Fact_Market_Prices` ADD FOREIGN KEY (`quality_key`) REFERENCES `Dim_Data_Quality` (`quality_key`);


-- ==============================================================================
-- 3. ESTRATEGIA DE ÍNDICES (Optimizador analítico)
-- ==============================================================================

-- Índices en las llaves foráneas de la tabla de hechos (Obligatorio para que los JOINs vuelen)
CREATE INDEX idx_fact_product ON Fact_Market_Prices(product_key);
CREATE INDEX idx_fact_store ON Fact_Market_Prices(store_key);
CREATE INDEX idx_fact_date ON Fact_Market_Prices(date_key);
CREATE INDEX idx_fact_source ON Fact_Market_Prices(source_key);

-- Índices en las columnas de las dimensiones por las que más filtra la aplicación web
CREATE INDEX idx_dim_brand ON Dim_Product(brand);
CREATE INDEX idx_dim_size ON Dim_Product(size);
CREATE INDEX idx_dim_tier ON Dim_Product(tier);
CREATE INDEX idx_dim_datefull ON Dim_Date(date_full);
