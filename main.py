import pandas as pd
import sqlite3

# Connect to SQLite (creates db file)
conn = sqlite3.connect("nyc_risk.db")

# === Load datasets from local CSV files ===
air = pd.read_csv("data/air_quality.csv")
dogs = pd.read_csv("data/dog_bites.csv")
shootings = pd.read_csv("data/shootings.csv")

# === Write to SQLite ===
air.to_sql("air_quality", conn, if_exists="replace", index=False)
dogs.to_sql("dog_bites", conn, if_exists="replace", index=False)
shootings.to_sql("shootings", conn, if_exists="replace", index=False)

# === Sample analytical querys ===
query = """
SELECT BORO AS borough,
       COUNT(*) AS shooting_count
FROM shootings
GROUP BY BORO
ORDER BY shooting_count DESC;
"""

query = """
SELECT Borough,
       COUNT(*) AS bite_count
FROM dog_bites
GROUP BY Borough
ORDER BY bite_count DESC;
"""

query = """
SELECT [Geo Place Name] AS place,
       AVG([Data Value]) AS avg_value
FROM air_quality
GROUP BY [Geo Place Name]
ORDER BY avg_value DESC
LIMIT 10;
"""

result = pd.read_sql_query(query, conn)
print("Shootings by Borough:")
print(result)

conn.close()
