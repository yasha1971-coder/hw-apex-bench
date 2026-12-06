LOAD './duckdb/sqlite_scanner.duckdb_extension';
SET threads = 1;
SET preserve_insertion_order = true;
ATTACH 'trips.sqlite' AS target (TYPE sqlite);
CREATE TABLE target.trips AS
SELECT * FROM read_parquet([
    'source/yellow_tripdata_2024-01.parquet',
    'source/yellow_tripdata_2024-02.parquet',
    'source/yellow_tripdata_2024-03.parquet'
], union_by_name = true);
DETACH target;
